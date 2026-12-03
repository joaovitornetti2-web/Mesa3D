"""SDF (campos de distância com sinal) para formas orgânicas imprimíveis.

Um SDF é uma função f(p) -> distância até a superfície (negativa dentro). Aqui cada
forma é um objeto `S` chamável em arrays (N, 3) em mm, e os operadores combinam formas:

    a | b               união dura          a & b        interseção
    a - b               subtração           a.suave(b, k) união suave (funde com raio k mm)
    a.cavar(b, k)       subtração suave     a.mover(x,y,z) / a.girar(eixo, graus) / a.escalar(s)
    a.deslocar(f)       soma um campo (ruído) à distância -> superfície irregular
    a.casca(e)          parede oca de espessura e
    a.chao(z=0)         corta tudo abaixo de z (base plana para a mesa)

Converter em malha:  malha(forma, passo=0.4) -> trimesh.Trimesh (fechada, pronta p/ STL).
`passo` é o tamanho do voxel em mm: 0.4 = bom para impressão; 0.25 = detalhe fino (lento).

Só depende de numpy, scikit-image e trimesh.
"""
import numpy as np
import trimesh
from skimage.measure import marching_cubes


class S:
    def __init__(self, f, caixa):
        self.f = f
        self.caixa = np.array(caixa, float)  # [[xmin,ymin,zmin],[xmax,ymax,zmax]] (estimativa)

    def __call__(self, p):
        return self.f(p)

    # --- booleanas
    def __or__(self, o):
        return S(lambda p: np.minimum(self(p), o(p)), _uniao(self.caixa, o.caixa))

    def __and__(self, o):
        return S(lambda p: np.maximum(self(p), o(p)), _inter(self.caixa, o.caixa))

    def __sub__(self, o):
        return S(lambda p: np.maximum(self(p), -o(p)), self.caixa)

    def suave(self, o, k=2.0):
        def f(p):
            a, b = self(p), o(p)
            h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
            return b + (a - b) * h - k * h * (1 - h)
        return S(f, _uniao(self.caixa, o.caixa) + [[-k] * 3, [k] * 3])

    def cavar(self, o, k=2.0):
        def f(p):
            a, b = self(p), -o(p)
            h = np.clip(0.5 - 0.5 * (b - a) / k, 0, 1)
            return b + (a - b) * h + k * h * (1 - h)
        return S(f, self.caixa)

    # --- transformações
    def mover(self, x=0, y=0, z=0):
        t = np.array([x, y, z], float)
        return S(lambda p: self(p - t), self.caixa + t)

    def girar(self, eixo, graus):
        r = trimesh.transformations.rotation_matrix(np.radians(graus), _eixo(eixo))[:3, :3]
        cantos = _cantos(self.caixa) @ r.T
        return S(lambda p: self(p @ r), [cantos.min(0), cantos.max(0)])

    def escalar(self, s):
        s = np.broadcast_to(np.array(s, float), 3)
        k = s.min()  # distância aproximada em escala não uniforme (ok p/ marching cubes)
        return S(lambda p: self(p / s) * k, self.caixa * s)

    # --- superfície
    def deslocar(self, campo, amplitude=1.0):
        a = abs(amplitude)
        return S(lambda p: self(p) + amplitude * campo(p), self.caixa + [[-a] * 3, [a] * 3])

    def casca(self, espessura):
        e = espessura / 2
        return S(lambda p: np.abs(self(p)) - e, self.caixa)

    def chao(self, z=0.0):
        cx = self.caixa.copy()
        cx[0, 2] = max(cx[0, 2], z)
        return S(lambda p: np.maximum(self(p), z - p[:, 2]), cx)


def _eixo(e):
    return {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[e] if isinstance(e, str) else e


def _uniao(a, b):
    return np.array([np.minimum(a[0], b[0]), np.maximum(a[1], b[1])])


def _inter(a, b):
    return np.array([np.maximum(a[0], b[0]), np.minimum(a[1], b[1])])


def _cantos(c):
    return np.array([[x, y, z] for x in c[:, 0] for y in c[:, 1] for z in c[:, 2]])


# ------------------------------------------------------------------ primitivas
def esfera(r):
    return S(lambda p: np.linalg.norm(p, axis=1) - r, [[-r] * 3, [r] * 3])


def elipsoide(rx, ry, rz):
    raios = np.array([rx, ry, rz], float)

    def f(p):  # aproximação de Inigo Quilez
        k0 = np.linalg.norm(p / raios, axis=1)
        k1 = np.linalg.norm(p / raios ** 2, axis=1)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
    return S(f, [-raios, raios])


def caixa(x, y, z, raio=0.0):
    """Caixa centrada na origem, com cantos arredondados de `raio` mm."""
    h = np.array([x, y, z], float) / 2 - raio

    def f(p):
        q = np.abs(p) - h
        return (np.linalg.norm(np.maximum(q, 0), axis=1)
                + np.minimum(q.max(axis=1), 0) - raio)
    return S(f, [-h - raio, h + raio])


def cilindro(r, h, raio=0.0):
    """Cilindro em Z, centrado na origem, borda arredondada de `raio` mm."""
    def f(p):
        d = np.column_stack([np.hypot(p[:, 0], p[:, 1]) - r + raio, np.abs(p[:, 2]) - h / 2 + raio])
        return np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(axis=1), 0) - raio
    return S(f, [[-r, -r, -h / 2], [r, r, h / 2]])


def capsula(a, b, r):
    """Bastão arredondado do ponto a ao ponto b (galhos, ossos, dedos, raízes)."""
    a, b = np.array(a, float), np.array(b, float)
    ba = b - a

    def f(p):
        pa = p - a
        h = np.clip(pa @ ba / (ba @ ba), 0, 1)
        return np.linalg.norm(pa - h[:, None] * ba, axis=1) - r
    return S(f, [np.minimum(a, b) - r, np.maximum(a, b) + r])


def toro(R, r):
    return S(lambda p: np.hypot(np.hypot(p[:, 0], p[:, 1]) - R, p[:, 2]) - r,
             [[-R - r, -R - r, -r], [R + r, R + r, r]])


def semiespaco(normal, d=0.0):
    """Tudo do lado de trás do plano n·p = d (para facetas e cortes retos)."""
    n = np.array(normal, float)
    n /= np.linalg.norm(n)
    return S(lambda p: p @ n - d, [[-1e3] * 3, [1e3] * 3])


# ------------------------------------------------------------------ ruído
def ruido(escala=10.0, oitavas=4, semente=0, ganho=0.5, crista=False):
    """Ruído fractal 3D (valor) em [-1, 1]. `escala` = tamanho dos maiores calombos em mm.
    crista=True dá vincos afiados (rocha estratificada, casca de árvore)."""
    rng = np.random.default_rng(semente)
    tabela = rng.uniform(-1, 1, 4096)
    perm = rng.permutation(4096)

    def h(ix, iy, iz):
        return tabela[perm[(perm[(perm[ix & 4095] + iy) & 4095] + iz) & 4095]]

    def valor(p):
        i = np.floor(p).astype(np.int64)
        t = p - i
        t = t * t * t * (t * (t * 6 - 15) + 10)  # suavização quíntica
        x, y, z = i[:, 0], i[:, 1], i[:, 2]
        tx, ty, tz = t[:, 0], t[:, 1], t[:, 2]
        def lerp(a, b, s):
            return a + (b - a) * s
        c = [[[h(x + dx, y + dy, z + dz) for dz in (0, 1)] for dy in (0, 1)] for dx in (0, 1)]
        return lerp(lerp(lerp(c[0][0][0], c[0][0][1], tz), lerp(c[0][1][0], c[0][1][1], tz), ty),
                    lerp(lerp(c[1][0][0], c[1][0][1], tz), lerp(c[1][1][0], c[1][1][1], tz), ty), tx)

    def f(p):
        tot, amp, freq, norma = 0.0, 1.0, 1.0 / escala, 0.0
        for o in range(oitavas):
            v = valor(p * freq + o * 17.3)
            if crista:
                v = 1 - 2 * np.abs(v)
            tot = tot + amp * v
            norma += amp
            amp *= ganho
            freq *= 2.03
        return tot / norma
    return f


# ------------------------------------------------------------------ malha
def malha(forma, passo=0.4, margem=None, max_voxels=6e7):
    """Amostra o SDF numa grade e extrai a superfície (marching cubes)."""
    margem = 2 * passo if margem is None else margem
    # deslocamento "irracional" da grade: planos como chao(z=0) não caem sobre nós
    # (valor exatamente 0 nos nós gera faces duplicadas no marching cubes)
    lo = forma.caixa[0] - margem - passo * 0.3183
    hi = forma.caixa[1] + margem
    n = np.ceil((hi - lo) / passo).astype(int) + 1
    if np.prod(n) > max_voxels:
        raise ValueError(f"grade {n} grande demais; aumente passo (agora {passo} mm)")
    xs, ys, zs = (np.linspace(lo[i], lo[i] + (n[i] - 1) * passo, n[i]) for i in range(3))
    vol = np.empty(n, np.float32)
    gy, gz = np.meshgrid(ys, zs, indexing="ij")
    yz = np.column_stack([gy.ravel(), gz.ravel()])
    for i, x in enumerate(xs):  # fatia por fatia: memória baixa
        pts = np.column_stack([np.full(len(yz), x), yz])
        vol[i] = forma(pts).reshape(n[1], n[2])
    # força a borda "fora" para a malha sair fechada
    vol[[0, -1], :, :] = vol[:, [0, -1], :] = vol[:, :, [0, -1]] = passo
    v, f, _, _ = marching_cubes(vol, 0.0, spacing=(passo,) * 3)
    m = trimesh.Trimesh(v + lo, f[:, ::-1], process=True)
    # descarta fragmentos soltos (< 1% do volume da peça principal): não imprimem
    partes = m.split(only_watertight=False)
    if len(partes) > 1:
        vols = np.array([abs(pt.volume) for pt in partes])
        m = trimesh.util.concatenate([pt for pt, vo in zip(partes, vols) if vo >= 0.01 * vols.max()])
    m.fix_normals()
    return m

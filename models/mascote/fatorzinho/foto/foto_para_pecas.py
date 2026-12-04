#!/usr/bin/env python3
"""Fatorzinho fiel à foto: malha gerada da imagem (Hunyuan3D-2) -> peças articuladas coloridas.

1. fecha a malha por voxels (0.3 mm) e escala para ALTURA;
2. pinta cada voxel da superfície projetando a foto (frente, lateral, costas) e espalha a cor para dentro;
3. corta cabeça / tronco / 2 braços / 2 mãos / 2 pernas com folga entre elas;
4. gera a superfície de cada peça e cor (marching cubes suavizado) e coloca as juntas de bola
   (bola com fendas numa peça, cavidade com boca menor na outra) com booleanas exatas (manifold3d);
5. grava saida/partes/<peca>_<cor>.stl (posição de impressão) e saida/montado/... (posição no boneco).

Uso: python3 foto_para_pecas.py [--altura 100]
Depois: python3 ../montar_3mf.py foto/saida   (3MF colorido, STL de teste, prévias)
"""
import argparse
from pathlib import Path

import manifold3d as mf
import numpy as np
import scipy.ndimage as nd
import trimesh
from PIL import Image
from skimage.measure import marching_cubes

AQUI = Path(__file__).resolve().parent
CORES = ["branco", "azul", "pele", "marrom"]

ap = argparse.ArgumentParser()
ap.add_argument("--fonte", choices=["meshy", "hunyuan"], default="meshy",
                help="meshy: malha+textura do Meshy (cores pela textura); hunyuan: malha sem textura (cores projetadas da foto)")
ap.add_argument("--altura", type=float, default=100.0)
ap.add_argument("--voxel", type=float, default=0.3)
ap.add_argument("--interf", type=float, default=0.35, help="boca do encaixe menor que a bola, por lado (mm)")
ap.add_argument("--folga-bola", type=float, default=0.0, help="folga bola/cavidade por lado (mm)")
ap.add_argument("--fenda", type=float, default=1.0, help="largura da fenda da bola (mm)")
ap.add_argument("--fendas", type=int, default=2, choices=[0, 1, 2], help="2 = em cruz (bola mais macia), 1 = uma só (segura mais)")
ap.add_argument("--haste", type=float, default=0.55, help="raio da haste da bola / raio da bola (mais grosso = mais forte)")
ap.add_argument("--vao", type=float, default=1.0, help="vão entre peças nos cortes (mm)")
ap.add_argument("--superficie", choices=["lisa", "voxel"], default="lisa",
                help="lisa: superfície original da malha (voxels só para cores); voxel: superfície por marching cubes")
ap.add_argument("--sem-pulso", action="store_true", help="mão colada no braço (boneco pequeno: bola do pulso fica fraca)")
ap.add_argument("--d-quadril", type=float, default=9.0, help="bola do quadril no boneco de 100 mm (mm)")
ap.add_argument("--saida", default="saida", help="pasta de saída (dentro de foto/)")
A = ap.parse_args()
S = AQUI / A.saida
# medidas de cada malha (boneco de 100 mm): centro x, corte do quadril, do pescoço, do pulso, centro y do pescoço
CFG = {"hunyuan": dict(glb="hunyuan_bruto.glb", xc=29.6, zq=18.6, zp=50.4, zw=32.0, yc=22.0),
       "meshy": dict(glb="meshy/meshy.glb", xc=30.65, zq=20.0, zp=50.4, zw=33.2, yc=23.0)}[A.fonte]
E = A.altura / 100.0          # medidas abaixo são para o boneco de 100 mm
P = A.voxel

# ---------------------------------------------------------------- 1. voxels
m = trimesh.load(AQUI / CFG["glb"]).to_geometry()
m.apply_transform(np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]]))  # Y-up -> Z-up, frente = -Y
m.apply_translation(-m.bounds[0])
m.apply_scale(A.altura / m.extents[2])
vx = m.voxelized(P, method="subdivide")
occ = np.pad(nd.binary_fill_holes(vx.matrix), 3)
org = vx.transform[:3, 3] - 3 * P
print(f"voxels {occ.shape}, volume {occ.sum() * P**3 / 1000:.1f} cm³")
I, J, K = np.indices(occ.shape, sparse=True)
X, Y, Z = org[0] + I * P, org[1] + J * P, org[2] + K * P

# ---------------------------------------------------------------- 3. cortes
xc = CFG["xc"] * E
vao = A.vao / 2
Z_QUADRIL, Z_PESCOCO = CFG["zq"] * E, CFG["zp"] * E
# plano entre braço e tronco (vista de frente): |x - xc| = 15.2 - 0.2556 (z - 30)
nb = np.array([1, 0, 0.2556]) / np.linalg.norm([1, 0, 0.2556])     # normal (lado +x), aponta para fora


def lado_braco(sgn):
    return ((sgn * (X - xc)) * nb[0] + (Z - 30 * E) * nb[2] - 15.2 * E * nb[0])  # >0 = braço


peca = np.zeros(occ.shape, np.int8)  # 0 nada/vão
peca[(Z >= Z_PESCOCO + vao) & occ] = 1                                      # cabeça
meio = (Z > Z_QUADRIL + vao) & (Z < Z_PESCOCO - vao) & occ
sd, se = lado_braco(-1), lado_braco(1)
peca[meio & (X < xc) & (sd < -vao)] = 2
peca[meio & (X >= xc) & (se < -vao)] = 2                                   # tronco
peca[meio & (X < xc) & (sd > vao)] = 3                                     # braço/mão direita (figura)
peca[meio & (X >= xc) & (se > vao)] = 4
peca[(Z < Z_QUADRIL - vao) & occ & (X < xc)] = 5                          # perna direita
peca[(Z < Z_QUADRIL - vao) & occ & (X >= xc)] = 6

# pulso: plano perpendicular ao braço (que desce inclinado para fora)
JUNTAS = {}
PULSO = {}
for idp, sgn, nm in [(3, -1, "d"), (4, 1, "e")]:
    a_desce = np.array([sgn * 0.2556, 0, -1.0])
    a_desce /= np.linalg.norm(a_desce)
    reg = peca == idp
    zz = np.broadcast_to(Z, occ.shape)[reg]
    xx = np.broadcast_to(X, occ.shape)[reg]
    yy = np.broadcast_to(Y, occ.shape)[reg]
    fat = np.abs(zz - CFG["zw"] * E) < 0.5 * E
    W = np.array([xx[fat].mean(), yy[fat].mean(), CFG["zw"] * E])
    t = (X - W[0]) * a_desce[0] + (Y - W[1]) * a_desce[1] + (Z - W[2]) * a_desce[2]
    PULSO[nm] = (a_desce, W)
    if not A.sem_pulso:
        mao = reg & (t > vao)
        vaop = reg & (np.abs(t) <= vao)
        peca[vaop] = 0
        peca[mao] = 6 + (1 if nm == "d" else 2)                                 # 7 mão d, 8 mão e
        JUNTAS[f"pulso_{nm}"] = dict(face=W - a_desce * vao, dir=-a_desce, D=6.5 * E, bola=6 + (1 if nm == "d" else 2),
                                     enc=idp, teto=None)
    # ombro: centro da face de contato braço/tronco na altura do ombro
    s = lado_braco(sgn)
    fat = reg & (np.abs(s) < 1.5) & (np.abs(Z - 44 * E) < 3 * E)
    fat |= meio & (np.abs(s) < vao + 0.6) & (np.abs(Z - 44 * E) < 3 * E) & ((X - xc) * sgn > 0)
    pts = np.stack([np.broadcast_to(c, occ.shape)[fat] for c in (X, Y, Z)], 1)
    c = pts.mean(0)
    no = np.array([sgn * nb[0], 0, nb[2]])
    c = c - no * (np.dot(c - [xc, 0, 30 * E], no) - 15.2 * E * nb[0])           # projeta no plano
    JUNTAS[f"ombro_{nm}"] = dict(face=c - no * vao, dir=-no, D=8 * E, bola=idp, enc=2, teto=[0, 0, 1])

for idp, nm in [(5, "d"), (6, "e")]:
    reg = (peca == idp) & (np.abs(Z - (Z_QUADRIL - vao - 0.6)) < 0.5)
    pts = np.stack([np.broadcast_to(c, occ.shape)[reg] for c in (X, Y)], 1).mean(0)
    JUNTAS[f"quadril_{nm}"] = dict(face=np.array([*pts, Z_QUADRIL + vao]), dir=np.array([0, 0, 1.0]), D=A.d_quadril * E,
                                   bola=idp, enc=2, teto=[0, 0, 1], sentido_face=-1)
reg = (peca == 2) & (np.abs(Z - (Z_PESCOCO - vao - 0.6)) < 0.5)
pts = np.stack([np.broadcast_to(c, occ.shape)[reg] for c in (X, Y)], 1).mean(0)
JUNTAS["pescoco"] = dict(face=np.array([*pts, Z_PESCOCO + vao]), dir=np.array([0, 0, 1.0]), D=10 * E,
                         bola=2, enc=1, teto=[0, 0, 1])
# ---------------------------------------------------------------- 2. cores pela foto
PALETA = [  # (rgb, cor)
    ((236, 233, 238), 0), ((205, 200, 210), 0), ((180, 178, 190), 0),
    ((35, 58, 105), 1), ((55, 82, 135), 1), ((25, 40, 75), 1),
    ((246, 208, 172), 2), ((222, 168, 128), 2), ((200, 140, 105), 2), ((234, 132, 130), 2),
    ((55, 37, 33), 3), ((97, 75, 73), 3), ((85, 25, 18), 3), ((30, 22, 20), 3)]
PAL = np.array([p[0] for p in PALETA], float)
PLAB = np.array([p[1] for p in PALETA])


def mascara(im):
    a = np.asarray(im, float)
    bg = np.array([236, 238, 249.0])
    fg = np.linalg.norm(a - bg, axis=2) > 22
    fg = nd.binary_fill_holes(nd.binary_opening(fg, iterations=1))
    lab, n = nd.label(fg)
    if n > 1:
        fg = lab == (np.argmax(nd.sum(fg, lab, range(1, n + 1))) + 1)
    return a, fg


vistas = {}
for nome, arq, flip in [("frente", "frente.png", False), ("costas", "traseira.png", False),
                        ("esq", "lateral.png", False), ("dir", "lateral.png", True)]:
    im = Image.open(AQUI / arq).convert("RGB")
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    vistas[nome] = mascara(im)

sup = occ & ~nd.binary_erosion(occ)
si, sj, sk = np.nonzero(sup)
g = nd.gaussian_filter(occ.astype(np.float32), 1.5)
n = -np.stack([nd.sobel(g, a)[si, sj, sk] for a in range(3)], 1)
n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
px, py, pz = org[0] + si * P, org[1] + sj * P, org[2] + sk * P

# visibilidade: o voxel é o primeiro (até 0.9 mm) na direção da câmera
jmin = np.where(occ.any(1), occ.argmax(1), 99999)
jmax = np.where(occ.any(1), occ.shape[1] - 1 - occ[:, ::-1].argmax(1), -1)
imin = np.where(occ.any(0), occ.argmax(0), 99999)
imax = np.where(occ.any(0), occ.shape[0] - 1 - occ[::-1].argmax(0), -1)
vis = {"frente": sj <= jmin[si, sk] + 3, "costas": sj >= jmax[si, sk] - 3,
       "esq": si >= imax[sj, sk] - 3, "dir": si <= imin[sj, sk] + 3}
peso = {"frente": -n[:, 1], "costas": n[:, 1], "esq": n[:, 0], "dir": -n[:, 0]}
horiz = {"frente": px, "costas": -px, "esq": py, "dir": -py}


# pontos de referência medidos (malha de 100 mm: altura z -> linha da foto de frente; frente.png tem 790 px)
REF_Z = np.array([0, 9, 20.5, 29.5, 37, 43.5, 49, 51, 55, 58.5, 63.5, 69, 79.5, 99.5])
REF_V = np.array([780, 705, 605, 545, 460, 415, 385, 375, 343, 298, 270, 240, 130, 12])
FX, FC = 7.55, (243, 29.4)   # px por mm na horizontal, e (coluna, x da malha) do centro


def amostra(nome, h, v):
    a, fg = vistas[nome]
    vf = np.interp(v / E, REF_Z, REF_V)
    if nome == "frente":
        u, w = FC[0] + (h / E - FC[1]) * FX, vf
    else:
        rows, cols = np.nonzero(fg)
        k = (rows.max() - rows.min()) / (REF_V[0] - REF_V[-1])
        w = rows.min() + (vf - REF_V[-1]) * k
        hh = {"costas": -X.ravel(), "esq": Y.ravel(), "dir": -Y.ravel()}[nome]
        ocup = occ.any(2)
        hv = hh[ocup.any(1)] if nome == "costas" else hh[ocup.any(0)]
        u = (cols.min() + cols.max()) / 2 + (h - (hv.min() + hv.max()) / 2) * FX / E * k
    u = np.clip(np.round(u).astype(int), 0, a.shape[1] - 1)
    w = np.clip(np.round(w).astype(int), 0, a.shape[0] - 1)
    return a[w, u], fg[w, u]


# cores possíveis em cada peça (0 vão, 1 cabeça, 2 tronco, 3-4 braços, 5-6 pernas, 7-8 mãos)
PERM = np.array([[1, 1, 1, 1], [1, 0, 1, 1], [1, 1, 1, 0], [1, 1, 1, 0], [1, 1, 1, 0],
                 [1, 1, 0, 0], [1, 1, 0, 0], [0, 0, 1, 0], [0, 0, 1, 0]], bool)
_, ind = nd.distance_transform_edt(peca == 0, return_indices=True)
pecaq = peca[tuple(ind)]
del ind
pv = pecaq[si, sj, sk]
# onde cada cor pode aparecer (pela foto): evita sombra virar outra cor
zz, xr, fr = pz / E, np.abs(px / E - CFG["xc"]), n[:, 1] < -0.3
rpesc = np.hypot(px / E - CFG["xc"], py / E - CFG["yc"])
perm = PERM[pv].copy()
cab, tro, bra, per = pv == 1, pv == 2, (pv == 3) | (pv == 4), (pv == 5) | (pv == 6)
perm[tro, 1] &= ((zz < 30.5) | ((zz > 44) & (rpesc < 13)) | (fr & (zz > 40.5) & (xr < 2.0)))[tro]   # o logo entra depois, vetorial
if A.fonte == "hunyuan":
  perm[cab, 0] &= (fr & (zz > 62) & (zz < 75))[cab]
  perm[cab, 2] &= (((zz < 80) & (n[:, 1] < -0.15)) | ((zz < 67) & (np.abs(n[:, 0]) > 0.45)) | (zz < 57))[cab]
  perm[tro, 2] &= (zz > 48.5)[tro]
  perm[bra, 1] &= ((zz > 33) & (zz < 42))[bra]
  perm[bra, 2] &= (zz < 41)[bra]
  perm[bra, 0] &= (zz > 35)[bra]
  perm[per, 0] &= ((zz < 6) | (fr & (zz < 9.5)))[per]
  perm[per, 1] &= (zz > 2.2)[per]   # sola branca em volta
rot = -np.ones(len(si), int)
LOGO = dict(XC=CFG["xc"] - 0.2, ZTOPO=37.0, LARG=17.5)
if A.fonte == "meshy":  # cor = textura do Meshy no ponto da malha mais perto de cada voxel da superfície
    TEXPAL = [((49, 23, 16), 3), ((43, 18, 11), 3), ((254, 202, 164), 2), ((235, 150, 140), 2), ((183, 99, 87), 3), ((120, 40, 30), 3),
              ((8, 44, 93), 1), ((8, 38, 82), 1), ((95, 97, 114), 1),
              ((249, 245, 253), 0), ((230, 224, 233), 0), ((174, 165, 169), 0)]
    TP = np.array([t[0] for t in TEXPAL], float)
    TL = np.array([t[1] for t in TEXPAL])
    pts = np.stack([px, py, pz], 1)
    _, _, fi = trimesh.proximity.closest_point(m, pts)
    cp = trimesh.triangles.closest_point(m.triangles[fi], pts)
    bc = trimesh.triangles.points_to_barycentric(m.triangles[fi], cp)
    uv = (m.visual.uv[m.faces[fi]] * bc[:, :, None]).sum(1)
    tex = np.asarray(m.visual.material.baseColorTexture.convert("RGB"))
    th, tw = tex.shape[:2]
    rgb = tex[np.clip(((1 - uv[:, 1] % 1) * th).astype(int), 0, th - 1), np.clip((uv[:, 0] % 1 * tw).astype(int), 0, tw - 1)].astype(float)
    d = np.linalg.norm(rgb[:, None, :] - TP[None], axis=2)
    livre = TL[d.argmin(1)]
    # onde está o logo na textura: azul na frente do peito -> posição do logo vetorial
    peito = tro & fr & (zz > 30.5) & (zz < 41.5) & (xr < 13)
    lg = peito & (livre == 1)
    if lg.sum() > 50:
        xs, zs = px[lg] / E, pz[lg] / E
        x0, x1 = np.percentile(xs, [1, 99]); z1 = np.percentile(zs, 99)
        LOGO = dict(XC=(x0 + x1) / 2, ZTOPO=z1, LARG=(x1 - x0))
        print(f"logo na textura: centro x {LOGO['XC']:.1f}, topo z {z1:.1f}, largura {LOGO['LARG']:.1f} mm")
    perm[peito, 2] = False      # letras da textura viram branco; o vetorial entra por cima
    d[~perm[:, TL]] = 1e9
    rot = TL[d.argmin(1)]
else:
  melhor = np.full(len(si), -1.0)
  for nome in vistas:
    rgb, ok = amostra(nome, horiz[nome], pz)
    d = np.linalg.norm(rgb[:, None, :] - PAL[None], axis=2)
    d[~perm[:, PLAB]] = 1e9
    lab = PLAB[d.argmin(1)]
    w = np.where(vis[nome] & ok, peso[nome], -1)
    usa = w > np.maximum(melhor, 0.05)
    rot[usa] = lab[usa]
    melhor[usa] = w[usa]
print("superfície sem cor (preenchida pelo vizinho):", (rot < 0).mean().round(3))

cor = np.full(occ.shape, -1, np.int8)
cor[si[rot >= 0], sj[rot >= 0], sk[rot >= 0]] = rot[rot >= 0]
_, ind = nd.distance_transform_edt(cor < 0, return_indices=True)
cor = cor[tuple(ind)]
del ind
cor[~occ] = -1
for _ in range(2):  # filtro de moda 3×3×3: tira pontinhos soltos
    cont = np.stack([nd.uniform_filter((cor == c).astype(np.float32), 3) * PERM[pecaq, c] for c in range(4)])
    cor = np.where(occ, cont.argmax(0), -1).astype(np.int8)
    del cont
for c in range(4):  # manchas com menos de ~1 mm³ viram a cor vizinha
    lab, nl = nd.label(cor == c)
    tam = nd.sum(np.ones_like(lab), lab, range(1, nl + 1))
    peq = np.isin(lab, np.nonzero(tam < 40)[0] + 1)
    cor[peq] = -2
_, ind = nd.distance_transform_edt(cor == -2, return_indices=True)
cor = cor[tuple(ind)]
del ind
cor[~occ] = -1

NOMES = {1: "cabeca", 2: "tronco", 3: "braco_d", 4: "braco_e", 5: "perna_d", 6: "perna_e", 7: "mao_d", 8: "mao_e"}
if A.sem_pulso:
    del NOMES[7], NOMES[8]
# o braço imprime com a bola do ombro para cima: o "teto" da cavidade do pulso é essa direção
for nm in "de" if not A.sem_pulso else "":
    JUNTAS[f"pulso_{nm}"]["teto"] = JUNTAS[f"ombro_{nm}"]["dir"]
for k in NOMES:  # cada peça fica só com o pedaço maior (lascas soltas do corte viram vão)
    lab, nl = nd.label(peca == k)
    if nl > 1:
        tam = nd.sum(np.ones_like(lab), lab, range(1, nl + 1))
        peca[(lab > 0) & (lab != np.argmax(tam) + 1)] = 0
for k in NOMES:
    print(f"  {NOMES[k]:8s} {np.sum(peca == k) * P**3 / 1000:5.1f} cm³  pedaços: {nd.label(peca == k)[1]}")

# ---------------------------------------------------------------- 4. malhas
def to_mf(t):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))


def to_tm(M):
    M = M.simplify(0.002)   # junta vértices quase iguais (senão o STL em float32 vira não-manifold)
    partes = [q for q in M.decompose() if q.volume() > 0.05]
    if partes:
        M = mf.Manifold.batch_boolean(partes, mf.OpType.Add)
    mm = M.to_mesh()
    remap = np.arange(len(mm.vert_properties))
    if len(mm.merge_from_vert):
        remap[np.asarray(mm.merge_from_vert)] = np.asarray(mm.merge_to_vert)
    t = trimesh.Trimesh(mm.vert_properties[:, :3], remap[np.asarray(mm.tri_verts)], process=False)
    t.merge_vertices()
    # tira faces degeneradas e pares de faces opostas (lâminas de espessura zero que sobram nos cortes)
    f = t.faces
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    _, inv, cnt = np.unique(np.sort(f, axis=1), axis=0, return_inverse=True, return_counts=True)
    ok &= cnt[inv.ravel()] == 1
    t.update_faces(ok)
    t.remove_unreferenced_vertices()
    return t


def superficie(mask):
    idx = np.argwhere(mask)
    lo, hi = np.maximum(idx.min(0) - 4, 0), np.minimum(idx.max(0) + 5, mask.shape)
    sub = nd.gaussian_filter(mask[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]].astype(np.float32), 0.8)
    sub = np.pad(sub, 1)
    v, f, _, _ = marching_cubes(sub, 0.5, spacing=(P, P, P))
    t = trimesh.Trimesh(v + org + (lo - 1) * P, f[:, ::-1])
    t.update_faces(t.nondegenerate_faces())
    t.merge_vertices()
    return t


def alinhar(d):
    return trimesh.geometry.align_vectors([0, 0, 1], np.asarray(d, float))


def bola(j):
    r = j["D"] / 2
    rh = r * A.haste
    prof = max(np.sqrt(max(r * r - (j["D"] / 2 - A.interf) ** 2, 0)) + 0.4, 0.27 * j["D"])
    haste = prof + 2 * vao + 2.573
    b = mf.Manifold.sphere(r, 64)
    if rh < r * 0.7:   # cone de apoio da bola (haste fina); haste grossa já apoia a bola sozinha
        b += mf.Manifold.cylinder(r * 0.707 - rh, rh, r * 0.707, 48).translate([0, 0, -r * 0.707 - (r * 0.707 - rh)])
    b += mf.Manifold.cylinder(haste, rh, rh, 48).translate([0, 0, -haste])
    for a in (0, 90)[:A.fendas]:
        b -= mf.Manifold.cube([A.fenda, 2 * r + 2, 2 * r]).translate([-A.fenda / 2, -r - 1, -0.4 * r]).rotate([0, 0, a])
    T = alinhar(j["dir"])
    T[:3, 3] = j["face"] + np.asarray(j["dir"]) * prof
    return b.transform(T[:3]), T[:3, 3]


def encaixe(j, centro):
    r = j["D"] / 2 + A.folga_bola
    Do = j["D"] - 2 * A.interf
    d0 = np.sqrt(max(r * r - Do * Do / 4, 0))
    teto = alinhar(j["teto"])
    teto[:3, 3] = centro
    gota = mf.Manifold.batch_hull([mf.Manifold.sphere(r, 64),
                                    mf.Manifold.cylinder(0.01, r * 0.31, r * 0.31, 32).translate([0, 0, r * 1.1])])
    # roda a gota em torno do centro para o teto apontar para cima na impressão
    gota = gota.transform(np.hstack([teto[:3, :3], [[0], [0], [0]]])).translate(centro)
    canal = mf.Manifold.cylinder(d0 + 0.01, Do / 2, Do / 2, 48) + \
        mf.Manifold.cylinder(20, Do / 2, Do / 2 + 20, 48).translate([0, 0, d0])
    T = alinhar(-np.asarray(j["dir"]))   # a boca abre para o lado da bola (contra "dir")
    T[:3, 3] = centro
    return gota + canal.transform(T[:3])


def maior(M):
    partes = M.decompose()
    return max(partes, key=lambda q: q.volume()) if len(partes) > 1 else M


def maior_limpo(M):
    """tira lascas minúsculas (< 0.05 mm³) que sobram das booleanas"""
    partes = [q for q in M.decompose() if q.volume() > 0.05]
    return mf.Manifold.batch_boolean(partes, mf.OpType.Add) if partes else M


def solido_peca(k):
    """Peça k recortada da malha original (lisa) pelos mesmos planos dos voxels, com o vão."""
    M = MALHA
    if k == 1:
        return maior(M.trim_by_plane([0, 0, 1], Z_PESCOCO + vao))
    if k in (5, 6):
        M = M.trim_by_plane([0, 0, -1], -(Z_QUADRIL - vao))
        return maior(M.trim_by_plane([-1, 0, 0], -xc) if k == 5 else M.trim_by_plane([1, 0, 0], xc))
    M = M.trim_by_plane([0, 0, 1], Z_QUADRIL + vao).trim_by_plane([0, 0, -1], -(Z_PESCOCO - vao))
    planos = {}
    for sgn in (-1, 1):
        nv = np.array([sgn * nb[0], 0, nb[2]])
        planos[sgn] = (nv, sgn * xc * nb[0] + 30 * E * nb[2] + 15.2 * E * nb[0])
    if k == 2:
        for nv, kk in planos.values():
            M = M.trim_by_plane(list(-nv), -(kk - vao))
        return maior(M)
    sgn = -1 if k in (3, 7) else 1
    nv, kk = planos[sgn]
    M = M.trim_by_plane(list(nv), kk + vao)
    M = M.trim_by_plane([-1, 0, 0], -xc) if sgn < 0 else M.trim_by_plane([1, 0, 0], xc)
    a, W = PULSO["d" if sgn < 0 else "e"]
    if k in (3, 4) and A.sem_pulso:
        return maior(M)
    if k in (3, 4):
        return maior(M.trim_by_plane(list(-a), -(a @ W - vao)))
    return maior(M.trim_by_plane(list(a), a @ W + vao))


def corpos_lisos(k):
    """Corpos de cor da peça k: casca externa = malha original; divisa entre cores = marching cubes das cores
    (estendidas para fora da peça, para a divisa sempre atravessar a casca)."""
    Pk = solido_peca(k)
    idx = np.argwhere(peca == k)
    lo, hi = np.maximum(idx.min(0) - 8, 0), np.minimum(idx.max(0) + 9, occ.shape)
    sl = tuple(slice(a, b) for a, b in zip(lo, hi))
    ck = np.where(peca[sl] == k, cor[sl], -1)
    _, ind = nd.distance_transform_edt(ck < 0, return_indices=True)
    ck = ck[tuple(ind)]
    vol = {c: int((ck[peca[sl] == k] == c).sum()) for c in range(4)}
    usadas = sorted([c for c in range(4) if vol[c] >= 40], key=lambda c: vol[c])
    if len(usadas) <= 1:
        return {usadas[0] if usadas else 0: Pk}
    corpos, acum = {}, mf.Manifold()
    for c in usadas[:-1]:
        sub = np.pad(nd.gaussian_filter((ck == c).astype(np.float32), 0.8), 1)
        # nível 0.45 (não 0.5): entre duas cores as superfícies a 0.5 coincidem e a booleana fica beliscada
        v, f, _, _ = marching_cubes(sub, 0.45, spacing=(P, P, P))
        t = trimesh.Trimesh(v + org + (lo - 1) * P, f[:, ::-1])
        t.update_faces(t.nondegenerate_faces())
        t.merge_vertices()
        R = to_mf(t)
        B = (Pk ^ R) - acum      # subtrai as regiões brutas (não os corpos): sem faces coincidentes na casca
        acum = acum + R
        if B.volume() > 1e-3:
            corpos[c] = maior_limpo(B)
    corpos[usadas[-1]] = maior_limpo(Pk - acum)
    return corpos


if A.superficie == "lisa":
    lisa = trimesh.Trimesh(m.vertices.copy(), m.faces.copy(), process=True)
    lisa.merge_vertices()
    print("malha original fechada:", lisa.is_watertight, "faces", len(lisa.faces))
    MALHA = to_mf(lisa)
    assert MALHA.status() == mf.Error.NoError, MALHA.status()

(S / "partes").mkdir(parents=True, exist_ok=True)
(S / "montado").mkdir(parents=True, exist_ok=True)
for f in list((S / "partes").glob("*.stl")) + list((S / "montado").glob("*.stl")):
    f.unlink()

bolas, encs = {k: [] for k in NOMES}, {k: [] for k in NOMES}
rng = np.random.default_rng(0)
print("== parede em volta das cavidades (pontos a 0.8 mm da cavidade que caem dentro da peça)")
for nome, j in JUNTAS.items():
    b, c = bola(j)
    bolas[j["bola"]].append(b)
    encs[j["enc"]].append(encaixe(j, c))
    u = rng.normal(size=(4000, 3))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    q = c + u * (j["D"] / 2 * 1.1 + 0.8)
    q = q[(q - j["face"]) @ np.asarray(j["dir"]) > 0.3]   # só o lado de dentro da face do corte
    ii = np.clip(np.round((q - org) / P).astype(int), 0, np.array(occ.shape) - 1)
    dentro = (peca[ii[:, 0], ii[:, 1], ii[:, 2]] == j["enc"]).mean()
    print(f"  {nome:10s} {dentro * 100:5.1f}%" + ("" if dentro > 0.97 else "  <- parede fina/furada"))

# orientação de impressão: as bolas da peça para cima
CIMA = {1: [0, 0, 1], 2: [0, 0, 1], 5: [0, 0, 1], 6: [0, 0, 1],
        3: JUNTAS["ombro_d"]["dir"], 4: JUNTAS["ombro_e"]["dir"], }
if not A.sem_pulso:
    CIMA.update({7: JUNTAS["pulso_d"]["dir"], 8: JUNTAS["pulso_e"]["dir"]})
for k, nome in NOMES.items():
    corpos = corpos_lisos(k) if A.superficie == "lisa" else {}
    for c in range(4) if A.superficie == "voxel" else []:
        msk = (peca == k) & (cor == c)
        if msk.sum() < 40:
            continue
        corpos[c] = to_mf(superficie(msk))
    # cor da bola = cor que domina a peça perto da junta (pele no pescoço/mão, branco no ombro, azul na perna)
    cor_bola = {1: None, 2: 2, 3: 0, 4: 0, 5: 1, 6: 1, 7: 2, 8: 2}[k]
    if cor_bola is not None and cor_bola not in corpos:
        cor_bola = max(corpos, key=lambda c: corpos[c].volume())
    if k == 2 and 0 in corpos:  # logo FATOR vetorial, 0.8 mm de fundo na frente do peito
        import subprocess
        subprocess.run(["openscad", "-q", "-o", str(S / "_logo.stl"), "-D", f"XC={LOGO['XC'] * E}", "-D", f"ZTOPO={LOGO['ZTOPO'] * E}", "-D", f"LARG={LOGO['LARG'] * E}",
                        str(AQUI / "logo.scad")], check=True)
        lg = to_mf(trimesh.load(S / "_logo.stl"))
        (S / "_logo.stl").unlink()
        T = corpos[0] + corpos.get(1, mf.Manifold())
        casca = T.translate([0, -0.06, 0]) - T.translate([0, 0.8, 0])
        frente = mf.Manifold.cube([200, 200, 200]).translate([-100, -200 + 15.0 * E, -100])  # só a frente do peito
        lg = lg ^ casca ^ frente
        corpos[1] = corpos.get(1, mf.Manifold()) + lg
        corpos[0] = corpos[0] - lg
    tirar = mf.Manifold.batch_boolean(encs[k], mf.OpType.Add) if encs[k] else None
    bola_k = mf.Manifold.batch_boolean(bolas[k], mf.OpType.Add) if bolas[k] else None
    final = {}
    for c, M in corpos.items():
        if tirar is not None:
            M = M - tirar
        if bola_k is not None:
            M = M + bola_k if c == cor_bola else M - bola_k
        final[c] = M
    if bola_k is not None and cor_bola not in final:
        final[cor_bola] = bola_k
    R = alinhar([0, 0, 1])
    R = trimesh.geometry.align_vectors(np.asarray(CIMA[k], float), [0, 0, 1])
    zmin = min(to_tm(M).apply_transform(R).bounds[0][2] for M in final.values())
    for c, M in final.items():
        t = to_tm(M)
        t.export(S / "montado" / f"{nome}_{CORES[c]}.stl")
        t.apply_transform(R)
        t.apply_translation([0, 0, -zmin])
        t.export(S / "partes" / f"{nome}_{CORES[c]}.stl")
    print(f"  {nome}: cores {[CORES[c] for c in final]}")
print("ok")

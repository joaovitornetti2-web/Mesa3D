#!/usr/bin/env python3
"""Personaliza o corpo do "Pencil Case" (BK-Projects) dentro do 3MF:
  - trava (presilha de encaixe por pressão) no meio da borda que abre
  - fórmulas de matemática em relevo nas faces externas
  - canaletas para canetas (metade direita) e divisórias (metade esquerda)

Uso: build_estojo.py entrada.3mf saida.3mf
Coordenadas: as do objeto "Astuccio Matita" do 3MF (z = comprimento do lápis,
estojo impresso aberto e em pé). Dobradiça no eixo x=X0, y=0.
"""
import io, re, sys, zipfile, subprocess, tempfile, os, math
import numpy as np
import manifold3d as mf
import trimesh

ENTRADA, SAIDA = sys.argv[1], sys.argv[2]
AQUI = os.path.dirname(os.path.abspath(__file__))

# ---------------- parâmetros ----------------
X0 = -12.77            # plano da borda (e eixo da dobradiça)
YC = 67.13             # canto (virtual) da borda livre, metade direita
F = np.array([0.8824, -0.4706])   # direção da face inclinada externa (x, y), metade direita
N = np.array([0.4706, 0.8824])    # normal para fora dessa face
PISO = 13.71           # face interna do "fundo" (face de cima, por dentro)
WALL_IN = 0.4          # quanto as peças internas entram na parede

# trava
TRAVA_Z = (12.0, 50.0)
RESSALTO = 1.0         # altura do ressalto na outra metade

# fórmulas: (metade, face, texto, tamanho, deslocamento da linha, centro em z, comprimento máx.)
# As faces do lado da dobradiça têm blocos em relevo do modelo original: ali só cabem
# fórmulas curtas, nos trechos lisos (medidos no corpo original).
FORMULAS = [
    ("R", "topo",  "a² + b² = c²",        7.0, +5.5,  -3.0, 110),
    ("R", "topo",  "A = π · r²",          7.0, -5.5,  -3.0, 110),
    ("R", "fora",  "Δ = b² − 4ac",        5.5, +3.6,  -3.0, 110),
    ("R", "fora",  "x = (−b ± √Δ) / 2a",  5.5, -3.6,  -3.0, 110),
    ("L", "fora",  "π ≈ 3,14159…",        7.0,  0.0,  -3.0, 110),
    ("R", "dobra", "C=2πr",               5.5,  0.0, -20.0,  27),
    ("R", "dobra", "V=a³",                5.5,  0.0,  44.0,  23),
    ("L", "dobra", "7×8=56",              5.0,  0.0, -52.0,  30),
    ("L", "dobra", "9×9=81",              5.0,  0.0,  14.0,  30),
]

def cs(pts):
    return mf.CrossSection([[(float(a), float(b)) for a, b in pts]], mf.FillRule.EvenOdd)

def prisma(pts_xy, z0, z1):
    return cs(pts_xy).extrude(z1 - z0).translate((0, 0, z0))

def hull_prisma(pts_xy, z0, z1):
    return cs(pts_xy).hull().extrude(z1 - z0).translate((0, 0, z0))

def to_mf(m):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                               tri_verts=np.asarray(m.faces, np.uint32)))

def to_tm(M):
    me = M.to_mesh()
    return trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts), process=False)

def espelho_y(M):           # metade direita -> metade esquerda
    return M.mirror((0, 1, 0))

# ---------------- leitura do 3MF ----------------
z = zipfile.ZipFile(ENTRADA)
OBJ = z.read("3D/Objects/object_29.model").decode("utf-8")
MOD = z.read("3D/3dmodel.model").decode("utf-8")

def le_obj(oid):
    a = OBJ.index(f'<object id="{oid}"'); b = OBJ.index('</object>', a); blk = OBJ[a:b]
    v = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', blk), float)
    t = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', blk), int)
    return v, t

def translacao(oid):
    m = re.search(rf'objectid="{oid}"[^>]*transform="([^"]+)"', MOD)
    return np.array(m.group(1).split()[9:12], float)

# ---------------- trava (no referencial da metade direita) ----------------
C = np.array([X0, YC])
FL = np.array([-F[0], F[1]])      # face da outra metade, vista daqui (espelho em x=X0)
NL = np.array([-N[0], N[1]])
def pR(u, n): return C + u * F + n * N
def pL(u, n): return C + u * FL + n * NL
def K(d):     return np.array([X0, YC + d / N[1]])

z0, z1 = TRAVA_Z
# Trava em arco: as superfícies de contato são cilindros com o eixo da dobradiça,
# então ao fechar elas só deslizam; a presilha dobra apenas para passar o ressalto.
RB = 67.6                          # raio da face do bloco (metade esquerda)
def P(s, r):                       # s = arco (mm, medido em RB) a partir do canto; s>0 = lado da outra metade
    t = s / RB
    return np.array([X0 - r * math.sin(t), r * math.cos(t)])
def arco(s0, s1, r0, r1, passo=0.5):
    n = max(2, int(abs(s1 - s0) / passo) + 1)
    ss = np.linspace(s0, s1, n)
    return [P(q, r0) for q in ss] + [P(q, r1) for q in ss[::-1]]
R_IN = RB + RESSALTO + 0.4         # face interna da presilha (68.9)
R_OUT = R_IN + 1.5                 # espessura 1.5 mm
pecas = [
    ("poly", arco(-10.5, 15.3, R_IN, R_OUT)),                                              # lâmina
    ("hull", [P(-11.0, R_IN + 0.5), P(-2.7, R_IN + 0.5), pR(3, -0.4), pR(11.5, -0.4)]),    # base colada
    ("hull", [P(12.2, RB + 0.2), P(14.4, RB + 0.2), P(15.2, RB + 1.0), P(15.2, R_IN + 0.3), P(12.2, R_IN + 0.3)]),  # gancho
    ("hull", [P(14.8, R_IN + 0.2), P(14.8, R_OUT - 0.2), P(20.0, R_OUT + 2.0), P(20.0, R_OUT + 0.6)]),  # aba p/ abrir
]
def cone45(seg, zb, ztop):
    """cone de 45° apoiado no segmento seg (z=zb): o que fica dentro imprime sem suporte"""
    R = 60.0
    pts = [(q[0], q[1], zb) for q in seg]
    for q in seg:
        for k in range(64):
            a = 2 * math.pi * k / 64
            pts.append((q[0] + R * math.cos(a), q[1] + R * math.sin(a), zb + R))
            pts.append((q[0] + R * math.cos(a), q[1] + R * math.sin(a), ztop + 5))
    return mf.Manifold.hull_points(pts)

presilha = None
for tipo, p in pecas:
    sld = prisma(p, z0, z1) if tipo == "poly" else hull_prisma(p, z0, z1)
    presilha = sld if presilha is None else presilha + sld
presilha = presilha ^ cone45([pR(0, -0.3), pR(12, -0.3)], z0, z1)

# bloco + ressalto (metade esquerda): desenhado aqui e levado para lá por (x,y)->(2*X0-x,-y)
bloco = hull_prisma(arco(3.0, 15.0, RB, RB)[:25] + [pL(3.3, -0.5), pL(15.4, -0.5)], z0, z1)
dente = hull_prisma([P(7.03, RB - 0.3), P(11.83, RB + RESSALTO), P(12.03, RB + RESSALTO), P(12.03, RB - 0.3)], z0, z1)
ress_R = (bloco + dente) ^ cone45([pL(0, -0.3), pL(20, -0.3)], 22.0, z1)
ressalto = ress_R.mirror((1, 0, 0)).translate((2 * X0, 0, 0)).mirror((0, 1, 0))

# ---------------- interior ----------------
def interior_R(piso=PISO):
    # trapézio interno da metade direita, expandido WALL_IN para dentro das paredes
    yo = lambda x: -0.5333 * x + 58.179     # parede interna do lado livre
    yh = lambda x: 0.5333 * x + 9.90        # parede interna do lado da dobradiça
    xb, xt = X0 - 5, piso
    pts = [(xb, yh(xb)), (xt, yh(xt)), (xt, yo(xt)), (xb, yo(xb))]
    return cs(pts).offset(WALL_IN, mf.JoinType.Miter)

ZB, ZT = -69.7, 60.5     # trecho do corpo
# canaletas: duas nervuras ao comprido no fundo da metade direita (3 vãos ~10.6 mm)
H_NERV = 7.0
nerv = None
for yc in (28.2, 39.9):
    perfil = [(PISO + WALL_IN, yc - 0.8), (PISO - H_NERV, yc - 0.45), (PISO - H_NERV, yc + 0.45), (PISO + WALL_IN, yc + 0.8)]
    s = prisma(perfil, ZB, ZT)
    nerv = s if nerv is None else nerv + s
# início em 45°: z >= ZB + (PISO - x)
corte = mf.Manifold.hull_points([(PISO + 1, -10, ZB), (PISO + 1, 80, ZB), (PISO + 1, -10, ZT + 1), (PISO + 1, 80, ZT + 1),
                                 (PISO - 40, -10, ZB + 41), (PISO - 40, 80, ZB + 41), (PISO - 40, -10, ZT + 1), (PISO - 40, 80, ZT + 1)])
nerv = nerv ^ corte
interno_R = nerv ^ interior_R().extrude(ZT - ZB).translate((0, 0, ZB))

# metade esquerda: divisória inclinada (45°) perto da borracha + parede ao comprido
# o fundo da esquerda tem o encaixe da plaquinha (fundo em 11.82 entre y=-45.3 e -22.8)
def interior_L():
    yo = lambda x: -0.5333 * x + 58.179
    yh = lambda x: 0.5333 * x + 9.90
    xb = X0 - 5
    pts = [(xb, yh(xb)), (PISO, yh(PISO)), (PISO, 22.8), (11.82, 22.8), (11.82, 45.3), (PISO, 45.3), (PISO, yo(PISO)), (xb, yo(xb))]
    sec = cs(pts).offset(WALL_IN, mf.JoinType.Miter)
    return sec.extrude(300).translate((0, 0, -150)).mirror((0, 1, 0))

ZDIV = -58.0                     # onde a divisória toca o fundo
TOPO_INT = X0 + 2.0              # 2 mm abaixo da borda
tz = 2.3                         # espessura medida em z (≈1.6 mm na normal)
div2d = [(PISO + WALL_IN, ZDIV - WALL_IN - tz / 2), (PISO + WALL_IN, ZDIV - WALL_IN + tz / 2),
         (TOPO_INT, ZDIV + (PISO - TOPO_INT) + tz / 2), (TOPO_INT, ZDIV + (PISO - TOPO_INT) - tz / 2)]
# polígono no plano (x,z), extrudado em y
div = cs([(x, zz) for x, zz in div2d]).extrude(80).rotate((90, 0, 0)).translate((0, 10, 0))
H_PAREDE = 12.0
parede = prisma([(PISO + WALL_IN, -34.74), (PISO - H_PAREDE, -34.74), (PISO - H_PAREDE, -33.34), (PISO + WALL_IN, -33.34)], -80, ZT)
acima = mf.Manifold.hull_points([(PISO + 2, -80, ZDIV - 2), (PISO + 2, 0, ZDIV - 2), (PISO + 2, -80, ZT + 1), (PISO + 2, 0, ZT + 1),
                                 (X0, -80, ZDIV + PISO - X0 - 2), (X0, 0, ZDIV + PISO - X0 - 2), (X0, -80, ZT + 1), (X0, 0, ZT + 1)])
interno_L = (div + (parede ^ acima)) ^ interior_L()

# ---------------- fórmulas em relevo ----------------
def texto(t, s):
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "t.stl")
        subprocess.run(["openscad", "-o", out, "-D", f'T="{t}"', "-D", f"S={s}",
                        os.path.join(AQUI, "texto.scad")], check=True, capture_output=True)
        return trimesh.load(out)

def quadro(metade, face):
    """origem e eixos (leitura r=+z, cima=n×z, n=normal) da face, no referencial global"""
    if face == "topo":
        o = np.array([15.6, 34.03]); n = np.array([1.0, 0.0])
    elif face == "fora":
        u = 21.0; o = C + u * F; n = N
    elif face == "dobra":
        Fh = np.array([F[0], -F[1]]); Nh = np.array([N[0], -N[1]])
        u = 17.5; o = np.array([X0, 0.5333 * X0 + 7.75]) + u * Fh; n = Nh   # face externa: y = 0.5333x + 7.75
    if metade == "L":
        o = np.array([o[0], -o[1]]); n = np.array([n[0], -n[1]])
    n3 = np.array([n[0], n[1], 0.0]); r3 = np.array([0, 0, 1.0]); up = np.cross(n3, r3)
    return np.array([o[0], o[1]]), r3, up, n3

def coloca(m, metade, face, desloc, zc):
    o, r, up, n = quadro(metade, face)
    v = m.vertices
    P = np.array([o[0], o[1], zc]) + np.outer(v[:, 0], r) + np.outer(v[:, 1] + desloc, up) + np.outer(v[:, 2], n)
    return trimesh.Trimesh(P, m.faces)

relevo = {"R": None, "L": None}
for metade, face, t, s, d, zc, cmax in FORMULAS:
    m = coloca(texto(t, s), metade, face, d, zc)
    comp = m.bounds[1, 2] - m.bounds[0, 2]
    print(f"  {t!r}: {comp:.0f} mm (máx {cmax})")
    assert comp <= cmax, (t, comp)
    M = to_mf(m)
    relevo[metade] = M if relevo[metade] is None else relevo[metade] + M

# ---------------- monta e grava ----------------
# As fórmulas viram peças separadas (filamento 4 = preto). O corpo fica rosa.
COR_FORMULAS = 4
novos, textos = {}, {}
for oid, metade in ((5, "R"), (4, "L")):
    v, t = le_obj(oid); T = translacao(oid)
    corpo = to_mf(trimesh.Trimesh(v + T, t))
    add = (presilha + interno_R) if metade == "R" else (ressalto + interno_L)
    res = corpo + add
    ncomp = len(res.decompose())
    assert ncomp == 1, (metade, 'partes soltas', ncomp)
    tm = to_tm(res)
    assert tm.is_watertight, metade
    txt = relevo[metade] - res              # só o que fica para fora da parede, encostado nela
    tt = to_tm(txt)
    assert tt.is_watertight and txt.volume() > 0, metade
    print(metade, "faces", len(tm.faces), "volume +%.1f cm3" % ((tm.volume - corpo.volume()) / 1000),
          "| fórmulas %.2f cm3" % (txt.volume() / 1000))
    tm.export(os.path.join(os.path.dirname(SAIDA), f"debug_corpo_{metade}.stl"))
    tt.export(os.path.join(os.path.dirname(SAIDA), f"debug_formulas_{metade}.stl"))
    tm.vertices -= T; tt.vertices -= T
    novos[oid] = tm; textos[oid] = tt

def malha_xml(tm):
    vs = ''.join(f'<vertex x="{x:.6g}" y="{y:.6g}" z="{zz:.6g}"/>\n' for x, y, zz in tm.vertices)
    ts = ''.join(f'<triangle v1="{i}" v2="{j}" v3="{k}"/>\n' for i, j, k in tm.faces)
    return f'<mesh>\n<vertices>\n{vs}</vertices>\n<triangles>\n{ts}</triangles>\n</mesh>'

def troca(xml, oid, tm):
    a = xml.index(f'<object id="{oid}"'); b = xml.index('</object>', a); blk = xml[a:b]
    ma = blk.index('<mesh>'); mb = blk.index('</mesh>') + len('</mesh>')
    return xml[:a] + blk[:ma] + malha_xml(tm) + blk[mb:] + xml[b:]

for oid, tm in novos.items():
    OBJ = troca(OBJ, oid, tm)
cfg = z.read("Metadata/model_settings.config").decode("utf-8")
for oid, nome in ((4, "Body Left"), (5, "Body Right")):
    cfg = re.sub(rf'(<part id="{oid}" subtype="normal_part">\s*<metadata key="name" value="{nome}"/>(?:.|\n)*?<mesh_stat face_count=")\d+',
                 lambda m: m.group(1) + str(len(novos[oid].faces)), cfg)

# novas peças: mesma posição/referencial do corpo correspondente
NOVAS = {4: (31, "Formulas Left"), 5: (30, "Formulas Right")}
for oid_corpo, (oid, nome) in NOVAS.items():
    tt = textos[oid_corpo]
    uuid = f"001d{oid:04x}-81cb-4c03-9d28-80fed5dfa1dc"
    OBJ = OBJ.replace(" </resources>", f'  <object id="{oid}" p:UUID="{uuid}" type="model">\n{malha_xml(tt)}\n  </object>\n </resources>', 1)
    m = re.search(rf'<component p:path="/3D/Objects/object_29.model" objectid="{oid_corpo}" [^>]*/>', MOD)
    comp = m.group(0).replace(f'objectid="{oid_corpo}"', f'objectid="{oid}"')
    comp = re.sub(r'p:UUID="[^"]+"', f'p:UUID="001d{oid:04x}-b206-40ff-9872-83e8017abed1"', comp)
    MOD = MOD.replace(m.group(0), m.group(0) + "\n    " + comp)
    blk = re.search(rf'    <part id="{oid_corpo}" subtype="normal_part">(?:.|\n)*?</part>\n', cfg).group(0)
    novo = blk.replace(f'<part id="{oid_corpo}"', f'<part id="{oid}"')
    novo = re.sub(r'(<metadata key="name" value=")[^"]+', rf'\g<1>{nome}', novo)
    novo = re.sub(r'(<metadata key="extruder" value=")\d+', rf'\g<1>{COR_FORMULAS}', novo)
    novo = re.sub(r'(<mesh_stat face_count=")\d+', rf'\g<1>{len(tt.faces)}', novo)
    novo = re.sub(r'(<metadata key="source_volume_id" value=")\d+', r'\g<1>0', novo)
    cfg = cfg.replace(blk, blk + novo)

with zipfile.ZipFile(SAIDA, "w", zipfile.ZIP_DEFLATED) as zo:
    for item in z.infolist():
        if item.filename == "3D/Objects/object_29.model":
            zo.writestr(item.filename, OBJ)
        elif item.filename == "3D/3dmodel.model":
            zo.writestr(item.filename, MOD)
        elif item.filename == "Metadata/model_settings.config":
            zo.writestr(item.filename, cfg)
        else:
            zo.writestr(item, z.read(item.filename))
print("ok ->", SAIDA)

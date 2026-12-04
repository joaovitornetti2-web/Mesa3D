#!/usr/bin/env python3
"""Enche a mesa da A1 (256×256 mm) com o máximo de bonecos completos.

Cada peça é encaixada sozinha (com giros de 15°) pela sombra real dela na mesa, deixando um canto livre
para a torre de purga das trocas de cor. Tenta N bonecos, depois N+1, até não caber; grava o maior N
num 3MF do Bambu Studio (um objeto por peça, com N cópias; cores já ligadas aos filamentos 1-4).

Uso: python3 mesa_cheia.py foto/saida_5cm [--folga 3] [--borda 5]
"""
import argparse
import json
import uuid
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation
from scipy import fft as sfft

AQUI = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("pasta")
ap.add_argument("--folga", type=float, default=3.0, help="distância mínima entre peças (mm)")
ap.add_argument("--borda", type=float, default=5.0, help="margem da beira da mesa (mm)")
ap.add_argument("--torre", type=float, default=62.0, help="canto reservado para a torre de purga (mm)")
ap.add_argument("--passo", type=int, default=15, help="giro em graus")
ap.add_argument("--n", type=int, default=0, help="número fixo de bonecos (0 = o máximo que couber)")
A = ap.parse_args()
S = AQUI / A.pasta
MESA, RES = 256.0, 0.5
CORES = ["branco", "azul", "pele", "marrom"]
HEX = {"branco": "#FFFFFF", "azul": "#1B3A6B", "pele": "#F2C8A0", "marrom": "#4A2A1E"}
ORDEM = ["cabeca", "tronco", "perna_d", "perna_e", "braco_d", "braco_e", "mao_d", "mao_e"]

# ---------------------------------------------------------------- peças e sombras
PECAS = {}
for p in ORDEM:
    partes = [(c, trimesh.load(f)) for c in CORES if (f := S / "partes" / f"{p}_{c}.stl").exists()]
    if not partes:
        continue
    tudo = trimesh.util.concatenate([m for _, m in partes])
    b = tudo.bounds
    centro = np.array([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, b[0][2]])
    partes = [(c, m.copy().apply_translation(-centro)) for c, m in partes]
    tudo.apply_translation(-centro)
    baixo = tudo.face_normals[:, 2] < 0      # as faces de baixo cobrem toda a sombra de uma malha fechada
    PECAS[p] = dict(partes=partes, tri=tudo.vertices[tudo.faces[baixo]][:, :, :2])


N_GRADE = int(MESA / RES)
livre0 = np.zeros((N_GRADE, N_GRADE), bool)   # [y, x]
b0 = int(A.borda / RES)
livre0[b0:N_GRADE - b0, b0:N_GRADE - b0] = True
t0 = int((MESA - A.borda - A.torre) / RES)
livre0[t0:, t0:] = False                       # canto de trás à direita: torre de purga


DISCO = np.hypot(*np.mgrid[-8:9, -8:9]) <= A.folga / 2 / RES


def raster(tri, ang, res=RES, dil=True):
    """sombra da peça girada: máscara [y, x] e o canto (x0, y0) em mm"""
    c, s_ = np.cos(np.radians(ang)), np.sin(np.radians(ang))
    q = tri @ np.array([[c, s_], [-s_, c]])
    x0, y0 = q[..., 0].min() - A.folga, q[..., 1].min() - A.folga
    w = int(np.ceil((q[..., 0].max() + A.folga - x0) / res)) + 1
    h = int(np.ceil((q[..., 1].max() + A.folga - y0) / res)) + 1
    im = Image.new("1", (w, h), 0)
    dr = ImageDraw.Draw(im)
    for t in (q - [x0, y0]) / res:
        dr.polygon([tuple(v) for v in t], fill=1)
    m = np.array(im, bool)
    if dil:
        m = binary_dilation(m, DISCO)
    return m, (x0, y0)


GIROS = {p: [(a, *raster(d["tri"], a)) for a in range(0, 360, A.passo)] for p, d in PECAS.items()}
for p in PECAS:
    PECAS[p]["area"] = GIROS[p][0][1].sum() * RES ** 2
print("peças:", {p: f"{d['area']:.0f} mm²" for p, d in PECAS.items()})
L = N_GRADE + max(m.shape[0] for g in GIROS.values() for _, m, _ in g) + 2
KF = {p: [sfft.rfft2(m[::-1, ::-1].astype(np.float32), s=(L, L), workers=-1) for _, m, _ in g] for p, g in GIROS.items()}


def encaixa(n):
    """tenta n bonecos; devolve a lista de (peça, ângulo, x, y) ou None"""
    ocup = ~livre0
    lista = []
    fila = sorted([p for p in PECAS for _ in range(n)], key=lambda p: -PECAS[p]["area"])
    for p in fila:
        melhor = None
        OF = sfft.rfft2(ocup.astype(np.float32), s=(L, L), workers=-1)
        for (a, msk, (x0, y0)), K in zip(GIROS[p], KF[p]):
            h, w = msk.shape
            if h > N_GRADE or w > N_GRADE:
                continue
            # posições onde a máscara não bate em nada ocupado (correlação por FFT)
            cv = sfft.irfft2(OF * K, s=(L, L), workers=-1)
            bate = cv[h - 1:N_GRADE, w - 1:N_GRADE] > 0.5
            ys, xs = np.nonzero(~bate)
            if not len(ys):
                continue
            # canto de baixo à esquerda, com peso para não espalhar
            k = np.argmin((ys + h) * 3 + (xs + w))
            nota = (ys[k] + h) * 3 + (xs[k] + w)
            if melhor is None or nota < melhor[0]:
                melhor = (nota, a, msk, ys[k], xs[k], x0, y0)
        if melhor is None:
            return None
        _, a, msk, iy, ix, x0, y0 = melhor
        ocup[iy:iy + msk.shape[0], ix:ix + msk.shape[1]] |= msk
        # translação do centro da peça: canto da máscara na mesa menos o canto da sombra girada
        lista.append((p, a, ix * RES - x0, iy * RES - y0))
    return lista


if A.n:
    melhor, N = encaixa(A.n), A.n
    assert melhor, f"{A.n} bonecos não cabem com folga {A.folga} mm"
else:
    area_util = livre0.sum() * RES ** 2
    lo, hi = 0, int(area_util / sum(d["area"] for d in PECAS.values())) + 1   # hi: nem com encaixe perfeito
    melhor = None
    while hi - lo > 1:   # busca binária no número de bonecos
        n = (lo + hi) // 2
        r = encaixa(n)
        print(f"  {n} bonecos: {'cabe' if r else 'não cabe'}", flush=True)
        if r:
            lo, melhor = n, r
        else:
            hi = n
    N = lo
print(f"{N} bonecos completos ({len(melhor)} peças)")


# ---------------------------------------------------------------- 3MF
def xml_mesh(m):
    v = "\n".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in m.vertices)
    t = "\n".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
    return f"<mesh><vertices>\n{v}\n</vertices><triangles>\n{t}\n</triangles></mesh>"


NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
I4 = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"
SUPORTE = "".join(f'    <metadata key="{k}" value="{v}"/>\n' for k, v in [
    ("enable_support", "1"), ("support_type", "tree(auto)"), ("support_style", "default"),
    ("support_on_build_plate_only", "1"), ("support_threshold_angle", "30"),
    ("brim_type", "outer_only"), ("brim_width", "3")])   # suporte em árvore só da mesa, em cada objeto
u = lambda: str(uuid.uuid4())  # noqa: E731
arq, res, build, cfg, inst, rels = {}, [], [], [], [], []
prox, ident = 1, 100
for n_obj, (p, d) in enumerate(PECAS.items(), start=1):
    sub, comp, part_cfg = [], [], []
    for c, m in d["partes"]:
        sub.append(f'<object id="{prox}" p:UUID="{u()}" type="model">{xml_mesh(m)}</object>')
        comp.append(f'<component p:path="/3D/Objects/object_{n_obj}.model" objectid="{prox}" p:UUID="{u()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>')
        part_cfg.append(f'    <part id="{prox}" subtype="normal_part">\n      <metadata key="name" value="{p}_{c}"/>\n'
                        f'      <metadata key="matrix" value="{I4}"/>\n      <metadata key="extruder" value="{CORES.index(c) + 1}"/>\n    </part>')
        prox += 1
    pai = prox
    prox += 1
    arq[f"3D/Objects/object_{n_obj}.model"] = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        '<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n' + "\n".join(sub) + "\n</resources>\n<build/>\n</model>\n")
    rels.append(f'<Relationship Target="/3D/Objects/object_{n_obj}.model" Id="rel-{n_obj}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
    res.append(f'<object id="{pai}" p:UUID="{u()}" type="model"><components>\n' + "\n".join(comp) + "\n</components></object>")
    cfg.append(f'  <object id="{pai}">\n    <metadata key="name" value="{p}"/>\n    <metadata key="extruder" value="{CORES.index(d["partes"][0][0]) + 1}"/>\n'
               + SUPORTE + "\n".join(part_cfg) + "\n  </object>")
    for i, (_, a, tx, ty) in enumerate([q for q in melhor if q[0] == p]):
        cs, sn = np.cos(np.radians(a)), np.sin(np.radians(a))
        build.append(f'<item objectid="{pai}" p:UUID="{u()}" transform="{cs:.6f} {sn:.6f} 0 {-sn:.6f} {cs:.6f} 0 0 0 1 {tx:.3f} {ty:.3f} 0" printable="1"/>')
        ident += 1
        inst.append(f'    <model_instance>\n      <metadata key="object_id" value="{pai}"/>\n      <metadata key="instance_id" value="{i}"/>\n'
                    f'      <metadata key="identify_id" value="{ident}"/>\n    </model_instance>')

arq["3D/3dmodel.model"] = (
    f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
    '<metadata name="Application">BambuStudio-01.09.00.70</metadata>\n<metadata name="BambuStudio:3mfVersion">1</metadata>\n'
    f'<metadata name="Title">Fatorzinho x{N}</metadata>\n<resources>\n' + "\n".join(res) +
    f'\n</resources>\n<build p:UUID="{u()}">\n' + "\n".join(build) + "\n</build>\n</model>\n")
arq["3D/_rels/3dmodel.model.rels"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                                      + "\n".join(rels) + "\n</Relationships>\n")
arq["Metadata/model_settings.config"] = (
    '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(cfg) +
    '\n  <plate>\n    <metadata key="plater_id" value="1"/>\n    <metadata key="plater_name" value="Fatorzinho"/>\n'
    '    <metadata key="locked" value="false"/>\n' + "\n".join(inst) + "\n  </plate>\n</config>\n")
tx = MESA - A.borda - 40          # torre de 35 mm de largura encostada na direita
ty = MESA - A.borda - A.torre + 6  # cresce para trás conforme as trocas de cor
arq["Metadata/project_settings.config"] = json.dumps({
    "from": "project", "name": "project_settings", "version": "01.09.00.70",
    "printer_settings_id": "Bambu Lab A1 0.4 nozzle", "printer_model": "Bambu Lab A1", "nozzle_diameter": ["0.4"],
    "print_settings_id": "0.12mm Fine @BBL A1", "layer_height": "0.12",
    "filament_colour": [HEX[c] for c in CORES], "filament_type": ["PLA"] * 4,
    "filament_settings_id": ["Bambu PLA Basic @BBL A1"] * 4, "filament_ids": ["GFA00"] * 4, "filament_vendor": ["Bambu Lab"] * 4, "filament_density": ["1.26"] * 4, "filament_diameter": ["1.75"] * 4, "filament_cost": ["24.99"] * 4,
    "default_filament_profile": ["Bambu PLA Basic @BBL A1"],
    "brim_type": "outer_only", "brim_width": "3", "sparse_infill_density": "15%",
    "enable_support": "1", "support_type": "tree(auto)", "support_on_build_plate_only": "1",
    "enable_prime_tower": "1", "prime_tower_width": "35", "wipe_tower_x": [f"{tx:.0f}"], "wipe_tower_y": [f"{ty:.0f}"],
}, indent=4)
arq["[Content_Types].xml"] = (
    '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
    ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
    ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
    ' <Default Extension="png" ContentType="image/png"/>\n</Types>\n')
arq["_rels/.rels"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                      ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
destino = S / f"fatorzinho_mesa_cheia_x{N}.3mf"
for f in S.glob("fatorzinho_mesa_cheia_x*.3mf"):
    f.unlink()
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    for k in ["[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model", "3D/_rels/3dmodel.model.rels"] + \
            sorted(k for k in arq if k.startswith("3D/Objects")) + ["Metadata/model_settings.config", "Metadata/project_settings.config"]:
        z.writestr(k, arq[k])

# ---------------------------------------------------------------- conferência e prévia
cena = trimesh.load(destino)
geo = cena.dump(concatenate=False) if hasattr(cena, "dump") else [cena]
allb = np.array([g.bounds for g in geo])
lo, hi = allb[:, 0].min(0), allb[:, 1].max(0)
print(f"{destino.name}: {len(geo)} partes, ocupa x {lo[0]:.1f}–{hi[0]:.1f}, y {lo[1]:.1f}–{hi[1]:.1f}, altura {hi[2]:.1f} mm")
assert lo[0] >= 0 and lo[1] >= 0 and hi[0] <= MESA and hi[1] <= MESA, "saiu da mesa"
# sobreposição entre peças: sombra real (sem folga) de cada peça, grade de 0.1 mm
F = 0.1
dono = np.zeros((int(MESA / F), int(MESA / F)), np.int16)
bate = 0
for n_, (p, a, tx_, ty_) in enumerate(melhor, start=1):
    m, (x0, y0) = raster(PECAS[p]["tri"], a, res=F, dil=False)
    ix, iy = int(round((x0 + tx_) / F)), int(round((y0 + ty_) / F))
    sub = dono[iy:iy + m.shape[0], ix:ix + m.shape[1]]
    bate += int(((sub > 0) & m).sum())
    sub[m] = n_
print(f"área sobreposta entre peças: {bate * F * F:.2f} mm²")
RGB = {"branco": (240, 240, 240), "azul": (27, 58, 107), "pele": (242, 200, 160), "marrom": (74, 42, 30)}
esc = 4
im = Image.new("RGB", (int(MESA * esc), int(MESA * esc)), (60, 60, 64))
dr = ImageDraw.Draw(im)
Y = lambda y: (MESA - y) * esc  # noqa: E731
t = MESA - A.borda - A.torre
dr.rectangle([t * esc, Y(MESA - A.borda), (MESA - A.borda) * esc, Y(t)], outline=(200, 80, 80), width=4)
dr.text((t * esc + 10, Y(MESA - A.borda) + 10), "torre de purga", fill=(220, 120, 120))
for p, a, tx_, ty_ in melhor:
    cs, sn = np.cos(np.radians(a)), np.sin(np.radians(a))
    for c, m in sorted(PECAS[p]["partes"], key=lambda q: q[1].vertices[:, 2].mean()):
        cima = m.face_normals[:, 2] > 0
        tri = m.vertices[m.faces[cima]][:, :, :2] @ np.array([[cs, sn], [-sn, cs]]) + [tx_, ty_]
        for t in tri:
            dr.polygon([(x * esc, Y(y)) for x, y in t], fill=RGB[c])
im.save(S / "mesa_cheia.png")

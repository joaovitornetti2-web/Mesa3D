#!/usr/bin/env python3
"""Porta-canetas xícara + emblema da logo em 3 cores.

Peças (saida/):
  xicara.3mf             corpo + alça + pires, 1 cor, com rebaixo curvo na frente para o emblema
  emblema_2cores.3mf     emblema PLANO e fino (1 mm), impresso de face para baixo: traços e disco
                         em 2 objetos (verde / creme). As cores só existem nas 2 primeiras camadas,
                         então o AMS troca de cor poucas vezes.
  montagem.3mf           só para prévia: emblema já curvado no lugar (3 objetos)

Por que não pintar a logo direto na parede da xícara: na vertical, cada uma das ~400 camadas
da logo teria 2 trocas de cor (>800 trocas, >100 g de purga, horas a mais). O emblema de 1 mm
curva sem esforço no Ø96 da xícara (deformação ~1%, o PLA aguenta ~3%) e é colado no rebaixo;
a nervura atrás dele só entra na posição certa.

Uso: python3 gerar.py [--logo desenho_afetto.png] [--diametro 80]
"""
import argparse
import re
import subprocess
from pathlib import Path

import manifold3d as mf
import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure
from skimage.morphology import skeletonize

AQUI = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--logo", default=str(AQUI / "desenho_afetto.png"))
ap.add_argument("--diametro", type=float, default=80, help="diâmetro do emblema (borda do anel), mm")
ap.add_argument("--z-centro", type=float, default=63, help="altura do centro do emblema na xícara")
ap.add_argument("--linha-min", type=float, default=0.5, help="traço verde mais fino que o bico imprime, mm")
ap.add_argument("--fresta", type=float, default=0.45, help="menor vão creme que o engrossamento pode deixar, mm")
ap.add_argument("--saida", default=str(AQUI / "saida"))
ap.add_argument("--so-mascara", action="store_true", help="só gera emblema_mascara.png (ajuste rápido)")
a = ap.parse_args()

PX = 0.04            # resolução do raster da logo (mm/pixel)
ESP = 1.0            # espessura do emblema (curva fácil; mais grosso fica duro de curvar)
ESP_COR = 0.4        # profundidade das cores na face (2 camadas de 0.2)
FOLGA = 0.2          # por lado, emblema no rebaixo (colado)
NERV_L, NERV_C, NERV_H = 2.4, 30.0, 0.6   # nervura de posição atrás do emblema (largura, comprimento, altura)
scad = (AQUI / "xicara.scad").read_text()
R = float(re.search(r"^R\s*=\s*([\d.]+)", scad, re.M).group(1))
PAREDE = float(re.search(r"^PAREDE\s*=\s*([\d.]+)", scad, re.M).group(1))
assert ESP + NERV_H + 0.2 + 1.0 <= PAREDE, "parede da xícara fina demais para rebaixo + nervura"
out = Path(a.saida)
out.mkdir(exist_ok=True)

# ------------------------------------------------------------------ 1. logo -> máscara verde
rgb = np.asarray(Image.open(a.logo).convert("RGB")).astype(float)
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
lum = rgb.mean(axis=2)
verde = np.clip((g - b - 25) / 30, 0, 1) * (lum < 200)          # verde da logo: g bem maior que b
disco = ndi.binary_fill_holes(lum > 40)                          # tudo que não é o preto de fora
lab, n = ndi.label(disco)
disco = lab == 1 + np.argmax(ndi.sum(disco, lab, range(1, n + 1)))
cy, cx = ndi.center_of_mass(disco)
raio_px = np.sqrt(disco.sum() / np.pi)
mm_por_px_logo = a.diametro / (2 * raio_px)
print(f"logo: disco de {2 * raio_px:.0f} px -> {a.diametro} mm ({mm_por_px_logo * 1000:.0f} µm/px na imagem)")

N = int(round(a.diametro / PX))
x0, y0 = cx - raio_px, cy - raio_px
img = Image.fromarray((verde * 255).astype(np.uint8)).crop(
    (int(round(x0)), int(round(y0)), int(round(x0 + 2 * raio_px)), int(round(y0 + 2 * raio_px))))
m = np.asarray(img.resize((N, N), Image.LANCZOS)).astype(float) / 255
# suaviza antes do limiar: a imagem (webp) tem blocos de compressão que viram dentes na borda
m = ndi.gaussian_filter(m, 2.5)
mask = m > 0.5
yy, xx = (np.mgrid[0:N, 0:N] + 0.5) * PX - a.diametro / 2
dentro = np.hypot(xx, yy) <= a.diametro / 2
mask &= dentro
original = mask.copy()

# engrossa SÓ onde o traço é mais fino que linha_min: largura local = 2 × distância à borda,
# medida no esqueleto; o acréscimo é um disco redondo em volta do trecho fino.
# (o método do quadro.py, com abertura/dilatação em cruz, marcava todo canto como "fino" e
#  enchia as letras de dentes em losango – visto na comparação por etapas)
cruz = ndi.generate_binary_structure(2, 1)
rb = max(1, int(round(a.fresta / 2 / PX)))


def protege_vaos(mk):
    estreito = ~mk & ~ndi.binary_opening(~mk, structure=cruz, iterations=rb)
    return mk & ~(mk & ~original & ndi.binary_dilation(estreito, structure=cruz, iterations=rb + 1))


dist = ndi.distance_transform_edt(mask) * PX
esq = skeletonize(mask)
fino = esq & (2 * dist < a.linha_min)
if fino.any():
    mask = mask | (ndi.distance_transform_edt(~fino) * PX <= a.linha_min / 2)
    mask = protege_vaos(mask)
print(f"traços finos engrossados: {100 * fino.sum() / max(1, esq.sum()):.1f}% do esqueleto")
mask = ndi.gaussian_filter(mask.astype(float), 1.0) > 0.5
mask = protege_vaos(mask) & dentro
for alvo, amin in ((mask, 0.25), (~mask & dentro, 0.15)):     # ilhas e furinhos que não imprimem
    lab, n = ndi.label(alvo)
    if n:
        ar = ndi.sum(alvo, lab, range(1, n + 1)) * PX * PX
        peq = np.isin(lab, 1 + np.nonzero(ar < amin)[0])
        mask = (mask & ~peq) if alvo is mask else (mask | peq)
Image.fromarray(np.where(mask, 60, 240).astype(np.uint8)).save(out / "emblema_mascara.png")
if a.so_mascara:
    print(f"máscara em {out / 'emblema_mascara.png'}")
    raise SystemExit(0)

# ------------------------------------------------------------------ 2. 2D (mm) e emblema plano
def contorno(mk):
    z = ndi.gaussian_filter(ndi.zoom(np.pad(mk, 2).astype(float), 2, order=1), 0.9)
    polys = []
    for c in measure.find_contours(z, 0.5):
        if len(c) >= 4:
            x = (c[:, 1] / 2 - 2 + 0.5) * PX - a.diametro / 2
            y = a.diametro / 2 - (c[:, 0] / 2 - 2 + 0.5) * PX
            polys.append(np.c_[-x, y])      # espelha em X: impresso de FACE PARA BAIXO
    return mf.CrossSection(polys, mf.FillRule.EvenOdd).simplify(0.015)


def tm(man):
    g = man.to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)


def man(t):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                               tri_verts=np.asarray(t.faces, np.uint32)))


circ = mf.CrossSection.circle(a.diametro / 2, 360)
# abertura de 0.02 mm: separa pontos onde duas regiões se tocam num vértice só. Sem isso o STL
# relido tem arestas com 4+ faces ("beliscões") e o check_mesh reprova a malha
def abrir(cs, e=0.02):
    return cs.offset(-e, mf.JoinType.Round).offset(e, mf.JoinType.Round)


# a borda externa do disco é o anel verde: força 0.3 mm de verde na borda para não sobrar lasca
# creme quase sem largura entre o anel e a borda (vértices a 0.001 mm = arestas com 4 faces)
faixa = mf.CrossSection.circle(a.diametro / 2 + 1, 360) - mf.CrossSection.circle(a.diametro / 2 - 0.3, 360)
verde2d = ((abrir(contorno(mask)) + faixa) ^ circ).simplify(0.005)   # corta no círculo UMA vez só
creme2d = abrir(circ - verde2d, 0.06)
nerv2d = mf.CrossSection.square((NERV_L, NERV_C), center=True)

verde3d = verde2d.extrude(ESP_COR)
creme3d = (creme2d.extrude(ESP_COR) + circ.extrude(ESP - ESP_COR).translate((0, 0, ESP_COR))
           + nerv2d.extrude(NERV_H).translate((0, 0, ESP)))

# ------------------------------------------------------------------ 3. curvar para a xícara
def curvar(t, max_aresta=1.2):
    """Coordenadas de impressão do emblema (face em z=0, espelhado) -> parede da xícara (frente = -Y).
    Vista de frente, a direita da logo é -x de impressão; profundidade para dentro da parede é z."""
    v, f = trimesh.remesh.subdivide_to_size(t.vertices, t.faces, max_edge=max_aresta)
    u, w, prof = -v[:, 0], v[:, 1], v[:, 2]
    th = u / R
    rho = R - prof
    nv = np.column_stack([rho * np.sin(th), -rho * np.cos(th), a.z_centro + w])
    return trimesh.Trimesh(nv, f, process=True)


# rebaixo: disco com folga, de 1 mm para fora da parede até a profundidade do emblema, + canal da nervura
rebaixo2d = circ.offset(FOLGA, mf.JoinType.Round, circular_segments=360)
canal2d = nerv2d.offset(0.2, mf.JoinType.Miter)
rebaixo = (rebaixo2d.extrude(ESP + 1.5).translate((0, 0, -1.5))
           + canal2d.extrude(NERV_H + 0.2).translate((0, 0, ESP - 0.01)))

stl_xic = out / "xicara_sem_rebaixo.stl"
print("OpenSCAD: xícara (~1 min)…")
subprocess.run(["openscad", "-q", "-o", str(stl_xic), str(AQUI / "xicara.scad")], check=True)
xic = man(trimesh.load(stl_xic)) - man(curvar(tm(rebaixo)))
stl_xic.unlink()

xic_t = tm(xic)
verde_t, creme_t = tm(verde3d), tm(creme3d)
xic_t.export(out / "xicara.stl")
verde_t.export(out / "emblema_verde.stl")
creme_t.export(out / "emblema_creme.stl")


def cena(partes):
    c = trimesh.Scene()
    for nome, t in partes:
        c.add_geometry(t, node_name=nome, geom_name=nome)
    return c


cena([("1_xicara_preto", xic_t)]).export(out / "xicara.3mf")
cena([("1_emblema_creme", creme_t), ("2_emblema_verde", verde_t)]).export(out / "emblema_2cores.3mf")
cena([("1_xicara_preto", xic_t), ("2_emblema_creme", curvar(creme_t)), ("3_emblema_verde", curvar(verde_t))]
     ).export(out / "montagem.3mf")
for nome, t in (("xícara", xic_t), ("emblema verde", verde_t), ("emblema creme", creme_t)):
    print(f"{nome}: {t.extents.round(1)} mm, fechada={t.is_watertight}, corpos={t.body_count}")
print("arquivos em", out)

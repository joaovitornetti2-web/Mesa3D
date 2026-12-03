#!/usr/bin/env python3
"""Pinta uma malha SEM textura projetando a imagem de referência de frente (e de trás, no mesmo ponto).
Faces que nenhuma das duas vistas enxerga herdam a cor dos vizinhos.
Saída: PLY com cor por face, que o montar_cores.py lê no lugar da textura.

Uso: python3 projetar_cores.py malha.glb referencia.png saida.ply [--fundo 235]
"""
import argparse
import numpy as np
import trimesh
from PIL import Image
from scipy import sparse
from scipy.sparse.csgraph import dijkstra

ap = argparse.ArgumentParser()
ap.add_argument("malha"); ap.add_argument("imagem"); ap.add_argument("saida")
ap.add_argument("--fundo", type=int, default=235, help="pixel com todos os canais acima disso é fundo")
ap.add_argument("--res", type=int, default=1024)
a = ap.parse_args()

cena = trimesh.load(a.malha)
m = cena.dump(concatenate=True) if isinstance(cena, trimesh.Scene) else cena
m = trimesh.Trimesh(m.vertices, m.faces, process=True)

img = np.asarray(Image.open(a.imagem).convert("RGB")).astype(float)
H, W = img.shape[:2]
obj = ~(img > a.fundo).all(2)
ys, xs = np.nonzero(obj)
# caixa da figura na imagem
ix0, ix1, iy0, iy1 = xs.min(), xs.max(), ys.min(), ys.max()

V = m.vertices                        # GLB: Y para cima, câmera olhando para -Z (frente = +Z)
x0, x1 = V[:, 0].min(), V[:, 0].max()
y0, y1 = V[:, 1].min(), V[:, 1].max()


def para_pixel(p):
    u = ix0 + (p[:, 0] - x0) / (x1 - x0) * (ix1 - ix0)
    v = iy1 - (p[:, 1] - y0) / (y1 - y0) * (iy1 - iy0)
    return np.clip(u, 0, W - 1), np.clip(v, 0, H - 1)


# mapa de profundidade por splat de pontos (frente: maior z; trás: menor z)
pts, fi = trimesh.sample.sample_surface_even(m, 2_000_000)
u, v = para_pixel(pts)
R = a.res
gu = np.clip((u / W * R).astype(int), 0, R - 1); gv = np.clip((v / H * R).astype(int), 0, R - 1)
frente = np.full((R, R), -np.inf); tras = np.full((R, R), np.inf)
np.maximum.at(frente, (gv, gu), pts[:, 2]); np.minimum.at(tras, (gv, gu), pts[:, 2])

c = m.triangles_center
u, v = para_pixel(c)
gu = np.clip((u / W * R).astype(int), 0, R - 1); gv = np.clip((v / H * R).astype(int), 0, R - 1)
tol = 0.01 * m.extents.max()
vis = (c[:, 2] >= frente[gv, gu] - tol) | (c[:, 2] <= tras[gv, gu] + tol)
# cor média 3x3 em volta do pixel, ignorando o fundo
cor = np.zeros((len(c), 3)); ok = np.zeros(len(c), bool)
ui, vi = u.astype(int), v.astype(int)
acc = np.zeros((len(c), 3)); n = np.zeros(len(c))
for dx in (-2, 0, 2):
    for dy in (-2, 0, 2):
        uu = np.clip(ui + dx, 0, W - 1); vv = np.clip(vi + dy, 0, H - 1)
        bom = obj[vv, uu]
        acc[bom] += img[vv[bom], uu[bom]]; n[bom] += 1
ok = vis & (n > 0)
cor[ok] = acc[ok] / n[ok, None]
print(f"faces vistas: {ok.mean() * 100:.0f}%")

# faces escondidas: cor da face vista mais próxima pela superfície
adj = m.face_adjacency
d = np.linalg.norm(c[adj[:, 0]] - c[adj[:, 1]], axis=1) + 1e-9
G = sparse.coo_matrix((np.r_[d, d], (np.r_[adj[:, 0], adj[:, 1]], np.r_[adj[:, 1], adj[:, 0]])), shape=(len(c),) * 2).tocsr()
fontes = np.nonzero(ok)[0]
if (~ok).any():
    _, _, origem = dijkstra(G, indices=fontes, min_only=True, return_predecessors=True)
    falta = ~ok & (origem >= 0)
    cor[falta] = cor[origem[falta]]
fc = np.c_[cor.clip(0, 255), np.full(len(c), 255)].astype(np.uint8)
m.visual = trimesh.visual.ColorVisuals(m, face_colors=fc)
m.export(a.saida)
print("ok:", a.saida, len(m.faces), "faces")

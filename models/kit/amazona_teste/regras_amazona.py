#!/usr/bin/env python3
"""Correções de cor por região, específicas desta estátua (a projeção da imagem erra nas bordas e no que fica escondido).
Lê amazona_cores.npz (V, F, C em mm, Z para cima) e regrava o npz.

Regras (cores: 0 rosa, 1 branco, 2 preto, 3 marrom):
- base (abaixo do topo da base) -> rosa; cascos (até 3 mm acima da base) -> preto
- cavalo (fora do cilindro da amazona): branco/rosa -> marrom, crina (pescoço) e rabo -> preto
- cabeça da amazona: branco -> marrom (cabelo), menos o rosto (frente da cabeça)
- rosa só fica no teste e na sela
"""
import sys
import numpy as np

arq = sys.argv[1] if len(sys.argv) > 1 else "amazona_cores.npz"
d = np.load(arq); V, F, C = d["V"], d["F"], d["C"].copy()
c = V[F].mean(1)
n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
z = c[:, 2]

# base: onde a seção horizontal deixa de ser o disco largo
zs = np.arange(0.2, 12, 0.2)
larg = np.array([np.ptp(V[np.abs(V[:, 2] - h) < 0.15][:, :2], 0).max() if (np.abs(V[:, 2] - h) < 0.15).sum() > 3 else 0 for h in zs])
zb = zs[np.argmax(larg < larg[0] * 0.8)]
print(f"topo da base: {zb:.1f} mm")

# eixo do cavalo: componente principal do tronco (z entre 35% e 45% da altura... usa a faixa do corpo)
H = z.max()
tronco = c[(z > H * 0.22) & (z < H * 0.40)][:, :2]
cen = tronco.mean(0)
w, vec = np.linalg.eigh(np.cov((tronco - cen).T)); eixo = vec[:, -1]
t = (c[:, :2] - cen) @ eixo
# cabeça do cavalo = lado com mais massa alta fora do eixo central
alto = (z > H * 0.45) & (z < H * 0.65)
if np.median(t[alto & (np.abs(t) > 8)]) < 0: eixo, t = -eixo, -t

# amazona: cilindro em volta da jaqueta (preto entre 50% e 68% da altura, perto do centro)
jaq = (C == 2) & (z > H * 0.5) & (z < H * 0.68) & (np.linalg.norm(c[:, :2] - cen, axis=1) < 16)
rc = c[jaq][:, :2].mean(0)
dist_r = np.linalg.norm(c[:, :2] - rc, axis=1)
amazona = (dist_r < 11) & (z > H * 0.40)
teste_braco = z > H * 0.80
print(f"centro da amazona: {np.round(rc, 1)}  eixo do cavalo: {np.round(eixo, 2)}")

cavalo = ~amazona & ~teste_braco & (z > zb)
pescoco_topo = cavalo & (t > 0) & (z > H * 0.42) & (n[:, 2] > -0.2)
rabo = cavalo & (t < t[cavalo].min() + 9) & (z > zb + 6)

nova = C.copy()
nova[cavalo & np.isin(C, [0, 1])] = 3
# crina: o que a projeção marcou branco/preto no alto do pescoço vira preto
nova[pescoco_topo & np.isin(C, [1, 2])] = 2
nova[rabo] = 2
nova[(z <= zb)] = 0
nova[(z > zb) & (z < zb + 3)] = 2

# cabeça da amazona
cabelo = (C == 3) & amazona & (z > H * 0.64)
if cabelo.any():
    hc = c[cabelo].mean(0); rh = np.percentile(np.linalg.norm(c[cabelo] - hc, axis=1), 90)
    cabeca = amazona & (np.linalg.norm(c - hc, axis=1) < rh * 1.1)
    rosto = (cabeca & (n[:, 1] < -0.6) & (np.abs(z - hc[2] + rh * 0.15) < rh * 0.45)
             & (np.abs(c[:, 0] - hc[0]) < rh * 0.45) & (c[:, 1] < hc[1] - rh * 0.35))
    nova[cabeca & (C == 1) & ~rosto] = 3
    nova[rosto & (C != 2)] = 1
# manchas pretas no corpo do cavalo (sombra da amazona na imagem) -> marrom; fica preto: crina, rabo, cascos, perna dela
nova[cavalo & (nova == 2) & (z < H * 0.42) & (z >= zb + 3) & (dist_r > 14) & ~rabo] = 3
# teste: ponta de cima rosa, o resto branco
teste = z > H * 0.86
nova[teste & (z > H * 0.95)] = 0
nova[teste & (z <= H * 0.95) & (nova == 0)] = 1
# rosa solto fora do teste/sela -> marrom
sela = amazona & (z < H * 0.50)
nova[(nova == 0) & (z > zb) & ~teste_braco & ~sela] = 3

np.savez_compressed(arq, V=V, F=F, C=nova)
cont = np.bincount(nova, minlength=4)
print("cores:", ", ".join(f"{k} {100 * cont[i] / len(nova):.0f}%" for i, k in enumerate(["Rosa", "Branco", "Preto", "Marrom"])))

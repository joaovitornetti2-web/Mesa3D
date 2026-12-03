#!/usr/bin/env python3
"""Receita: toco de árvore com raízes (SDF) – cenário de floresta.

  python3 tronco.py [--diametro 30] [--altura 28] [--raizes 5] [--semente 2] [-o tronco.stl]

Técnicas que valem para qualquer forma orgânica "de galhos":
  - partes como cápsulas (bastões arredondados) fundidas com união SUAVE (k = raio de
    fusão): é isso que faz a raiz "nascer" do tronco em vez de parecer colada;
  - textura com DIREÇÃO: ruído esticado no eixo Z (amostrado em p*[1,1,0.25]) vira
    veio vertical de casca – ruído isotrópico pareceria pedra;
  - topo cortado com leve depressão + anéis (toro subtraído CENTRADO na superfície;
    enterrado vira túnel oculto – o check_mesh pegou isso como parede de 0.25 mm);
  - raízes terminam ACIMA de z=0 (ponta arredondada e grossa): se descem abaixo do
    chão, o corte deixa lâminas < 0.8 mm que falham na impressão (o check_mesh avisa).
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from sdf_mesa import capsula, cilindro, esfera, malha, ruido, toro  # noqa: E402


def tronco(diametro=30, altura=28, raizes=5, semente=2):
    rng = np.random.default_rng(semente)
    r = diametro / 2
    corpo = cilindro(r, altura * 2).mover(z=0)          # vai de -h a +h; o topo é cortado abaixo
    # alarga na base: esfera achatada fundida
    corpo = corpo.suave(esfera(r * 1.15).escalar([1, 1, 0.45]), k=r * 0.5)
    for i in range(raizes):
        ang = 2 * np.pi * (i + rng.uniform(-0.25, 0.25)) / raizes
        comp = r * rng.uniform(0.9, 1.4)
        a = np.array([np.cos(ang) * r * 0.5, np.sin(ang) * r * 0.5, r * 0.45])
        b = np.array([np.cos(ang) * (r + comp), np.sin(ang) * (r + comp), r * 0.12])  # ponta acima do chão: termina grossa
        corpo = corpo.suave(capsula(a, b, r * rng.uniform(0.22, 0.3)), k=r * 0.35)
    veio = ruido(escala=diametro * 0.18, oitavas=3, semente=semente, crista=True)
    corpo = corpo.deslocar(lambda p: veio(p * [1, 1, 0.25]), diametro * 0.03)
    calombo = ruido(escala=diametro * 0.6, oitavas=2, semente=semente + 5)
    corpo = corpo.deslocar(calombo, diametro * 0.03)
    # topo serrado: corta em z=altura, cava levemente o centro e grava 3 anéis
    topo = cilindro(r * 3, altura * 2).mover(z=altura + altura)   # tudo acima de z=altura
    corpo = corpo - topo
    R, fundo = r * 2.2, 0.6                     # depressão: esfera grande, 0.6 mm no centro
    corpo = corpo.cavar(esfera(R).mover(z=altura + R - fundo), k=1.0)
    for frac in (0.3, 0.55, 0.8):
        rho = r * frac
        # anel CENTRADO na superfície real naquele raio -> sulco aberto de 0.5 mm.
        # (abaixo da superfície ele vira túnel escondido com pele finíssima)
        z_sup = altura - max(0.0, fundo - (R - np.sqrt(R * R - rho * rho)))
        corpo = corpo - toro(rho, 0.5).mover(z=z_sup)
    return corpo.chao(0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--diametro", type=float, default=30)
    ap.add_argument("--altura", type=float, default=28)
    ap.add_argument("--raizes", type=int, default=5)
    ap.add_argument("--semente", type=int, default=2)
    ap.add_argument("--passo", type=float, default=0.35)
    ap.add_argument("-o", "--saida", default="tronco.stl")
    a = ap.parse_args()
    m = malha(tronco(a.diametro, a.altura, a.raizes, a.semente), passo=a.passo)
    m.export(a.saida)
    print(f"{a.saida}: {m.extents.round(1)} mm, fechada={m.is_watertight}, {len(m.faces)} faces")

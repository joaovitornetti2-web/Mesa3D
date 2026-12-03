#!/usr/bin/env python3
"""Receita: rocha / pedregulho de cenário (SDF).

  python3 rocha.py [--largura 60] [--altura 30] [--semente 3] [--passo 0.4] [-o rocha.stl]

Por que fica com cara de pedra (e não de batata ou de flor):
  1. base elipsoide achatada (pedras são mais largas que altas);
  2. FACETAS: interseção com planos inclinados aleatórios -> faces quase planas e
     arestas, que é o que o olho lê como "rocha";
  3. ruído grande e suave (forma) + ruído com crista pequeno (fraturas) com
     amplitude baixa – ruído alto demais vira "pétalas";
  4. chão plano em z=0 (apoia na mesa, imprime sem suporte).
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from sdf_mesa import elipsoide, malha, ruido, semiespaco  # noqa: E402


def rocha(largura=60, altura=30, semente=3, facetas=7):
    rng = np.random.default_rng(semente)
    rx, ry, rz = largura / 2, largura * 0.38, altura * 0.62
    f = elipsoide(rx, ry, rz)
    # facetas: planos com normal aleatória (mais de lado que de cima), cortando ~15% da forma
    for _ in range(facetas):
        n = rng.normal(size=3)
        n[2] = abs(n[2]) * 0.6
        n /= np.linalg.norm(n)
        alcance = np.linalg.norm(n * [rx, ry, rz])  # função suporte do elipsoide
        f = f & semiespaco(n, alcance * rng.uniform(0.62, 0.82))
    f = f.deslocar(ruido(escala=largura * 0.35, oitavas=3, semente=semente), largura * 0.035)
    f = f.deslocar(ruido(escala=largura * 0.08, oitavas=3, semente=semente + 1, crista=True),
                   largura * 0.006)
    # afunda um pouco e corta: base plana com ~70% da largura
    return f.mover(z=rz * 0.35).chao(0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--largura", type=float, default=60)
    ap.add_argument("--altura", type=float, default=30)
    ap.add_argument("--semente", type=int, default=3)
    ap.add_argument("--passo", type=float, default=0.4)
    ap.add_argument("-o", "--saida", default="rocha.stl")
    a = ap.parse_args()
    m = malha(rocha(a.largura, a.altura, a.semente), passo=a.passo)
    m.export(a.saida)
    print(f"{a.saida}: {m.extents.round(1)} mm, fechada={m.is_watertight}, {len(m.faces)} faces")

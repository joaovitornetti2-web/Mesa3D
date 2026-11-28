#!/usr/bin/env python3
"""Receita build123d: base de miniatura redonda com borda chanfrada, piso de lajotas
em relevo e rebaixo para ímã.

  python3 base_mini_build123d.py [--diametro 25] [--altura 4.2] [--lajota 5] [-o base.stl]

Quando usar build123d em vez de OpenSCAD:
  - precisa de FILLET/CHAMFER em arestas escolhidas depois de booleanas (o OpenSCAD não
    faz; BOSL2 só faz em primitivas). Aqui: chanfro só na borda de cima, depois de tudo;
  - seleção de arestas/faces por posição: edges().group_by(Axis.Z)[-1] = arestas do topo;
  - exporta STEP também (CAD de verdade, se alguém for editar em Fusion/FreeCAD).
"""
import argparse

from build123d import (Align, Axis, BuildPart, BuildSketch, Circle, Cylinder, GridLocations,
                       Mode, Plane, Rectangle, chamfer, export_step, export_stl, extrude)


def base(diametro=25.0, altura=4.2, lajota=5.0, rejunte=0.5, relevo=0.4,
         ima_d=6.3, ima_h=3.2, chanfro=1.0):
    if altura < ima_h + 0.8:  # menos de 4 camadas sobre o ímã: vaza ou fica translúcido
        raise ValueError(f"altura {altura} mm < ímã {ima_h} + 0.8 mm de cobertura")
    r = diametro / 2
    with BuildPart() as p:
        Cylinder(r, altura, align=(Align.CENTER, Align.CENTER, Align.MIN))
        chamfer(p.edges().group_by(Axis.Z)[-1], length=chanfro)       # só a borda de cima
        # lajotas: quadrados em grade, recortados ao círculo útil, em relevo sobre o topo
        topo_util = r - chanfro - 0.6
        with BuildSketch(Plane.XY.offset(altura)) as lajotas:
            n = int(diametro // lajota) + 2
            with GridLocations(lajota, lajota, n, n):
                Rectangle(lajota - rejunte, lajota - rejunte)
            Circle(topo_util, mode=Mode.INTERSECT)
        # lascas de lajota cortadas pelo círculo viram fiapos < 0.8 mm: descarta as pequenas
        inteiras = [f for f in lajotas.sketch.faces() if f.area > (lajota - rejunte) ** 2 / 3]
        extrude(inteiras, amount=relevo)
        # rebaixo do ímã, aberto por baixo
        Cylinder(ima_d / 2, ima_h, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    return p.part


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--diametro", type=float, default=25)
    ap.add_argument("--altura", type=float, default=4.2)
    ap.add_argument("--lajota", type=float, default=5)
    ap.add_argument("-o", "--saida", default="base_mini.stl")
    ap.add_argument("--step", action="store_true", help="exporta também .step")
    a = ap.parse_args()
    peca = base(a.diametro, a.altura, a.lajota)
    export_stl(peca, a.saida)
    if a.step:
        export_step(peca, a.saida.rsplit(".", 1)[0] + ".step")
    print(f"{a.saida}: volume {peca.volume:.0f} mm³")

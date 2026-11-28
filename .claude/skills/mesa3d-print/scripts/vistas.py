#!/usr/bin/env python3
"""Folha de vistas de um modelo: frente, lado, topo e 3/4 numa imagem só, com
régua em mm e dimensões. É o "olho" do Claude para comparar e iterar o modelo.

Uso:
  vistas.py modelo.scad|.stl|.obj|.3mf|.glb [-o saida.png] [--tam 700] [--bonito]

  --bonito  EXPERIMENTAL: usa Cycles (luz realista, contraste ainda fraco).
            Padrão: Workbench com cavity e contorno (~5 s, realça vincos e detalhes;
            é o melhor modo para conferir forma).
.scad é convertido com OpenSCAD; .3mf é convertido com trimesh.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent


def fonte(px):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, px)
    return ImageFont.load_default()


def para_malha(entrada: Path, tmp: Path) -> Path:
    ext = entrada.suffix.lower()
    if ext == ".scad":
        stl = tmp / (entrada.stem + ".stl")
        r = subprocess.run(["openscad", "-o", str(stl), str(entrada)],
                           capture_output=True, text=True)
        if r.returncode != 0 or not stl.exists():
            sys.exit("OpenSCAD falhou:\n" + r.stderr[-2000:])
        return stl
    if ext == ".3mf":
        import trimesh
        m = trimesh.load(entrada, force="mesh")
        stl = tmp / (entrada.stem + ".stl")
        m.export(stl)
        return stl
    return entrada


def regua(d: ImageDraw.ImageDraw, x, y, mm_px, largura_max, f):
    # escolhe um comprimento "redondo" que caiba em ~1/3 da imagem
    for mm in (1, 2, 5, 10, 20, 25, 50, 100, 200):
        if mm / mm_px > largura_max / 3:
            break
        alvo = mm
    px = alvo / mm_px
    d.line([(x, y), (x + px, y)], fill=(30, 30, 30), width=3)
    for xx in (x, x + px):
        d.line([(xx, y - 6), (xx, y + 6)], fill=(30, 30, 30), width=3)
    d.text((x + px + 8, y - 9), f"{alvo:g} mm", fill=(30, 30, 30), font=f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada")
    ap.add_argument("-o", "--saida")
    ap.add_argument("--tam", type=int, default=700)
    ap.add_argument("--bonito", action="store_true")
    a = ap.parse_args()

    entrada = Path(a.entrada).resolve()
    saida = Path(a.saida) if a.saida else entrada.with_name(entrada.stem + "_vistas.png")
    motor = "CYCLES" if a.bonito else "WORKBENCH"

    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        malha = para_malha(entrada, tmp)
        cmd = ["blender", "-b", "--factory-startup", "-P", str(AQUI / "_blender_vistas.py"),
               "--", str(malha), str(tmp), str(a.tam), motor]
        if motor == "WORKBENCH" and shutil.which("xvfb-run"):
            cmd = ["xvfb-run", "-a"] + cmd
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not (tmp / "iso.png").exists():
            sys.exit("Blender falhou:\n" + (r.stdout + r.stderr)[-3000:])

        mm_px, dims = (tmp / "escala.txt").read_text().splitlines()
        mm_px = float(mm_px)
        dx, dy, dz = (float(v) for v in dims.split())

        T = a.tam
        topo_h = 60
        folha = Image.new("RGB", (2 * T, 2 * T + topo_h), (255, 255, 255))
        d = ImageDraw.Draw(folha)
        f_tit, f_txt = fonte(26), fonte(20)
        d.text((16, 16), f"{entrada.name}   —   X {dx:.1f}  ×  Y {dy:.1f}  ×  Z {dz:.1f} mm",
               fill=(20, 20, 20), font=f_tit)
        rotulos = {"frente": "FRENTE (olhando de -Y)", "lado": "LADO DIREITO (de +X)",
                   "topo": "TOPO (de cima)", "iso": "3/4"}
        for i, nome in enumerate(["frente", "lado", "topo", "iso"]):
            img = Image.open(tmp / f"{nome}.png").convert("RGB")
            x, y = (i % 2) * T, topo_h + (i // 2) * T
            folha.paste(img, (x, y))
            d.rectangle([x, y, x + T - 1, y + T - 1], outline=(180, 180, 185), width=2)
            d.text((x + 12, y + 10), rotulos[nome], fill=(40, 40, 40), font=f_txt)
            if nome != "iso":  # ortográficas têm escala real
                regua(d, x + 16, y + T - 24, mm_px, T, f_txt)
        folha.save(saida)
    print(saida)


if __name__ == "__main__":
    main()

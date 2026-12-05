#!/usr/bin/env python3
"""Fotos das miniaturas de classe para o site: site/img/mini_<sistema>_<classe>[_<m|f>]_<cor>.webp (branco, preto, vermelho).
Uso: python3 models/meshy/fotos_minis.py [sistema/arquivo ...]   (sem nomes: todas as prontas que ainda não têm foto)"""
import json
import os
import subprocess
import sys

from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(os.path.dirname(AQUI))
MINI = os.path.join(WS, "models", "colecoes", "miniaturas")
SITE = os.path.join(WS, "site")
IMG = os.path.join(SITE, "img")
CACHE = os.path.join(SITE, ".cache", "minis")
LIN = {"branco": (0.78, 0.78, 0.76), "preto": (0.018, 0.018, 0.02), "vermelho": (0.42, 0.008, 0.012)}


def foto(nome):
    sis, arq = nome.split("/")
    stl = os.path.join(MINI, sis, "stl", arq + ".stl")
    os.makedirs(CACHE, exist_ok=True)
    pngs = {os.path.join(CACHE, f"mini_{sis}_{arq}_{c}.png"): {"c1": LIN[c]} for c in LIN}
    trab = os.path.join(CACHE, f"{sis}_{arq}.json")
    json.dump({"partes": [{"stl": stl, "papel": "c1", "suave": True}], "variantes": pngs, "amostras": 64, "estudio": "vivo",
               "elevacao": 12, "azimute": -20, "folga": 1.02, "tamanho": [1000, 1200]}, open(trab, "w"))
    r = subprocess.run(["blender", "-b", "-noaudio", "-P", os.path.join(SITE, "render_blender.py"), "--", trab],
                       capture_output=True, text=True)
    if r.returncode:
        print("FALHOU", nome, r.stderr[-400:], flush=True)
        return
    for png in pngs:
        im = Image.open(png).convert("RGB")
        im.thumbnail((1000, 1200))
        im.save(os.path.join(IMG, os.path.basename(png)[:-4] + ".webp"), quality=84)
    print("ok", nome, flush=True)


if __name__ == "__main__":
    est = json.load(open(os.path.join(AQUI, "estado_minis.json")))
    nomes = sys.argv[1:] or [n for n, e in est.items() if e.get("pronto") and not os.path.exists(
        os.path.join(IMG, f"mini_{n.replace('/', '_')}_vermelho.webp"))]
    for n in nomes:
        foto(n)

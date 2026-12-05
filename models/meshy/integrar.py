#!/usr/bin/env python3
"""Leva as criaturas do Meshy para o site.
Para cada peça pronta (models/meshy/<projeto>/<nome>/model.glb + model.3mf):
  - gira de Y-up para Z-up, centraliza, apoia na mesa e escala para a altura da peça atual;
  - separa a malha em até 4 partes pela cor da textura (c1 corpo = maior área, c2 a mais escura,
    c3 a mais clara, c4 o destaque) e grava os STL que o site usa para as fotos em todas as cores;
  - copia o 3MF do Meshy (já pintado em 4 cores para o AMS da Bambu), na mesma escala, no lugar do 3MF da peça.
Uso: python3 models/meshy/integrar.py [nome ...]   (sem nomes: todas as prontas em estado.json)"""
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile

import numpy as np
import trimesh

AQUI = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(AQUI, "20261204_225238_melhorias-meshy_4333")
M = os.path.dirname(AQUI)

# nome no Meshy -> (pasta dos STL, prefixo dos STL, 3MF a substituir, medida-alvo em mm, eixo da medida, uma cor só)
E = os.path.join(M, "esculpidos")
C = os.path.join(M, "colecoes")
DESTINO = {
    "fantasminha": (os.path.join(E, "stl"), "boo", os.path.join(E, "boo.3mf"), 67, "z", False),
    "gosminha": (os.path.join(E, "stl"), "gosminha", os.path.join(E, "gosminha.3mf"), 36, "z", False),
    "olhinho": (os.path.join(E, "stl"), "olhinho", os.path.join(E, "olhinho.3mf"), 48, "z", False),
    "caveirinha": (os.path.join(E, "stl"), "caveirinha", os.path.join(E, "caveirinha.3mf"), 36, "z", False),
    "morceguinho": (os.path.join(E, "stl"), "morceguinho", os.path.join(E, "morceguinho.3mf"), 45, "z", False),
    "pedra": (os.path.join(E, "sensoriais", "stl"), "pedra", os.path.join(E, "sensoriais", "pedrinha_sonolenta.3mf"), 59, "xy", False),
    "agentinho": (os.path.join(M, "kit", "meshy_op"), "chibi_agente", os.path.join(M, "kit", "meshy_op", "chibi_agente.3mf"), 50, "z", True),
    "criaturinha": (os.path.join(M, "kit", "meshy_op"), "chibi_criatura", os.path.join(M, "kit", "meshy_op", "chibi_criatura.3mf"), 50, "z", True),
    "dragaozinho": (os.path.join(C, "masmorra", "stl"), "dragaozinho", os.path.join(C, "masmorra", "dragaozinho.3mf"), 66, "z", False),
    "corujurso": (os.path.join(C, "masmorra", "stl"), "corujurso", os.path.join(C, "masmorra", "corujurso.3mf"), 56, "z", False),
    "entidade": (os.path.join(C, "paranormal", "stl"), "entidade", os.path.join(C, "paranormal", "entidade.3mf"), 65, "z", False),
    "mascara": (os.path.join(C, "paranormal", "stl"), "mascara", os.path.join(C, "paranormal", "mascara.3mf"), 128, "xy", False),
    "minotauro": (os.path.join(C, "tempestade", "stl"), "minotauro", os.path.join(C, "tempestade", "minotauro.3mf"), 64, "z", False),
    "goblin": (os.path.join(C, "tempestade", "stl"), "goblin", os.path.join(C, "tempestade", "goblin.3mf"), 55, "z", False),
    "aberracao": (os.path.join(C, "tempestade", "stl"), "aberracao", os.path.join(C, "tempestade", "aberracao.3mf"), 44, "z", False),
    "gargula": (os.path.join(C, "tempestade", "stl"), "gargula", os.path.join(C, "tempestade", "gargula.3mf"), 81, "z", True),
}
FORA = {"pedra"}
# peças que ficam deitadas na mesa (a frente do modelo vira para cima)
DEITADAS = {"mascara"}


def paleta_3mf(f):
    with zipfile.ZipFile(f) as z:
        cfg = json.loads(z.read("Metadata/project_settings.config"))
    return np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in cfg["filament_colour"]], float)


def carrega_glb(f, deitada):
    s = trimesh.load(f)
    ms = list(s.geometry.values()) if hasattr(s, "geometry") else [s]
    partes = []
    for m in ms:
        cor = m.visual.to_color().vertex_colors[:, :3].astype(float)
        partes.append((m.vertices.copy(), m.faces.copy(), cor[m.faces].mean(1)))
    v = np.vstack([p[0] for p in partes])
    off = np.cumsum([0] + [len(p[0]) for p in partes[:-1]])
    f_ = np.vstack([p[1] + o for p, o in zip(partes, off)])
    fc = np.vstack([p[2] for p in partes])
    v = v @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float).T     # Y-up -> Z-up (frente do modelo para -Y)
    if deitada:
        v = v @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float).T  # frente para cima (+Z)
    return v, f_, fc


def papeis(fc, area, pal):
    """rótulo de cor (0..3) por face e o papel c1..c4 de cada rótulo."""
    lab = np.argmin(((fc[:, None, :] - pal[None]) ** 2).sum(2), 1)
    usados = [i for i in range(len(pal)) if area[lab == i].sum() > 0.002 * area.sum()]
    corpo = max(usados, key=lambda i: area[lab == i].sum())
    import colorsys
    papel = {corpo: "c1"}
    for i in usados:
        if i == corpo:
            continue
        r, g, b = pal[i] / 255
        h, l, sat = colorsys.rgb_to_hls(r, g, b)
        lum = pal[i] @ [0.299, 0.587, 0.114]
        if lum < 70:
            papel[i] = "c2"            # escuro: olhos, boca, detalhes pretos
        elif sat < 0.3 and lum > 150:
            papel[i] = "c3"            # claro e neutro: dentes, brilhos, ossos
        else:
            papel[i] = "c4"            # cor forte: destaque
    # rótulos com área desprezível juntam-se ao corpo
    for i in range(len(pal)):
        papel.setdefault(i, "c1")
    return lab, papel


def escala_para(v, alvo, eixo):
    ext = v.max(0) - v.min(0)
    med = ext[2] if eixo == "z" else max(ext[0], ext[1])
    return alvo / med


def ajusta_3mf(orig, dest, s, centro, uma_cor=False):
    """copia o 3MF do Meshy aplicando escala s e centralizando na mesa (256 mm)."""
    tmp = tempfile.mkdtemp()
    with zipfile.ZipFile(orig) as z:
        z.extractall(tmp)
    p = os.path.join(tmp, "3D", "3dmodel.model")
    x = open(p, encoding="utf-8").read()
    cx, cy = centro
    tr = f"{s:.6f} 0 0 0 {s:.6f} 0 0 0 {s:.6f} {128 - s * cx:.4f} {128 - s * cy:.4f} 0"
    x = re.sub(r'(<item objectid="\d+"[^>]*transform=")[^"]*"', lambda m_: m_.group(1) + tr + '"', x, count=1)
    open(p, "w", encoding="utf-8").write(x)
    if uma_cor:
        for raiz, _, arqs in os.walk(os.path.join(tmp, "3D", "Objects")):
            for a in arqs:
                q = os.path.join(raiz, a)
                open(q, "w", encoding="utf-8").write(re.sub(r' paint_color="[^"]*"', "", open(q, encoding="utf-8").read()))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest):
        os.remove(dest)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for raiz, _, arqs in os.walk(tmp):
            for a in arqs:
                cam = os.path.join(raiz, a)
                z.write(cam, os.path.relpath(cam, tmp))
    shutil.rmtree(tmp)


def integra(nome):
    pasta = os.path.join(PROJ, nome)
    glb, mf = os.path.join(pasta, "model.glb"), os.path.join(pasta, "model.3mf")
    d_stl, pref, d_3mf, alvo, eixo, uma_cor = DESTINO[nome]
    deitada = nome in DEITADAS
    v, f, fc = carrega_glb(glb, deitada)
    s = escala_para(v, alvo, eixo)
    v = v * s
    v[:, :2] -= (v[:, :2].max(0) + v[:, :2].min(0)) / 2
    v[:, 2] -= v[:, 2].min()
    malha = trimesh.Trimesh(v, f, process=False)
    os.makedirs(d_stl, exist_ok=True)
    if uma_cor:
        for c in ("c2", "c3", "c4", "c5"):
            arq = os.path.join(d_stl, f"{pref}_{c}.stl")
            if os.path.exists(arq):
                os.remove(arq)
        malha.export(os.path.join(d_stl, f"{pref}_pronto.stl" if "meshy_op" in d_stl else f"{pref}_c1.stl"))
        resumo = "uma cor"
    else:
        pal = paleta_3mf(mf)
        lab, papel = papeis(fc, malha.area_faces, pal)
        for c in ("c1", "c2", "c3", "c4", "c5"):
            arq = os.path.join(d_stl, f"{pref}_{c}.stl")
            if os.path.exists(arq):
                os.remove(arq)
        resumo = []
        for c in ("c1", "c2", "c3", "c4"):
            sel = np.isin(lab, [i for i, p in papel.items() if p == c])
            if sel.any():
                parte = malha.submesh([np.where(sel)[0]], append=True)
                parte.export(os.path.join(d_stl, f"{pref}_{c}.stl"))
                resumo.append(f"{c}={'#%02x%02x%02x' % tuple(int(x) for x in pal[[i for i, p in papel.items() if p == c][0]])}")
        resumo = " ".join(resumo)
    # 3MF do Meshy: o modelo dele está em mm (Z-up), com a mesma forma do GLB; escala pela mesma medida
    with zipfile.ZipFile(mf) as z:
        obj = [n for n in z.namelist() if n.startswith("3D/Objects/")][0]
        xs = np.array(re.findall(r'<vertex x="([-\d.e]+)" y="([-\d.e]+)" z="([-\d.e]+)"', z.read(obj).decode()), float)
    ext = xs.max(0) - xs.min(0)
    s3 = alvo / (ext[2] if eixo == "z" else max(ext[0], ext[1]))
    if not deitada:   # a máscara deitada fica com o 3MF do Meshy em pé; a gente avisa para deitar no fatiador
        pass
    cen = ((xs[:, 0].max() + xs[:, 0].min()) / 2, (xs[:, 1].max() + xs[:, 1].min()) / 2)
    ajusta_3mf(mf, d_3mf, s3, cen, uma_cor)
    ext_f = v.max(0) - v.min(0)
    print(f"ok {nome}: {ext_f[0]:.0f} × {ext_f[1]:.0f} × {ext_f[2]:.0f} mm, {resumo}", flush=True)


if __name__ == "__main__":
    estado = json.load(open(os.path.join(AQUI, "estado.json")))
    nomes = sys.argv[1:] or [n for n, e in estado.items() if e.get("pronto") and n not in FORA]
    for n in nomes:
        integra(n)

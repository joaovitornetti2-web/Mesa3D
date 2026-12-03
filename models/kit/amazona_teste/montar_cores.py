#!/usr/bin/env python3
"""Amazona do teste de gravidez: malha texturizada (GLB) -> estátua de 4 cores pintada para o Bambu Studio.

1. Lê a cor da textura em cada triângulo e escolhe a mais próxima entre rosa, branco, preto e marrom.
2. Limpa manchas pequenas (cada triângulo vira a cor da maioria dos vizinhos, algumas rodadas).
3. Põe em pé, achata o fundo e escala para ALTURA mm.
4. Grava um 3MF com a pintura por triângulo (paint_color), um STL de 1 cor e uma prévia PNG.

Uso: python3 montar_cores.py texturizado.glb saida_prefixo [--altura 90]
"""
import argparse, json, zipfile
import numpy as np
import trimesh

ap = argparse.ArgumentParser()
ap.add_argument("glb"); ap.add_argument("saida")
ap.add_argument("--altura", type=float, default=90.0)
ap.add_argument("--suavizar", type=int, default=6)
a = ap.parse_args()

# ordem = filamento 1..4 no AMS
CORES = [("Rosa", "#F2A7C3", (242, 167, 195)),
         ("Branco", "#F2F2F2", (242, 242, 242)),
         ("Preto", "#151515", (21, 21, 21)),
         ("Marrom", "#6B3E26", (107, 62, 38))]
PAINT = ["4", "8", "0C", "1C"]          # códigos do Bambu Studio para filamento 1..4


def lab(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    xyz /= [0.9505, 1.0, 1.089]
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.c_[116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])]


if a.glb.endswith(".npz"):   # cores já decididas (ex.: depois do regras_amazona.py)
    _d = np.load(a.glb); g = trimesh.Trimesh(_d["V"], _d["F"], process=False); C = _d["C"]
else:
    cena = trimesh.load(a.glb)
    m = cena.to_geometry() if isinstance(cena, trimesh.Scene) else cena

    # cor por triângulo: média de 4 amostras de UV (centro + perto de cada vértice)
    vis = m.visual
    if hasattr(vis, "uv") and vis.uv is not None and getattr(vis.material, "baseColorTexture", None) is not None:
        tex = np.asarray(vis.material.baseColorTexture.convert("RGB"))
        h, w = tex.shape[:2]
        uvf = vis.uv[m.faces]                                  # (F,3,2)
        pts = [uvf.mean(1)] + [uvf.mean(1) * 0.5 + uvf[:, i] * 0.5 for i in range(3)]
        amostras = []
        for uv in pts:
            x = np.clip((uv[:, 0] % 1) * (w - 1), 0, w - 1).astype(int)
            y = np.clip((1 - uv[:, 1] % 1) * (h - 1), 0, h - 1).astype(int)
            amostras.append(tex[y, x].astype(float))
        rgb = np.mean(amostras, 0)
    else:
        vc = m.visual if isinstance(m.visual, trimesh.visual.ColorVisuals) else m.visual.to_color()
        rgb = vc.face_colors[:, :3].astype(float)

    paleta = lab([c[2] for c in CORES])
    d = np.linalg.norm(lab(rgb)[:, None, :] - paleta[None], axis=2)
    C = d.argmin(1)

    # suavização por maioria dos vizinhos (tira pontinhos soltos que dão troca de cor à toa)
    viz = m.face_adjacency
    for _ in range(a.suavizar):
        votos = np.zeros((len(C), 4))
        np.add.at(votos, (viz[:, 0], C[viz[:, 1]]), 1)
        np.add.at(votos, (viz[:, 1], C[viz[:, 0]]), 1)
        votos[np.arange(len(C)), C] += 1.5
        C = votos.argmax(1)

    # geometria: em pé (Y para cima no GLB -> Z), fundo plano, centro na mesa, escala
    g = trimesh.Trimesh(m.vertices.copy(), m.faces.copy(), process=False)
    g.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    g.apply_translation(-g.bounds[0])
    g.apply_scale(a.altura / g.extents[2])
    V = g.vertices
    cx, cy = (V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2
    V[:, 0] -= cx; V[:, 1] -= cy
    V[:, 2] = np.maximum(V[:, 2] - 0.4, 0)                 # corta 0,4 mm do fundo -> base bem plana na mesa
    g = trimesh.Trimesh(V, g.faces, process=False)

cont = np.bincount(C, minlength=4)
print("tamanho (mm):", np.round(g.extents, 1), "| triângulos:", len(g.faces),
      "| fechada:", g.is_watertight, "| volume cm³:", round(abs(g.volume) / 1000, 1))
print("cores:", ", ".join(f"{CORES[i][0]} {100 * cont[i] / len(C):.0f}%" for i in range(4)))
if not a.glb.endswith(".npz"):
    np.savez_compressed(a.saida + "_cores.npz", V=g.vertices, F=g.faces, C=C)
g.export(a.saida + "_1cor.stl")

# --- 3MF pintado ---
vs = "\n".join(f'     <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in g.vertices)
fs = "\n".join(f'     <triangle v1="{p}" v2="{q}" v3="{r}" paint_color="{PAINT[k]}"/>' for (p, q, r), k in zip(g.faces, C))
modelo = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">
 <metadata name="Application">BambuStudio-01.10.00.00</metadata>
 <metadata name="BambuStudio:3mfVersion">1</metadata>
 <metadata name="Title">Amazona do teste positivo</metadata>
 <resources>
  <object id="1" type="model">
   <mesh>
    <vertices>
{vs}
    </vertices>
    <triangles>
{fs}
    </triangles>
   </mesh>
  </object>
 </resources>
 <build>
  <item objectid="1" transform="1 0 0 0 1 0 0 0 1 128 128 0" printable="1"/>
 </build>
</model>
'''
cfg = f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="1">
    <metadata key="name" value="Amazona do teste positivo"/>
    <metadata key="extruder" value="1"/>
    <part id="1" subtype="normal_part">
      <metadata key="name" value="Amazona"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
      <metadata key="extruder" value="1"/>
    </part>
  </object>
  <plate>
    <metadata key="plater_id" value="1"/>
    <model_instance>
      <metadata key="object_id" value="1"/>
      <metadata key="instance_id" value="0"/>
    </model_instance>
  </plate>
</config>
'''
proj = {"filament_colour": [c[1] for c in CORES], "filament_type": ["PLA"] * 4,
        "printer_model": "Bambu Lab A1", "layer_height": "0.12"}
rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
'''
ct = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="config" ContentType="text/xml"/>
</Types>
'''
with zipfile.ZipFile(a.saida + "_4cores.3mf", "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", ct)
    z.writestr("_rels/.rels", rels)
    z.writestr("3D/3dmodel.model", modelo)
    z.writestr("Metadata/model_settings.config", cfg)
    z.writestr("Metadata/project_settings.config", json.dumps(proj, indent=1))
print("ok:", a.saida + "_4cores.3mf")

# --- prévia: frente, lado e costas, pontos coloridos pela cor escolhida ---
try:
    from PIL import Image
    pal = np.array([c[2] for c in CORES], np.uint8)
    pts, fi = trimesh.sample.sample_surface_even(g, 1_500_000)
    luz = np.clip(0.55 + 0.45 * g.face_normals[fi] @ np.array([0.3, -0.6, 0.75]) / 1.0, 0.35, 1.0)
    col = (pal[C[fi]] * luz[:, None]).astype(np.uint8)
    S = 700; quadros = []
    for ang in (0, np.pi / 2, np.pi):
        R_ = trimesh.transformations.rotation_matrix(ang, [0, 0, 1])[:3, :3]
        p = pts @ R_.T
        esc = (S - 40) / g.extents[2]
        u = (p[:, 0] * esc + S / 2).astype(int); v = (S - 20 - p[:, 2] * esc).astype(int)
        prof = -p[:, 1]
        im = np.full((S, S, 3), 255, np.uint8); zb = np.full((S, S), -np.inf)
        ordem = np.argsort(prof)
        u, v, prof, cc = u[ordem], v[ordem], prof[ordem], col[ordem]
        okk = (u >= 0) & (u < S) & (v >= 0) & (v < S)
        im[v[okk], u[okk]] = cc[okk]
        quadros.append(im)
    Image.fromarray(np.hstack(quadros)).save(a.saida + "_preview.png")
    print("prévia:", a.saida + "_preview.png")
except Exception as e:
    print("prévia falhou:", e)

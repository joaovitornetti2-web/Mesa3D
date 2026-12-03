# Executado pelo Blender:  blender -b -P _blender_vistas.py -- config.json
# Renderiza vistas ortográficas de uma ou mais malhas STL com fundo transparente
# (o alfa vira a silhueta usada nas comparações). Enquadramento (centro/raio) vem
# do config para que duas versões de um modelo saiam na mesma escala.
import json
import math
import sys

import bpy
from mathutils import Vector

cfg = json.load(open(sys.argv[sys.argv.index("--") + 1]))
tam, motor = cfg["tam"], cfg["motor"]
centro, raio = Vector(cfg["centro"]), cfg["raio"]

bpy.ops.wm.read_factory_settings(use_empty=True)
cena = bpy.context.scene

PALETA = [(0.80, 0.80, 0.82), (0.85, 0.25, 0.22), (0.25, 0.25, 0.28), (0.30, 0.55, 0.85),
          (0.95, 0.75, 0.25), (0.35, 0.70, 0.40), (0.70, 0.45, 0.80), (0.95, 0.55, 0.30)]

objs = []
for i, caminho in enumerate(cfg["malhas"]):
    antes = set(cena.objects)
    bpy.ops.wm.stl_import(filepath=caminho)
    for o in set(cena.objects) - antes:
        objs.append((i, o))
if not objs:
    raise SystemExit("nenhuma malha importada")

varias = len(cfg["malhas"]) > 1
for i, o in objs:
    if cfg.get("cores"):
        cor = tuple(cfg["cores"][i % len(cfg["cores"])])
    else:
        cor = PALETA[i % len(PALETA)] if varias else (0.72, 0.72, 0.75)
    o.color = (*cor, 1)
    mat = bpy.data.materials.new(f"m{i}")
    mat.diffuse_color = (*cor, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    # cor do filamento como está (o fator 0.7 antigo deixava verde escuro quase preto)
    bsdf.inputs["Base Color"].default_value = (*cor, 1)
    bsdf.inputs["Roughness"].default_value = 0.55
    o.data.materials.clear()
    o.data.materials.append(mat)
    # faces planas ficam planas; curvas suaves (< 35°) ficam lisas
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.use_auto_smooth = True
    o.data.auto_smooth_angle = math.radians(35)

cena.render.resolution_x = tam
cena.render.resolution_y = tam
cena.render.film_transparent = True
cena.view_settings.view_transform = "Standard"

if motor == "CYCLES":
    cena.render.engine = "CYCLES"
    cena.cycles.device = "CPU"
    cena.cycles.samples = 48
    cena.cycles.use_denoising = False  # o Blender do apt vem sem OpenImageDenoise
    cena.view_settings.view_transform = "Filmic"
    cena.view_settings.look = "Medium High Contrast"
    mundo = bpy.data.worlds.new("w")
    mundo.use_nodes = True
    mundo.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    mundo.node_tree.nodes["Background"].inputs[1].default_value = 0.05
    cena.world = mundo

    def luz(nome, energia, direcao, angulo):
        # sol: intensidade não depende da distância nem do tamanho da peça
        l = bpy.data.lights.new(nome, "SUN")
        l.energy, l.angle = energia, math.radians(angulo)
        ob = bpy.data.objects.new(nome, l)
        ob.rotation_euler = (-Vector(direcao).normalized()).to_track_quat("-Z", "Y").to_euler()
        cena.collection.objects.link(ob)

    luz("principal", 2.2, (-0.6, -1.0, 1.3), 12)
    luz("preenche", 0.5, (1.2, -0.4, 0.4), 30)
    luz("recorte", 0.9, (0.3, 1.2, 0.9), 8)
    luz("de_baixo", 2.2, (0.3, -0.4, -1.0), 30)  # para a vista BAIXO não sair preta
else:
    cena.render.engine = "BLENDER_WORKBENCH"
    sh = cena.display.shading
    sh.light = "STUDIO"
    sh.color_type = "OBJECT"
    sh.show_cavity = True          # realça vincos e detalhes finos
    sh.cavity_type = "BOTH"
    sh.show_shadows = True
    sh.show_object_outline = True
    cena.display.shadow_focus = 0.2

cam_dados = bpy.data.cameras.new("cam")
cam_dados.type = "ORTHO"
cam_dados.ortho_scale = cfg["ortho"]
cam_dados.clip_end = raio * 10
cam = bpy.data.objects.new("cam", cam_dados)
cena.collection.objects.link(cam)
cena.camera = cam

# direção de onde a câmera olha + rotação fixa (câmera olha para -Z local, Y local = cima)
VISTAS = {
    "frente": ((0, -1, 0), (90, 0, 0)),
    "tras": ((0, 1, 0), (90, 0, 180)),
    "lado": ((1, 0, 0), (90, 0, 90)),
    "esquerda": ((-1, 0, 0), (90, 0, -90)),
    "topo": ((0, 0, 1), (0, 0, 0)),
    "baixo": ((0, 0, -1), (0, 180, 0)),  # peça virada como página (gira em Y)
    "iso": ((1, -1, 0.8), None),
}
for nome in cfg["vistas"]:
    d, rot = VISTAS[nome]
    d = Vector(d).normalized()
    cam.location = centro + d * raio * 4
    if rot:
        cam.rotation_euler = [math.radians(v) for v in rot]
    else:
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cena.render.filepath = f"{cfg['saida']}/{nome}.png"
    bpy.ops.render.render(write_still=True)

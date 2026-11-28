# Executado pelo Blender:  blender -b -P _blender_vistas.py -- malha.stl pasta_saida tamanho motor
# Renderiza 4 vistas (frente, lado, topo, 3/4) de uma malha e salva PNGs separados.
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
malha, saida, tam, motor = args[0], args[1], int(args[2]), args[3]

bpy.ops.wm.read_factory_settings(use_empty=True)
cena = bpy.context.scene

ext = malha.lower().rsplit(".", 1)[-1]
if ext == "stl":
    bpy.ops.wm.stl_import(filepath=malha)
elif ext == "obj":
    bpy.ops.wm.obj_import(filepath=malha)
elif ext in ("glb", "gltf"):
    bpy.ops.import_scene.gltf(filepath=malha)
elif ext == "ply":
    bpy.ops.wm.ply_import(filepath=malha)
else:
    raise SystemExit(f"formato não suportado no Blender: {ext}")

objs = [o for o in cena.objects if o.type == "MESH"]
if not objs:
    raise SystemExit("nenhuma malha importada")

# Caixa envolvente de todos os objetos
cantos = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
mn = Vector((min(c.x for c in cantos), min(c.y for c in cantos), min(c.z for c in cantos)))
mx = Vector((max(c.x for c in cantos), max(c.y for c in cantos), max(c.z for c in cantos)))
centro = (mn + mx) / 2
raio = (mx - mn).length / 2 or 1.0

mat = bpy.data.materials.new("cinza")
mat.diffuse_color = (0.72, 0.72, 0.74, 1)
if motor == "CYCLES":
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.7, 0.7, 0.72, 1)
    bsdf.inputs["Roughness"].default_value = 0.6
for o in objs:
    o.data.materials.clear()
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = False

cena.render.resolution_x = tam
cena.render.resolution_y = tam
cena.render.film_transparent = False

if motor == "CYCLES":
    cena.render.engine = "CYCLES"
    cena.cycles.device = "CPU"
    cena.cycles.samples = 64
    cena.cycles.use_denoising = False  # o Blender do apt vem sem OpenImageDenoise
    mundo = bpy.data.worlds.new("w")
    mundo.use_nodes = True
    mundo.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.86, 0.9, 1)
    mundo.node_tree.nodes["Background"].inputs[1].default_value = 0.25
    cena.world = mundo
    sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
    sol.data.energy = 3.0
    cena.view_settings.view_transform = "Filmic"
    cena.view_settings.look = "Medium High Contrast"
    sol.data.angle = math.radians(8)
    sol.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
    cena.collection.objects.link(sol)
else:
    cena.render.engine = "BLENDER_WORKBENCH"
    sh = cena.display.shading
    sh.light = "STUDIO"
    sh.color_type = "SINGLE"
    sh.single_color = (0.75, 0.75, 0.78)
    sh.show_cavity = True          # realça vincos e detalhes finos
    sh.cavity_type = "BOTH"
    sh.show_shadows = True
    sh.show_object_outline = True
    sh.background_type = "VIEWPORT"
    sh.background_color = (0.93, 0.93, 0.95)
    cena.display.shadow_focus = 0.2

cam_dados = bpy.data.cameras.new("cam")
cam_dados.type = "ORTHO"
cam = bpy.data.objects.new("cam", cam_dados)
cena.collection.objects.link(cam)
cena.camera = cam

# direção da câmera -> olhando para o centro
vistas = {
    "frente": Vector((0, -1, 0)),
    "lado": Vector((1, 0, 0)),
    "topo": Vector((0, 0, 1)),
    "iso": Vector((1, -1, 0.8)).normalized(),
}
for nome, d in vistas.items():
    cam.location = centro + d * raio * 4
    # rotações explícitas nas ortográficas (câmera olha para -Z local, Y local = cima)
    fixas = {"frente": (90, 0, 0), "lado": (90, 0, 90), "topo": (0, 0, 0)}
    if nome in fixas:
        cam.rotation_euler = [math.radians(v) for v in fixas[nome]]
    else:
        olhar = (centro - cam.location).normalized()
        cam.rotation_euler = olhar.to_track_quat("-Z", "Y").to_euler()
    cam_dados.ortho_scale = raio * 2.15
    cam_dados.clip_end = raio * 10
    cena.render.filepath = f"{saida}/{nome}.png"
    bpy.ops.render.render(write_still=True)

with open(f"{saida}/escala.txt", "w") as f:
    # mm por pixel (para a régua) e dimensões
    f.write(f"{raio * 2.15 / tam}\n{mx.x - mn.x} {mx.y - mn.y} {mx.z - mn.z}\n")

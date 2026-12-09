import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_mesh.stl(filepath="/home/user/Mesa3D/meshy_output/casca_hi.stl")
o = bpy.context.selected_objects[0]; bpy.context.view_layer.objects.active = o
m = o.modifiers.new("d", "DECIMATE"); m.ratio = 0.12
bpy.ops.object.modifier_apply(modifier="d")
bpy.ops.export_mesh.stl(filepath="/home/user/Mesa3D/meshy_output/casca.stl", use_selection=True)
print("faces", len(o.data.polygons))

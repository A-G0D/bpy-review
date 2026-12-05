import bpy

wood = bpy.data.materials.new("Wood")
wood.use_nodes = True
wood.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.27, 0.12, 1)


def box(name, loc, scale):
    # size=2 gives extents +-1, so scale is the half-size.
    bpy.ops.mesh.primitive_cube_add(size=2, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(wood)
    return o


top = box("Top", (0, 0, 0.75), (0.9, 0.5, 0.03))
bevel = top.modifiers.new("Bevel", "BEVEL")
bevel.width = 0.02
bevel.segments = 3

for i, (x, y) in enumerate([(-0.8, -0.4), (0.8, -0.4), (-0.8, 0.4), (0.8, 0.4)]):
    box("Leg%d" % i, (x, y, 0.36), (0.04, 0.04, 0.36))

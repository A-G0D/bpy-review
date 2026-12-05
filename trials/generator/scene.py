import bpy, bmesh, math, random
from mathutils import Vector
random.seed(3)
# --- materials
def mat(name, col, rough, metal, wear_col=(0.55,0.55,0.5,1), grime=0.6, scale=4):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeNewGeometry"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,)*3
    L.new(tc.outputs["Position"], mp.inputs[0])
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 8; n1.inputs["Detail"].default_value = 15
    L.new(mp.outputs[0], n1.inputs["Vector"])
    r1 = N.new("ShaderNodeValToRGB"); r1.color_ramp.elements[0].position = 0.5; r1.color_ramp.elements[1].position = 0.85
    L.new(n1.outputs["Fac"], r1.inputs[0])
    # grime darkening
    mixg = N.new("ShaderNodeMix"); mixg.data_type = "RGBA"
    mixg.inputs[6].default_value = col; mixg.inputs[7].default_value = tuple(c*0.65 for c in col[:3])+(1,)
    L.new(r1.outputs[0], mixg.inputs[0])
    # chips: voronoi/noise high-freq thresholded
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 40; n2.inputs["Detail"].default_value = 15
    L.new(mp.outputs[0], n2.inputs["Vector"])
    r2 = N.new("ShaderNodeValToRGB"); r2.color_ramp.elements[0].position = 0.76; r2.color_ramp.elements[1].position = 0.78
    L.new(n2.outputs["Fac"], r2.inputs[0])
    # edge wear via bevel-normal geometry pointiness substitute: AO node
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.05; ao.only_local = True
    ra = N.new("ShaderNodeValToRGB"); ra.color_ramp.elements[0].position = 0.93; ra.color_ramp.elements[1].position = 0.99
    L.new(ao.outputs["AO"], ra.inputs[0])
    mw = N.new("ShaderNodeMath"); mw.operation = "MAXIMUM"
    mw2 = N.new("ShaderNodeMath"); mw2.operation = "MULTIPLY"; mw2.inputs[1].default_value = 1.0
    L.new(r2.outputs[0], mw.inputs[0]); L.new(ra.outputs[0], mw.inputs[1])
    L.new(mw.outputs[0], mw2.inputs[0])
    mixw = N.new("ShaderNodeMix"); mixw.data_type = "RGBA"
    L.new(mixg.outputs[2], mixw.inputs[6]); mixw.inputs[7].default_value = wear_col
    L.new(mw2.outputs[0], mixw.inputs[0])
    L.new(mixw.outputs[2], b.inputs["Base Color"])
    rr = N.new("ShaderNodeMath"); rr.operation = "ADD"; rr.inputs[1].default_value = rough
    L.new(r1.outputs[0], rr.inputs[0]); rr.inputs[0].default_value = 0
    L.new(r1.outputs[0], rr.inputs[0])
    L.new(rr.outputs[0], b.inputs["Roughness"])
    mt = N.new("ShaderNodeMath"); mt.operation = "MAXIMUM"; mt.inputs[1].default_value = metal
    L.new(mw2.outputs[0], mt.inputs[0]); L.new(mt.outputs[0], b.inputs["Metallic"])
    bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.8; bm.inputs["Distance"].default_value = 0.02
    L.new(n1.outputs["Fac"], bm.inputs["Height"]); L.new(bm.outputs[0], b.inputs["Normal"])
    return m
green = mat("PaintGreen", (0.07,0.22,0.12,1), 0.45, 0.2)
orange = mat("PaintOrange", (0.7,0.28,0.04,1), 0.5, 0.2)
steel = mat("Steel", (0.45,0.45,0.47,1), 0.4, 0.9, wear_col=(0.7,0.7,0.7,1))
gearm = mat("GearSteel", (0.35,0.33,0.30,1), 0.35, 0.9, wear_col=(0.8,0.78,0.7,1), scale=10)
conc = mat("Concrete", (0.32,0.31,0.29,1), 0.9, 0.0, wear_col=(0.45,0.44,0.42,1), scale=1.5)
rubber = mat("Rubber", (0.02,0.02,0.02,1), 0.7, 0.0)

def fin(o, m): o.data.materials.append(m); return o
def box(name, loc, sc, m, rot=(0,0,0), bev=0):
    bpy.ops.mesh.primitive_cube_add(size=2, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.scale = sc; o.data.materials.append(m)
    if bev:
        b = o.modifiers.new("B","BEVEL"); b.width = bev; b.segments = 2
    return o
def cyl(name, loc, r, d, m, rot=(0,0,0), v=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m); return o
def bolt(name, loc, rot, m, r=0.025, h=0.03):
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m); return o

X90 = (0, math.pi/2, 0)
# floor
box("Floor", (0,0,-0.05), (4,3,0.05), conc)
for i in range(6):  # stains/cracks as dark flat slabs
    box("Stain%d"%i, (random.uniform(-1.8,1.8), random.uniform(-1.8,1.5), 0.002), (random.uniform(.1,.35),random.uniform(.05,.2),0.001), rubber, rot=(0,0,random.random()*3))
# base frame
box("Skid", (0,0,0.08), (1.35,0.62,0.08), orange, bev=0.01)
for s in (-1,1):
    for x in (-1.15,-0.4,0.4,1.15):
        box("Foot", (x,s*0.62,0.0), (0.12,0.04,0.03), steel)
        bolt("SkidBolt", (x,s*0.62,0.04), (0,0,0), steel, 0.03, 0.04)
# motor
cz = 0.85
cyl("Housing", (-0.1,0,cz), 0.42, 1.4, green, X90, 64)
cyl("EndCapL", (-0.85,0,cz), 0.38, 0.1, orange, X90, 48)
cyl("EndCapR", (0.68,0,cz), 0.45, 0.06, orange, X90, 48)
for s in (-1,1):
    box("Saddle", (-0.1+s*0.45,0,0.37), (0.12,0.5,0.2), orange, bev=0.01)
# fins: radial
NF = 36
for i in range(NF):
    a = i*2*math.pi/NF
    r = 0.42+0.04
    box("Fin%d"%i, (-0.1, math.cos(a)*r*0+ -math.sin(a)*r*-1*0 + math.sin(a)*r, cz+math.cos(a)*r), (0.62,0.008,0.045), green, rot=(-a,0,0))
# fin rings
for i in range(10):
    cyl("Ring%d"%i, (-0.6+i*0.12,0,cz), 0.43, 0.02, green, X90, 48)
# end cap bolts
for i in range(12):
    a = i*2*math.pi/12
    bolt("CapBolt%d"%i, (0.72, math.cos(a)*0.4, cz+math.sin(a)*0.4), X90, steel)
    bolt("CapBoltL%d"%i, (-0.91, math.cos(a)*0.34, cz+math.sin(a)*0.34), X90, steel)
# shaft and keyway
cyl("Shaft", (1.1,0,cz), 0.07, 0.9, steel, X90, 32)
box("Key", (1.1,0,cz+0.07), (0.15,0.012,0.012), steel)
cyl("Bearing", (0.78,0,cz), 0.12, 0.1, steel, X90, 32)
# gear
def gear(teeth=28, ro=0.42, ri=0.36, th=0.1):
    me = bpy.data.meshes.new("GearMesh"); bm = bmesh.new()
    pts = []
    for i in range(teeth):
        a0 = i*2*math.pi/teeth; w = 2*math.pi/teeth
        for f, r in ((0,ri),(0.2,ro),(0.5,ro),(0.6,ri)):
            a = a0+f*w*1.0; pts.append((math.cos(a)*r, math.sin(a)*r))
    vs = [bm.verts.new((x,y,-th/2)) for x,y in pts]
    f = bm.faces.new(vs)
    # hole
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]: v.co.z += th
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("Gear", me); bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(gearm); return o
g = gear(); g.location = (1.12,0,cz); g.rotation_euler = X90
# hub, web ring, spokes
cyl("Hub", (1.12,0,cz), 0.13, 0.16, gearm, X90, 32)
cyl("HubCap", (1.22,0,cz), 0.09, 0.03, steel, X90, 6)
for i in range(6):
    a = i*math.pi/3
    box("Spoke%d"%i, (1.12, math.cos(a)*0.24, cz+math.sin(a)*0.24), (0.04,0.11,0.025), gearm, rot=(a,0,0))
# second small pinion meshing
pin = gear(14, 0.18, 0.145, 0.1); pin.name="Pinion"; pin.location=(1.12, 0, cz-0.42-0.17+0.01); pin.rotation_euler = (math.pi/2,0,0)
pin.rotation_euler = (0,math.pi/2,0)
pin.rotation_euler = (math.pi/2,0,0)
# fix: pinion axis along X -> rotate Y 90
pin.rotation_euler = (0,math.pi/2,0)
cyl("PinionShaft", (1.12,0,pin.location.z), 0.04, 0.35, steel, X90, 16)
box("PinionBlock", (1.12,0,0.2), (0.12,0.15,0.1), orange, bev=0.01)
# guard bracket + bolts on gear web
for i in range(8):
    a = i*math.pi/4+0.2
    bolt("GearBolt%d"%i, (1.2, math.cos(a)*0.2, cz+math.sin(a)*0.2), X90, steel, 0.015, 0.02)
# control box
bx = (-0.1,0.0,0)
cb = box("CtrlBox", (-0.1,-0.6,1.0), (0.3,0.12,0.25), orange, bev=0.01)
box("Door", (-0.1,-0.725,1.0), (0.27,0.01,0.22), green, bev=0.005)
for i in range(4):
    cyl("Knob%d"%i, (-0.27+i*0.1,-0.75,1.08), 0.025, 0.03, rubber, (math.pi/2,0,0), 16)
for i in range(3):
    cyl("Lamp%d"%i, (-0.27+i*0.1,-0.74,0.92), 0.015, 0.02, steel, (math.pi/2,0,0), 12)
for sx in (-1,1):
    for sz in (-1,1):
        bolt("DoorBolt", (-0.1+sx*0.25,-0.74,1.0+sz*0.19), (math.pi/2,0,0), steel, 0.012, 0.015)
box("Hinge", (-0.4,-0.73,1.0), (0.01,0.015,0.2), steel)
# conduit tubes + cable (bezier curve)
cu = bpy.data.curves.new("CableCurve","CURVE"); cu.dimensions="3D"; cu.bevel_depth=0.015; cu.bevel_resolution=4
sp = cu.splines.new("BEZIER"); sp.bezier_points.add(3)
for p,(x,y,z) in zip(sp.bezier_points,[(-0.1,-0.6,0.75),(-0.1,-0.9,0.7),(0.3,-1.0,0.2),(0.8,-0.9,0.01)]):
    p.co=(x,y,z); p.handle_left_type=p.handle_right_type="AUTO"
co = bpy.data.objects.new("Cable",cu); bpy.context.scene.collection.objects.link(co); co.data.materials.append(rubber)
for i,(x,y,z) in enumerate([(-0.1,-0.82,0.72),(0.1,-0.97,0.5),(0.45,-0.98,0.22),(0.7,-0.92,0.05)]):
    cyl("CableClamp%d"%i,(x,y,z),0.025,0.03,steel,v=8)
cyl("Gland", (-0.1,-0.6,0.73), 0.03, 0.05, steel, v=16)
# exhaust/terminal box on top
box("TermBox", (-0.5,0,1.35), (0.15,0.12,0.06), orange, bev=0.01)
for i in range(4):
    bolt("TermBolt%d"%i, (-0.5+(-1)**i*0.12, (-1)**(i//2)*0.09, 1.415), (0,0,0), steel, 0.015, 0.02)
# lifting eye
bpy.ops.mesh.primitive_torus_add(location=(-0.1,0,1.33), major_radius=0.06, minor_radius=0.015, rotation=(math.pi/2,0,0))
t = bpy.context.active_object; t.name="LiftEye"; t.data.materials.append(steel)
# nameplate
box("Plate", (-0.1,0.425,0.9), (0.1,0.004,0.06), steel, rot=(0,0,0))
# rubber pads, scattered debris
for i in range(10):
    box("Debris%d"%i, (random.uniform(-1.8,1.8), random.uniform(-1.8,1.2), 0.015), (0.03,0.02,0.015), steel, rot=(0,0,random.random()*3))
# --- light + fog
bpy.ops.object.light_add(type="POINT", location=(0.6,-1.2,1.9))
L = bpy.context.active_object; L.data.energy = 500; L.data.color=(1,0.65,0.35); L.data.shadow_soft_size=0.15
w = bpy.data.worlds.new("W"); bpy.context.scene.world = w; w.use_nodes=True
w.node_tree.nodes["Background"].inputs[0].default_value=(0.06,0.07,0.09,1)
pv = w.node_tree.nodes.new("ShaderNodeVolumePrincipled"); pv.inputs["Density"].default_value=0.006; pv.inputs["Color"].default_value=(0.8,0.8,0.8,1)
w.node_tree.links.new(pv.outputs[0], w.node_tree.nodes["World Output"].inputs["Volume"])
# camera
bpy.ops.object.camera_add(location=(2.9,-2.9,1.7))
c = bpy.context.active_object
c.rotation_euler = (Vector((0.4,0,0.75))-c.location).to_track_quat("-Z","Y").to_euler()
c.data.lens = 35
bpy.context.scene.camera = c

sc=bpy.context.scene
sc.eevee.volumetric_samples=128; sc.eevee.volumetric_tile_size='2'
# more parts
for i in range(40):  # cracks
    box("Crack%d"%i,(random.uniform(-3.5,3.5),random.uniform(-2.5,2.5),0.003),(random.uniform(.08,.3),0.004,0.001),rubber,rot=(0,0,random.random()*6))
for i in range(24):  # end cap radial ribs
    a=i*math.pi/12
    box("RibR%d"%i,(0.75,math.cos(a)*0.3,cz+math.sin(a)*0.3),(0.02,0.1,0.01),orange,rot=(a,0,0))
for i in range(24):  # second fin layer
    a=(i+0.5)*2*math.pi/24
    box("Fin2_%d"%i,(-0.1,math.sin(a)*0.45,cz+math.cos(a)*0.45),(0.55,0.006,0.03),green,rot=(-a,0,0))
for x in (-0.55,-0.1,0.35):  # saddle/skid flange bolts
    for s_ in (-1,1):
        for dy in (-0.15,0.15):
            bolt("SaddleBolt",(x,s_*0.5+dy*0,0.18),(0,0,0),steel,0.025,0.03)
for i in range(10):  # skid top bolts
    bolt("SkidTop%d"%i,(-1.2+i*0.27,0.55,0.165),(0,0,0),steel,0.025,0.03)
    bolt("SkidTopB%d"%i,(-1.2+i*0.27,-0.55,0.165),(0,0,0),steel,0.025,0.03)
for i in range(8):  # cable clips
    t_=i/7; cyl("Clip%d"%i,(-0.1+0.9*t_,-0.75-0.2*math.sin(t_*3),0.7-0.68*t_),0.022,0.02,steel,v=8)
box("Plate2",(1.0,0.0,0.22),(0.1,0.004,0.05),steel)

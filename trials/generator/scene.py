import bpy, bmesh, math, random
from mathutils import Vector
random.seed(3)
# --- materials: Poly Haven PBR, box-projected on world position (no stretching)
ROOT=__import__("os").path.abspath(__file__+"/../../..")
TEX=ROOT+"/assets/textures/"
def img(N, name, f, cs, vec, ts):
    n = N.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(TEX+name+"/"+f+".jpg", check_existing=True)
    n.image.colorspace_settings.name = cs; n.projection = "BOX"; n.projection_blend = 0.2
    L_.new(vec.outputs[0], n.inputs[0]); return n
def pbr(name, scale, col=None, edge=None, rough_mul=1.0, metal=0.0, tex="rusty_metal", nstr=0.6, tint=(1,1,1,1), oil_=False):
    global L_
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L_ = L = nt.links; b = N["Principled BSDF"]
    g_ = N.new("ShaderNodeTexCoord");  mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,)*3
    L.new(g_.outputs["Object"], mp.inputs[0])
    d = img(N, tex, "diff", "sRGB", mp, scale); r = img(N, tex, "rough", "Non-Color", mp, scale); nn = img(N, tex, "nor", "Non-Color", mp, scale)
    nm = N.new("ShaderNodeNormalMap"); nm.space = "WORLD"; nm.inputs["Strength"].default_value = nstr
    L.new(nn.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs[0], b.inputs["Normal"]) if col is None else None
    if col is None:  # raw texture material
        tm = N.new("ShaderNodeMix"); tm.data_type = "RGBA"; tm.blend_type = "MULTIPLY"; tm.inputs[0].default_value = 1
        L.new(d.outputs["Color"], tm.inputs[6]); tm.inputs[7].default_value = tint; L.new(tm.outputs[2], b.inputs["Base Color"])
        rm = N.new("ShaderNodeMath"); rm.operation = "MULTIPLY"; rm.inputs[1].default_value = rough_mul
        L.new(r.outputs["Color"], rm.inputs[0]); L.new(rm.outputs[0], b.inputs["Roughness"]); b.inputs["Metallic"].default_value = metal
        if oil_:  # oil stains painted into the shader: noise-masked, darker, glossy, soft edges
            nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.7; nz.inputs["Detail"].default_value = 6; nz.inputs["Roughness"].default_value = 0.6
            L.new(g_.outputs["Object"], nz.inputs["Vector"])
            rp = N.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].position = 0.60; rp.color_ramp.elements[1].position = 0.68; L.new(nz.outputs["Fac"], rp.inputs[0])
            c2 = N.new("ShaderNodeMix"); c2.data_type = "RGBA"; c2.inputs[7].default_value = (0.02,0.018,0.015,1); L.new(rp.outputs[0], c2.inputs[0]); L.new(tm.outputs[2], c2.inputs[6]); dz = N.new("ShaderNodeTexNoise"); dz.inputs["Scale"].default_value = 0.6; dz.inputs["Detail"].default_value = 5; L.new(g_.outputs["Object"], dz.inputs["Vector"])
            dr = N.new("ShaderNodeValToRGB"); dr.color_ramp.elements[0].position = 0.58; dr.color_ramp.elements[1].position = 0.8; L.new(dz.outputs["Fac"], dr.inputs[0])
            c3 = N.new("ShaderNodeMix"); c3.data_type = "RGBA"; c3.inputs[7].default_value = (0.22,0.2,0.17,1); L.new(dr.outputs[0], c3.inputs[0]); L.new(c2.outputs[2], c3.inputs[6]); L.new(c3.outputs[2], b.inputs["Base Color"])
            r2 = N.new("ShaderNodeMix"); r2.data_type = "FLOAT"; r2.inputs[3].default_value = 0.15; L.new(rp.outputs[0], r2.inputs[0]); L.new(rm.outputs[0], r2.inputs[2]); r3 = N.new("ShaderNodeMix"); r3.data_type = "FLOAT"; r3.inputs[3].default_value = 1.0; L.new(dr.outputs[0], r3.inputs[0]); L.new(r2.outputs[0], r3.inputs[2]); L.new(r3.outputs[0], b.inputs["Roughness"])
        return m
    # painted: solid colour modulated by texture grain; rust shows only on AO-detected edges
    gr = N.new("ShaderNodeMix"); gr.data_type = "RGBA"; gr.blend_type = "MULTIPLY"; gr.inputs[0].default_value = 0.0
    gr.inputs[6].default_value = col; L.new(d.outputs["Color"], gr.inputs[7])
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.03; ao.only_local = True; ao.inside = True
    ra = N.new("ShaderNodeValToRGB"); ra.color_ramp.elements[0].position = 0.0; ra.color_ramp.elements[1].position = 1.0; ra.color_ramp.elements[0].color=(1,1,1,1); ra.color_ramp.elements[1].color=(0,0,0,1); ra.color_ramp.elements[0].position=0.0; ra.color_ramp.elements[1].position=0.6
    L.new(ao.outputs["AO"], ra.inputs[0])
    # Cycles: Bevel node normal vs true normal -> edges; max'ed with AO mask (EEVEE falls back to AO)
    bv = N.new("ShaderNodeBevel"); bv.inputs["Radius"].default_value = 0.004
    dt = N.new("ShaderNodeVectorMath"); dt.operation = "DOT_PRODUCT"; L.new(bv.outputs[0], dt.inputs[0]); gn = N.new("ShaderNodeNewGeometry"); L.new(gn.outputs["Normal"], dt.inputs[1])
    be = N.new("ShaderNodeValToRGB"); be.color_ramp.elements[0].position = 0.97; be.color_ramp.elements[0].color=(1,1,1,1); be.color_ramp.elements[1].position = 0.999; be.color_ramp.elements[1].color=(0,0,0,1)
    L.new(dt.outputs["Value"], be.inputs[0])
    mxe = N.new("ShaderNodeMath"); mxe.operation = "MAXIMUM"; L.new(ra.outputs[0], mxe.inputs[0]); L.new(be.outputs[0], mxe.inputs[1]); ra = mxe
    # break the edge mask up with the texture so wear is chippy, not a uniform line
    ch = N.new("ShaderNodeMath"); ch.operation = "MULTIPLY"; L.new(ra.outputs[0], ch.inputs[0])
    sep = N.new("ShaderNodeSeparateColor"); L.new(d.outputs["Color"], sep.inputs[0])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = 0.2; cr.color_ramp.elements[1].position = 0.5
    nzc = N.new("ShaderNodeTexNoise"); nzc.inputs["Scale"].default_value = 25; L.new(g_.outputs["Object"], nzc.inputs["Vector"]); L.new(nzc.outputs["Fac"], cr.inputs[0]); L.new(cr.outputs[0], ch.inputs[1])
    # large-scale rust patches, stretched in Z so they streak downward (~20% coverage)
    rmp = N.new("ShaderNodeMapping"); rmp.inputs["Scale"].default_value = (3.0,3.0,0.6); L.new(g_.outputs["Object"], rmp.inputs[0])
    rnz = N.new("ShaderNodeTexNoise"); rnz.inputs["Scale"].default_value = 1.5; rnz.inputs["Detail"].default_value = 5; L.new(rmp.outputs[0], rnz.inputs["Vector"])
    rrp = N.new("ShaderNodeValToRGB"); rrp.color_ramp.elements[0].position = 0.5; rrp.color_ramp.elements[1].position = 0.6; L.new(rnz.outputs["Fac"], rrp.inputs[0])
    rsm = N.new("ShaderNodeMath"); rsm.operation = "MAXIMUM"; L.new(ch.outputs[0], rsm.inputs[0]); L.new(rrp.outputs[0], rsm.inputs[1]); ch = rsm
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; L.new(ch.outputs[0], mx.inputs[0])
    L.new(gr.outputs[2], mx.inputs[6]); L.new(d.outputs["Color"], mx.inputs[7])
    # baked vertex mask: R = convex edges (bare steel), G = concave cavities (grime)
    vc = N.new("ShaderNodeVertexColor"); vc.layer_name = "wear"; vs = N.new("ShaderNodeSeparateColor"); L.new(vc.outputs["Color"], vs.inputs[0])
    ecr = N.new("ShaderNodeValToRGB"); ecr.color_ramp.elements[0].position = 0.35; ecr.color_ramp.elements[1].position = 0.6; L.new(vs.outputs[0], ecr.inputs[0])
    enm = N.new("ShaderNodeValToRGB"); enm.color_ramp.elements[0].position = 0.35; enm.color_ramp.elements[1].position = 0.55; L.new(nzc.outputs["Fac"], enm.inputs[0])
    em = N.new("ShaderNodeMath"); em.operation = "MULTIPLY"; L.new(ecr.outputs[0], em.inputs[0]); L.new(enm.outputs[0], em.inputs[1])
    m1 = N.new("ShaderNodeMix"); m1.data_type = "RGBA"; m1.inputs[7].default_value = (0.6,0.6,0.63,1); L.new(em.outputs[0], m1.inputs[0]); L.new(mx.outputs[2], m1.inputs[6])
    gm = N.new("ShaderNodeMath"); gm.operation = "MULTIPLY"; gm.inputs[1].default_value = 0.5; gcr = N.new("ShaderNodeValToRGB"); gcr.color_ramp.elements[0].position = 0.4; gcr.color_ramp.elements[1].position = 0.9; L.new(vs.outputs[1], gcr.inputs[0]); L.new(gcr.outputs[0], gm.inputs[0])
    m2 = N.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.inputs[7].default_value = (0.015,0.013,0.01,1); L.new(gm.outputs[0], m2.inputs[0]); L.new(m1.outputs[2], m2.inputs[6])
    nsp = N.new("ShaderNodeSeparateXYZ"); L.new(gn.outputs["Normal"], nsp.inputs[0])
    dzr = N.new("ShaderNodeValToRGB"); dzr.color_ramp.elements[0].position = 0.7; dzr.color_ramp.elements[1].position = 0.95; L.new(nsp.outputs["Z"], dzr.inputs[0])
    dnz = N.new("ShaderNodeTexNoise"); dnz.inputs["Scale"].default_value = 9; L.new(g_.outputs["Object"], dnz.inputs["Vector"])
    dnr = N.new("ShaderNodeValToRGB"); dnr.color_ramp.elements[0].position = 0.3; dnr.color_ramp.elements[1].position = 0.6; L.new(dnz.outputs["Fac"], dnr.inputs[0])
    dm_ = N.new("ShaderNodeMath"); dm_.operation = "MULTIPLY"; dm_.inputs[1].default_value = 1.0; L.new(dzr.outputs[0], dm_.inputs[0]); L.new(dnr.outputs[0], dm_.inputs[1])
    m3 = N.new("ShaderNodeMix"); m3.data_type = "RGBA"; m3.inputs[7].default_value = (0.38,0.36,0.33,1); L.new(dm_.outputs[0], m3.inputs[0]); L.new(m2.outputs[2], m3.inputs[6]); L.new(m3.outputs[2], b.inputs["Base Color"])
    rr = N.new("ShaderNodeMath"); rr.operation = "MULTIPLY"; rr.inputs[1].default_value = 0.6
    rr.inputs[0].default_value = 0.8
    rm = N.new("ShaderNodeMix"); rm.data_type = "FLOAT"; rm.inputs[2].default_value = 0.42
    L.new(ch.outputs[0], rm.inputs[0]); L.new(rr.outputs[0], rm.inputs[3])
    rd = N.new("ShaderNodeMix"); rd.data_type = "FLOAT"; rd.inputs[3].default_value = 0.95; L.new(dm_.outputs[0], rd.inputs[0]); L.new(rm.outputs[0], rd.inputs[2]); L.new(rd.outputs[0], b.inputs["Roughness"])
    b.inputs["Metallic"].default_value = metal; L.new(em.outputs[0], b.inputs["Metallic"])
    b.inputs["Coat Weight"].default_value = 0.0; b.inputs["Coat Roughness"].default_value = 0.1
    return m
green = pbr("PaintGreen", 1.2, (0.05,0.2,0.1,1))
orange = pbr("PaintOrange", 1.2, (0.75,0.3,0.04,1))
def plain_steel(name, col, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; Lk = m.node_tree.links; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = col; b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    tc = N.new("ShaderNodeTexCoord"); sc_ = N.new("ShaderNodeMapping"); sc_.inputs["Scale"].default_value = (60,60,60)
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Detail"].default_value = 8; bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.08; bm.inputs["Distance"].default_value = 0.002
    Lk.new(tc.outputs["Object"], sc_.inputs[0]); Lk.new(sc_.outputs[0], nz.inputs["Vector"]); Lk.new(nz.outputs["Fac"], bm.inputs["Height"]); Lk.new(bm.outputs[0], b.inputs["Normal"])
    return m
steel = plain_steel("Steel", (0.62,0.62,0.65,1), 0.28)
gearm = pbr("GearPaint", 1.2, (0.22,0.27,0.34,1))
conc = pbr("Concrete", 0.45, tex="concrete", rough_mul=1.0, nstr=1.0, oil_=True)
rubber = pbr("Rubber", 4, tex="rubber", rough_mul=1.0, tint=(0.25,0.25,0.25,1))
oil = bpy.data.materials.new("Oil"); oil.use_nodes = True
ob_ = oil.node_tree.nodes["Principled BSDF"]; ob_.inputs["Base Color"].default_value = (0.01,0.008,0.006,1); ob_.inputs["Roughness"].default_value = 0.08
dust = bpy.data.materials.new("Dust"); dust.use_nodes = True
db_ = dust.node_tree.nodes["Principled BSDF"]; db_.inputs["Base Color"].default_value = (0.05,0.045,0.04,1); db_.inputs["Roughness"].default_value = 1
rag = bpy.data.materials.new("Rag"); rag.use_nodes = True
rb_ = rag.node_tree.nodes["Principled BSDF"]; rb_.inputs["Base Color"].default_value = (0.5,0.12,0.1,1); rb_.inputs["Roughness"].default_value = 0.95

def fin(o, m): o.data.materials.append(m); return o
def box(name, loc, sc, m, rot=(0,0,0), bev=0):
    bpy.ops.mesh.primitive_cube_add(size=2, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.scale = sc; o.data.materials.append(m)
    if bev or name != "Floor":
        b = o.modifiers.new("B","BEVEL"); b.width = 0.002; b.segments = 2
    return o
def cyl(name, loc, r, d, m, rot=(0,0,0), v=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m); return o
def bolt(name, loc, rot, m, r=0.025, h=0.03):
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m); return o

X90 = (0, math.pi/2, 0)
# floor
fl = box("Floor", (0,0,-0.05), (4,3,0.05), conc); fl["noframe"] = 1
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
        for f, r in ((0,ri),(0.22,ro),(0.38,ro),(0.6,ri)):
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
cu = bpy.data.curves.new("CableCurve","CURVE"); cu.dimensions="3D"; cu.bevel_depth=0.02; cu.bevel_resolution=8; cu.use_fill_caps=True
sp = cu.splines.new("BEZIER"); sp.bezier_points.add(3)
for p,(x,y,z) in zip(sp.bezier_points,[(-0.1,-0.6,0.75),(-0.1,-0.9,0.7),(0.3,-1.0,0.2),(0.8,-0.9,0.02)]):
    p.co=(x,y,z); p.handle_left_type=p.handle_right_type="AUTO"
co = bpy.data.objects.new("Cable",cu); bpy.context.scene.collection.objects.link(co); co.data.materials.append(rubber)
for i,(x,y,z) in enumerate([(-0.1,-0.82,0.72),(0.1,-0.97,0.5),(0.45,-0.98,0.22),(0.7,-0.92,0.05)]):
    cyl("CableClamp%d"%i,(x,y,z),0.032,0.03,steel,v=8)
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
# --- light + fog
bpy.ops.object.light_add(type="POINT", location=(0.6,-1.2,1.9))
L = bpy.context.active_object; L.data.energy = 120; L.data.color=(1,0.65,0.35); L.data.shadow_soft_size=0.15
w = bpy.data.worlds.new("W"); bpy.context.scene.world = w; w.use_nodes=True
w.node_tree.nodes["Background"].inputs[0].default_value=(0.1,0.11,0.13,1)
pv = w.node_tree.nodes.new("ShaderNodeVolumePrincipled"); pv.inputs["Density"].default_value=0.006; pv.inputs["Color"].default_value=(0.8,0.8,0.8,1)
w.node_tree.links.new(pv.outputs[0], w.node_tree.nodes["World Output"].inputs["Volume"])
bpy.ops.object.light_add(type='AREA', location=(0.5,-0.5,4)); A=bpy.context.active_object; A.data.energy=220; A.data.size=4
# camera
bpy.ops.object.camera_add(location=(2.9,-2.9,1.7))
c = bpy.context.active_object
c.rotation_euler = (Vector((0.4,0,0.75))-c.location).to_track_quat("-Z","Y").to_euler()
c.data.lens = 35
bpy.context.scene.camera = c

sc=bpy.context.scene
sc.view_settings.view_transform='Standard'; sc.view_settings.look='None'
sc.eevee.volumetric_samples=128; sc.eevee.volumetric_tile_size='2'
# more parts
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
    t_=i/7; cyl("Clip%d"%i,(-0.1+0.9*t_,-0.75-0.2*math.sin(t_*3),0.7-0.68*t_),0.03,0.02,steel,v=8)
box("Plate2",(1.0,0.0,0.22),(0.1,0.004,0.05),steel)

# --- floor debris (seeded), resting at z = half-height, outside the machine footprint
rnd = random.Random(11)
MX0, MX1, MY0, MY1 = -1.65, 1.75, -1.2, 0.85
placed = []
def spot(rad):
    while True:
        x, y = rnd.uniform(-2.6,2.6), rnd.uniform(-1.9,1.9)
        if MX0-rad < x < MX1+rad and MY0-rad < y < MY1+rad: continue
        if any((x-p)**2+(y-q)**2 < (rad+r2+0.01)**2 for p,q,r2 in placed): continue
        placed.append((x,y,rad)); return x, y
def deb(name, prim, rad, h, m, rot=(0,0,0), lie=False, **kw):
    x, y = spot(rad)
    getattr(bpy.ops.mesh, prim)(location=(x,y,h/2), rotation=rot, **kw)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m); o["noframe"] = 1; return o
for i in range(14):  # bolts: lying hex shank + head
    z = rnd.random()*6.28; x, y = spot(0.05)
    r_ = 0.008; ln = rnd.uniform(0.04,0.08)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=r_, depth=ln, location=(x,y,r_*0.87), rotation=(0,math.pi/2,z)); o1 = bpy.context.active_object
    o1.name="DBolt%d"%i; o1.data.materials.append(steel); o1["noframe"]=1
    hx, hy = x+math.cos(z)*(ln/2+0.003), y+math.sin(z)*(ln/2+0.003)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0135, depth=0.006, location=(hx,hy,0.0117), rotation=(0,math.pi/2,z)); o2 = bpy.context.active_object
    o2.name="DBoltHead%d"%i; o2.data.materials.append(steel); o2["noframe"]=1
for i in range(14): deb("DNut%d"%i, "primitive_cylinder_add", 0.015, 0.012, steel, (0,0,rnd.random()*6), vertices=6, radius=0.014, depth=0.012)
for i in range(12): deb("DWasher%d"%i, "primitive_torus_add", 0.018, 0.004, steel, (0,0,0), major_radius=0.014, minor_radius=0.002)
for i in range(6):  # cable offcuts, same radius family as the cable
    ln = rnd.uniform(0.12,0.3); z = rnd.random()*6.28; x, y = spot(ln/2)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.018, depth=ln, location=(x,y,0.018), rotation=(0,math.pi/2,z))
    o = bpy.context.active_object; o.name="DOffcut%d"%i; o.data.materials.append(rubber); o["noframe"]=1
# rag: flattened blob with displacement
x, y = spot(0.2)
bpy.ops.mesh.primitive_cube_add(size=1, location=(x,y,0.012), scale=(0.34,0.22,0.024), rotation=(0,0,0.7))
rg = bpy.context.active_object; rg.name="DRag"; rg.data.materials.append(rag); rg["noframe"]=1
rg.modifiers.new("S","SUBSURF").levels = 3
tx = bpy.data.textures.new("RagN","CLOUDS"); tx.noise_scale = 0.08
dm = rg.modifiers.new("D","DISPLACE"); dm.texture = tx; dm.strength = 0.012; dm.mid_level = 0.5
# wrench: flat handle + ring head
x, y = spot(0.16); z = rnd.random()*6.28
bpy.ops.mesh.primitive_cube_add(size=1, location=(x,y,0.006), scale=(0.24,0.022,0.012), rotation=(0,0,z)); w1 = bpy.context.active_object
w1.name="DWrench"; w1.data.materials.append(steel); w1["noframe"]=1
for k,sg in enumerate((-1,1)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.03, depth=0.012, location=(x+math.cos(z)*0.12*sg, y+math.sin(z)*0.12*sg, 0.006))
    h_ = bpy.context.active_object; h_.name="DWrenchHead%d"%k; h_.data.materials.append(steel); h_["noframe"]=1

import bmesh
def bake_wear(o):  # subdivide long edges, then store convex (R) / concave (G) edge angle in vertex colour "wear"
    bm = bmesh.new(); bm.from_mesh(o.data)
    for _ in range(6):
        e = [x for x in bm.edges if x.calc_length() > 0.09]
        if not e or len(bm.verts) > 60000: break
        bmesh.ops.subdivide_edges(bm, edges=e, cuts=1, use_grid_fill=True)
    bm.to_mesh(o.data); bm.free()
    bm = bmesh.new(); bm.from_mesh(o.data); lay = bm.verts.layers.float_color.new("wear")
    for v in bm.verts:
        r = g = 0.0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                a = e.calc_face_angle(0)
                if a > 0.3:
                    if e.is_convex: r = 1.0
                    else: g = 1.0
        v[lay] = (r, g, 0, 1)
    for _ in range(2):  # blur
        new = {v.index: tuple(sum(c)/(len(v.link_edges)+1) for c in zip(v[lay], *[e.other_vert(v)[lay] for e in v.link_edges])) for v in bm.verts}
        for v in bm.verts: v[lay] = new[v.index]
    bm.to_mesh(o.data); bm.free()
PAINT = {green, orange, gearm}
for o in list(bpy.context.scene.objects):
    if o.type == "MESH" and o.data.users == 1 and o.data.materials and o.data.materials[0] in PAINT:
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        for md in list(o.modifiers):
            if md.type == "BEVEL": bpy.ops.object.modifier_apply(modifier=md.name)
        bake_wear(o)
# CC0 Poly Haven props, pushed to the edges of the frame
before = set(bpy.context.scene.objects)
for pid, (px, py), rz, sc_ in (("Barrel_01",(-1.9,1.2),0.4,1.0), ("wooden_crate_01",(1.9,1.3),0.6,1.0), ("metal_toolbox",(-1.8,-1.1),2.2,1.0), ("wooden_bucket_01",(1.6,-1.2),0,1.0), ("cardboard_box_01",(-1.2,1.5),0.3,1.0), ("metal_jerrycan",(1.2,1.6),1.0,1.0)):
    bpy.ops.import_scene.gltf(filepath=ROOT+"/assets/models/%s/%s.gltf" % (pid, pid))
    new = [o for o in bpy.context.scene.objects if o not in before]; before |= set(new)
    roots = [o for o in new if o.parent is None]
    for o in roots: o.location = (px, py, 0); o.rotation_euler[2] = rz; o.scale = (sc_,)*3
    for o in new: o["noframe"] = 1
for o in bpy.context.scene.objects:  # bake scale so box projection density is uniform
    if o.type == "MESH" and o.data.users == 1:
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

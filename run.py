#!/usr/bin/env python3
"""Render a bpy scene script into 3 review PNGs (background Blender, EEVEE).

Usage: python3 run.py scene.py --out DIR [--res 512] [--samples 16] [--timeout 120]
"""
import argparse
import json
import os
import subprocess
import sys
import time

BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"

# Runs inside Blender. Argv after "--": scene_path out res samples.
WRAPPER = r'''
import sys, os, json, time, traceback
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
scene_path, out, res, samples = argv[0], argv[1], int(argv[2]), int(argv[3])
engine = argv[4] if len(argv) > 4 else "eevee"
os.makedirs(out, exist_ok=True)
t0 = time.time()

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

g = {"__name__": "__scene__", "__file__": scene_path}
try:
    with open(scene_path) as f:
        code = compile(f.read(), scene_path, "exec")
    exec(code, g)
except Exception:
    with open(os.path.join(out, "error.txt"), "w") as f:
        f.write(traceback.format_exc())
    raise SystemExit(1)

scn = bpy.context.scene
objs = list(scn.objects)
mesh_objs = [o for o in objs if o.type == "MESH"]
user_cams = [o for o in objs if o.type == "CAMERA"]
user_lights = [o for o in objs if o.type == "LIGHT"]
mats = set()
for o in mesh_objs:
    for s in o.material_slots:
        if s.material:
            mats.add(s.material.name)
stats = {
    "objects": len(objs),
    "meshes": len(mesh_objs),
    "verts": sum(len(o.data.vertices) for o in mesh_objs),
    "faces": sum(len(o.data.polygons) for o in mesh_objs),
    "materials": len(mats),
}

bpy.context.view_layer.update()  # matrix_world is stale until the depsgraph updates
# Bounding box of all mesh objects in world space.
# objects tagged noframe (floor, debris) do not drive review-camera framing
corners = [o.matrix_world @ Vector(c) for o in mesh_objs if not o.get("noframe") for c in o.bound_box]
if corners:
    mn = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    mx = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
else:
    mn, mx = Vector((-1, -1, -1)), Vector((1, 1, 1))
center = (mn + mx) / 2
radius = max((mx - mn).length / 2, 0.1)

cam_data = bpy.data.cameras.new("ReviewCam")
cam = bpy.data.objects.new("ReviewCam", cam_data)
scn.collection.objects.link(cam)
dist = radius / max(__import__("math").sin(cam_data.angle / 2), 0.1) * 1.05

if not user_lights:
    for name, loc, energy, size in [("Key", (4, -4, 6), 600, 4), ("Fill", (-5, -2, 3), 200, 6), ("Rim", (0, 5, 4), 300, 3)]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scn.collection.objects.link(lo)
        lo.location = loc

if scn.world is None:
    scn.world = bpy.data.worlds.new("ReviewWorld")
    scn.world.use_nodes = True
    scn.world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.05, 0.05, 1)

r = scn.render
try:
    r.engine = "BLENDER_EEVEE_NEXT"
except (TypeError, ValueError):
    r.engine = "BLENDER_EEVEE"
r.resolution_x = r.resolution_y = res
r.resolution_percentage = 100
r.image_settings.file_format = "PNG"
if engine == "cycles":
    r.engine = "CYCLES"
    scn.cycles.samples = min(samples, 64)
    scn.cycles.use_denoising = True
    scn.cycles.device = "CPU"
elif hasattr(scn, "eevee"):
    scn.eevee.taa_render_samples = samples

views = [Vector((1, -1, 0.7)), Vector((1, 0, 0.15)), Vector((0.0001, -0.0001, 1))]
t1 = time.time()
for i, d in enumerate(views):
    if i == 0 and user_cams:
        scn.camera = user_cams[0]
    else:
        # tight fit: shrink distance until the framed bbox corners just fit (5% margin)
        from bpy_extras.object_utils import world_to_camera_view
        dd = dist
        for _ in range(40):
            cam.location = center + d.normalized() * dd
            cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
            scn.camera = cam
            bpy.context.view_layer.update()
            ext = max(max(abs(v.x - .5), abs(v.y - .5)) for v in (world_to_camera_view(scn, cam, c) for c in corners))
            if ext > 0.475: dd *= 1.05
            elif ext < 0.44: dd /= 1.03
            else: break
    r.filepath = os.path.join(out, "view_%d.png" % i)
    bpy.ops.render.render(write_still=True)
t2 = time.time()

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "scene.blend"), copy=True)
stats["seconds_build"] = round(t1 - t0, 3)
stats["seconds_render"] = round(t2 - t1, 3)
with open(os.path.join(out, "stats.json"), "w") as f:
    json.dump(stats, f, indent=2)
'''


def tail(text, n=60):
    return "\n".join(text.splitlines()[-n:])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("scene")
    p.add_argument("--out", required=True)
    p.add_argument("--res", type=int, default=512)
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--engine", choices=["eevee", "cycles"], default="eevee")
    p.add_argument("--timeout", type=int, default=120)
    a = p.parse_args()

    scene = os.path.abspath(a.scene)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    err_path = os.path.join(out, "error.txt")
    for name in ("error.txt", "stats.json"):
        path = os.path.join(out, name)
        if os.path.exists(path):
            os.remove(path)
    wrapper = os.path.join(out, "wrapper.py")
    with open(wrapper, "w") as f:
        f.write(WRAPPER)

    cmd = ["nice", "-n", "10", BLENDER, "-b", "--factory-startup",
           "--python-exit-code", "1", "--python", wrapper, "--",
           scene, out, str(a.res), str(a.samples), a.engine]
    t0 = time.time()
    timed_out = False
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=a.timeout)
        rc, log = proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        # subprocess.run kills the child on timeout.
        timed_out, rc, log = True, 124, ""
    wall = time.time() - t0

    with open(os.path.join(out, "blender.log"), "w") as f:
        f.write(log)
    if rc != 0 and not os.path.exists(err_path):
        msg = "timed out after %ss" % a.timeout if timed_out else "blender exited %d" % rc
        with open(err_path, "w") as f:
            f.write(msg + "\n" + tail(log))

    summary = {"ok": rc == 0, "rc": rc, "out": out, "wall_s": round(wall, 2)}
    if timed_out:
        summary["timed_out"] = True
    if rc != 0:
        summary["error"] = err_path
    stats_path = os.path.join(out, "stats.json")
    if rc == 0 and os.path.exists(stats_path):
        with open(stats_path) as f:
            summary["stats"] = json.load(f)
    print(json.dumps(summary))
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

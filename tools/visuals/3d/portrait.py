"""Portrait stills: portrait.py size|press|array OUT WIDTH HEIGHT SAMPLES"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from film import *
from bpy_extras.object_utils import world_to_camera_view

kind, out, w, h, samples = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:6])
bpy.ops.wm.read_factory_settings(use_empty=True)
kit = Kit()
if kind == "array":                       # two columns, cables leaving to the outside
    parts = sensor(kit, cable="straight")
    home = {o: (o.location.copy(), o.rotation_euler.z) for o in parts}
    spots = [(-14.5 if c == 0 else 14.5, 40 - r * 27) for r in range(4) for c in range(2)]
    for i, (x, y) in enumerate(spots):
        turn = -1 if x < 0 else 1
        for o in parts:
            n = o if i == 0 else o.copy()
            if i:
                bpy.context.collection.objects.link(n)
            p, rz = home[o]
            n.location = Vector((turn * p.x + x, turn * p.y + y, p.z))
            n.rotation_euler.z = rz + (math.pi if turn < 0 else 0)
else:
    sensor(kit)
studio(True)
setup(w, h, samples)
if kind == "size":
    target = (-1, 0, 2.6); camera(orbit(-62, 33, 150, target), target, 85, (0, -3, 5), 0.035); shift = 0.17
elif kind == "press":
    plunger(kit).location = (0, 0, TOP - 0.02)
    target = (-1, 0, 5); camera(orbit(-64, 17, 152, target), target, 85, (0, -2, 5), 0.035); shift = 0.2
else:
    target = (0, -1, 0); camera(orbit(-90, 52, 325, target), target, 85, (0, -5, 5), 0.09); shift = 0.11
s = bpy.context.scene
s.camera.data.shift_y = shift
s.cycles.denoising_prefilter, s.cycles.denoising_quality = "ACCURATE", "HIGH"
s.render.filepath = out
bpy.ops.render.render(write_still=True)
if kind == "array":
    bpy.context.view_layer.update()
    pos = [world_to_camera_view(s, s.camera, Vector((x, y - 9.6, 0))) for x, y in spots]
    open("html/array-portrait.js", "w").write("const SPOTS=" + json.dumps([[round(p.x, 4), round(1 - p.y, 4)] for p in pos]) + ";\n")

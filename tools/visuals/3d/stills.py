"""Hero stills: stills.py dark|light|array OUT WIDTH HEIGHT SAMPLES"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from film import *

kind, out, w, h, samples = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:6])
if kind == "array":
    film = Film("array", w, h, samples); film.pose(200)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sensor(Kit())
    studio(kind == "dark", kind == "light")
    setup(w, h, samples, kind == "light")
    target = (-15, 2, -0.6)
    camera(orbit(-58, 27, 146, target), target, 85, (0, -3, 5), 0.035)
s = bpy.context.scene
s.cycles.denoising_prefilter, s.cycles.denoising_quality = "ACCURATE", "HIGH"
s.render.filepath = out
bpy.ops.render.render(write_still=True)

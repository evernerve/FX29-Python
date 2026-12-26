"""Render a range of film frames: film.py SHOT OUTDIR START END [w h samples step]"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sensor import *

FPS = 60
ADDRESSES = [0x11, 0x12, 0x14, 0x15, 0x31, 0x32, 0x34, 0x35]   # lib/sanity_check.py


def press_force(t):
    """Force in newtons in the press shot, t in seconds. Also used for the graph."""
    if t < 0.5: return 0.0
    if t < 1.3: return 140 * ease((t - 0.5) / 0.8)
    if t < 2.5: return 140.0
    if t < 3.1: return 140 * (1 - ease((t - 2.5) / 0.6))
    return 0.0


def grid():
    return [((c - 1.5) * 29 + (r - 0.5) * 14.5, (r - 0.5) * -27) for r in range(2) for c in range(4)]


class Film:
    def __init__(self, shot, w=1920, h=1080, samples=24):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.shot, kit = shot, Kit()
        if shot == "array":
            parts = sensor(kit, cable="straight")
            for o in parts:              # turn it so the cable leaves to the back
                o.location.xy = (-o.location.y, o.location.x)
                o.rotation_euler.z += math.pi / 2
            home = {o: o.location.copy() for o in parts}
            for i, (x, y) in enumerate(grid()):
                for o in parts:
                    n = o if i == 0 else o.copy()
                    if i:
                        bpy.context.collection.objects.link(n)
                    n.location = home[o] + Vector((x, y, 0))
        else:
            sensor(kit)
        studio(True)
        self.plunger = plunger(kit) if shot == "press" else None
        setup(w, h, samples)
        bpy.context.scene.cycles.seed = 0

    def pose(self, f):
        t = f / FPS
        if self.shot == "intro":            # 4.2 s: macro on the button, pull back
            k = ease(t / 4.2)
            az, el, d = -92 + 34 * k, 12 + 15 * k, 40 + 74 * k
            tx = (0 + 13 * (1 - 0) * k * -1, 0, 3.6 - 1.2 * k)
            target = (tx[0], 0, tx[2])
            camera(orbit(az, el, d, target), target, 85, (0, -1.5 * k, 5), 0.012 + 0.014 * k)
        elif self.shot == "press":          # 3.6 s
            target = (-9, 0, 5)
            camera(orbit(-64, 17, 104, target), target, 85, (0, -2, 5), 0.026)
            down = ease(t / 0.5) if t < 0.5 else 1 - ease((t - 3.1) / 0.5)
            self.plunger.location = (0, 0, TOP - 0.03 * press_force(t) / 222.4 + 9 * (1 - down))
        elif self.shot == "array":          # 4 s: eight sensors, slow crane
            k = ease(t / 4.0)
            target = (2, -4 - 2 * k, 2)
            camera(orbit(-90 - 7 * (1 - k), 30 + 14 * k, 225 + 22 * k, target), target, 70, (0, -10, 5), 0.06)


if __name__ == "__main__":
    shot, out, start, end = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    w, h, samples, step = (list(map(int, sys.argv[5:])) + [1920, 1080, 24, 1][len(sys.argv) - 5:])
    os.makedirs(out, exist_ok=True)
    film = Film(shot, w, h, samples)
    s = bpy.context.scene
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.compression = 15
    for f in range(start, end, step):
        path = f"{out}/{shot}_{f:04d}.png"
        if os.path.exists(path):
            continue
        film.pose(f)
        s.render.filepath = path
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print("FRAME", f, round(time.time() - t, 1), flush=True)

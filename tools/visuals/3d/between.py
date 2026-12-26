"""Fill the frames between the rendered ones of the intro shot, using the real geometry.

For every missing frame the scene is traced once for depth only. Each pixel's point in space is then looked
up in the rendered frames before and after it. between.py DIR KEYFRAMES(comma list) PART PARTS [test frame]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from film import *
import cv2, numpy as np, OpenEXR
from scipy import ndimage

d, keys, part, parts = sys.argv[1], sorted(map(int, sys.argv[2].split(","))), int(sys.argv[3]), int(sys.argv[4])
test = int(sys.argv[5]) if len(sys.argv) > 5 else None
W, H = 1920, 1080
P = lambda n: f"{d}/intro_{n:04d}.png"
film = Film("intro", W, H, 1); s = bpy.context.scene; c = s.cycles
c.use_denoising = False; c.max_bounces = 0; c.pixel_filter_type = "BOX"; c.filter_width = 0.01; s.render.threads = 1
for o in list(bpy.data.objects):
    if o.type == "LIGHT": bpy.data.objects.remove(o)
s.view_layers[0].use_pass_position = True
s.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
s.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"; s.render.image_settings.color_depth = "32"

def matrix(f):
    film.pose(f); bpy.context.view_layer.update(); cam = s.camera
    return np.array(cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=W, y=H) @ cam.matrix_world.inverted())

def position(f):
    film.pose(f); s.camera.data.dof.use_dof = False
    tmp = f"/tmp/pos_{part}.exr"; s.render.filepath = tmp; bpy.ops.render.render(write_still=True)
    ch = {k: v for q in OpenEXR.File(tmp, separate_channels=True).parts for k, v in q.channels.items()}
    return np.stack([next(v.pixels for k, v in ch.items() if k.endswith("Position." + a)) for a in "XYZ"], -1).astype(np.float32)

def shift(M, p, gx, gy):
    q = p @ M[:3, :3].T + M[:3, 3]; w = p @ M[3, :3] + M[3, 3]
    return np.stack([(q[..., 0] / w * .5 + .5) * W - .5 - gx, (.5 - q[..., 1] / w * .5) * H - .5 - gy], -1).astype(np.float32)

gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
todo = [n for n in range(keys[-1]) if n not in keys and n < 252][part::parts] if test is None else [test]
for n in todo:
    a, b = max(k for k in keys if k < n), min(k for k in keys if k > n)
    p = position(n); solid = p[..., 2] > 0.02
    # carry the sensor's motion a little past its edge, so that out-of-focus edges move in one piece
    dist, idx = ndimage.distance_transform_edt(~solid, return_indices=True)
    mix = np.clip((dist - 24) / 60, 0, 1)[..., None].astype(np.float32)
    out = 0
    for k, w in ((a, (b - n) / (b - a)), (b, (n - a) / (b - a))):
        f = shift(matrix(k), p, gx, gy); f = f[idx[0], idx[1]] * (1 - mix) + f * mix
        f = cv2.GaussianBlur(f, (0, 0), 1.5)
        out = out + w * cv2.remap(cv2.imread(P(k)).astype(np.float32), gx + f[..., 0], gy + f[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    out = np.clip(out + .5, 0, 255).astype(np.uint8)
    if test is None: cv2.imwrite(P(n), out, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    else:
        t = cv2.imread(P(n)); print("PSNR", cv2.PSNR(out, t), "worst", cv2.absdiff(out, t).max()); cv2.imwrite("/tmp/mid.png", out)
    print("MADE", n, flush=True)

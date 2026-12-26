"""Screen positions (0..1) of the eight sensor centres in the array still, same camera as film.py."""
import math, json, numpy as np
k = 200 / 60 / 4.0; k = k**3 * (k * (6 * k - 15) + 10)
target = np.array([2, -4 - 2 * k, 2.0]); az, el, d = map(float, (-90 - 7 * (1 - k), 30 + 14 * k, 225 + 22 * k))
a, e = math.radians(az), math.radians(el)
loc = target + d * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
f = (target - loc) / np.linalg.norm(target - loc); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f)
out = []
for row in range(2):
    for c in range(4):
        v = np.array([(c - 1.5) * 29 + (row - 0.5) * 14.5, (row - 0.5) * -27 - 9.6, 0.0]) - loc
        z = v @ f; s = 70 / 36
        out.append([round(0.5 + v @ r / z * s, 4), round(0.5 - v @ u / z * s * 16 / 9, 4)])
open("html/array.js", "w").write("const SPOTS=" + json.dumps(out) + ";\n"); print(out)

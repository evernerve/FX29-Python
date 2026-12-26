"""3D model of the FX29 and the camera moves used in the visuals.

Dimensions in mm from the outline drawing in TE's FX29 datasheet (rev. A5, p. 12):
19.70 diameter, 19.12 and 19.40 across the flats, 4.95 body, 5.45 to the button,
cable 2.90 below the top. Ring radii and depths carry no dimension there, so they are
read off the drawing and the product photo. Scene unit: 1 = 1 mm.

python sensor.py SHOT OUT START END [width height samples step]
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector

R, BODY, TOP = 9.85, 4.95, 5.45
CABLE_Z = BODY - 2.90
WIRES = [("black", (0.012, 0.012, 0.014)), ("white", (0.78, 0.78, 0.76)),
         ("yellow", (0.90, 0.55, 0.02)), ("red", (0.62, 0.02, 0.015))]


def ease(t):
    t = min(max(t, 0), 1)
    return t * t * t * (t * (6 * t - 15) + 10)


def mat(name, color, rough, metal=0.0, bump=0.0, scale=900, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    if bump:
        c, t, b = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = 3
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.02
        l.new(c.outputs["Object"], t.inputs["Vector"])
        l.new(t.outputs["Fac"], b.inputs["Height"])
        l.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def fillet(points, seg=6):
    """points: (r, z, radius). Rounds each corner of a lathe profile."""
    out = []
    for i, (x, z, rad) in enumerate(points):
        if not rad or i in (0, len(points) - 1):
            out.append((x, z)); continue
        p, a, b = Vector((x, z)), Vector(points[i - 1][:2]), Vector(points[i + 1][:2])
        u, v = (a - p).normalized(), (b - p).normalized()
        half = math.acos(max(-1, min(1, u.dot(v)))) / 2
        d = rad / math.tan(half)
        s, e = p + u * d, p + v * d
        for k in range(seg + 1):
            t = k / seg
            q = s * (1 - t) ** 2 + p * 2 * t * (1 - t) + e * t * t
            out.append((q.x, q.y))
    return out


def lathe(name, profile, material, seg=256, flats=()):
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-5:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z))
                          for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            j = (k + 1) % seg
            vs = [a[k % len(a)], a[j % len(a)], b[j % len(b)], b[k % len(b)]]
            vs = list(dict.fromkeys(vs))
            if len(vs) > 2:
                bm.faces.new(vs)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for direction, dist in flats:
        d = Vector(direction).normalized()
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        cut = bmesh.ops.bisect_plane(bm, geom=g, plane_co=d * dist, plane_no=d, clear_outer=True)
        edges = [e for e in cut["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        bmesh.ops.holes_fill(bm, edges=edges)
        bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for f in me.polygons:
        f.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(28))
    o = bpy.data.objects.new(name, me)
    me.materials.append(material)
    bpy.context.collection.objects.link(o)
    return o


def wire(points, radius, material, name):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", radius, 6
    s = cu.splines.new("POLY")
    s.points.add(len(points) - 1)
    for p, q in zip(s.points, points):
        p.co = (*q, 1)
    s.use_smooth = True
    o = bpy.data.objects.new(name, cu)
    cu.materials.append(material)
    bpy.context.collection.objects.link(o)
    return o


class Kit:
    def __init__(self):
        self.black = mat("body", (0.075, 0.077, 0.082), 0.40, 1.0, 0.55, 9)
        self.mark = mat("mark", (0.30, 0.31, 0.32), 0.6, 0.6)
        self.steel = mat("steel", (0.62, 0.63, 0.65), 0.22, 1.0)
        self.pvc = [mat(n, c, 0.38, coat=0.15) for n, c in WIRES]


def sensor(kit, cable="curve"):
    """Returns the parts, body centred on the origin, cable leaving along +x."""
    profile = fillet([
        (0, TOP, 0), (1.2, TOP - 0.02, 0.5), (1.9, TOP - 0.22, 0.12), (1.95, 4.55, 0.10),
        (3.35, 4.55, 0.10), (3.45, 4.78, 0.10), (4.10, 4.78, 0.14), (4.22, 3.55, 0.22),
        (6.00, 3.55, 0.22), (6.12, BODY, 0.16), (R, BODY, 0.22), (R, 0, 0.12), (0, 0, 0)])
    body = lathe("body", profile, kit.black, flats=[((-1, 0, 0), 19.12 - R), ((0, -1, 0), 19.40 - R)])
    parts = [body]
    cu = bpy.data.curves.new("mark", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = "050LB", 1.15, "CENTER", "CENTER", 0.004
    cu.font = bpy.data.fonts.load("/usr/share/fonts/opentype/inter/Inter-Medium.otf")
    t = bpy.data.objects.new("mark", cu)
    t.location, t.rotation_euler = (7.95, 0, BODY + 0.004), (0, 0, -math.pi / 2)
    cu.materials.append(kit.mark)
    bpy.context.collection.objects.link(t)
    parts.append(t)
    if cable:
        rad, n = 0.33, 160
        for i in range(4):
            off = (i - 1.5) * rad * 2
            pts, x, y, a = [], R - 0.5, 0.0, 0.0
            for k in range(n):
                s = k / (n - 1) * 95
                bend = 0.020 * math.sin(min(s / 48, 1) * math.pi) if cable == "curve" else 0
                a += bend * 95 / (n - 1)
                x += math.cos(a) * 95 / (n - 1)
                y += math.sin(a) * 95 / (n - 1)
                z = rad + (CABLE_Z - rad) * (1 - ease((s - 0.6) / 11))
                pts.append((x - math.sin(a) * off, y + math.cos(a) * off, z))
            parts.append(wire(pts, rad, kit.pvc[i], f"wire{i}"))
    return parts


def area(name, loc, target, size, power, color=(1, 1, 1), size_y=None):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.color, d.size = power, color, size
    if size_y:
        d.shape, d.size_y = "RECTANGLE", size_y
    o = bpy.data.objects.new(name, d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    return o


def camera(loc, target, lens, focus=None, fstop=4.0):
    c = bpy.context.scene.camera
    if not c:
        c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        bpy.context.collection.objects.link(c)
        bpy.context.scene.camera = c
    c.location = loc
    c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    c.data.lens = lens
    c.data.clip_end = 5000
    if focus is not None:
        c.data.dof.use_dof = True
        c.data.dof.focus_distance = (Vector(focus) - Vector(loc)).length
        # fstop is for scene units of 1 m; here 1 unit is 1 mm
        c.data.dof.aperture_fstop = fstop
    return c


def orbit(az, el, dist, target=(0, 0, 2.6)):
    a, e = math.radians(az), math.radians(el)
    return (target[0] + dist * math.cos(e) * math.cos(a), target[1] + dist * math.cos(e) * math.sin(a),
            target[2] + dist * math.sin(e))


def studio(dark, catcher=False):
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.004, 0.006, 0.010, 1) if dark else (0.92, 0.93, 0.95, 1)
    bg.inputs[1].default_value = 1.0 if dark else 0.55
    bpy.context.scene.world = w
    if dark:
        area("top", (-10, 26, 40), (0, 0, 4), 30, 15000, (0.90, 0.95, 1), 40)
        area("rim", (-120, 70, 34), (0, 0, 3), 16, 48000, (0.42, 0.62, 1), 80)
        area("warm", (110, 90, 30), (0, 0, 3), 14, 70000, (1, 0.42, 0.13), 70)
        area("front", (-26, -56, 34), (0, 0, 2), 14, 9000, (0.95, 0.97, 1), 30)
        area("kick", (6, -70, 5), (0, 0, 2.5), 7, 9000, (0.85, 0.92, 1), 60)
        floor = mat("floor", (0.010, 0.013, 0.018), 0.55)
    else:
        area("top", (-14, 8, 52), (0, 0, 3), 44, 15000, size_y=50)
        area("side", (-55, -20, 26), (0, 0, 3), 10, 14000, size_y=60)
        area("edge", (46, 40, 14), (0, 0, 3), 5, 14000, size_y=50)
        floor = mat("floor", (0.90, 0.89, 0.87), 0.6)
    bpy.ops.mesh.primitive_plane_add(size=1600, location=(0, 0, -0.001))
    p = bpy.context.object
    p.data.materials.append(floor)
    p.is_shadow_catcher = catcher
    return p


def setup(w, h, samples, transparent=False):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, 0.03
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 3, 1, 3
    c.denoising_prefilter, c.denoising_quality = 'FAST', 'BALANCED'
    s.render.threads_mode, s.render.threads = 'FIXED', 4
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 4
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.film_transparent = transparent
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"


def plunger(kit):
    p = lathe("plunger", fillet([(0, 0, 0), (1.5, 0.05, 0.4), (2.3, 0.6, 0.5), (2.3, 26, 0.3), (0, 26, 0)]), kit.steel)
    return p

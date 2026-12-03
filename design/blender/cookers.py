"""Two Japanese rice cookers, modelled closely from product photos but with no names, logos or labels on them,
rendered with simulated steam in a dark scene and a light one.

  fuzzy    the rounded "micom" kind: an egg of white plastic with a silver control panel, an LCD and a bail
           handle round the back. Steam comes from the vent cap on top.
  classic  the plain kind: a white enamelled drum, a grey rim, a glass lid with a grey knob and a cooking switch
           in front. Steam comes from the hole in the glass.

Run with Blender 5 (the steam takes a few minutes to bake, once per cooker; the renders open the baked file):

  blender -b -P design/blender/cookers.py -- look fuzzy            the bare model from the reference photo's angle
  blender -b -P design/blender/cookers.py -- sim fuzzy             bake the steam into <raw>/sim_fuzzy.blend
  blender -b -P design/blender/cookers.py -- dark fuzzy light fuzzy

The home page's picture is the day scene's cooker and its shadow alone, without steam (the page draws the steam
live, over the vent), on a transparent ground that the page's own colour shows through:

  blender -b -P design/blender/cookers.py -- home fuzzy --raw <dir>
  python3 design/blender/home.py <dir>/home_fuzzy

The day scene can also be a video, the simulated steam looping (the page doesn't use it now): bake more steam,
render the frames, then put them together:

  blender -b -P design/blender/cookers.py -- sim fuzzy --frames 280 --raw <dir>
  blender -b -P design/blender/cookers.py -- loop fuzzy --raw <dir>
  python3 design/blender/loop.py --raw <dir>

Options: --preview, --samples N, --px N (long edge), --frame N, --frames N (to bake), --raw DIR, --no-steam, --save
"""
import argparse
import json
import math
import os
import random
import shutil
import sys
import time

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ricecooker as rc  # noqa: E402  (the helpers; its main() only runs as a script)
from ricecooker import MM, _nodes, area, camera, fillet, lathe, link, mesh_obj, principled, setup_render  # noqa: E402

COOKERS = ["fuzzy", "classic"]
SHOTS = ["look", "sim", "dark", "light", "loop", "home"]


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("jobs", nargs="+", help="pairs of shot and cooker, e.g. look fuzzy dark classic")
    p.add_argument("--preview", action="store_true")
    p.add_argument("--samples", type=int, default=0)
    p.add_argument("--px", type=int, default=0, help="long edge in pixels")
    p.add_argument("--frame", type=int, default=0, help="the frame of the steam to render")
    p.add_argument("--frames", type=int, default=0, help="how many frames of steam to bake (a loop needs more)")
    p.add_argument("--raw", default=os.environ.get("RICECOOKER_RAW", os.path.join(HERE, "raw")))
    p.add_argument("--no-steam", action="store_true")
    p.add_argument("--save", action="store_true", help="also save the .blend")
    p.add_argument("--az", type=float, default=None, help="camera azimuth override")
    p.add_argument("--el", type=float, default=None, help="camera elevation override")
    p.add_argument("--dist", type=float, default=None, help="camera distance override")
    p.add_argument("--density", type=float, default=0.0, help="steam density override")
    p.add_argument("--tag", default="", help="suffix for the output file")
    p.add_argument("--wide", type=float, default=2.2, help="home: how many times wider than the day shot to frame")
    p.add_argument("--border", default=None, type=lambda v: tuple(float(x) for x in v.split(",")) if v else (),
                   help="home: x0,x1,y0,y1 of the frame to render (0..1, y up); empty for all of it")
    p.add_argument("--exposure", type=float, default=None, help="exposure override")
    a = p.parse_args(argv)
    if len(a.jobs) % 2:
        p.error("jobs come in pairs: shot cooker")
    a.jobs = list(zip(a.jobs[::2], a.jobs[1::2]))
    for s, c in a.jobs:
        if s not in SHOTS or c not in COOKERS:
            p.error(f"unknown job {s} {c}; shots {SHOTS}, cookers {COOKERS}")
    os.makedirs(a.raw, exist_ok=True)
    return a


# --------------------------------------------------------------------------------------------------------------
# Curves and lofts (mm)
# --------------------------------------------------------------------------------------------------------------

def cr_eval(pts, u):
    """Catmull-Rom through pts at u in [0, len - 1]. An end on the axis (r = 0) mirrors its neighbour, so a
    profile meets the axis flat instead of in a point."""
    n = len(pts)
    u = min(max(u, 0.0), n - 1.0)
    i = min(int(u), n - 2)
    t = u - i

    def P(k):
        if k < 0:
            return (-pts[1][0], pts[1][1]) if pts[0][0] == 0 else pts[0]
        if k > n - 1:
            return (-pts[-2][0], pts[-2][1]) if pts[-1][0] == 0 else pts[-1]
        return pts[k]

    p0, p1, p2, p3 = P(i - 1), P(i), P(i + 1), P(i + 2)
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                        + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2))


def spow(c, e):
    return math.copysign(abs(c) ** e, c)


class Loft:
    """A closed shell lofted through three meridian profiles of (r, z) points with matching counts: one for the
    sides (+-x), one for the front (-y) and one for the back (+y). Each ring is a superellipse through the three.
    Row parameter u runs 0..len-1 along the profiles; phi is the angle from +x towards +y."""

    def __init__(self, side, front, back, n=2.5, n_pole=2.05):
        self.S, self.F, self.B = side, front, back
        self.N = len(side)
        self.n, self.n_pole = n, n_pole

    def expo(self, u):
        k = math.sin(math.pi * u / (self.N - 1)) ** 0.6
        return 2.0 / (self.n_pole + (self.n - self.n_pole) * k)

    def at(self, u, phi):
        rs, zs = cr_eval(self.S, u)
        rf, zf = cr_eval(self.F, u)
        rb, zb = cr_eval(self.B, u)
        c, s = math.cos(phi), math.sin(phi)
        e = self.expo(u)
        x = rs * spow(c, e)
        if s < 0:
            return Vector((x, -rf * abs(s) ** e, c * c * zs + s * s * zf))
        return Vector((x, rb * abs(s) ** e, c * c * zs + s * s * zb))

    def normal(self, u, phi, h=1e-3):
        du = self.at(u + h, phi) - self.at(u - h, phi)
        dp = self.at(u, phi + h) - self.at(u, phi - h)
        return dp.cross(du).normalized()

    def speed(self, u, phi, h=1e-3):
        return (self.at(u + h, phi) - self.at(u - h, phi)).length / (2 * h)

    def u_at_z(self, phi, z, lo=0.5, hi=None):
        hi = hi if hi is not None else self.N - 1.5
        for _ in range(48):
            mid = (lo + hi) / 2
            if self.at(mid, phi).z < z:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2


def groove_rows(u0, gap, R, D, K=5, blend=1.4):
    """Rows (u0, d, depth) for a parting line at u0: two rounded lips of radius R either side of a gap, dropping
    D mm into the shell. d is mm along the surface from u0."""
    lip = [(R - R * math.sin(t), R - R * math.cos(t)) for t in (math.pi / 2 * k / K for k in range(K + 1))]
    out = [(u0, -(gap / 2 + R + blend), 0.0)]
    out += [(u0, -(gap / 2 + e), off) for e, off in lip]
    out += [(u0, -gap / 2, D), (u0, gap / 2, D)]
    out += [(u0, gap / 2 + e, off) for e, off in reversed(lip)]
    out.append((u0, gap / 2 + R + blend, 0.0))
    return out


def loft_mesh(L, step, ncol, grooves=()):
    """The loft's vertices (mm) and faces, with grooves given as (u0, gap, R, D)."""
    seams = []
    for g in grooves:
        u0 = g[0]
        smin = min(L.speed(u0, 2 * math.pi * k / 24) for k in range(24))
        band = (g[1] / 2 + g[2] + 1.4 + 1.2) / smin
        seams.append((u0, band, groove_rows(*g)))
    rows = []
    k = 0
    while k * step <= L.N - 1 + 1e-9:
        u = k * step
        if not any(abs(u - u0) < band for u0, band, _ in seams):
            rows.append((u, 0.0, 0.0))
        k += 1
    for _, _, gr in seams:
        rows += gr
    rows.sort(key=lambda r: r[0] + r[1] * 1e-4)   # a groove's rows sit together at its u0, in order across it
    verts, ring_idx = [], []
    phis = [2 * math.pi * j / ncol for j in range(ncol)]
    for u0, d, off in rows:
        if d == 0 and off == 0 and (u0 <= 1e-9 or u0 >= L.N - 1 - 1e-9):
            ring_idx.append([len(verts)])
            verts.append(L.at(u0, 0.0))
            continue
        idx = []
        for phi in phis:
            if d == 0 and off == 0:
                p = L.at(u0, phi)
            else:
                u = u0 + d / L.speed(u0, phi)
                p = L.at(u, phi) - L.normal(u0, phi) * off
            idx.append(len(verts))
            verts.append(p)
        ring_idx.append(idx)
    faces = []
    for A, B in zip(ring_idx, ring_idx[1:]):
        if len(A) == 1:
            faces += [(A[0], B[(j + 1) % ncol], B[j]) for j in range(ncol)]
        elif len(B) == 1:
            faces += [(A[j], A[(j + 1) % ncol], B[0]) for j in range(ncol)]
        else:
            faces += [(A[j], A[(j + 1) % ncol], B[(j + 1) % ncol], B[j]) for j in range(ncol)]
    return verts, faces


def obj_from(name, verts_mm, faces, mat, angle=40):
    bm = bmesh.new()
    vs = [bm.verts.new(tuple(v * MM)) for v in verts_mm]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return mesh_obj(name, bm, mat, angle)


# --------------------------------------------------------------------------------------------------------------
# Plates: raised shapes laid onto a curved surface
# --------------------------------------------------------------------------------------------------------------

class Surf:
    """What a plate is laid onto: BVH trees in metres. A ray takes the nearest hit of any."""

    def __init__(self, *trees):
        self.trees = list(trees)

    def cast(self, origin, d):
        best = None
        for t in self.trees:
            loc, nrm, idx, dist = t.ray_cast(origin, d)
            if loc is not None and (best is None or dist < best[1]):
                best = (loc, dist, nrm)
        return best


def tree_of(verts_mm, faces):
    return BVHTree.FromPolygons([tuple(v * MM) for v in verts_mm], [list(f) for f in faces])


class Frame:
    """A drawing plane at a point on a surface: U to the right, V up the surface, N out of it."""

    def __init__(self, origin_mm, normal, right=None):
        self.o = Vector(origin_mm)
        self.N = Vector(normal).normalized()
        r = Vector(right) if right is not None else Vector((0, 0, 1)).cross(self.N)
        self.U = (r - self.N * r.dot(self.N)).normalized()
        self.V = self.N.cross(self.U)


def resample(poly, m):
    pts = list(poly) + [poly[0]]
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seg)
    out, i, acc = [], 0, 0.0
    for k in range(m):
        target = total * k / m
        while i < len(seg) - 1 and acc + seg[i] < target:
            acc += seg[i]
            i += 1
        t = (target - acc) / seg[i] if seg[i] > 0 else 0.0
        out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t))
    return out


def rrect(w, h, r, m=96):
    """A rounded rectangle, counter-clockwise."""
    r = max(0.01, min(r, w / 2, h / 2))
    poly = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)):
        for k in range(25):
            a = math.radians(a0 + 90 * k / 24)
            poly.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return resample(poly, m)


def oval(w, h, n=2.0, m=96):
    """A superellipse w x h: n = 2 is an ellipse, larger is squarer."""
    poly = []
    for k in range(480):
        t = 2 * math.pi * k / 480
        poly.append((w / 2 * spow(math.cos(t), 2 / n), h / 2 * spow(math.sin(t), 2 / n)))
    return resample(poly, m)


def rounded_poly(pts, r, m=64):
    return resample(fillet(pts, [r] * len(pts), n=8, closed=True), m)


def plate(name, surf, fr, outline, h, mat, edge=None, at=(0.0, 0.0), rot=0.0, shear=0.0, skirt=0.8, K=6, fill=None,
          angle=50, stack=True):
    """A raised plate: the outline (mm, counter-clockwise round its centre) is moved to `at` in the frame's plane,
    projected along -N onto the surface and lifted h mm along N, with a rounded edge `edge` mm wide, a skirt
    down into whatever it sits on, and a filled top that follows the surface."""
    M = len(outline)
    edge = h if edge is None else edge
    nrm = []
    for i in range(M):
        (ax, ay), (bx, by) = outline[i - 1], outline[(i + 1) % M]
        ln = math.hypot(bx - ax, by - ay) or 1.0
        nrm.append((-(by - ay) / ln, (bx - ax) / ln))

    def inset(d):
        return [(x + nx * d, y + ny * d) for (x, y), (nx, ny) in zip(outline, nrm)]

    wall = max(0.0, h - edge)
    rings = [(inset(0.0), -skirt)]
    for k in range(K + 1):
        t = math.pi / 2 * k / K
        rings.append((inset(edge * (1 - math.cos(t))), wall + min(edge, h) * math.sin(t)))
    top = rings[-1][0]
    cx = sum(p[0] for p in top) / M
    cy = sum(p[1] for p in top) / M
    if fill is None:
        # rings about 3 mm apart, so the top follows a tight curve instead of cutting under what it sits on
        fill = max(3, math.ceil(max(math.hypot(x - cx, y - cy) for x, y in top) / 3.0))
    for k in range(1, fill + 1):
        s = 1 - k / fill
        rings.append(([(cx, cy)] if k == fill else [(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in top], h))

    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def place(x, y, z):
        x = x + shear * y
        x, y = at[0] + ca * x - sa * y, at[1] + sa * x + ca * y
        w = fr.o + fr.U * x + fr.V * y
        hit = surf.cast((w + fr.N * 120) * MM, -fr.N)
        base = hit[0] if hit else w * MM
        return base + fr.N * (z * MM)

    bm = bmesh.new()
    R = [[bm.verts.new(place(x, y, z)) for x, y in pts] for pts, z in rings]
    for A, B in zip(R, R[1:]):
        if len(B) == 1:
            for i in range(M):
                bm.faces.new((A[i], A[(i + 1) % M], B[0]))
        else:
            for i in range(M):
                bm.faces.new((A[i], A[(i + 1) % M], B[(i + 1) % M], B[i]))
    if stack:
        surf.trees.append(BVHTree.FromBMesh(bm))
    return mesh_obj(name, bm, mat, angle)


def seven_seg(text, x0, y0, H, W, t, slant=0.12):
    """Outlines of seven-segment digits, slanted like an LCD's, as a list of (outline, (x, y), rot)."""
    segs = {"a": (W / 2, H, 0), "b": (W, 3 * H / 4, 90), "c": (W, H / 4, 90), "d": (W / 2, 0, 0),
            "e": (0, H / 4, 90), "f": (0, 3 * H / 4, 90), "g": (W / 2, H / 2, 0)}
    lit = {"8": "abcdefg", "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd"}
    out, x = [], x0
    for ch in text:
        if ch == ":":
            for yy in (H * 0.3, H * 0.7):
                ol = [(px + slant * py, py) for px, py in rrect(t * 0.9, t * 0.9, t * 0.2, 24)]
                out.append((ol, (x + t * 0.45 + slant * yy, y0 + yy), 0))
            x += t * 0.9 + 2.6
            continue
        for s in lit[ch]:
            sx, sy, r = segs[s]
            ln = (W if r == 0 else H / 2) - t * 0.9
            hexa = [(-ln / 2, 0), (-ln / 2 + t / 2, -t / 2), (ln / 2 - t / 2, -t / 2), (ln / 2, 0),
                    (ln / 2 - t / 2, t / 2), (-ln / 2 + t / 2, t / 2)]
            ol = rounded_poly(hexa, t * 0.12, 32)
            if r:
                ol = [(-py, px) for px, py in ol]
            out.append(([(px + slant * py, py) for px, py in ol], (x + sx + slant * sy, y0 + sy), 0))
        x += W + 3.2
    return out


# --------------------------------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------------------------------

def plastic(name, color, rough=0.32, coat=0.25, coat_rough=0.12, sss=0.0):
    return principled(name, color, rough, coat=coat, coat_rough=coat_rough, sss=sss, sss_radius=(1.0, 0.9, 0.8),
                      sss_scale=0.002)


def glass_mat(name, fog=0.2, tint=(0.94, 0.96, 0.97)):
    """Glass misted on the inside: a rough transmission under a smooth clear coat."""
    m = bpy.data.materials.new(name)
    nt, N, L = _nodes(m)
    b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = tint + (1,)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = fog
    b.inputs["IOR"].default_value = 1.5
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.02
    out = N.new("ShaderNodeOutputMaterial")
    L.new(b.outputs[0], out.inputs["Surface"])
    return m


def lamp(name, color, strength):
    return principled(name, tuple(c * 0.5 for c in color), 0.3, emit=color, emit_strength=strength, coat=0.6,
                      coat_rough=0.05)


def lcd_mat():
    m = principled("lcd", (0.36, 0.47, 0.10), 0.5, coat=1.0, coat_rough=0.03, emit=(0.55, 0.75, 0.25),
                   emit_strength=0.35)
    return m


# --------------------------------------------------------------------------------------------------------------
# The fuzzy cooker
# --------------------------------------------------------------------------------------------------------------

# meridian profiles, (r, z) mm: the sides, the front (the panel slants back above the bulge) and the back
F_SIDE = [(0, 9), (86, 9), (113, 17), (124, 33), (127.5, 52), (128.5, 85), (128, 120), (126.5, 148), (123, 168),
          (110, 190), (70, 203), (0, 206)]
F_FRONT = [(0, 9), (94, 9), (128, 19), (148, 38), (155, 58), (152, 82), (142, 115), (129, 150), (119, 166),
           (102, 188), (60, 202), (0, 206)]
F_BACK = [(0, 9), (90, 9), (122, 18), (138, 36), (144, 56), (146, 85), (146, 120), (144, 150), (139, 170),
          (124, 190), (80, 203), (0, 206)]
F_SEAM = 7.2      # where the lid meets the body
F_BASE = 4.4      # the parting line round the bottom
F_VENT = (0.0, 38.0)  # the steam vent on top, in plan


def fuzzy_mats():
    return {
        "shell": plastic("shell", (0.80, 0.80, 0.775), 0.3, coat=0.3, sss=0.04),
        "silver": principled("silver", (0.24, 0.25, 0.26), 0.42, metal=0.3, coat=0.35, coat_rough=0.1),
        "cream": plastic("cream", (0.83, 0.70, 0.45), 0.35),
        "gold": principled("gold", (0.62, 0.42, 0.16), 0.32, metal=0.6, coat=0.3),
        "lcd": lcd_mat(),
        "lcd-edge": plastic("lcd-edge", (0.05, 0.06, 0.04), 0.4),
        "seg": principled("seg", (0.025, 0.035, 0.015), 0.45, coat=1.0, coat_rough=0.03),
        "pink": plastic("pink", (0.88, 0.42, 0.42), 0.3, coat=0.35),
        "rose": plastic("rose", (0.92, 0.52, 0.60), 0.3, coat=0.35),
        "mint": plastic("mint", (0.58, 0.80, 0.52), 0.3, coat=0.35),
        "key": plastic("key", (0.84, 0.84, 0.82), 0.3, coat=0.35),
        "key-grey": plastic("key-grey", (0.50, 0.51, 0.52), 0.32, coat=0.3),
        "glyph": plastic("glyph", (0.03, 0.03, 0.03), 0.4),
        "led": lamp("led", (1.0, 0.33, 0.04), 6.0),
        "led-off": plastic("led-off", (0.12, 0.12, 0.12), 0.3),
        "gap": plastic("gap", (0.10, 0.10, 0.10), 0.6, coat=0.0),
        "slot": plastic("slot", (0.26, 0.25, 0.25), 0.4),
        "foot": plastic("foot", (0.70, 0.70, 0.68), 0.45, coat=0.0),
        "vent": plastic("vent", (0.015, 0.015, 0.015), 0.5, coat=0.0),
    }


def build_fuzzy():
    M = fuzzy_mats()
    L = Loft(F_SIDE, F_FRONT, F_BACK)
    grooves = [(F_SEAM, 0.9, 1.3, 3.0), (F_BASE, 0.35, 0.7, 0.9)]
    v, f = loft_mesh(L, 1 / 12, 384, grooves)
    shell = obj_from("shell", v, f, M["shell"], angle=45)
    sv, sf = loft_mesh(L, 1 / 12, 384)            # the same without the grooves, to lay things across them
    shell_tree = tree_of(v, f)
    smooth_tree = tree_of(sv, sf)
    parts = [shell]

    # ---- the control panel, on the slanted front below the lid
    front = -math.pi / 2
    uf = L.u_at_z(front, 108)
    fp = Frame(L.at(uf, front), L.normal(uf, front))
    us = F_SEAM
    v_seam = (L.at(us, front) - fp.o).dot(fp.V)
    S = Surf(shell_tree)
    parts.append(plate("panel-rim", S, fp, oval(218, 85, 3.8, 256), 1.3, M["shell"], edge=1.3, at=(0, -3)))
    parts.append(plate("panel", S, fp, oval(206, 77, 4.2, 256), 0.9, M["silver"], edge=0.9, at=(0, -1.5)))
    # the LCD in its frame
    parts.append(plate("lcd-gold", S, fp, rrect(104, 50, 9, 160), 0.35, M["gold"], at=(-10, 2.5)))
    parts.append(plate("lcd-frame", S, fp, rrect(101, 47, 7.8, 160), 0.35, M["cream"], at=(-10, 2.5)))
    parts.append(plate("lcd-edge", S, fp, rrect(58, 37, 3.5, 128), 0.12, M["lcd-edge"], at=(-6, 3.5)))
    parts.append(plate("lcd", S, fp, rrect(55, 34, 2.6, 128), 0.1, M["lcd"], at=(-6, 3.5)))
    for i, (ol, (x, y), r) in enumerate(seven_seg("8:00", -26, -5.5, 18, 9, 2.3)):
        parts.append(plate(f"seg{i}", S, fp, ol, 0.05, M["seg"], at=(x, y), rot=r, K=2, fill=2))
    # an arrow beside the LCD, pointing at the menu
    parts.append(plate("menu-arrow", S, fp, rounded_poly([(0, -2.4), (2.6, 0), (0, 2.4)], 0.3, 24), 0.05,
                       M["seg"], at=(-37, 5.5), rot=180, K=2, fill=2))
    # The keys, a touch smaller than in the photo so the silver shows round each one: every key, its ring and
    # its glyph are scaled by KEY about the key's own centre, and its lamp moves in with it. The centres stay.
    KEY = 0.88

    def kd(*d):
        return tuple(x * KEY for x in d)

    def by(c, d):
        return (c[0] + d[0] * KEY, c[1] + d[1] * KEY)

    # keep warm: a cream key with its orange lamp; reset; timer; the two time keys; pre-washed
    W, TM, C, MN = (-80, 12), (-60, -30), (66, 8), (62, -25)
    parts.append(plate("warm-ring", S, fp, oval(*kd(22, 36), 2.2, 128), 0.5, M["gold"], at=W, rot=-6))
    parts.append(plate("warm", S, fp, oval(*kd(20, 34), 2.2, 128), 2.2, M["cream"], edge=1.6, at=W, rot=-6))
    parts.append(plate("warm-led", S, fp, oval(3.2, 3.2, 2, 32), 0.4, M["led"], at=by(W, (-2, 8)), K=3, fill=2))
    parts.append(plate("xwarm-led", S, fp, oval(2.6, 2.6, 2, 32), 0.3, M["led-off"], at=by(W, (-2.5, -7)), K=3,
                       fill=2))
    parts.append(plate("reset", S, fp, oval(*kd(16, 13), 2.3, 96), 2.0, M["rose"], edge=1.5, at=(-82, -16)))
    parts.append(plate("timer", S, fp, rrect(*kd(23, 12.5, 6.25), 96), 2.0, M["key"], edge=1.5, at=TM))
    parts.append(plate("timer-led", S, fp, oval(2.4, 2.4, 2, 24), 0.2, M["led-off"], at=by(TM, (-8, 0)), K=2, fill=2))
    for nm, x, rot in (("down", -35, -90), ("up", -18, 90)):
        parts.append(plate(nm, S, fp, oval(*kd(13.5, 13.5), 2, 96), 2.0, M["key-grey"], edge=1.6, at=(x, -32)))
        parts.append(plate(nm + "-glyph", S, fp, rounded_poly([kd(-2.3, -3.0), kd(3.6, 0), kd(-2.3, 3.0)], 0.5, 32),
                           0.08, M["glyph"], at=(x, -32), rot=rot, K=2, fill=2))
    parts.append(plate("rinse", S, fp, oval(*kd(28, 14.5), 2.4, 128), 2.0, M["mint"], edge=1.5, at=(12, -31)))
    # cooking: a big pink key in a cream ring; menu
    parts.append(plate("cook-ring", S, fp, oval(*kd(42, 42), 2, 192), 0.6, M["cream"], at=C))
    parts.append(plate("cook-gold", S, fp, oval(*kd(39.5, 39.5), 2, 192), 0.2, M["gold"], at=C))
    parts.append(plate("cook", S, fp, oval(*kd(37, 37), 2, 192), 2.6, M["pink"], edge=2.0, at=C))
    parts.append(plate("cook-led", S, fp, oval(3.0, 3.0, 2, 32), 0.3, M["led-off"], at=by(C, (-12.5, 1.5)), K=3,
                       fill=2))
    parts.append(plate("menu-ring", S, fp, oval(*kd(31, 18.5), 2.3, 128), 0.5, M["cream"], at=MN))
    parts.append(plate("menu", S, fp, oval(*kd(27.5, 15), 2.3, 128), 2.0, M["key"], edge=1.5, at=MN))

    # ---- the lid catch at the front of the seam, laid over the groove
    T = Surf(smooth_tree)
    parts.append(plate("catch-gap", T, fp, rrect(60, 22, 9.5, 160), 0.12, M["gap"], at=(0, v_seam + 2.5)))
    parts.append(plate("catch", T, fp, rrect(56, 18, 8, 160), 3.2, M["shell"], edge=2.4, at=(0, v_seam + 2.5)))

    # ---- the steam vent on top
    top_hit = Surf(smooth_tree).cast(Vector((F_VENT[0] * MM, F_VENT[1] * MM, 0.5)), Vector((0, 0, -1)))
    vt = Frame(Vector(top_hit[0]) / MM, top_hit[2], right=(1, 0, 0))
    V = Surf(smooth_tree)
    parts.append(plate("vent-gap", V, vt, oval(78, 52, 2.6, 192), 0.12, M["gap"]))
    parts.append(plate("vent-cap", V, vt, oval(74.5, 48.5, 2.6, 192), 2.2, M["shell"], edge=2.0))
    parts.append(plate("vent-well", V, vt, rrect(30, 10, 5, 96), 0.2, M["gap"], at=(0, 7)))
    parts.append(plate("vent-hole", V, vt, rrect(24, 4.2, 2.1, 96), 0.15, M["vent"], at=(0, 7)))
    vent_world = vt.o + vt.V * 7 + vt.N * 2.4

    # ---- the slots on each side under the lid
    for side, phi in ((1, 0.0), (-1, math.pi)):
        ul = L.u_at_z(phi, 141)
        sp = Frame(L.at(ul, phi), L.normal(ul, phi))
        parts.append(plate(f"slot{side}", Surf(shell_tree), sp, rrect(86, 7.5, 3.75, 160), 0.35, M["slot"],
                           at=(5 * side, 0)))

    # ---- the bail handle: arms along each side from a pivot near the middle, round the back
    parts += bail(L, M["shell"])

    # ---- feet
    for x, y in ((-70, -98), (70, -98), (-66, 72), (66, 72)):
        parts.append(lathe("foot", [(0, 0.0), (9.6, 0.0), (11.3, 1.8), (11.6, 24), (0, 24)], M["foot"], seg=48,
                           rads=[0, 1.6, 2.2, 0, 0], at=(x, y, 0)))
    return parts, vent_world


def bail(L, mat):
    """The carrying handle. It sits a few mm off the sides and further off the back, rising towards the back."""
    phi0 = math.radians(-1.0)
    n = 140
    path, nrms = [], []
    for k in range(n + 1):
        t = k / n
        phi = phi0 + (math.pi - 2 * phi0) * t
        q = max(0.0, math.sin(phi))
        lift = min(1.0, abs((phi - phi0) / (math.pi / 2 - phi0)) if phi <= math.pi / 2 else
                   abs((math.pi - phi0 - phi) / (math.pi / 2 - phi0)))
        z = 132 + 20 * lift ** 1.2
        u = L.u_at_z(phi, z, lo=2.0, hi=F_SEAM)
        p = L.at(u, phi)
        nh = L.normal(u, phi)
        nh.z = 0
        nh.normalize()
        off = 4.0 + 4.0 + 14.0 * q ** 3
        path.append(p + nh * off)
        nrms.append(tuple(nh))
    arm = rc.sweep_band("handle", path, nrms, 15.0, 8.0, mat, r=3.8, n=5)
    ends = []
    for i in (0, n):
        ends.append(rc.disc("handle-end", 7.5, 8.0, tuple(path[i]), nrms[i], mat, rads=[0, 3.0, 3.0, 0], seg=48))
    return [arm] + ends


# --------------------------------------------------------------------------------------------------------------
# The classic cooker
# --------------------------------------------------------------------------------------------------------------

C_VENT = (31.0, -58.0)


def classic_mats():
    return {
        "enamel": principled("enamel", (0.83, 0.83, 0.81), 0.16, coat=0.7, coat_rough=0.04),
        "grey": plastic("grey", (0.18, 0.19, 0.20), 0.36, coat=0.25),
        "housing": plastic("housing", (0.52, 0.50, 0.47), 0.42, coat=0.15),
        "label": plastic("label", (0.80, 0.80, 0.78), 0.35, coat=0.25),
        "lever": plastic("lever", (0.84, 0.84, 0.82), 0.3, coat=0.3),
        "slot": plastic("slot", (0.02, 0.02, 0.02), 0.6, coat=0.0),
        "red": lamp("red", (1.0, 0.07, 0.03), 4.0),
        "glass": glass_mat("glass", 0.07),
        "steel": principled("steel", (0.72, 0.72, 0.71), 0.25, metal=1.0),
        "pot": principled("pot", (0.62, 0.62, 0.60), 0.45, metal=1.0),
        "rice": principled("rice", (0.93, 0.92, 0.88), 0.4, sss=0.5, sss_radius=(1.0, 0.85, 0.6), sss_scale=0.002),
        "grommet": plastic("grommet", (0.85, 0.72, 0.38), 0.45, coat=0.1, sss=0.2),
        "cord": plastic("cord", (0.012, 0.012, 0.012), 0.45, coat=0.1),
        "foot": plastic("foot", (0.20, 0.21, 0.22), 0.5, coat=0.0),
    }


C_BODY = [(0, 6.5), (52, 6.5), (68, 7.4), (76.5, 10.6), (80.0, 17.0), (81.8, 30), (83.6, 52), (85.4, 74),
          (87.2, 100), (88.8, 126), (89.5, 140), (89.4, 145.5)]


def c_body_r(z):
    for (r0, z0), (r1, z1) in zip(C_BODY[4:], C_BODY[5:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return C_BODY[-1][0]


def build_classic():
    M = classic_mats()
    parts = []
    body = rc.spline(C_BODY, n=10) + [(87.5, 146.2), (84.0, 146.2), (84.0, 120)]
    parts.append(lathe("body", body, M["enamel"], seg=288, closed=False, angle=35))
    # the grey rim: its outer edge flares out from the body, its top slopes in to the lid
    rim = [(84.5, 139.5), (89.8, 140.0), (95.4, 145.6), (96.3, 151.0), (95.8, 156.6), (92.0, 159.8), (88.6, 160.2),
           (87.4, 158.6), (86.4, 152.0), (84.5, 151.0)]
    parts.append(lathe("rim", rim, M["grey"], seg=288, rads=[0.3, 1.8, 3.0, 3.0, 3.0, 2.2, 1.0, 0.6, 0.4, 0.3]))
    # the lid: glass domed up to the knob, in a steel edge
    dome = rc.spline([(0, 167.2), (30, 166.2), (55, 163.9), (74, 160.9), (86.6, 157.6)], n=10)
    inner = [(r * 0.97, z - 3.6) for r, z in reversed(dome)]
    parts.append(lathe("glass", dome + inner, M["glass"], seg=288, angle=60))
    parts.append(lathe("lid-edge", [(84.6, 153.4), (88.3, 153.8), (88.6, 158.3), (86.0, 159.2), (84.6, 158.0)],
                       M["steel"], seg=288, rads=[0.3, 0.8, 1.0, 1.0, 0.3]))
    # the knob
    parts.append(lathe("knob-base", [(0, 164.8), (34.5, 163.6), (35.2, 166.5), (31.5, 171.8), (9, 172.8), (0, 172.8)],
                       M["grey"], seg=160, rads=[0, 1.2, 2.6, 3.4, 1.0, 0]))
    parts.append(lathe("knob-stem", [(0, 172), (8.8, 172), (7.6, 186), (0, 186)], M["grey"], seg=96,
                       rads=[0, 2.0, 1.0, 0]))
    parts.append(lathe("knob", [(0, 184.6), (19.5, 184.6), (22.6, 187.0), (22.8, 191.4), (20.5, 194.0), (0, 194.8)],
                       M["grey"], seg=160, rads=[0, 1.0, 2.0, 2.2, 3.0, 0]))
    # the steam vent in the glass: a grommet with a hole
    dome_tree = tree_of(*_lathe_verts(dome, 96))
    hit = Surf(dome_tree).cast(Vector((C_VENT[0] * MM, C_VENT[1] * MM, 0.5)), Vector((0, 0, -1)))
    vf = Frame(Vector(hit[0]) / MM, hit[2], right=(1, 0, 0))
    G = Surf(dome_tree)
    parts.append(plate("grommet", G, vf, oval(12.5, 12.5, 2, 96), 1.6, M["grommet"], edge=1.2, skirt=2.0))
    parts.append(plate("vent-hole", G, vf, oval(5.6, 5.6, 2, 64), 0.12, M["slot"], K=3, fill=3))
    vent_world = vf.o + vf.N * 1.8
    # inside, seen through the misted glass: the pot's rolled rim and a bed of rice
    parts.append(lathe("pot", [(0, 70), (79.5, 70), (80.5, 148), (82.4, 150.2), (83.2, 148.4), (81.6, 147.0),
                               (81.4, 72)], M["pot"], seg=192, closed=False))
    parts.append(lathe("rice", rc.spline([(0, 131), (40, 130.3), (70, 128.5), (80, 126.5)], n=6) + [(80, 110)],
                       M["rice"], seg=192, closed=False))
    parts += classic_switch(M)
    parts += classic_handles(M)
    for phi in (-135, -45, 90):
        a = math.radians(phi)
        parts.append(lathe("foot", [(0, 0), (9.5, 0), (11, 1.6), (11.4, 10), (0, 10)], M["foot"], seg=48,
                           rads=[0, 1.2, 1.4, 0, 0], at=(60 * math.cos(a), 60 * math.sin(a), 0)))
    parts.append(classic_cord(M))
    return parts, vent_world


def _lathe_verts(prof, seg):
    verts, faces = [], []
    rings = []
    for r, z in prof:
        ring = []
        for i in range(seg):
            t = 2 * math.pi * i / seg
            ring.append(len(verts))
            verts.append(Vector((r * math.cos(t), r * math.sin(t), z)))
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        faces += [(A[i], A[(i + 1) % seg], B[(i + 1) % seg], B[i]) for i in range(seg)]
    return verts, faces


def prism(name, outline_xz, y0, y1, mat, bevel_mm=2.0, seg=4, angle=35):
    """An outline in the x-z plane (mm, counter-clockwise seen from the front) extruded along y from y0 (front)
    to y1, with its edges rounded."""
    bm = bmesh.new()
    front = [bm.verts.new((x * MM, y0 * MM, z * MM)) for x, z in outline_xz]
    back = [bm.verts.new((x * MM, y1 * MM, z * MM)) for x, z in outline_xz]
    n = len(front)
    bm.faces.new(front)
    bm.faces.new(back[::-1])
    for i in range(n):
        bm.faces.new((front[(i + 1) % n], front[i], back[i], back[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = mesh_obj(name, bm, mat, angle)
    if bevel_mm:
        rc.bevel(o, bevel_mm, seg=seg, angle=angle)
    return o


def arch(w_bot, w_top, z0, z_spring, m=24):
    """An arch-topped outline: straight sides from z0 (w_bot wide) to z_spring (w_top wide), then a half circle."""
    r = w_top / 2
    pts = [(-w_bot / 2, z0), (w_bot / 2, z0), (w_top / 2, z_spring)]
    for k in range(1, m):
        a = math.pi * k / m
        pts.append((r * math.cos(a), z_spring + r * math.sin(a)))
    pts.append((-w_top / 2, z_spring))
    return pts


def classic_switch(M):
    """The cooking switch: an arched housing standing off the front, a pale face with the lamp, and the lever in
    its slot below."""
    yf = -97.5
    out = []
    housing = prism("switch", arch(47, 41, 13.5, 85.5), yf, -70, M["housing"], bevel_mm=2.8, seg=5)
    # the slot the lever runs in, cut into the housing
    cutter = prism("slot-cut", [(-12.8, 17), (12.8, 17), (12.8, 50), (-12.8, 50)], yf - 5, yf + 7.5, None, 0)
    cutter.hide_render = True
    cutter.hide_viewport = True
    b = housing.modifiers.new("slot", "BOOLEAN")
    b.operation = "DIFFERENCE"
    b.solver = "EXACT"
    b.object = cutter
    out += [housing, cutter]
    out.append(prism("slot-back", [(-12.8, 17), (12.8, 17), (12.8, 50), (-12.8, 50)], yf + 7.4, yf + 9, M["slot"], 0))
    out.append(prism("face", arch(33.5, 33.5, 55, 86.5), yf - 0.7, yf + 0.5, M["label"], bevel_mm=0.45, seg=3))
    out.append(prism("lamp", [(-6.6, 64.6), (6.6, 64.6), (6.6, 68.8), (-6.6, 68.8)], yf - 1.3, yf, M["red"],
                     bevel_mm=0.6, seg=3))
    out.append(prism("lever", [(-10.8, 28.5), (10.8, 28.5), (10.8, 37.5), (-10.8, 37.5)], yf - 6.5, yf + 7,
                     M["lever"], bevel_mm=1.3, seg=4))
    return out


def classic_handles(M):
    """Grey handles on each side: a plate on the body, a grip standing out from it and a lip turned down."""
    out = []
    for s in (1, -1):
        r = c_body_r(120)
        parts = [
            ((r - 3 + 3.5, 0, 120), (7, 52, 36)),          # the plate against the body
            ((r + 13, 0, 131.5), (28, 48, 11)),            # the grip
            ((r + 25.5, 0, 123), (6.5, 48, 26)),           # its lip
        ]
        for (cx, cy, cz), (sx, sy, sz) in parts:
            bpy.ops.mesh.primitive_cube_add(size=1, location=(s * cx * MM, cy * MM, cz * MM))
            o = bpy.context.active_object
            o.name = "handle"
            o.scale = (sx * MM, sy * MM, sz * MM)
            bpy.ops.object.transform_apply(scale=True)
            o.data.materials.append(M["grey"])
            rc.bevel(o, 2.4, seg=4, angle=30)
            rc.smooth(o.data, 30)
            out.append(o)
    return out


def classic_cord(M):
    """The power cord, out of the back on the right and away across the counter."""
    cu = bpy.data.curves.new("cord", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 3.1 * MM
    cu.bevel_resolution = 6
    cu.resolution_u = 24
    sp = cu.splines.new("BEZIER")
    a = math.radians(24)
    r0 = c_body_r(28)
    pts = [(r0 - 6, 28, 28.0), (r0 + 22, 32, 18), (r0 + 70, 36, 3.1), (r0 + 190, 70, 3.1), (r0 + 420, 210, 3.1)]
    sp.bezier_points.add(len(pts) - 1)
    for bp, (rr, dy, z) in zip(sp.bezier_points, pts):
        bp.co = ((rr * math.cos(a)) * MM, (rr * math.sin(a) + dy) * MM, z * MM)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = link(bpy.data.objects.new("cord", cu))
    o.data.materials.append(M["cord"])
    return o


BUILD = {"fuzzy": build_fuzzy, "classic": build_classic}


# --------------------------------------------------------------------------------------------------------------
# Steam
# --------------------------------------------------------------------------------------------------------------

def vent_of(cooker):
    """Where the steam comes out (m), without building the whole cooker's materials into the file."""
    parts, vent = BUILD[cooker]()
    for o in parts:
        bpy.data.objects.remove(o)
    return Vector(vent) * MM


SIM = {
    # domain size (m), frames, the jet: radius (mm), speed (m/s), and how fast it fades (frames)
    "fuzzy": dict(size=(0.42, 0.36, 0.56), frames=120, r=6.0, speed=0.7, dissolve=24, draft=0.03),
    "classic": dict(size=(0.42, 0.36, 0.56), frames=120, r=4.5, speed=0.8, dissolve=24, draft=0.03),
}


def bake(cooker, a):
    rc.clear_scene()
    cfg = dict(SIM[cooker])
    cfg["frames"] = a.frames or cfg["frames"]
    vent = vent_of(cooker)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, cfg["frames"]
    sc.render.fps = 24
    sx, sy, sz = cfg["size"]
    bpy.ops.mesh.primitive_cube_add(size=1, location=(vent.x - 0.05, vent.y + 0.02, vent.z - 0.006 + sz / 2))
    dom = bpy.context.active_object
    dom.name = "steam"
    dom.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    m = dom.modifiers.new("Fluid", "FLUID")
    m.fluid_type = "DOMAIN"
    d = m.domain_settings
    d.domain_type = "GAS"
    d.resolution_max = 64 if a.preview else 144
    d.use_noise = True
    d.noise_scale = 2
    d.noise_strength = 0.7
    d.noise_pos_scale = 2.0
    d.noise_time_anim = 0.12
    d.vorticity = 0.18
    d.alpha = 0.0
    d.beta = 1.4
    d.use_dissolve_smoke = True
    d.dissolve_speed = cfg["dissolve"]
    d.use_dissolve_smoke_log = False
    for side in ("front", "back", "right", "left", "top"):
        setattr(d, f"use_collision_border_{side}", False)
    d.use_collision_border_bottom = True
    d.cache_type = "ALL"
    d.cache_frame_start, d.cache_frame_end = 1, cfg["frames"]
    cache = os.path.join(a.raw, f"cache_{cooker}")
    shutil.rmtree(cache, ignore_errors=True)   # a bake over an old cache keeps some of the old frames
    d.cache_directory = cache
    # the jet: a small disc in the vent, its strength wandering so the steam comes in breaths
    bpy.ops.mesh.primitive_cylinder_add(radius=cfg["r"] * MM, depth=0.004, vertices=24,
                                        location=(vent.x, vent.y, vent.z + 0.001))
    fl = bpy.context.active_object
    fl.name = "jet"
    fl.hide_render = True
    f = fl.modifiers.new("Fluid", "FLUID")
    f.fluid_type = "FLOW"
    fs = f.flow_settings
    fs.flow_type = "SMOKE"
    fs.flow_behavior = "INFLOW"
    fs.flow_source = "MESH"
    fs.surface_distance = 1.2
    fs.subframes = 2
    fs.use_initial_velocity = True
    fs.temperature = 1.6
    rnd = random.Random(11 if cooker == "fuzzy" else 23)
    for fr in range(1, cfg["frames"] + 1, 5):
        k = rnd.uniform(0.55, 1.15)
        fs.density = 0.6 * k
        fs.temperature = 1.0 + 0.5 * k
        fs.velocity_coord = (rnd.uniform(-0.03, 0.05), rnd.uniform(-0.04, 0.02), cfg["speed"] * (0.7 + 0.5 * k))
        fs.keyframe_insert("density", frame=fr)
        fs.keyframe_insert("temperature", frame=fr)
        fs.keyframe_insert("velocity_coord", frame=fr)
    # a faint draft across the room, so the plume leans a little and breaks up as it goes
    bpy.ops.object.effector_add(type="WIND", location=(vent.x + 0.3, vent.y, vent.z + 0.2))
    w = bpy.context.active_object
    w.rotation_euler = (0, math.radians(-90), 0)
    w.field.strength = cfg["draft"]
    w.field.flow = 0.0
    t0 = time.time()
    with bpy.context.temp_override(scene=sc, active_object=dom, object=dom, selected_objects=[dom]):
        r = bpy.ops.fluid.bake_all()
    print("BAKE", cooker, r, round(time.time() - t0, 1), "s")
    out = os.path.join(a.raw, f"sim_{cooker}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print("saved", out)


def steam_material(dom, density):
    m = bpy.data.materials.new("steam")
    nt, N, L = _nodes(m)
    at = N.new("ShaderNodeAttribute")
    at.attribute_type = "GEOMETRY"
    at.attribute_name = "density"
    # soften the thin edges and keep the cores from going solid
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 1.25
    L.new(at.outputs["Fac"], pw.inputs[0])
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = density
    L.new(pw.outputs[0], mul.inputs[0])
    v = N.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (0.96, 0.97, 0.98, 1)
    v.inputs["Anisotropy"].default_value = 0.45
    try:
        v.inputs["Density Attribute"].default_value = ""
    except (KeyError, AttributeError):
        pass
    L.new(mul.outputs[0], v.inputs["Density"])
    out = N.new("ShaderNodeOutputMaterial")
    L.new(v.outputs[0], out.inputs["Volume"])
    dom.data.materials.clear()
    dom.data.materials.append(m)
    return m


def centre(o):
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return sum(bb, Vector()) / 8


def open_sim(cooker, a):
    """Open the baked steam, if there is one, and clear everything else out of it. Returns the domain."""
    path = os.path.join(a.raw, f"sim_{cooker}.blend")
    if a.no_steam or not os.path.exists(path):
        if not a.no_steam:
            print("no baked steam at", path, "- rendering without it")
        rc.clear_scene()
        return None
    bpy.ops.wm.open_mainfile(filepath=path)
    keep = {"steam", "jet"}
    for o in list(bpy.data.objects):
        if o.name not in keep:
            bpy.data.objects.remove(o)
    return bpy.data.objects["steam"]


# --------------------------------------------------------------------------------------------------------------
# Scenes
# --------------------------------------------------------------------------------------------------------------

def noise_mat(name, c0, c1, rough, scale=6.0, detail=8.0, coat=0.0, bump=0.0, speck=None):
    """A stone: two colours mixed by noise, optional fine specks and a whisper of bump."""
    m = bpy.data.materials.new(name)
    nt, N, L = _nodes(m)
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = 0.6
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = tuple(c0) + (1,)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = tuple(c1) + (1,)
    L.new(nz.outputs["Fac"], ramp.inputs[0])
    b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.15
    col = ramp.outputs[0]
    if speck:
        vor = N.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = speck[0]
        L.new(tc.outputs["Object"], vor.inputs["Vector"])
        st = N.new("ShaderNodeMath")
        st.operation = "LESS_THAN"
        st.inputs[1].default_value = speck[1]
        L.new(vor.outputs["Distance"], st.inputs[0])
        mix = N.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        L.new(st.outputs[0], mix.inputs["Factor"])
        L.new(col, mix.inputs["A"])
        mix.inputs["B"].default_value = tuple(speck[2]) + (1,)
        col = mix.outputs["Result"]
    L.new(col, b.inputs["Base Color"])
    if bump:
        bn = N.new("ShaderNodeBump")
        bn.inputs["Strength"].default_value = bump
        bn.inputs["Distance"].default_value = 0.0004
        L.new(nz.outputs["Fac"], bn.inputs["Height"])
        L.new(bn.outputs["Normal"], b.inputs["Normal"])
    out = N.new("ShaderNodeOutputMaterial")
    L.new(b.outputs[0], out.inputs["Surface"])
    return m


def slab(name, size, loc, mat, bevel_mm=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(mat)
    if bevel_mm:
        rc.bevel(o, bevel_mm, seg=4, angle=30)
    return o


def plane(name, size, loc, rot, mat):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = (size[0], size[1], 1)
    o.data.materials.append(mat)
    return o


def world(color, strength, diffuse=1.0):
    w = bpy.data.worlds.new("world")
    bpy.context.scene.world = w
    nt, N, L = _nodes(w)
    bg = N.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = tuple(color) + (1,)
    lp = N.new("ShaderNodeLightPath")
    mix = N.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"
    L.new(lp.outputs["Is Diffuse Ray"], mix.inputs[0])
    mix.inputs[1].default_value = -(1 - diffuse) * strength
    mix.inputs[2].default_value = strength
    L.new(mix.outputs[0], bg.inputs["Strength"])
    out = N.new("ShaderNodeOutputWorld")
    L.new(bg.outputs[0], out.inputs["Surface"])


# per cooker: the hero camera (azimuth, elevation, distance, lens) and its target (m)
HERO = {
    "fuzzy": dict(az=30, el=12, dist=1.6, lens=85, target=(0.0, 0.0, 0.2)),
    "classic": dict(az=22, el=12, dist=1.4, lens=85, target=(0.0, 0.0, 0.19)),
}
LOOK = {
    "fuzzy": dict(az=34, el=30, dist=1.25, lens=85, target=(0.0, 0.0, 0.1)),
    "classic": dict(az=20, el=13, dist=1.25, lens=85, target=(0.0, 0.0, 0.1)),
}


def hero_camera(cooker, a, cfg=None, fstop=None):
    c = dict(cfg or HERO[cooker])
    if a.az is not None:
        c["az"] = a.az
    if a.el is not None:
        c["el"] = a.el
    if a.dist is not None:
        c["dist"] = a.dist
    return camera(c["az"], c["el"], c["dist"], c["target"], c["lens"], fstop=fstop,
                  focus=c["dist"] - 0.02 if fstop else None)


def sheen(cooker, a, energy, parts, color=(1, 1, 1)):
    """A long soft strip behind the cooker, on the far side from the camera and seen only in reflections: a
    highlight along the lid and down the glossy shell."""
    az = (a.az if a.az is not None else HERO[cooker]["az"]) + 180 + 12
    li = area("sheen", az, 20, 1.1, 1.0, energy, Vector((0, 0, 0.15)), size_y=0.22, color=color,
              only=[o for o in parts if o.type == "MESH"])
    li.visible_camera = False
    li.visible_diffuse = False
    return li


def shot_look(cooker, a):
    rc.clear_scene()
    BUILD[cooker]()
    rc.studio_world(0.9, diffuse=0.3)
    floor = plane("floor", (6, 6), (0, 0, 0), (0, 0, 0), principled("floor", (0.55, 0.55, 0.54), 0.6))
    floor.name = "floor"
    px = a.px or (1000 if a.preview else 1600)
    setup_render(px, round(px * 0.75), a.samples or (48 if a.preview else 256), transparent=False)
    hero_camera(cooker, a, LOOK[cooker])
    T = Vector((0, 0, 0.1))
    area("key", -55, 42, 1.4, 1.0, 70, T, size_y=0.8, color=(1.0, 0.97, 0.93))
    area("fill", 50, 18, 1.6, 1.4, 18, T)
    area("top", 0, 85, 1.2, 1.2, 25, T)
    rc.render(os.path.join(a.raw, f"look_{cooker}{a.tag}.png"))


def shot_dark(cooker, a):
    """At night: a dark stone counter that falls away into black, the cooker in a pool of soft light, and the
    steam lit from behind so it glows against the dark."""
    dom = open_sim(cooker, a)
    parts, _ = BUILD[cooker]()
    world((0.0015, 0.0014, 0.0013), 1.0)
    stone = noise_mat("stone", (0.016, 0.015, 0.014), (0.028, 0.026, 0.024), 0.36, scale=4.0, coat=0.2, bump=0.05,
                      speck=(260.0, 0.06, (0.08, 0.08, 0.075)))
    slab("counter", (3.0, 2.6, 0.04), (0, -0.3, -0.02), stone, bevel_mm=3)
    plane("wall", (5, 3), (0, 1.2, 1.0), (math.radians(90), 0, 0), principled("wall", (0.012, 0.011, 0.010), 0.95))
    px = a.px or (1100 if a.preview else 2000)
    setup_render(px, round(px * 0.8), a.samples or (64 if a.preview else 384), transparent=False)
    sc = bpy.context.scene
    sc.view_settings.look = "AgX - Medium High Contrast"
    hero_camera(cooker, a, fstop=4.0)
    T = Vector((0, 0, 0.11))
    key = area("key", -48, 38, 0.9, 0.5, 3.2, T, size_y=0.4, color=(1.0, 0.95, 0.88))
    key.data.spread = math.radians(50)
    rim = area("rim", 132, 24, 0.9, 0.4, 2.4, T, size_y=0.2, color=(0.92, 0.96, 1.0))
    rim.data.spread = math.radians(40)
    top = area("top", 20, 75, 0.8, 0.6, 1.2, T, color=(1.0, 0.97, 0.94))
    top.data.spread = math.radians(60)
    # a faint warm glow on the wall far behind, so the dark has some depth
    glow = area("glow", 0, 5, 0.5, 0.8, 1.5, Vector((0.1, 1.2, 0.3)), color=(1.0, 0.68, 0.4))
    glow.data.spread = math.radians(70)
    sheen(cooker, a, 2.5, parts, color=(1.0, 0.97, 0.93))
    if dom:
        sc.frame_set(a.frame or 100)
        steam_material(dom, a.density or 12.0)
        v = centre(dom)
        tgt = Vector((v.x, v.y, 0.34))
        area("steam-back", 165, 12, 0.8, 0.5, 60, tgt, only=[dom], color=(1.0, 0.97, 0.93))
        area("steam-side", -60, 30, 0.8, 0.4, 14, tgt, only=[dom], color=(1.0, 0.95, 0.9))
    rc.render(os.path.join(a.raw, f"dark_{cooker}{a.tag}.png"))
    if a.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a.raw, f"dark_{cooker}.blend"))


def shot_light(cooker, a):
    """By day: a plain pale wall and a pale stone counter, soft window light from the left. The steam has its own
    light from behind, so it reads white against the grey."""
    light_scene(cooker, a)
    rc.render(os.path.join(a.raw, f"light_{cooker}{a.tag}.png"))
    if a.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a.raw, f"light_{cooker}.blend"))


# The wall's colour in the home picture: lighter than the day shot's, as the page it stands for is
HOME_WALL = (0.72, 0.715, 0.70)
# The part of the wide frame the cooker and its shadow take up (from the left, from the bottom, 0..1), with room
# to spare; None renders it all, to find it.
HOME_BORDER = (0.368, 0.962, 0.175, 0.554)
# A little brighter than the day shot (0.1), so the white cooker reads white on the lighter page
HOME_EXPOSURE = 0.4


def shot_home(cooker, a):
    """The home page's picture: the day scene's cooker and its shadow, and nothing else, so it lies on the page's
    own colour, which stands in for the room, with no edge between the two. Three renders of the day scene
    without steam, framed --wide times wider at the same scale so the long shadow from the low window fits:

      _scene  as it is
      _bare   without the cooker: the counter as it would be with no shadow on it
      _cover  the cooker alone, everything else held out: its outline, as alpha

    home.py divides the first by the second for the shadow (anything else the room does is in both, and cancels)
    and lays the cooker over it. Also writes a .json of where the vent is and how it was framed."""
    a.no_steam = True
    light_scene(cooker, a)
    sc = bpy.context.scene
    r = sc.render
    day = (r.resolution_x, r.resolution_y)
    r.resolution_x, r.resolution_y = round(day[0] * a.wide), round(day[1] * a.wide)
    cam = sc.camera
    cam.data.lens /= a.wide
    sc.view_settings.exposure = HOME_EXPOSURE if a.exposure is None else a.exposure
    objs = bpy.data.objects
    counter, wall = objs["counter"], objs["wall"]
    wall.active_material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = HOME_WALL + (1,)
    cooker_parts = [o for o in objs if o.type not in ("LIGHT", "CAMERA") and o.name not in ("counter", "wall")]
    border = HOME_BORDER if a.border is None else (a.border or None)
    if border:
        r.use_border, r.use_crop_to_border = True, True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = border
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    vc = world_to_camera_view(sc, cam, Vector(sc["vent_mm"]) * MM)
    print("VENT IN FRAME x %.4f y %.4f" % (vc.x, vc.y))
    base = os.path.join(a.raw, f"home_{cooker}{a.tag}")
    with open(base + ".json", "w") as f:
        json.dump(dict(vent=[vc.x, vc.y], border=list(border or (0, 1, 0, 1)), wide=a.wide, day=list(day),
                       frame=[r.resolution_x, r.resolution_y]), f)
    rc.render(base + "_scene.png")
    for o in cooker_parts:
        o.hide_render = True
    rc.render(base + "_bare.png")
    for o in cooker_parts:
        o.hide_render = False
    counter.is_holdout = wall.is_holdout = True
    r.film_transparent = True
    r.image_settings.color_mode = "RGBA"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = 128, False, 0
    rc.render(base + "_cover.png")


def light_scene(cooker, a):
    """Build the day scene, ready to render; returns the steam's domain (None without steam)."""
    dom = open_sim(cooker, a)
    parts, vent = BUILD[cooker]()
    world((0.80, 0.80, 0.80), 0.12, diffuse=0.7)
    stone = noise_mat("stone", (0.64, 0.63, 0.61), (0.72, 0.71, 0.685), 0.4, scale=2.5, coat=0.12, bump=0.02,
                      speck=(320.0, 0.05, (0.45, 0.44, 0.42)))
    slab("counter", (3.0, 2.1, 0.04), (0, -0.6, -0.02), stone, bevel_mm=3)
    px = a.px or (1100 if a.preview else 2000)
    setup_render(px, round(px * 0.8), a.samples or (64 if a.preview else 384), transparent=False)
    sc = bpy.context.scene
    sc.view_settings.look = "AgX - Base Contrast"
    sc.view_settings.exposure = 0.1
    cam = hero_camera(cooker, a, fstop=4.0)
    # where the vent lands in the frame, for steam drawn over the render on the page (from the left, from the
    # bottom, 0..1)
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()    # the new camera's placement, which the projection reads
    vc = world_to_camera_view(sc, cam, Vector(vent) * MM)
    print("VENT IN FRAME x %.4f y %.4f" % (vc.x, vc.y))
    sc["vent_mm"] = list(vent)
    wall_y = 0.45
    wall = plane("wall", (5, 3), (0, wall_y, 1.0), (math.radians(90), 0, 0),
                 principled("wall", (0.52, 0.514, 0.497), 0.9))
    # a little light back across the wall from the right, so it doesn't sink into grey away from the window
    area("wall-fill", 45, 15, 1.6, 1.6, 6, Vector((0.25, wall_y, 0.35)), only=[wall], color=(1.0, 0.99, 0.97))
    T = Vector((0, 0, 0.11))
    area("window", -78, 22, 1.3, 1.1, 48, T, size_y=0.9, color=(0.97, 0.98, 1.0))
    area("bounce", 60, 10, 1.4, 1.4, 5, T, color=(1.0, 0.98, 0.95))
    sheen(cooker, a, 30, parts)
    if dom:
        sc.frame_set(a.frame or 100)
        steam_material(dom, a.density or 28.0)
        v = centre(dom)
        tgt = Vector((v.x, v.y, 0.34))
        area("steam-back", 165, 16, 0.8, 0.5, 360, tgt, only=[dom], color=(1.0, 0.99, 0.97))
        area("steam-side", -78, 22, 0.8, 0.5, 50, tgt, only=[dom], color=(0.97, 0.98, 1.0))
    return dom


# The loop: frames of the baked steam (bake with --frames 280 or more), a 6 s loop at 24 fps once the plume has
# settled, plus 1.5 s more that loop.py crossfades over its start so the end runs back into it.
LOOP = dict(start=90, length=144, overlap=36)


def shot_loop(cooker, a):
    """The day scene for a video: the room once, without steam (the plate), then frame by frame only the patch the
    steam passes through. design/blender/loop.py lays the patches over the plate, fades the edges and makes the
    loop. Writes <raw>/loop_<cooker>/plate.png and f_####.png; frames already there are kept, so a stopped run
    picks up where it left off."""
    out = os.path.join(a.raw, f"loop_{cooker}")
    os.makedirs(out, exist_ok=True)
    dom = light_scene(cooker, a)
    if dom is None:
        raise SystemExit("the loop needs baked steam")
    sc = bpy.context.scene
    r = sc.render
    r.dither_intensity = 0          # loop.py dithers once, the same everywhere, so still parts stay still
    r.image_settings.color_depth = "8"
    s, n = LOOP["start"], LOOP["length"] + LOOP["overlap"]
    W, H = r.resolution_x, r.resolution_y

    # 1. Where the steam goes: the steam alone, small and rough, every few frames, and the union of where it shows
    samples, denoise = sc.cycles.samples, sc.cycles.use_denoising
    hidden = [o for o in sc.objects if o.type == "MESH" and o.name != dom.name and o.visible_camera]
    for o in hidden:
        o.visible_camera = False
    r.film_transparent = True
    r.image_settings.color_mode = "RGBA"
    r.resolution_percentage = 25
    sc.cycles.samples, sc.cycles.use_denoising = 8, False
    lo, hi = [1.0, 1.0], [0.0, 0.0]
    probe = os.path.join(out, "probe.png")
    for f in range(s, s + n, 6):
        sc.frame_set(f)
        r.filepath = probe
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(probe, check_existing=False)
        px = np.array(im.pixels[:], dtype=np.float32)    # reading the pixels loads the image; its size comes after
        w, h = im.size
        bpy.data.images.remove(im)
        ys, xs = np.nonzero(px.reshape(h, w, 4)[..., 3] > 0.004)   # rows from the bottom, as the border counts
        if len(xs):
            lo = [min(lo[0], xs.min() / w), min(lo[1], ys.min() / h)]
            hi = [max(hi[0], (xs.max() + 1) / w), max(hi[1], (ys.max() + 1) / h)]
    os.remove(probe)
    m = 0.05   # room round it, for the plume's soft edge and loop.py's feather
    box = (max(0.0, lo[0] - m), min(1.0, hi[0] + m), max(0.0, lo[1] - m), min(1.0, hi[1] + m))
    print("STEAM REGION x %.3f-%.3f y %.3f-%.3f (from the bottom)" % box)
    for o in hidden:
        o.visible_camera = True
    r.film_transparent = False
    r.resolution_percentage = 100
    sc.cycles.samples, sc.cycles.use_denoising = samples, denoise
    r.use_persistent_data = True    # the room's geometry stays loaded from frame to frame

    # 2. The plate: everything but the steam
    plate = os.path.join(out, "plate.png")
    if not os.path.exists(plate):
        r.image_settings.color_mode = "RGB"
        dom.hide_render = True
        sc.frame_set(s)
        r.filepath = plate
        bpy.ops.render.render(write_still=True)
        dom.hide_render = False

    # 3. The steam's patch, frame by frame; the rest of each frame is left empty (alpha 0)
    r.image_settings.color_mode = "RGBA"
    r.use_border, r.use_crop_to_border = True, False
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = box
    r.use_overwrite, r.use_placeholder = False, True
    sc.frame_start, sc.frame_end = s, s + n - 1
    r.filepath = os.path.join(out, "f_####")
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    print("LOOP", cooker, W, H, n, "frames", round(time.time() - t0, 1), "s")


def main():
    a = parse()
    for shot, cooker in a.jobs:
        t = time.time()
        {"look": shot_look, "sim": bake, "dark": shot_dark, "light": shot_light, "loop": shot_loop,
         "home": shot_home}[shot](cooker, a)
        print("DONE", shot, cooker, round(time.time() - t, 1), "s")


if __name__ == "__main__":
    main()

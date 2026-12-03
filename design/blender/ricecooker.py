#!/usr/bin/env python3
"""Ricecooker: a rice cooker modelled from primitives, for the website.

The cooker is built at real size (millimetres, written in metres) from lathed profiles: a flared body on a dark
foot, a domed lid hinged at the back with a steam vent, a latch and a fold-flat handle, a smoked control panel
with a button and two lamps, and an inner pot. Open, it holds a mound of cooked rice (a few thousand grains on
a domed surface) under a column of steam (a volume shaded with stretched noise).

Shots:
  object    the closed cooker on transparency with its shadow, in a soft studio, for a page of any colour
  open      the same studio, lid open, rice showing (no steam: it can't be seen on a light page)
  plate     night: the open cooker on a dark counter, backlit steam, warm lights far behind, shallow focus
  glb       the cooker for the browser, lid as its own node pivoting at the hinge (no rice: the page makes it)

  blender -b --python design/blender/ricecooker.py -- object plate          # some shots
  blender -b --python design/blender/ricecooker.py -- plate --preview       # quick pass
  blender -b --python design/blender/ricecooker.py -- plate --samples 512 --px 1600

Raw renders go to --raw (default: the scratch folder given by RICECOOKER_RAW, else ./raw next to this file).
"""
import argparse
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix

MM = 0.001
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = ["object", "open", "plate", "warm", "macro", "glb", "top"]


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("shots", nargs="*")
    p.add_argument("--preview", action="store_true")
    p.add_argument("--samples", type=int, default=0)
    p.add_argument("--px", type=int, default=0, help="long edge in pixels")
    p.add_argument("--raw", default=os.environ.get("RICECOOKER_RAW", os.path.join(HERE, "raw")))
    p.add_argument("--glb", default=os.path.join(HERE, "..", "..", "public", "explore", "ricecooker.glb"))
    p.add_argument("--open", type=float, default=0, help="lid angle in degrees (overrides the shot's)")
    p.add_argument("--save", action="store_true", help="also save the .blend")
    p.add_argument("--exposure", type=float, default=0.0)
    p.add_argument("--strength", type=float, default=0.0, help="steam density (overrides the shot's)")
    p.add_argument("--no-steam", action="store_true", help="leave the steam out (the page draws its own)")
    p.add_argument("--bracket", default="", help="comma-separated exposures to also save, e.g. -2,-1,0")
    a = p.parse_args(argv)
    a.shots = a.shots or ["object", "plate"]
    bad = [s for s in a.shots if s not in SHOTS]
    if bad:
        p.error(f"unknown shot(s) {bad}; choose from {SHOTS}")
    os.makedirs(a.raw, exist_ok=True)
    return a


# --------------------------------------------------------------------------------------------------------------
# Geometry helpers (profiles in mm, as (radius, z))
# --------------------------------------------------------------------------------------------------------------

def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def smooth(me, angle=40):
    me.shade_smooth()
    try:
        me.set_sharp_from_angle(angle=math.radians(angle))
    except AttributeError:
        pass


def mesh_obj(name, bm, mat, angle=40):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(mat)
    smooth(me, angle)
    return link(bpy.data.objects.new(name, me))


def fillet(pts, rads, n=8, closed=True):
    """Round the corners of a 2D polyline. rads[i] is the radius at pts[i] (0 = sharp)."""
    out = []
    N = len(pts)
    for i in range(N):
        px, pz = pts[i]
        r = rads[i]
        if r <= 0 or (not closed and (i == 0 or i == N - 1)):
            out.append((px, pz))
            continue
        ax, az = pts[i - 1]
        cx, cz = pts[(i + 1) % N]
        ux, uz = ax - px, az - pz
        lu = math.hypot(ux, uz); ux /= lu; uz /= lu
        vx, vz = cx - px, cz - pz
        lv = math.hypot(vx, vz); vx /= lv; vz /= lv
        ang = math.acos(max(-1.0, min(1.0, ux * vx + uz * vz)))
        if ang > math.pi - 1e-3 or ang < 1e-3:
            out.append((px, pz))
            continue
        t = min(r / math.tan(ang / 2), 0.49 * lu, 0.49 * lv)
        r = t * math.tan(ang / 2)
        p1 = (px + ux * t, pz + uz * t)
        p2 = (px + vx * t, pz + vz * t)
        bx, bz = ux + vx, uz + vz
        lb = math.hypot(bx, bz); bx /= lb; bz /= lb
        dc = r / math.sin(ang / 2)
        ccx, ccz = px + bx * dc, pz + bz * dc
        a1 = math.atan2(p1[1] - ccz, p1[0] - ccx)
        a2 = math.atan2(p2[1] - ccz, p2[0] - ccx)
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        for k in range(n + 1):
            a = a1 + da * k / n
            out.append((ccx + r * math.cos(a), ccz + r * math.sin(a)))
    return out


def spline(pts, n=6):
    """Catmull-Rom through the points (open), for soft curves like the body's belly and the lid's dome."""
    out = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    out.append(pts[-1])
    return out


SEG = 160      # segments round a full lathe; the browser model uses fewer
FILLET_N = 8   # segments in each rounded corner of a profile


def lathe(name, prof, mat, seg=None, closed=True, rads=None, sweep=None, angle=40, at=(0, 0, 0)):
    """Revolve (radius, z) mm points round the Z axis through `at` (mm). sweep=(a0, a1) degrees revolves part of the
    way and caps both ends (the profile must then be closed). Angles count from +X towards +Y; the front is -Y
    (270 degrees)."""
    seg = seg or SEG
    if rads is not None:
        prof = fillet(prof, rads, closed=closed, n=FILLET_N)
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        if r < 1e-6 and not sweep:
            rings.append([bm.verts.new((at[0] * MM, at[1] * MM, (z + at[2]) * MM))])
            continue
        ring = []
        for i in range(seg + (1 if sweep else 0)):
            t = math.radians(sweep[0] + (sweep[1] - sweep[0]) * i / seg) if sweep else 2 * math.pi * i / seg
            ring.append(bm.verts.new(((at[0] + r * math.cos(t)) * MM, (at[1] + r * math.sin(t)) * MM, (z + at[2]) * MM)))
        rings.append(ring)
    pairs = list(zip(rings, rings[1:]))
    if closed:
        pairs.append((rings[-1], rings[0]))
    for A, B in pairs:
        if len(A) == 1 and len(B) == 1:
            continue
        for i in range(seg):
            j = i + 1 if sweep else (i + 1) % seg
            if len(A) == 1:
                bm.faces.new((A[0], B[i], B[j]))
            elif len(B) == 1:
                bm.faces.new((A[i], A[j], B[0]))
            else:
                bm.faces.new((A[i], A[j], B[j], B[i]))
    if sweep:
        bm.faces.new([r[0] for r in rings])
        bm.faces.new([r[-1] for r in reversed(rings)])
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return mesh_obj(name, bm, mat, angle)


def bevel(obj, width_mm, seg=3, angle=30):
    m = obj.modifiers.new("bevel", "BEVEL")
    m.width = width_mm * MM
    m.segments = seg
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    m.harden_normals = False
    return obj


def sweep_band(name, path, normals, w, t, mat, r=None, n=4):
    """A band of rounded-rectangle section (w across, t thick, in mm) swept along a path (mm points), with the
    section's thickness along the given normals."""
    r = min(r if r is not None else t / 2, t / 2, w / 2)
    # rounded rectangle, counter-clockwise, as (across, thick) offsets
    prof = []
    for cx, cz, a0 in ((w / 2 - r, t / 2 - r, 0), (-w / 2 + r, t / 2 - r, 90), (-w / 2 + r, -t / 2 + r, 180),
                       (w / 2 - r, -t / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            prof.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    bm = bmesh.new()
    rings = []
    P = [Vector(p) for p in path]
    for i, p in enumerate(P):
        tan = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        nrm = Vector(normals[i])
        nrm = (nrm - tan * nrm.dot(tan)).normalized()
        bi = tan.cross(nrm).normalized()
        rings.append([bm.verts.new(tuple((p + bi * u + nrm * v) * MM)) for u, v in prof])
    m = len(prof)
    for A, B in zip(rings, rings[1:]):
        for k in range(m):
            bm.faces.new((A[k], A[(k + 1) % m], B[(k + 1) % m], B[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return mesh_obj(name, bm, mat, 50)


def disc(name, r, h, loc, axis, mat, rads=None, seg=48):
    """A short cylinder (mm) along a unit axis, centred at loc."""
    o = lathe(name, [(0, -h / 2), (r, -h / 2), (r, h / 2), (0, h / 2)], mat, seg=seg,
              rads=rads or [0, min(r, h) * 0.3, min(r, h) * 0.3, 0])
    ax = Vector(axis).normalized()
    o.rotation_euler = Vector((0, 0, 1)).rotation_difference(ax).to_euler()
    o.location = Vector(loc) * MM
    return o


def parent_keep(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


# --------------------------------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------------------------------

def _nodes(m):
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return nt, nt.nodes, nt.links


def principled(name, color, rough, metal=0.0, coat=0.0, coat_rough=0.1, sss=0.0, sss_radius=(1, 1, 1),
               sss_scale=0.001, emit=None, emit_strength=0.0, spec=0.5, ior=1.5):
    m = bpy.data.materials.new(name)
    nt, N, L = _nodes(m)
    b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = tuple(color) + (1,)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["IOR"].default_value = ior
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = sss_radius
        b.inputs["Subsurface Scale"].default_value = sss_scale
    if emit:
        b.inputs["Emission Color"].default_value = tuple(emit) + (1,)
        b.inputs["Emission Strength"].default_value = emit_strength
    out = N.new("ShaderNodeOutputMaterial")
    L.new(b.outputs[0], out.inputs["Surface"])
    m["bsdf"] = b.name
    return m


def palette(night=False):
    shell = (0.86, 0.85, 0.82)
    return {
        # warm white ABS with a light clear coat, like an appliance
        "shell": principled("shell", shell, 0.32, coat=0.35, coat_rough=0.12),
        "foot": principled("foot", (0.11, 0.11, 0.11), 0.55),
        "trim": principled("trim", (0.70, 0.70, 0.69), 0.28, metal=1.0),
        "panel": principled("panel", (0.010, 0.010, 0.011), 0.12, coat=0.45, coat_rough=0.04, spec=0.3),
        "button": principled("button", (0.80, 0.79, 0.76), 0.35, coat=0.2),
        "lamp-warm": principled("lamp-warm", (1.0, 0.55, 0.2), 0.3, emit=(1.0, 0.42, 0.1),
                                emit_strength=6.0 if night else 2.5),
        "lamp-off": principled("lamp-off", (0.05, 0.05, 0.05), 0.2),
        "pot": principled("pot", (0.045, 0.045, 0.048), 0.34, metal=0.35),
        "pot-rim": principled("pot-rim", (0.75, 0.75, 0.74), 0.3, metal=1.0),
        "steel": principled("steel", (0.78, 0.78, 0.77), 0.22, metal=1.0),
        "gasket": principled("gasket", (0.5, 0.5, 0.49), 0.6),
        "vent": principled("vent", (0.80, 0.79, 0.76), 0.4),
        "rice": principled("rice", (0.93, 0.92, 0.88), 0.36, sss=0.55, sss_radius=(1.0, 0.85, 0.6),
                           sss_scale=0.0015, coat=0.6, coat_rough=0.18, ior=1.4),
    }


# --------------------------------------------------------------------------------------------------------------
# The cooker
# --------------------------------------------------------------------------------------------------------------

BODY_R = 126.0
LID_Z = 161.0            # where the lid's rim sits
HINGE = (0.0, 121.0, 166.0)

# The lid's outer dome, (r, z) from the top centre down to its rim.
DOME = spline([(0, 221), (46, 219.2), (82, 212.5), (104, 201.5), (117, 188.5), (123, 175.5), (124.5, 166.5), (124, LID_Z)], n=6)


def dome_z(r):
    """Height of the lid's outer surface at radius r (mm)."""
    for (r0, z0), (r1, z1) in zip(DOME, DOME[1:]):
        if r0 <= r <= r1:
            t = (r - r0) / (r1 - r0) if r1 > r0 else 0
            return z0 + (z1 - z0) * t
    return DOME[-1][1]


def build_cooker(M, with_rice=False):
    parts = []
    # foot: a dark ring that the body flares onto
    parts.append(lathe("foot", [(0, 0), (106, 0), (112, 3), (113, 10), (0, 10)], M["foot"],
                       rads=[0, 2, 2, 0, 0]))
    # body: belly, a shoulder, the top deck and the well the pot sits in
    side = spline([(113, 9), (119, 18), (123.5, 40), (125.6, 72), (BODY_R, 104), (125.4, 136), (123.6, 152), (122, 158.5)], n=5)
    body = [(0, 9)] + side + [(121.2, 160), (104, 160), (103, 152), (101, 60), (0, 60)]
    parts.append(lathe("body", body, M["shell"],
                       rads=[0] + [0] * len(side) + [2.0, 1.2, 1.0, 0, 0], angle=35))
    # a thin bright line where the lid meets the body
    parts.append(lathe("seam", [(121.0, 159.4), (123.3, 159.4), (123.3, 160.8), (121.0, 160.8)], M["trim"],
                       rads=[0, 0.5, 0.5, 0]))

    # inner pot, with its rim resting on the deck
    pot = [(0, 61), (86, 61), (97, 71), (99.2, 157), (107.5, 160.2), (107.5, 162.6), (97.5, 162.6), (96.6, 157), (95.8, 74),
           (86, 64.2), (0, 64.2)]
    parts.append(lathe("pot", pot, M["pot"], rads=[0, 6, 6, 1, 1, 0.8, 0.8, 0.6, 6, 6, 0]))
    # the rim catches light: a thin bright band on top
    parts.append(lathe("pot-rim", [(97.2, 162.4), (107.3, 162.4), (107.3, 162.9), (97.2, 162.9)], M["pot-rim"]))

    # control panel: a curved smoked window on the front, a round button below two lamps
    panel = lathe("panel", [(124.4, 70), (127.4, 70), (127.4, 122), (124.4, 122)], M["panel"],
                  sweep=(270 - 16.5, 270 + 16.5), seg=48)
    bevel(panel, 2.2, seg=4)
    parts.append(panel)
    btn_r = 128.6
    parts.append(disc("button", 10.5, 3.2, (0, -btn_r, 88), (0, -1, 0), M["button"], rads=[0, 1.4, 1.4, 0]))
    for x, mat in ((-15.0, "lamp-warm"), (15.0, "lamp-off")):
        a = math.radians(270) + x / 127.6
        loc = (127.9 * math.cos(a), 127.9 * math.sin(a), 110)
        parts.append(disc(f"lamp{int(x)}", 2.3, 1.2, loc, (math.cos(a), math.sin(a), 0), M[mat], rads=[0, 0.5, 0.5, 0]))

    # ---- lid, built closed and then hinged at the back
    lid_parts = []
    under = [(98, LID_Z + 0.5), (60, LID_Z + 7), (0, LID_Z + 8)]
    lid = [(0, DOME[0][1])] + DOME[1:] + [(118, LID_Z)] + under
    lid_parts.append(lathe("lid", lid, M["shell"], rads=[0] * len(DOME) + [1.2, 2, 0, 0], angle=35))
    # inner lid: a steel plate with a soft gasket round it
    lid_parts.append(lathe("inner-lid", [(0, LID_Z - 1.5), (100, LID_Z - 1.5), (101.5, LID_Z + 0.6), (0, LID_Z + 0.6)],
                           M["steel"], rads=[0, 1.2, 0.6, 0]))
    lid_parts.append(lathe("gasket", [(99.5, LID_Z - 3.2), (106, LID_Z - 3.2), (106, LID_Z + 0.4), (99.5, LID_Z + 0.4)],
                           M["gasket"], rads=[1.5, 1.5, 0, 0]))
    # the inner lid's own small vent and its centre knob
    lid_parts.append(disc("inner-knob", 9, 4, (0, 30, LID_Z - 3), (0, 0, 1), M["steel"], rads=[0, 2, 2, 0]))
    # steam vent on top, toward the back
    vy = 52.0
    vz = dome_z(vy) - 1.5
    lid_parts.append(lathe("vent", [(0, 0), (19, 0), (19, 6.5), (13, 9), (0, 9)], M["vent"],
                           rads=[0, 1.5, 3, 3, 0], at=(0, vy, vz), seg=64))
    lid_parts.append(lathe("vent-hole", [(0, 8.7), (5.5, 8.7), (5.5, 9.4), (0, 9.4)], M["foot"], at=(0, vy, vz), seg=32))
    # latch on the front, across the seam
    latch = lathe("latch", [(121.5, LID_Z - 3), (128.8, LID_Z - 3), (129.6, LID_Z + 13), (121.5, LID_Z + 15)],
                  M["button"], sweep=(270 - 8.5, 270 + 8.5), seg=24)
    bevel(latch, 1.6, seg=3)
    lid_parts.append(latch)
    # fold-flat carry handle: a band lying back over the dome between two pivots on the lid's flanks
    lid_parts += handle(M)

    pivot = bpy.data.objects.new("lid-pivot", None)
    link(pivot)
    pivot.location = Vector(HINGE) * MM
    bpy.context.view_layer.update()
    for o in lid_parts:
        parent_keep(o, pivot)
    # hinge block at the back
    parts.append(bevel(lathe("hinge", [(118, 150), (127.5, 150), (127.5, 168), (118, 168)], M["shell"],
                             sweep=(90 - 13, 90 + 13), seg=24), 2.4))

    rice = make_rice(M) if with_rice else []
    return parts, pivot, lid_parts, rice


def handle(M):
    """The handle lies back at PHI from upright, pivoting on an axis across the lid at (y0, z0)."""
    y0, z0, phi = 18.0, 172.0, math.radians(40)
    up = Vector((0, math.sin(phi), math.cos(phi)))       # out from the pivot axis, in the handle's plane
    path, normals = [], []
    xs = [118 * math.sin(math.pi / 2 * (i / 40 * 2 - 1)) for i in range(41)]
    for x in xs:
        # walk out along `up` until 4.5 mm clear of the dome
        s = 0.0
        while s < 300:
            p = Vector((x, y0, z0)) + up * s
            r = math.hypot(p.x, p.y)
            if r > 124.5 or p.z > dome_z(r) + 4.5:
                break
            s += 0.25
        path.append(Vector((x, y0, z0)) + up * s)
    for i, p in enumerate(path):
        r = max(1e-3, math.hypot(p.x, p.y))
        e = 0.5
        dz = (dome_z(min(r + e, 124.4)) - dome_z(max(r - e, 0))) / (2 * e)
        n = Vector((-dz * p.x / r, -dz * p.y / r, 1)).normalized()
        normals.append(n)
    band = sweep_band("handle", path, normals, 17, 6.0, M["button"])
    bosses = []
    for sx in (-1, 1):
        x = sx * 117.5
        bosses.append(disc(f"handle-boss{sx}", 9, 6, (x, y0 + 4, z0 + 6), (1, 0, 0), M["button"], rads=[0, 2, 2, 0]))
    return [band] + bosses


def make_rice(M, count=4400, seed=7):
    """A domed bed of rice in the pot, scattered with grains."""
    rnd = random.Random(seed)
    R = 95.0
    bm = bmesh.new()
    rings = 28
    seg = 96
    verts = []
    top = bm.verts.new((0, 0, 0))

    def height(r, t):
        base = 141.0 + 9.0 * (1 - (r / R) ** 2) ** 0.8
        wob = 1.4 * math.sin(3 * t + r * 0.07) * math.sin(r * 0.11) + 0.8 * math.sin(5 * t - r * 0.05)
        return base + wob * (r / R)

    top.co = (0, 0, height(0, 0) * MM)
    for i in range(1, rings + 1):
        r = R * i / rings
        ring = [bm.verts.new((r * math.cos(2 * math.pi * k / seg) * MM, r * math.sin(2 * math.pi * k / seg) * MM,
                              height(r, 2 * math.pi * k / seg) * MM)) for k in range(seg)]
        verts.append(ring)
    for k in range(seg):
        bm.faces.new((top, verts[0][k], verts[0][(k + 1) % seg]))
    for A, B in zip(verts, verts[1:]):
        for k in range(seg):
            bm.faces.new((A[k], B[k], B[(k + 1) % seg], A[(k + 1) % seg]))
    # turn the rim down into the pot wall so no gap shows
    edge = [bm.verts.new((96.2 * math.cos(2 * math.pi * k / seg) * MM, 96.2 * math.sin(2 * math.pi * k / seg) * MM,
                          136 * MM)) for k in range(seg)]
    for k in range(seg):
        bm.faces.new((verts[-1][k], edge[k], edge[(k + 1) % seg], verts[-1][(k + 1) % seg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bed = mesh_obj("rice-bed", bm, M["rice"], 60)

    # one grain: a plump, slightly bent ellipsoid
    gb = bmesh.new()
    bmesh.ops.create_uvsphere(gb, u_segments=12, v_segments=8, radius=1.0)
    for v in gb.verts:
        x, y, z = v.co
        bend = 0.18 * (x * x)
        v.co = (x * 3.7 * MM, y * 1.7 * MM, (z * 1.45 + bend) * MM)
    grain = mesh_obj("grain", gb, M["rice"], 80)
    grain.location = (0, 0, -10)   # out of every shot; only its instances show

    ps = bed.modifiers.new("grains", "PARTICLE_SYSTEM").particle_system
    s = ps.settings
    s.type = "HAIR"
    s.use_advanced_hair = True
    s.count = count
    s.hair_length = 1.0   # instance size is multiplied by the hair length
    s.emit_from = "FACE"
    s.use_emit_random = True
    s.use_even_distribution = True
    s.distribution = "RAND"
    s.render_type = "OBJECT"
    s.instance_object = grain
    s.particle_size = 1.0
    s.size_random = 0.3
    s.use_rotations = True
    s.rotation_mode = "NOR"
    s.rotation_factor_random = 0.85
    s.phase_factor_random = 2.0
    s.use_rotation_instance = True
    ps.seed = seed
    bed.show_instancer_for_render = True
    bed.show_instancer_for_viewport = True
    return [bed, grain]


# --------------------------------------------------------------------------------------------------------------
# Steam
# --------------------------------------------------------------------------------------------------------------

def steam(strength=9.0, height=0.5, seed=0.0, origin=(0.0, -0.01, 0.145), base=0.085, widen=0.36, lean=-0.04,
          threads=0.7, box=0.34, sway=0.10):
    """Steam rising from a point (m): a soft haze of stretched, warped noise with thin curling threads through it
    (ridged noise), fading in just above the source, widening and thinning as it rises. base is the plume's
    radius at the source and widen how much it grows per metre of height."""
    ox, oy, z0 = origin
    bpy.ops.mesh.primitive_cube_add(size=1)
    dom = bpy.context.active_object
    dom.name = "steam"
    dom.scale = (box, box, height)
    dom.location = (ox, oy, z0 + height / 2)
    m = bpy.data.materials.new("steam")
    nt, N, L = _nodes(m)

    def op(kind, a, b=None, c=None):
        n = N.new("ShaderNodeMath")
        n.operation = kind
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def smooth(v, a, b):
        n = N.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        n.inputs["From Min"].default_value = a
        n.inputs["From Max"].default_value = b
        L.new(v, n.inputs["Value"])
        return n.outputs[0]

    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep.inputs[0])
    h = op("SUBTRACT", sep.outputs["Z"], z0)                      # height above the source (m)
    # the plume wanders: its axis drifts sideways by slow noise along the height, more the higher it gets
    def wander(w):
        hv = N.new("ShaderNodeCombineXYZ")
        L.new(h, hv.inputs["Z"])
        n = N.new("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        n.inputs["Scale"].default_value = 5.0
        n.inputs["Detail"].default_value = 1.0
        n.inputs["W"].default_value = seed + w
        L.new(hv.outputs[0], n.inputs["Vector"])
        return op("MULTIPLY", op("SUBTRACT", n.outputs["Fac"], 0.5), op("MULTIPLY", h, sway / max(height, 1e-3) * 2.0))
    dx = op("SUBTRACT", op("SUBTRACT", op("SUBTRACT", sep.outputs["X"], ox), op("MULTIPLY", h, lean)), wander(11.0))
    dy = op("SUBTRACT", op("SUBTRACT", sep.outputs["Y"], oy), wander(23.0))
    rad = op("SQRT", op("ADD", op("MULTIPLY", dx, dx), op("MULTIPLY", dy, dy)))
    width = op("MULTIPLY_ADD", h, widen, base)
    radial = smooth(op("DIVIDE", rad, width), 1.0, 0.3)
    fin = smooth(h, 0.0, 0.012)
    fout = smooth(h, height * 0.8, height * 0.12)

    # local coordinates from the source, so the noise doesn't depend on where the plume is
    local = N.new("ShaderNodeCombineXYZ")
    L.new(dx, local.inputs["X"]); L.new(dy, local.inputs["Y"]); L.new(h, local.inputs["Z"])
    sc = N.new("ShaderNodeMapping")
    sc.inputs["Scale"].default_value = (1.0, 1.0, 0.45)
    L.new(local.outputs[0], sc.inputs["Vector"])
    warp = N.new("ShaderNodeTexNoise"); warp.noise_dimensions = "4D"
    warp.inputs["Scale"].default_value = 4.0; warp.inputs["Detail"].default_value = 1.5
    warp.inputs["W"].default_value = seed
    L.new(sc.outputs[0], warp.inputs["Vector"])
    wsub = N.new("ShaderNodeVectorMath"); wsub.operation = "SUBTRACT"
    wsub.inputs[1].default_value = (0.5, 0.5, 0.5)
    L.new(warp.outputs["Color"], wsub.inputs[0])
    wsc = N.new("ShaderNodeVectorMath"); wsc.operation = "SCALE"; wsc.inputs["Scale"].default_value = 0.10
    L.new(wsub.outputs[0], wsc.inputs[0])
    wadd = N.new("ShaderNodeVectorMath"); wadd.operation = "ADD"
    L.new(sc.outputs[0], wadd.inputs[0]); L.new(wsc.outputs[0], wadd.inputs[1])
    # haze
    noise = N.new("ShaderNodeTexNoise"); noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 11.0
    noise.inputs["Detail"].default_value = 3.5
    noise.inputs["Roughness"].default_value = 0.5
    noise.inputs["Distortion"].default_value = 0.2
    noise.inputs["W"].default_value = seed + 3.1
    L.new(wadd.outputs[0], noise.inputs["Vector"])
    haze = smooth(noise.outputs["Fac"], 0.50, 0.76)
    # threads: ridged noise, stretched upward much more, on the same warp
    st = N.new("ShaderNodeMapping")
    st.inputs["Scale"].default_value = (3.2, 3.2, 0.7)
    L.new(wadd.outputs[0], st.inputs["Vector"])
    tn = N.new("ShaderNodeTexNoise"); tn.noise_dimensions = "4D"
    tn.inputs["Scale"].default_value = 9.0
    tn.inputs["Detail"].default_value = 2.0
    tn.inputs["Roughness"].default_value = 0.45
    tn.inputs["W"].default_value = seed + 7.7
    L.new(st.outputs[0], tn.inputs["Vector"])
    ridge = op("SUBTRACT", 1.0, op("ABSOLUTE", op("MULTIPLY_ADD", tn.outputs["Fac"], 2.0, -1.0)))
    thr = op("MULTIPLY", op("POWER", ridge, 7.0), smooth(noise.outputs["Fac"], 0.36, 0.6))
    body = op("ADD", op("MULTIPLY", haze, 1.0 - 0.5 * threads), op("MULTIPLY", thr, 1.6 * threads))
    d = op("MULTIPLY", op("MULTIPLY", op("MULTIPLY", body, radial), op("MULTIPLY", fin, fout)), strength)
    vol = N.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.95, 0.95, 0.95, 1)
    vol.inputs["Anisotropy"].default_value = 0.55
    L.new(d, vol.inputs["Density"])
    out = N.new("ShaderNodeOutputMaterial")
    L.new(vol.outputs[0], out.inputs["Volume"])
    dom.data.materials.append(m)
    dom.visible_shadow = False
    return dom


# --------------------------------------------------------------------------------------------------------------
# Render setup
# --------------------------------------------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render(w, h, samples, transparent):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        gpu = False
        for d in prefs.devices:
            d.use = d.type != "CPU"
            gpu |= d.use
        sc.cycles.device = "GPU" if gpu else "CPU"
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.01
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 12
    sc.cycles.volume_bounces = 2
    sc.cycles.transparent_max_bounces = 16
    sc.cycles.blur_glossy = 0.5
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.filter_size = 1.3
    im = sc.render.image_settings
    im.file_format = "PNG"
    im.color_mode = "RGBA" if transparent else "RGB"
    im.color_depth = "16"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"


def direction(az, el):
    a, e = math.radians(az), math.radians(el)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, az, el, dist, size, energy, target, color=(1, 1, 1), size_y=None, spread=180.0, only=None):
    """A rectangular light at azimuth/elevation (degrees) and distance from the target, aimed at it. only: the
    objects it lights (Cycles light linking); everything else ignores it."""
    li = bpy.data.lights.new(name, "AREA")
    li.energy = energy
    li.shape = "RECTANGLE"
    li.size = size
    li.size_y = size_y or size
    li.color = color
    li.spread = math.radians(spread)
    o = link(bpy.data.objects.new(name, li))
    o.location = Vector(target) + direction(az, el) * dist
    aim(o, target)
    if only:
        coll = bpy.data.collections.new(name + "-receivers")
        for r in only:
            coll.objects.link(r)
        o.light_linking.receiver_collection = coll
        o.light_linking.blocker_collection = coll
    return o


def camera(az, el, dist, target, lens, fstop=None, focus=None, shift=(0, 0)):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_fit = "AUTO"
    cd.sensor_width = 36
    cd.shift_x, cd.shift_y = shift
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 0
        cd.dof.focus_distance = focus
    o = link(bpy.data.objects.new("cam", cd))
    o.location = Vector(target) + direction(az, el) * dist
    aim(o, target)
    bpy.context.scene.camera = o
    return o


def studio_world(strength=1.0, warm=(1.0, 0.99, 0.97), diffuse=0.25):
    """A soft cyc for reflections: bright above, a darker band at the horizon, a grey floor. It lights diffuse
    surfaces at a fraction of its strength, so the lights, not the sky, model the shell."""
    w = bpy.data.worlds.new("studio")
    bpy.context.scene.world = w
    nt, N, L = _nodes(w)
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs[0])
    mr = N.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -1
    mr.inputs["From Max"].default_value = 1
    L.new(sep.outputs["Z"], mr.inputs["Value"])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "EASE"
    stops = [(0.0, 0.45), (0.42, 0.36), (0.48, 0.10), (0.53, 0.12), (0.64, 0.6), (1.0, 1.0)]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], tuple(c * stops[0][1] for c in warm) + (1,)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], tuple(c * stops[-1][1] for c in warm) + (1,)
    for p, v in stops[1:-1]:
        e = cr.elements.new(p)
        e.color = tuple(c * v for c in warm) + (1,)
    L.new(mr.outputs[0], ramp.inputs[0])
    bg = N.new("ShaderNodeBackground")
    lp = N.new("ShaderNodeLightPath")
    mix = N.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"  # strength * (1 - (1 - diffuse) * is_diffuse)
    L.new(lp.outputs["Is Diffuse Ray"], mix.inputs[0])
    mix.inputs[1].default_value = -(1 - diffuse) * strength
    mix.inputs[2].default_value = strength
    L.new(mix.outputs[0], bg.inputs["Strength"])
    L.new(ramp.outputs[0], bg.inputs["Color"])
    out = N.new("ShaderNodeOutputWorld")
    L.new(bg.outputs[0], out.inputs["Surface"])


def dark_world(color=(0.006, 0.005, 0.004), strength=1.0):
    w = bpy.data.worlds.new("night")
    bpy.context.scene.world = w
    nt, N, L = _nodes(w)
    bg = N.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = tuple(color) + (1,)
    bg.inputs["Strength"].default_value = strength
    out = N.new("ShaderNodeOutputWorld")
    L.new(bg.outputs[0], out.inputs["Surface"])


def shadow_floor(size=4.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    f = bpy.context.active_object
    f.name = "floor"
    f.is_shadow_catcher = True
    return f


def counter():
    """A dark, oiled wood counter: long grain in warm browns, a soft sheen. It ends not far behind the cooker,
    so the room beyond is dark."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.02, -0.02))
    f = bpy.context.active_object
    f.scale = (3.0, 0.9, 0.04)
    f.name = "counter"
    bev = f.modifiers.new("bevel", "BEVEL")
    bev.width = 0.004
    bev.segments = 3
    m = bpy.data.materials.new("counter")
    nt, N, L = _nodes(m)
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 0.08, 1.0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    wave = N.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 3.0
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 3.0
    L.new(mp.outputs[0], wave.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.026, 0.016, 0.010, 1)
    ramp.color_ramp.elements[1].color = (0.060, 0.036, 0.022, 1)
    L.new(wave.outputs["Fac"], ramp.inputs[0])
    b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Coat Weight"].default_value = 0.25
    b.inputs["Coat Roughness"].default_value = 0.2
    L.new(ramp.outputs[0], b.inputs["Base Color"])
    out = N.new("ShaderNodeOutputMaterial")
    L.new(b.outputs[0], out.inputs["Surface"])
    f.data.materials.append(m)
    return f


def wall():
    """A wall far behind, barely lit, so the dark has some depth."""
    bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 2.6, 2), rotation=(math.radians(90), 0, 0))
    w = bpy.context.active_object
    w.name = "wall"
    w.data.materials.append(principled("wall", (0.05, 0.042, 0.036), 0.9))
    return w


def bokeh(cam, target, seed=3, n=26, depth=(1.3, 2.4), spread=0.55, rise=(-0.02, 0.5)):
    """Small warm lamps far behind the subject, placed in the camera's view, to blur into discs."""
    rnd = random.Random(seed)
    mats = [principled(f"glow{i}", (1, 1, 1), 0.5, emit=c, emit_strength=s) for i, (c, s) in
            enumerate([((1.0, 0.62, 0.30), 30), ((1.0, 0.75, 0.48), 22), ((1.0, 0.50, 0.22), 26)])]
    target = Vector(target)
    fwd = (target - cam.location).normalized()
    fwd.z = 0
    fwd.normalize()
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    out = []
    for i in range(n):
        d = rnd.uniform(*depth)
        p = target + fwd * d + right * rnd.uniform(-spread, spread) * (1 + d) + Vector((0, 0, rnd.uniform(*rise)))
        p.z = max(p.z, 0.05)
        r = rnd.uniform(0.007, 0.015)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=p, segments=12, ring_count=8)
        o = bpy.context.active_object
        o.name = f"bokeh{i}"
        o.data.materials.append(mats[i % len(mats)])
        o.visible_shadow = False
        out.append(o)
    return out


def set_lid(pivot, deg):
    pivot.rotation_euler = (-math.radians(deg), 0, 0)
    bpy.context.view_layer.update()


BRACKET = []   # extra exposures to save from each render, for choosing one without rendering again


def render(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("wrote", path)
    base = sc.view_settings.exposure
    for e in BRACKET:
        sc.view_settings.exposure = e
        out = path.replace(".png", f"_ev{e:+.1f}.png")
        bpy.data.images["Render Result"].save_render(out, scene=sc)
        print("wrote", out)
    sc.view_settings.exposure = base


# --------------------------------------------------------------------------------------------------------------
# Shots
# --------------------------------------------------------------------------------------------------------------

def shot_object(a, opened=False):
    clear_scene()
    M = palette()
    parts, pivot, lid, rice = build_cooker(M, with_rice=opened)
    set_lid(pivot, a.open or (78 if opened else 0))
    shadow_floor()
    studio_world(0.8, diffuse=0.12)
    px = a.px or (900 if a.preview else 2000)
    setup_render(px, px, a.samples or (48 if a.preview else 384), transparent=True)
    tgt = (0, 0, 0.115 if not opened else 0.14)
    camera(-32, 17 if not opened else 26, 1.18 if not opened else 1.3, tgt, 85)
    T = Vector(tgt)
    area("key", -64, 38, 1.4, 1.0, 70, T, size_y=0.7, color=(1.0, 0.97, 0.93))
    area("fill", 62, 10, 1.6, 1.4, 4, T, color=(0.95, 0.97, 1.0))
    area("rim", 150, 30, 1.4, 1.6, 55, T, size_y=0.4)
    area("top", 0, 85, 1.2, 1.0, 8, T)
    bpy.context.scene.view_settings.exposure = a.exposure
    render(os.path.join(a.raw, "open.png" if opened else "object.png"))


def shot_top(a):
    """Straight down into the open cooker: a circle of rice in a dark ring, for a square crop."""
    clear_scene()
    M = palette()
    parts, pivot, lid, rice = build_cooker(M, with_rice=True)
    for o in lid:
        o.hide_render = True
    shadow_floor()
    studio_world(0.9)
    px = a.px or (900 if a.preview else 1800)
    setup_render(px, px, a.samples or (48 if a.preview else 256), transparent=True)
    camera(0, 89.9, 0.9, (0, 0, 0.14), 85, fstop=2.0, focus=0.9 - 0.004)
    T = Vector((0, 0, 0.14))
    area("key", -40, 55, 1.2, 0.9, 200, T)
    area("fill", 120, 40, 1.3, 1.2, 60, T)
    render(os.path.join(a.raw, "top.png"))


def shot_plate(a):
    clear_scene()
    M = palette(night=True)
    parts, pivot, lid, rice = build_cooker(M, with_rice=True)
    set_lid(pivot, a.open or 92)
    counter()
    wall()
    plume = steam(strength=a.strength or 4.5, threads=0.85, sway=0.08)
    dark_world()
    w = a.px * 4 // 5 if a.px else (720 if a.preview else 1600)
    h = a.px or (900 if a.preview else 2000)
    setup_render(w, h, a.samples or (64 if a.preview else 512), transparent=False)
    tgt = Vector((0, 0.0, 0.22))
    cam = camera(-46, 12, 1.12, tgt, 70, fstop=2.4, focus=0)
    bokeh(cam, tgt)
    focus_pt = Vector((0, -0.06, 0.15))
    cam.data.dof.focus_distance = (cam.location - focus_pt).length
    night_lights(plume, rice)
    bpy.context.scene.view_settings.exposure = a.exposure
    render(os.path.join(a.raw, "plate.png"))


WARM = (1.0, 0.78, 0.55)


def night_lights(steam_obj, rice, k=1.0):
    T = Vector((0, 0, 0.16))
    S = Vector((0, 0, 0.30))
    # the steam's light: two lamps behind and to either side of the open lid, aimed through the plume, lighting
    # nothing but the steam
    area("back-l", -118, 46, 0.8, 0.3, 120 * k, S, color=WARM, size_y=0.2, only=[steam_obj])
    area("back-r", 122, 50, 0.8, 0.3, 140 * k, S, color=WARM, size_y=0.2, only=[steam_obj])
    # a low warm key from the front left, like a lamp across the counter
    area("key", -62, 22, 1.1, 0.5, 7 * k, T, color=(1.0, 0.82, 0.62), spread=40)
    # a faint cool fill from the right, so the white shell keeps its shape
    area("fill", 70, 10, 1.3, 1.0, 2 * k, T, color=(0.75, 0.82, 1.0), spread=50)
    # a lamp over the counter, out of frame, for the rice's top (and only the rice)
    area("top", -10, 70, 0.9, 0.3, 5 * k, T, color=WARM, spread=40, only=rice)
    # an edge light from behind on the right, for the shell's outline against the dark
    area("rim", 150, 18, 1.0, 0.6, 9 * k, T, color=WARM, size_y=0.3, spread=40)


def shot_warm(a):
    """Night, the cooker closed and keeping warm: the amber lamp on, a thread of steam from the vent, the
    kitchen beyond soft."""
    clear_scene()
    M = palette(night=True)
    parts, pivot, lid, rice = build_cooker(M, with_rice=False)
    counter()
    wall()
    vy = 52.0
    vent_top = (dome_z(vy) - 1.5 + 9.4) * MM
    plume = steam(strength=a.strength or 13.0, height=0.36, seed=5.0, origin=(0.0, vy * MM, vent_top), base=0.005,
                  widen=0.26, lean=0.05, threads=0.9, box=0.24, sway=0.09)
    if a.no_steam:
        plume.hide_render = True
    dark_world()
    w = a.px * 4 // 5 if a.px else (720 if a.preview else 1600)
    h = a.px or (900 if a.preview else 2000)
    setup_render(w, h, a.samples or (64 if a.preview else 512), transparent=False)
    tgt = Vector((0, 0.0, 0.23))
    cam = camera(-38, 9, 1.15, tgt, 75, fstop=2.2, focus=0)
    bokeh(cam, tgt, seed=5)
    focus_pt = Vector((0, -0.125, 0.12))
    cam.data.dof.focus_distance = (cam.location - focus_pt).length
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    v = world_to_camera_view(bpy.context.scene, cam, Vector((0, vy * MM, vent_top)))
    print(f"VENT at x={v.x:.4f} y={1 - v.y:.4f} of the frame (from the top left)")
    T = Vector((0, 0, 0.13))
    S = Vector((0, vy * MM, vent_top + 0.12))
    area("back-l", -140, 30, 0.7, 0.25, 40, S, color=WARM, size_y=0.18, only=[plume])
    area("back-r", 150, 34, 0.7, 0.25, 46, S, color=WARM, size_y=0.18, only=[plume])
    area("key", -70, 24, 1.1, 0.5, 7, T, color=(1.0, 0.82, 0.62), spread=40)
    area("fill", 70, 10, 1.3, 1.0, 1.5, T, color=(0.75, 0.82, 1.0), spread=50)
    area("rim", 155, 16, 1.0, 0.6, 10, T, color=WARM, size_y=0.3, spread=40)
    area("top", -20, 75, 0.9, 0.4, 2.5, T, color=WARM, spread=40)
    # the keep-warm lamp's glow on the counter and the shell just under it
    a15 = math.radians(270) - 15.0 / 127.6
    glow = bpy.data.lights.new("lamp-glow", "POINT")
    glow.energy = 0.06
    glow.color = (1.0, 0.45, 0.12)
    glow.shadow_soft_size = 0.002
    go = link(bpy.data.objects.new("lamp-glow", glow))
    go.location = (0.1305 * math.cos(a15), 0.1305 * math.sin(a15), 0.110)
    bpy.context.scene.view_settings.exposure = a.exposure
    render(os.path.join(a.raw, "warm-clear.png" if a.no_steam else "warm.png"))


def shot_macro(a):
    """Close on the rice: the near grains sharp, the pot's far rim, the open lid and the lamps beyond all soft,
    and steam lifting through the light."""
    clear_scene()
    M = palette(night=True)
    parts, pivot, lid, rice = build_cooker(M, with_rice=True)
    for o in lid:
        o.hide_render = True
    counter()
    wall()
    plume = steam(strength=12.0, height=0.45, seed=2.0)
    dark_world()
    w = a.px or (960 if a.preview else 2400)
    h = w * 2 // 3
    setup_render(w, h, a.samples or (64 if a.preview else 512), transparent=False)
    tgt = Vector((0.0, 0.03, 0.172))
    cam = camera(-14, 20, 0.50, tgt, 85, fstop=2.2, focus=0)
    bokeh(cam, tgt, seed=11, n=34, depth=(1.0, 2.2), spread=0.3, rise=(0.0, 0.3))
    focus_pt = Vector((0.0, -0.03, 0.150))
    cam.data.dof.focus_distance = (cam.location - focus_pt).length
    R = Vector((0, 0.01, 0.15))
    S = Vector((0, 0, 0.28))
    # steam: lamps behind either side, through the plume toward the camera, lighting only the steam
    area("back-l", -128, 40, 0.8, 0.3, 110, S, color=WARM, size_y=0.2, only=[plume])
    area("back-r", 132, 44, 0.8, 0.3, 120, S, color=WARM, size_y=0.2, only=[plume])
    # rice: a low lamp straight behind grazes the grains, lighting their backs and leaving their fronts in shade
    area("graze", 178, 30, 0.55, 0.22, 6, R, color=WARM, size_y=0.12, spread=60, only=rice)
    # a soft top light so the bed doesn't go black, and a whisper of fill from the camera's side
    area("top", -25, 68, 0.8, 0.4, 1.6, R, color=(1.0, 0.9, 0.78), spread=50)
    area("fill", -20, 12, 1.0, 0.8, 0.35, R, color=(0.85, 0.88, 1.0), spread=60)
    bpy.context.scene.view_settings.exposure = a.exposure
    render(os.path.join(a.raw, "macro.png"))


def shot_glb(a):
    global SEG, FILLET_N
    SEG, FILLET_N = 72, 4
    clear_scene()
    M = palette()
    parts, pivot, lid, rice = build_cooker(M, with_rice=False)
    pivot.name = "lid-hinge"
    for o in parts + lid:
        o.select_set(True)
    pivot.select_set(True)
    os.makedirs(os.path.dirname(os.path.abspath(a.glb)), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(a.glb), export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_normals=True, export_materials="EXPORT",
                              export_draco_mesh_compression_enable=False)
    print("wrote", os.path.abspath(a.glb))


def main():
    global BRACKET
    a = parse()
    BRACKET = [float(x) for x in a.bracket.split(",") if x.strip()]
    for s in a.shots:
        if s == "object":
            shot_object(a)
        elif s == "open":
            shot_object(a, opened=True)
        elif s == "plate":
            shot_plate(a)
        elif s == "top":
            shot_top(a)
        elif s == "macro":
            shot_macro(a)
        elif s == "warm":
            shot_warm(a)
        elif s == "glb":
            shot_glb(a)
        if a.save:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a.raw, f"{s}.blend"))


if __name__ == "__main__":  # Blender runs scripts as __main__; cookers.py imports the helpers
    main()

"""The interactive home shot. Units are mm until the light rig and camera.
blender -b -P design/blender/hinge.py -- --out design/blender/raw
node design/blender/pack.mjs design/blender/raw
Use --frames 0,20 --px 800 --samples 8 for proofs.
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import cookers as c
import ricecooker as rc
from cookers import MM, Frame, Surf, lathe, oval, plate, principled, rrect
from grains import steamed_rice

LAST = 20
Z = 148
FRONT = -math.pi / 2
FONT = Path("/System/Library/Fonts/Supplemental")


def level_seam(profile):
    return [*profile[:7], (profile[7][0], Z), *profile[8:]]


L = c.Loft(c.F_SIDE, level_seam(c.F_FRONT), level_seam(c.F_BACK), n=2.27)
fp = Frame(L.at(L.u_at_z(FRONT, 103), FRONT), L.normal(L.u_at_z(FRONT, 103), FRONT))
# A shallow fascia leaves a broad strip of shell below the display.
fp.V *= 0.896
marks = {}
moving = []


def shell(m):
    """Split through the bottom of the groove and return both lips into the well."""
    v, f = c.loft_mesh(L, 1 / 12, 256, [(7, 1.1, 1.3, 3), (3.42, 0.46, 0.85, 1.5)])
    for lid in (False, True):
        bm = bmesh.new()
        verts = [bm.verts.new(p * MM) if (p.z > Z) == lid else None for p in v]
        for face in f:
            if all(verts[i] is not None for i in face):
                bm.faces.new([verts[i] for i in face])
        boundary = [e for e in bm.edges if e.is_boundary]
        lip = (Z + (1 if lid else -1)) * MM
        for e in boundary:
            for p in e.verts:
                p.co.z = lip
        ring = bmesh.ops.extrude_edge_only(bm, edges=boundary)
        for p in ring['geom']:
            if isinstance(p, bmesh.types.BMVert):
                xy = p.co.xy.normalized() * (103 if lid else 101) * MM
                p.co = (xy.x, xy.y, lip)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        obj = rc.mesh_obj('dome' if lid else 'body', bm, m['shell'], 42)
        if lid:
            moving.append(obj)
    sv, sf = c.loft_mesh(L, 1 / 12, 256)
    smooth = c.tree_of(sv, sf)
    for side, phi in ((1, 0.0), (-1, math.pi)):
        u = L.u_at_z(phi, 138)
        side_frame = Frame(L.at(u, phi), L.normal(u, phi))
        plate('slot', Surf(smooth), side_frame, rrect(88, 8, 4), 0.4, m['slot'], at=(4 * side, 0))
        rc.disc('pivot', 8, 9, (131 * side, -29, 121), (side, 0, 0), m['shell'])
    # The bail folds back from two low pivots on the sides.
    for obj in c.bail(L, m['shell']):
        obj.scale.y *= 1.18
        obj.location.y = obj.location.y * 1.18 - 0.026
        obj.location.z -= 0.011
    for side in (-1, 1):
        c.slab('paddle rest', (0.012, 0.022, 0.007), (side * 0.128, 0.05, 0.075), m['shell'], 2)
        c.slab('paddle hook', (0.005, 0.022, 0.012), (side * 0.133, 0.05, 0.078), m['shell'], 2)
    for x, y in ((-70, -85), (70, -85), (-66, 72), (66, 72)):
        lathe('foot', [(0, 0), (10, 0), (13.5, 3), (14, 24), (0, 24)], m['foot'], rads=[0, 2, 3, 0, 0], at=(x, y, 0))
    c.slab('joint', (0.114, 0.034, 0.026), (0, 0.13, 0.14), m['shell'], 7)
    for x in (-42, 42):
        rc.disc('hinge', 9, 28, (x, 134, 150), (1, 0, 0), m['shell'])
    return smooth


def place(s, fr, x, y):
    loc = (fr.o + fr.U * x + fr.V * y + fr.N * 120) * MM
    return s.cast(loc, -fr.N)[0] if s.trees else (fr.o + fr.U * x + fr.V * y) * MM


def ink(s, fr, text, x, y, w, h, mat, font='Arial Narrow Bold', lift=0.19):
    # Fit each line to the pad, then conform the letters to its curved surface.
    curve = bpy.data.curves.new(text, 'FONT')
    path = FONT / (font + '.ttf')
    if path.exists():
        curve.font = bpy.data.fonts.load(str(path), check_existing=True)
    curve.body = text
    curve.resolution_u = 4
    tmp = rc.link(bpy.data.objects.new('type', curve))
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(tmp.evaluated_get(deps))
    bpy.data.objects.remove(tmp, do_unlink=True)
    vs = mesh.vertices
    for k, size in [(0, w), (1, h)]:
        lo, hi = min(p.co[k] for p in vs), max(p.co[k] for p in vs)
        for p in vs:
            p.co[k] = (p.co[k] - (hi + lo) * 0.5) * size / (hi - lo)
    for p in vs:
        p.co = place(s, fr, x + p.co.x, y + p.co.y) + fr.N * (lift * MM)
    mesh.update()
    mesh.materials.append(mat)
    return rc.link(bpy.data.objects.new(text, mesh))


def controls(tree, m):
    s = Surf(tree)
    black = m['ink']

    def pad(name, x, y, outline, key, h=0.28, edge=None):
        return plate(name, s, fp, outline, h, m[key], edge=edge, at=(x, y))

    def label(t, x, y, w, h, col=black, font='Arial Narrow Bold'):
        ink(s, fp, t, x, y, w, h, col, font)

    # A single pearl insert follows the molded lower shell. The key wells
    # and the LCD all sit inside the same seam.
    pad('seam', 0, -5.5, oval(191, 81, 3.7, 240), 'reveal', 0.32)
    pad('fascia', 0, -5.5, oval(189, 79.6, 3.7, 240), 'face', 0.72, 0.72)
    pad('glass rim', 0, 9, rrect(78, 41, 9), 'rim', 1.2, 1.15)
    pad('gasket', 0, 9, rrect(74.4, 37.6, 7.4), 'lcd-edge', 0.23)
    pad('glass', 0, 9, rrect(72.6, 36, 6.7), 'screen', 0.22)

    def project_key(name, x, y, w, h):
        # Hit areas use the actual slope and foreshortening at each key.
        # Sampling both axes also lets the LCD follow the curved glass.
        marks[name] = [place(s, fp, x + u * w / 2, y + v * h / 2) for v in (1, 0, -1) for u in (-1, -0.5, 0, 0.5, 1)]

    project_key('screen', 0, 9, 72, 36)

    def key(name, x, y, w, h, mat, radius):
        pad(name + ' well', x, y, rrect(w + 1.8, h + 1.8, radius + 0.9), 'reveal', 0.34)
        pad(name, x, y, rrect(w, h, radius), mat, 2.05, 1.95)
        project_key(name, x, y, w, h)

    for name, x, color, text, width in [
        ('warm', -64, 'cream', 'WARM', 18.4),
        ('cook', 64, 'pink', 'COOK', 19.4),
    ]:
        key(name, x, 9, 34, 33, color, 15.8)
        label(text, x, 6, width, 5.25, font='Arial Bold')
        pad(name + ' lamp', x, 17, oval(3.7, 3.7), 'led-off', 0.28)
        marks[name + 'LED'] = place(s, fp, x, 17)
    for name, x, width, text, size in [
        ('reset', -64, 25, 'RESET', 15.6),
        ('timer', -33, 27, 'TIMER', 14.4),
        ('down', -7, 16, '−', 7.2),
        ('up', 15, 16, '+', 7.2),
        ('pre', 39, 24, 'RINSED', 17.5),
        ('menu', 66, 22, 'MENU', 14.4),
    ]:
        key(name, x, -23.8, width, 15.6, 'key', 7.7)
        if name in ('down', 'up'):
            pad('minus', x, -23.8, rrect(7, 1.35, 0.6), 'ink', 0.12)
            if name == 'up':
                pad('plus', x, -23.8, rrect(1.35, 7, 0.6), 'ink', 0.12)
        else:
            label(text, x + (2 if name == 'timer' else 0), -23.8, size, 3.95, font='Arial Bold')
    pad('timer lamp', -41, -23.8, oval(2.75, 2.75), 'led-off', 0.25)
    marks['timerLED'] = place(s, fp, -41, -23.8)
    top = (L.at(7, FRONT) - fp.o).dot(fp.V) / fp.V.length_squared
    for key, w, h, depth in [('gap', 74, 16.5, 1.55), ('shell', 71, 15.4, 4.3)]:
        trapezoid = c.rounded_poly(
            [(-w / 2, h / 2), (-w * 0.405, -h / 2), (w * 0.405, -h / 2), (w / 2, h / 2)], 4.6, 168
        )
        pad('latch', 0, top - 8.9, trapezoid, key, depth, min(depth, 2.8))
    project_key('catch', 0, top - 8.9, 66, 14)
    vent = Surf(tree)
    hit = vent.cast(Vector((0, 0.046, 0.35)), Vector((0, 0, -1)))
    vt = Frame(hit[0] / MM, hit[2], right=(1, 0, 0))
    for w, h, z, y, name in [
        (66, 46, 0.3, 0, 'slot'),
        (64, 44, 1.8, 0, 'shell'),
        (32, 10, 0.25, 4, 'pearl'),
        (22, 4, 0.15, 4, 'vent'),
    ]:
        moving.append(plate('vent', vent, vt, oval(w, h, 2.4), z, m[name], at=(0, y)))
    marks['vent'] = place(vent, vt, 0, 4)


def pan_graphics(m):
    # Print the measurement scales inside the curved pan, toward the back.
    vv, ff = [], []
    for j in range(129):
        a = math.pi * j / 128
        for z in (80, 146):
            vv.append(Vector((94 * math.cos(a), 94 * math.sin(a), z)))
        if j:
            ff.append([2 * j - 2, 2 * j, 2 * j + 1, 2 * j - 1])
    s = Surf(c.tree_of(vv, ff))
    for a, lines in [
        (1.43, ['WHITE', 'RICE', 'MIXED RICE']),
        (1.77, ['BROWN', 'RICE']),
        (2.10, ['SUSHI', 'RICE']),
    ]:
        v = Vector((math.cos(a), math.sin(a), 0))
        fr = Frame(v * 94 + Vector((0, 0, 140)), -v)
        for j, text in enumerate(lines):
            ink(s, fr, text, -2, -j * 4, min(len(text) * 2.55, 19), 3.15, m['key'])
        for j in range(4):
            y = -14 - 5.4 * j
            ink(s, fr, str(5 - j), -5, y, 2.8, 3.7, m['key'])
            plate('mark', s, fr, rrect(7, 0.64, 0.2), 0.16, m['key'], at=(1, y))
        plate('scale', s, fr, rrect(0.64, 20, 0.3), 0.16, m['key'], at=(4.4, -23.7))
    rng = random.Random(10)
    for i in range(135):
        a = rng.uniform(0.3, 2.87)
        d = rng.uniform(0.19, 0.79)
        v = Vector((math.cos(a), math.sin(a), 0))
        rc.disc('moisture', d, d * 0.65, v * 93.8 + Vector((0, 0, rng.uniform(108, 144))), -v, m['bead'], seg=12)


def interior(m):
    lathe('well', [(99, 137), (108, 140), (108, 146.9), (100, 146.9)], m['slot'], rads=[1, 1, 1, 1])
    lathe(
        'pan',
        [(0, 40), (99, 40), (99, 148), (104, 148), (104, 150), (96, 150), (94, 145), (94, 45), (0, 45)],
        m['pot'],
        rads=[0, 22, 1, 0.6, 0.7, 1.2, 1, 22, 0],
    )
    lathe('edge', [(103.5, 148.3), (104.2, 147), (104.4, 149.6), (103, 149.6)], m['pot-rim'])
    for side in (-1, 1):
        # Stay-cool grips are attached to the inner pan. The inside edge
        # hugs the metal rim, with a little more width near the ends.
        bm = bmesh.new()
        ends = []
        for i in range(33):
            y = 39 * (i / 16 - 1)
            inner = math.sqrt(102.1**2 - y**2)
            outer = 119.5 - 0.0019 * y**2
            section = [
                bm.verts.new(Vector((side * x, y, z)) * MM)
                for x, z in [(inner, 146.5), (outer, 146.5), (outer, 151.8), (inner, 151.8)]
            ]
            if i in (0, 32):
                bm.faces.new(section)
            if i:
                for k in range(4):
                    bm.faces.new([ends[k-1], ends[k], section[k], section[k-1]])
            ends = section
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        rc.bevel(rc.mesh_obj('pan grip', bm, m['pearl']), 1.9, seg=6)
    grains = steamed_rice()
    pan_graphics(m)
    rc.area(
        'pan bounce',
        -68,
        48,
        0.65,
        0.4,
        6.3,
        Vector((0, 0, 0.12)),
        color=(1, 0.93, 0.83),
        only=[grains, bpy.data.objects['bed']],
    )
    marks['bowl'] = Vector((0, 0, 0.124))

    def ring(name, prof, mat, **kwargs):
        moving.append(lathe(name, prof, m[mat], **kwargs))

    ring('liner', [(0, 156), (95, 154), (101, 149), (105, 149.1), (105, 153), (0, 171)], 'pearl')
    ring('seal', [(88, 151), (93, 147), (99, 146.5), (101, 153), (88, 155)], 'gasket', rads=[1, 1, 1.5, 1, 1])
    ring('lip', [(87, 150), (89, 148.5), (91, 148.5), (91, 152), (86, 153)], 'steel', rads=[1, 0.6, 0.9, 1, 1])
    ring('lid plate', [(0, 151), (86, 151), (89, 150), (89, 155), (0, 155)], 'aluminum')
    ring('boss', [(0, 148), (16, 148), (23, 151.5), (0, 152)], 'aluminum', rads=[0, 3, 3, 0], at=(0, 36, 0))
    ring('exit', [(0, 147.9), (3.2, 147.9), (4.4, 149), (0, 149)], 'vent', at=(0, 36, 0))
    ring('reinforcement', [(3, 148.1), (3.6, 147.6), (4, 147.6), (5, 148.1)], 'steel', at=(0, 36, 0))
    ring('channel', [(91, 149), (93, 148), (95, 147.5), (95, 149)], 'slot')
    # Line the opening with darker silicone under the metal rolled edge.
    ring('seal rim', [(94, 148), (95, 146.9), (96, 147), (96, 149)], 'gasket')
    # Etched instructions and the retaining clips on the removable inner lid.
    face = Frame((0, 0, 151), (0, 0, -1), right=(1, 0, 0))
    for text, y, width in [
        ('WASH AFTER EVERY USE', 72, 46),
    ]:
        moving.append(ink(Surf(), face, text, 0, y, width, 3, m['face'], lift=0.22))
    for side in (-1, 1):
        x = side * 0.055
        moving.append(c.slab('hinge support', (0.018, 0.032, 0.012), (x, 0.108, 0.151), m['pearl'], 3))
        for radius, mat, z in [(4.3, 'slot', 144.8), (3.45, 'steel', 144.2)]:
            moving.append(rc.disc('screw', radius, 1, (x / MM, 110, z), (0, 0, -1), m[mat]))
        for k in (0, 1):
            moving.append(
                c.slab(
                    'cross',
                    (0.004, 0.001, 0.0004) if k else (0.001, 0.004, 0.0004),
                    (x, 0.11, 0.1436),
                    m['gap'],
                    0.12,
                )
            )
        ring(
            'lid tab',
            [(99, 145), (108, 146), (110, 150), (98, 150)],
            'shell',
            sweep=(210, 263) if side < 0 else (277, 330),
            seg=72,
            rads=[1, 1, 1, 1],
        )
    moving.append(c.slab('hook', (0.032, 0.012, 0.011), (0, -0.114, 0.147), m['shell'], 2))
    c.slab('recess', (0.035, 0.009, 0.002), (0, -0.116, 0.147), m['slot'], 1)
    for x in (-44, 44):
        moving.append(c.slab('tabs', (0.021, 0.013, 0.009), (x * MM, -0.079, 0.15), m['shell'], 3))
    # Beads of condensation on the hot liner.
    rng = random.Random(7)
    for i in range(145):
        r = rng.uniform(8, 86)
        a = rng.uniform(0, math.tau)
        x, y = r * math.cos(a), r * math.sin(a)
        radius = rng.uniform(0.32, 1.35)
        ring(
            'dew',
            [
                (0, 0),
                (0.5 * radius, 0.06 * radius),
                (0.82 * radius, 0.25 * radius),
                (radius, 0.62 * radius),
                (0.9 * radius, 1.4 * radius),
                (0, 1.5 * radius),
            ],
            'dew',
            seg=10,
            at=(x, y, 150.98 - radius),
        )
    # Shallow pressed dimples with a broad shoulder to catch the window.
    for j, r in enumerate(range(1, 84, 11)):
        n = round(math.tau * r / 11)
        for k in range(n):
            a = math.tau * (k + 0.5 * (j % 2)) / n
            x, y = r * math.cos(a), r * math.sin(a)
            if math.hypot(x, y - 36) < 27 or (y < -58 and abs(x) < 40):
                continue
            ring(
                'press',
                [(0, 150.77), (1.4, 150.79), (2.8, 150.89), (4.2, 150.98), (5, 151.03)],
                'aluminum',
                seg=16,
                at=(x, y, 0),
                closed=False,
            )


def scene(px, samples):
    rc.clear_scene()
    m = {
        **rc.palette(),
        **c.fuzzy_mats(),
        'pot': principled('teflon', (0.056, 0.064, 0.075), 0.45, metal=0.38),
        'gasket': c.plastic('seal', (0.28, 0.30, 0.32), 0.56),
        'shell': c.plastic('porcelain', (0.888, 0.872, 0.83), 0.27, coat=0.43, coat_rough=0.145),
        'pearl': principled('pearl', (0.69, 0.705, 0.72), 0.23, metal=0.25, coat=0.55, coat_rough=0.065),
        'screen': principled(
            'glass',
            (0.19, 0.235, 0.115),
            0.18,
            coat=0.64,
            coat_rough=0.09,
            emit=(0.39, 0.48, 0.18),
            emit_strength=0.18,
        ),
        'ink': principled('ink', (0.038, 0.033, 0.026), 0.45, spec=0.16),
        'bead': principled('bead', (0.09, 0.105, 0.116), 0.08, coat=1.0),
        'dew': c.glass_mat('water', 0.025),
        'aluminum': principled('aluminum', (0.275, 0.295, 0.32), 0.465, metal=0.88),
    }
    m['pink'] = c.plastic('apricot', (0.97, 0.367, 0.205), 0.30, coat=0.36, coat_rough=0.16)
    m['cream'] = c.plastic('custard', (0.99, 0.765, 0.36), 0.33, coat=0.28)
    m['face'] = principled('inlay', (0.635, 0.619, 0.579), 0.37, metal=0.22, coat=0.24)
    m['reveal'] = c.plastic('shadow', (0.237, 0.216, 0.19), 0.44)
    m['rim'] = principled('bevel', (0.42, 0.39, 0.325), 0.33, metal=0.47)
    m['key'] = c.plastic('ivory', (0.95, 0.92, 0.87), 0.31, coat=0.32)
    # Slight mold texture on ABS, more visible in a reflected softbox.
    for key, strength, scale in [
        ('shell', 0.08, 240),
        ('aluminum', 0.13, 520),
        ('pearl', 0.09, 270),
        ('face', 0.07, 430),
        ('pot', 0.14, 310),
    ]:
        mat = m[key]
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = 3
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = strength
        bump.inputs['Distance'].default_value = 0.000075
        links.new(noise.outputs['Fac'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], nodes[mat['bsdf']].inputs['Normal'])
    tree = shell(m)
    controls(tree, m)
    interior(m)
    pivot = rc.link(bpy.data.objects.new('hinge axis', None))
    pivot.location = (0, 0.134, 0.151)
    bpy.context.view_layer.update()
    for obj in moving:
        rc.parent_keep(obj, pivot)
    sc = bpy.context.scene
    rc.setup_render(px, px, samples, transparent=True)
    sc.cycles.max_bounces = 6
    sc.cycles.adaptive_threshold = 0.014
    sc.render.use_persistent_data = True
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = 0.095
    rc.camera(17.5, 21, 1.40, (0, 0, 0.18), 93, shift=(0.142, 0.032))
    c.world((0.81, 0.875, 1), 0.23, diffuse=0.64)
    floor = rc.shadow_floor()
    floor.data.materials.append(principled('counter', (0.59, 0.58, 0.565), 0.57))
    target = Vector((0, 0, 0.16))
    # Negative fill and window reflections in glossy plastic and steel.
    for az, el, w, h, power in [
        (-119, 34, 1.28, 0.32, 12),
        (129, 15, 0.13, 0.77, 3),
        (-35, 9, 0.16, 0.54, 1.1),
        (-46, 9, 0.12, 0.54, 2.3),
        (7, 12, 0.16, 0.68, 1.1),
    ]:
        strip = rc.area('reflection', az, el, 1.24, w, power, target, size_y=h)
        strip.visible_diffuse = False
    for az in (-96, 97, 21):
        card = c.plane(
            'flag',
            (0.95, 1.05),
            target + rc.direction(az, 10) * 0.99,
            (0, 0, 0),
            principled('flag', (0.08, 0.075, 0.068), 0.9),
        )
        card.rotation_euler = (target - card.location).to_track_quat('Z', 'Y').to_euler()
        card.visible_camera = card.visible_shadow = card.visible_diffuse = False
    rc.area('window', -66, 42, 1.56, 1.38, 44, target, size_y=1.64, color=(1, 0.976, 0.947))
    rc.area('rim', 164, 50, 1.45, 1.06, 14, target, size_y=0.7, color=(0.88, 0.94, 1))
    rc.area('bounce', 46, 27, 1.35, 1.56, 7.7, target, color=(1, 0.94, 0.88))
    bpy.context.view_layer.update()
    return sc, pivot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--frames', default=','.join(map(str, [0, LAST, *range(1, LAST)])))
    parser.add_argument('--px', type=int, default=2280)
    parser.add_argument('--samples', type=int, default=80)
    a = parser.parse_args(sys.argv[sys.argv.index('--') + 1 :])
    a.out.mkdir(parents=True, exist_ok=True)
    sc, pivot = scene(a.px, a.samples)

    def project(p):
        if isinstance(p, list):
            return [project(q) for q in p]
        q = world_to_camera_view(sc, sc.camera, p)
        return [round(q.x * 1000, 2), round((1 - q.y) * 1000, 2)]

    (a.out / 'marks.json').write_text(json.dumps({k: project(p) for k, p in marks.items()}, indent=2) + '\n')
    for i in map(int, a.frames.split(',')):
        rc.set_lid(pivot, i / LAST * 101)
        moving_frame = i not in (0, LAST)
        # Keep the projection pixel-aligned between the stills and the swing.
        sc.render.resolution_percentage = 50 if moving_frame else 100
        sc.cycles.samples = max(8, a.samples // 5) if moving_frame else a.samples
        rc.render(str(a.out / f'{i}.png'))


if __name__ == '__main__':
    main()

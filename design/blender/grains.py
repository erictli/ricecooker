"""Steamed short-grain rice, in mm. Freshly cooked, before fluffing."""

import bpy
import numpy as np
import ricecooker as rc


def mesh(name, xyz, faces, material):
    data = bpy.data.meshes.new(name)
    data.from_pydata((xyz * rc.MM).tolist(), [], faces.tolist())
    data.update()
    data.shade_smooth()
    data.materials.append(material)
    return rc.link(bpy.data.objects.new(name, data))


def steamed_rice():
    rng = np.random.default_rng(32)

    def material(name, tint):
        # Swollen starch diffuses light across a spoonful of grains.
        return rc.principled(
            name, tint, 0.59, spec=0.115, ior=1.33,
            sss=0.74, sss_radius=(1.0, 0.91, 0.8), sss_scale=0.00285,
            emit=(1.0, 0.94, 0.84), emit_strength=0.121,
        )

    white = material('starch', (0.985, 0.946, 0.823))
    warm = material('kernel', (0.935, 0.877, 0.736))
    bright = material('pearl grain', (0.993, 0.987, 0.941))

    # The rice is still undisturbed. Keep a shallow crown and leave
    # scattered depressions where steam escaped between clusters.
    vents = np.random.default_rng(81)
    holes = []
    for _ in range(24):
        x, y = vents.uniform(-84, 84, 2)
        if x * x + y * y < 82**2:
            holes.append((x, y, vents.uniform(3.3, 5.5), vents.uniform(4, 7)))

    def height(x, y):
        r2 = (x * x + y * y) / 93**2
        h = 111.8 - 1.2 * r2 - 0.9 * r2**4
        for cx, cy, radius, depth in holes:
            h -= depth * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / radius**2)
        # Broad undulations from expansion, with much smaller variations
        # across grains. No furrows or peaks from a rice paddle.
        h += 0.43 * (np.sin(0.107 * x + 0.062 * y) + np.sin(0.041 * x - 0.129 * y + 2))
        h += 0.28 * np.sin(0.21 * x - 0.16 * y) + 0.27 * np.cos(0.32 * y + 0.118 * x)
        return h

    # An opaque, softly scattering bed underneath the loose upper layers.
    r, a = np.mgrid[0:95:72j, 0 : 2 * np.pi : 224j]
    x, y = r * np.cos(a), r * np.sin(a)
    v = np.stack([x, y, height(x, y) - 3.6], axis=-1)
    idx = np.arange(x.size).reshape(x.shape)[:-1, :-1].flatten()
    faces = idx[:, None] + np.array([0, x.shape[1], x.shape[1] + 1, 1])
    mesh('bed', v.reshape(-1, 3), faces, white)

    # Grains stick together in small clusters that follow the contours of the bed.
    # Jittered lower layer fills the crevices between loose clumps.
    bx, by = np.mgrid[-93:94:3.4, -93:94:3.4]
    keep = bx**2 + by**2 < 93**2
    bx, by = bx[keep], by[keep]
    base = bx.size
    count = base + 3520
    radius = 93 * np.sqrt(rng.random(count - base))
    phi = rng.uniform(-np.pi, np.pi, count - base)
    x = np.r_[bx + rng.normal(0, 0.65, base), radius * np.cos(phi)]
    y = np.r_[by + rng.normal(0, 0.65, base), radius * np.sin(phi)]
    h = height(x, y)
    theta = 2.4 * np.sin(x * 0.064 + y * 0.057) + 1.6 * np.sin(y * 0.165 - x * 0.017) + rng.normal(0, 0.48, count)
    # Grains settle in the plane of the rice, with a slight lateral bias
    # so fewer of them present their short ends to the low camera.
    theta -= 0.27 * np.sin(2 * (theta - 0.3))
    ct, st = np.cos(theta), np.sin(theta)
    dh = (height(x + ct, y + st) - height(x - ct, y - st)) / 2
    angle = np.arctan(dh) * 0.8 + rng.normal(0, 0.137, count)
    ca, sa = np.cos(angle), np.sin(angle)
    u = np.stack([ct * ca, st * ca, sa], axis=1)
    v = np.stack([-st, ct, np.zeros(count)], axis=1)
    w = np.cross(u, v)
    loose = 0.5 + 0.5 * np.sin(x * 0.17 - y * 0.22) * np.cos(0.18 * y)
    lift = rng.normal(0, 0.17 + loose * 0.31, count)
    lift[:base] = rng.normal(-2.65, 0.5, base)
    centers = np.stack([x, y, h + lift], axis=1)
    lengths = rng.uniform(3.15, 4.16, (count, 1))
    widths = rng.uniform(1.04, 1.36, (count, 1))
    bend = rng.uniform(-0.32, 0.3, (count, 1))
    n, m = 11, 10
    long, lat = np.meshgrid(np.linspace(0, np.pi, n + 1)[1:-1], np.arange(m) * 2 * np.pi / m, indexing='ij')
    lx, ly = np.cos(long.ravel()), np.sin(long.ravel()) ** 0.99
    # Soft irregular ends and an occasional split in the starchy surface.
    seam = rng.uniform(-np.pi, np.pi, (count, 1))
    fold = np.maximum(0, np.cos(lat.ravel() - seam)) ** 10
    girth = widths * ly * (1 - rng.uniform(0.075, 0.4, (count, 1)) * fold)
    girth *= 1 + 0.085 * np.sin(7 * lx + seam) + 0.065 * np.cos(3 * lat.ravel() + seam)
    a = lx * lengths
    b = girth * np.cos(lat.ravel()) * (1 + 0.1 * lx) + 0.37 * (1 - lx * lx)
    c = girth * np.sin(lat.ravel()) * 0.8 + bend * lx * lx
    coords = centers[:, None] + a[:, :, None] * u[:, None] + b[:, :, None] * v[:, None] + c[:, :, None] * w[:, None]
    end = centers + bend * w
    coords = np.concatenate([coords, (end + lengths * u)[:, None], (end - lengths * u)[:, None]], axis=1)
    size = coords.shape[1]
    tris = []
    for j in range(m):
        k = (j + 1) % m
        tris.extend([[size - 2, j, k], [size - 1, size - 2 - m + k, size - 2 - m + j]])
        for i in range(n - 2):
            p, q = i * m + j, i * m + k
            tris.extend([[p, p + m, q + m], [q + m, q, p]])
    faces = np.array(tris) + np.arange(count)[:, None, None] * size
    grains = mesh('rice', coords.reshape(-1, 3), faces.reshape(-1, 3), white)
    grains.data.materials.append(warm)
    grains.data.materials.append(bright)
    colors = rng.choice(3, count, p=(0.53, 0.105, 0.365)).astype(np.int32)
    grains.data.polygons.foreach_set('material_index', np.repeat(colors, len(tris)))
    return grains

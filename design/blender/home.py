#!/usr/bin/env python3
"""Legacy static shot. For the current interactive cooker use hinge.py and pack.mjs.
Make the home page's picture from cookers.py's home shot: the cooker and its shadow on a transparent ground,
which the page lays on its own flat colour (the page draws the steam, live, over the vent).

  blender -b -P design/blender/cookers.py -- home fuzzy --raw <dir>
  python3 design/blender/home.py <dir>/home_fuzzy [--out public/home/cooker.webp]

The shadow is the scene divided by the same scene without the cooker, in brightness: the room's own light, the
wall's bounce and the counter's grain are in both and cancel, so what is left is only what the cooker does to the
counter, and the page is darkened by as much as the counter was. The cooker is laid over it, its edges from its
outline. Cropped to what is there, and prints what src/app/page.tsx needs to place it, and the border to render
next time (HOME_BORDER in cookers.py). Needs Pillow, numpy and scipy.
"""
import argparse
import json
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)
SOFT = 1.5        # px: smooths the shadow, which is soft anyway, so the render's last grain doesn't show on the page
# Darkening much below KNEE is the far edge of the window light's penumbra, too faint to read as shadow, and the
# render's last grain: it eases out to nothing below it (smoothly: no line where it stops), the rest is kept.
KNEE = 0.03
SEEN = 0.01      # the crop takes in the shadow where it darkens the page by more than this; the edge fade, the rest
MARGIN = 0.03     # round what is there, as a share of the day frame's width
EDGE = 0.06       # the shadow fades out over this much at the crop's top and sides, as a share of its width


def load(path, mode):
    return np.asarray(Image.open(path).convert(mode)).astype(np.float32) / 255


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("base", help="the renders' common path, e.g. <dir>/home_fuzzy")
    p.add_argument("--out", default=os.path.join(HERE, "..", "..", "public", "home", "cooker.webp"))
    p.add_argument("--quality", type=int, default=88)
    a = p.parse_args()
    info = json.load(open(a.base + ".json"))
    scene = load(a.base + "_scene.png", "RGB")
    bare = load(a.base + "_bare.png", "RGB")
    cover = load(a.base + "_cover.png", "RGBA")[..., 3]
    h, w = cover.shape

    # how much of the counter's light is left at each pixel, from the two renders where the counter shows
    ground = cover < 0.002
    ratio = np.clip((scene @ LUM) / np.maximum(bare @ LUM, 1e-4), 0, 1)
    # and under the cooker's edges, filled in from round about
    wgt = gaussian_filter(ground.astype(np.float32), 6)
    filled = gaussian_filter(np.where(ground, ratio, 0), 6) / np.maximum(wgt, 1e-6)
    ratio = np.where(ground, ratio, np.clip(filled, 0, 1))
    d = np.clip(1 - gaussian_filter(ratio, SOFT), 0, 1)
    shade = np.where(d < 2 * KNEE, d * d / (4 * KNEE), d - KNEE) / (1 - KNEE)

    # the cooker, as it stands over the counter: its colour times its cover, the counter behind its edges taken out
    behind = bare * (ratio * (1 - cover))[..., None]
    cooker = np.where(cover[..., None] > 0, np.clip(scene - behind, 0, 1), 0)   # its colour times its cover

    # crop to what is there, with room round it; the bottom stays where it is if the shadow runs off it
    day_w, day_h = info["day"]
    alpha = cover + shade * (1 - cover)
    ys, xs = np.nonzero((cover > 1 / 255) | (shade > SEEN))
    m = round(MARGIN * day_w)
    x0, x1 = max(xs.min() - m, 0), min(xs.max() + 1 + m, w)
    y0, y1 = max(ys.min() - m, 0), min(ys.max() + 1 + m, h)
    sl = np.s_[y0:y1, x0:x1]
    cover, shade, cooker = cover[sl], shade[sl], cooker[sl]
    ch, cw = cover.shape
    # the shadow eases out before the top and sides, so nothing of it stops at an edge
    e = EDGE * cw
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    fade = smoothstep(np.minimum.reduce([xx / e, (cw - 1 - xx) / e, yy / e]))
    shade = shade * fade

    alpha = cover + shade * (1 - cover)
    colour = cooker / np.maximum(alpha, 1e-6)[..., None]
    rng = np.random.default_rng(0)
    # the colour dithered against banding; not the alpha, kept smooth (it is stored losslessly, and noise in it
    # would make the file several times the size)
    rgba = np.dstack([colour * 255 + rng.uniform(-0.5, 0.5, (ch, cw, 3)), alpha * 255])
    rgba = np.clip(np.round(rgba), 0, 255).astype(np.uint8)
    rgba[..., :3][rgba[..., 3] == 0] = 0
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(a.out, quality=a.quality, method=6, alpha_quality=100)

    # where things are, for the page
    bx0, bx1, by0, by1 = info["border"]
    fw, fh = info["frame"]
    ox, oy = round(bx0 * fw), round((1 - by1) * fh)       # the render's top left corner in the whole frame
    left, top = ox + x0, oy + y0                         # the crop's, likewise
    vx, vy = info["vent"]
    vent = ((vx * fw - left) / cw, 1 - (((1 - vy) * fh) - top) / ch)
    print(f"{a.out}: {cw}x{ch}, {os.path.getsize(a.out) // 1024} KB")
    print(f"  width   {cw / day_w:.4f} of the day frame's width")
    print(f"  aspect  {cw / ch:.4f}")
    print(f"  middle  {(fw / 2 - left) / cw:.4f} of the way across (the day frame's middle)")
    print(f"  vent    [{vent[0]:.4f}, {vent[1]:.4f}] (from the left, from the bottom)")
    print(f"  dayH    {day_h / ch:.4f} of its height (the day frame's height)")
    pad = 0.02
    print("  HOME_BORDER = (%.3f, %.3f, %.3f, %.3f)" % (
        max(left / fw - pad, 0), min((left + cw) / fw + pad, 1),
        max(1 - (top + ch) / fh - pad, 0), min(1 - top / fh + pad, 1)))


if __name__ == "__main__":
    main()

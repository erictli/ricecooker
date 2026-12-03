#!/usr/bin/env python3
"""The app icons for the home page's "ourselves" card, from the apps' own repos (checked out side by side with this
one, or pass their paths):

  python3 design/app-icons.py [--scratch ../scratch] [--collar ../collar]

Scratch's is its Mac icon, trimmed to its rounded square. Collar's is built as iOS draws its Icon Composer file:
the artwork on the icon's light fill, square (the page rounds it, as iOS masks it). Written small, as WebP, to
public/apps/. Needs Pillow and numpy.
"""
import argparse
import json
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = 120   # px: 40 on the page, at 3x


def save(im, name):
    out = os.path.join(HERE, "..", "public", "apps", f"{name}.webp")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im.resize((SIZE, SIZE), Image.LANCZOS).save(out, quality=90, method=6)
    print(out, os.path.getsize(out), "bytes")


def scratch(repo):
    im = Image.open(os.path.join(repo, "src-tauri", "icons", "icon.png")).convert("RGBA")
    a = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(a > 8)
    save(im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)), "scratch")


def collar(repo):
    icon = os.path.join(repo, "Collar", "AppIcon.icon")
    spec = json.load(open(os.path.join(icon, "icon.json")))
    fill = next(f["value"]["solid"] for f in spec["fill-specializations"] if "appearance" not in f)
    rgb = tuple(round(float(v) * 255) for v in fill.split(":")[1].split(",")[:3])
    layer = Image.open(os.path.join(icon, "Assets", "collar-light.png")).convert("RGBA")
    tile = Image.new("RGBA", layer.size, rgb + (255,))
    tile.alpha_composite(layer)
    save(tile, "collar")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scratch", default=os.path.join(HERE, "..", "..", "scratch"))
    p.add_argument("--collar", default=os.path.join(HERE, "..", "..", "collar"))
    a = p.parse_args()
    scratch(a.scratch)
    collar(a.collar)


if __name__ == "__main__":
    main()

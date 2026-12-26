#!/usr/bin/env python3
"""The coach's kettlebell, still, for a browser that can't draw it in 3D (src/app/collar/live/bell.ts), from the art in
Collar's repo (beside this one, or pass its path):

  python3 design/collar-art.py [--collar ../collar]

Written to public/collar/coach.webp. Needs Pillow. The page's other pictures come from collar-devices.mjs.
"""
import argparse
import os

from PIL import Image, ImageChops, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))

p = argparse.ArgumentParser()
p.add_argument("--collar", default=os.path.join(HERE, "..", "..", "collar"))
art = os.path.join(p.parse_args().collar, "Packages/CollarLab/Sources/LabKit/Resources")

# The app's matte render (CoachAvatar.swift: its box on the 100-point grid, a shade greyer when large) with its eyes,
# framed as bell.ts frames the 3D one.
unit, left, top = 6, -2, -3.6
out = Image.new("RGBA", (104 * unit, 101 * unit))
at = lambda x, y: (round((x - left) * unit), round((y - top) * unit))
render = Image.open(os.path.join(art, "coach-bell-matte-dark.png")).convert("RGBA")
render = ImageChops.multiply(render, Image.new("RGBA", render.size, (209, 209, 209, 255)))
render = render.resize((round(84.77 * unit), round(100.01 * unit)), Image.LANCZOS)
out.alpha_composite(render, at(7.62, -1.68))
draw = ImageDraw.Draw(out)
for x in (38, 62):
    draw.rounded_rectangle([*at(x - 5, 60.9), *at(x + 5, 74.9)], radius=5 * unit, fill=(22, 23, 26, 255))
    draw.ellipse([*at(x - 0.8, 62.9), *at(x + 2.8, 66.5)], fill=(238, 238, 240, 255))
out.save(os.path.join(HERE, "..", "public", "collar", "coach.webp"), quality=84, method=6)

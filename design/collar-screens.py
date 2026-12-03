#!/usr/bin/env python3
"""The pictures for Collar's page (/collar), from Collar's repo (checked out beside this one, or pass its path):

  python3 design/collar-screens.py [--collar ../collar]

The pages are dark (owner, 3 Dec 2026), so everything is the app's dark appearance: screenshots from Collar's
Design/screens; the share posters as the app renders them, from Design/share; the Lock Screen cropped to its Live
Activity; and the app icon as iOS draws its Icon Composer file in dark, the artwork on the icon's dark fill, square
(the page rounds it). Written as WebP to public/collar/. Needs Pillow.
"""
import argparse
import json
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "public", "collar")

# name on the page: its file in Collar's Design folder
SCREENS = {
    "workout": "screens/blog/after/resting-dark.png",
    "plan": "screens/blog/after/plantab-dark.png",
    "lift": "screens/blog/after/liftpage-dark.png",
    "detail": "screens/round-strava/posted/detail-dark.png",
    "coach": "screens/round-changes/final-chat-dark.png",
    "changes": "screens/round-changes/final-open-dark.png",
}
POSTERS = {
    "poster-figures": "share/three/figures-portrait-dark.png",
    "poster-lifts": "share/three/lifts-portrait-dark.png",
    "poster-body": "share/three/body-portrait-dark.png",
}
LOCK = "screens/round-lockcheck/ring-lock.png"
# The Live Activity and some wallpaper round it, in the screenshot's pixels (1206 × 2622): left, top, right, bottom.
LOCK_CROP = (0, 1790, 1206, 2320)

SCREEN_W = 804  # px: two thirds of the screenshot, sharp at 3x up to 268 px wide on the page
POSTER_W = 720
ICON = 192  # px: 64 on the page, at 3x


def save(im, name, width=None):
    os.makedirs(OUT, exist_ok=True)
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    out = os.path.join(OUT, f"{name}.webp")
    im.convert("RGB").save(out, quality=82, method=6)
    print(f"{name}.webp", im.size, os.path.getsize(out), "bytes")


def icon(repo):
    path = os.path.join(repo, "Collar", "AppIcon.icon")
    spec = json.load(open(os.path.join(path, "icon.json")))
    fill = next(f["value"]["solid"] for f in spec["fill-specializations"] if f.get("appearance") == "dark")
    rgb = tuple(round(float(v) * 255) for v in fill.split(":")[1].split(",")[:3])
    layer = Image.open(os.path.join(path, "Assets", "collar-dark.png")).convert("RGBA")
    tile = Image.new("RGBA", layer.size, rgb + (255,))
    tile.alpha_composite(layer)
    save(tile.resize((ICON, ICON), Image.LANCZOS), "icon")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--collar", default=os.path.join(HERE, "..", "..", "collar"))
    a = p.parse_args()
    design = os.path.join(a.collar, "Design")
    for name, src in SCREENS.items():
        save(Image.open(os.path.join(design, src)), name, SCREEN_W)
    for name, src in POSTERS.items():
        save(Image.open(os.path.join(design, src)), name, POSTER_W)
    save(Image.open(os.path.join(design, LOCK)).crop(LOCK_CROP), "lock", SCREEN_W)
    icon(a.collar)


if __name__ == "__main__":
    main()

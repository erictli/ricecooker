#!/usr/bin/env python3
"""The site's own icons, to match src/app/icon.svg (a white dot edged in grey):

  python3 design/site-icons.py

favicon.ico   for browsers that don't take the SVG, and search results: 16, 32 and 48 px, on transparency
apple-icon    for a phone's home screen: the dot, without its edge, on the page's grey, 180 px

Written to src/app/, where Next puts them in the page's head. Needs Pillow.
"""
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "src", "app")
SS = 16                    # supersampling
EDGE = (220, 220, 220)     # icon.svg's stroke
PAGE = (230, 230, 230)     # the page's grey, #e6e6e6


def favicon(px):
    """The dot as icon.svg draws it: 80% of the tile, its edge 1.6/32 of it."""
    big = px * SS
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, r, w = big / 2, 0.4 * big, 1.6 / 32 * big
    d.ellipse((c - r, c - r, c + r, c + r), fill=EDGE + (255,))
    d.ellipse((c - r + w, c - r + w, c + r - w, c + r - w), fill=(255, 255, 255, 255))
    return im.resize((px, px), Image.LANCZOS)


def apple_icon(px=180):
    """Half the tile across, as ericli.io's is, on the page's grey (the phone rounds the corners)."""
    big = px * SS
    im = Image.new("RGB", (big, big), PAGE)
    c, r = big / 2, 0.25 * big
    ImageDraw.Draw(im).ellipse((c - r, c - r, c + r, c + r), fill=(255, 255, 255))
    return im.resize((px, px), Image.LANCZOS)


def main():
    ico = os.path.join(APP, "favicon.ico")
    favicon(48).save(ico, sizes=[(16, 16), (32, 32), (48, 48)], append_images=[favicon(16), favicon(32)])
    apple = os.path.join(APP, "apple-icon.png")
    apple_icon().save(apple, optimize=True)
    for f in (ico, apple):
        print(os.path.relpath(f), os.path.getsize(f), "bytes")


if __name__ == "__main__":
    main()

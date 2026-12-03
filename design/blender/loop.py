#!/usr/bin/env python3
"""Put the loop frames from cookers.py (`loop fuzzy`) together into a video of the day scene (the home page
used it before it drew its steam live; see home.py).

  python3 design/blender/loop.py --raw <folder the loop was rendered into> --out <folder> [--cooker fuzzy]

Each frame's patch of steam is laid over the plate (the room without steam), feathered at its edges. The frame is
faded into one flat grey at its sides and top, in an oval round the cooker; not at the bottom, which sits on the
bottom of the page. The last frames are crossfaded over the first, so the end runs back into the start. Written as
an H.264 MP4 tagged sRGB, so browsers show it in the same colours as the page round it, plus the first frame as a
JPEG poster. Prints the page colour for page.tsx. Needs Pillow, numpy and ffmpeg.
"""
import argparse
import glob
import os
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
FEATHER = 24      # px, inside the steam patch's edge
# The fade: an oval centred on the cooker's middle (CY of the way down), none below that line; nothing changes
# inside INNER of the way out to the frame's edge, and it is all page colour by OUTER (a CSS mask on the page
# takes the last few percent, to hide a browser showing the video a shade off).
CY, INNER, OUTER, N = 0.62, 0.6, 0.94, 2.2


def load(path):
    return np.asarray(Image.open(path).convert("RGBA" if path.endswith(".png") else "RGB")).astype(np.float32)


def fade_amount(h, w):
    """0 where the frame shows as rendered, 1 where it is all page colour."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    ex = np.abs((x + 0.5) / w * 2 - 1)
    ey = np.clip((CY - (y + 0.5) / h) / CY, 0, 1)
    d = (ex ** N + ey ** N) ** (1 / N)
    t = np.clip((d - INNER) / (OUTER - INNER), 0, 1)
    return (t * t * (3 - 2 * t))[..., None]


def page_colour(plate, t):
    """The grey the fade goes to: the middle of the colours it fades across, made neutral (a video's colour can't
    hold a tint that faint), so the room thins out into the page rather than lightening or darkening into it."""
    band = plate[(t[..., 0] > 0.05) & (t[..., 0] < 0.95)]
    g = float(np.median(band.mean(axis=1)))
    # and one the video keeps exactly: video stores greys in 219 steps, not 255, so most come back a level off
    exact = [v for v in range(256) if round((round(16 + v * 219 / 255) - 16) * 255 / 219) == v]
    g = min(exact, key=lambda v: abs(v - g))
    return np.array([g, g, g], dtype=np.float32)


def patch_mask(alpha):
    """1 well inside the rendered patch, easing to 0 at its edge."""
    ys, xs = np.nonzero(alpha > 0)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    h, w = alpha.shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.minimum.reduce([x - x0, x1 - 1 - x, y - y0, y1 - 1 - y])
    t = np.clip(d / FEATHER, 0, 1)
    return (t * t * (3 - 2 * t))[..., None]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", required=True)
    p.add_argument("--cooker", default="fuzzy")
    p.add_argument("--out", required=True)
    p.add_argument("--crf", type=int, default=20)
    p.add_argument("--overlap", type=int, default=36, help='frames crossfaded, as LOOP["overlap"] in cookers.py')
    p.add_argument("--width", type=int, default=0, help="scale the video down to this width")
    a = p.parse_args()
    src = os.path.join(a.raw, f"loop_{a.cooker}")
    plate = load(os.path.join(src, "plate.png"))[..., :3]
    files = sorted(glob.glob(os.path.join(src, "f_*.png")))
    OVERLAP = a.overlap
    n = len(files) - OVERLAP
    assert n > OVERLAP, f"only {len(files)} frames in {src}"
    t = fade_amount(*plate.shape[:2])
    colour = page_colour(plate, t)
    first = load(files[0])
    mask = patch_mask(first[..., 3])
    # one dither for every frame, so what doesn't move stays exactly the same from frame to frame
    dither = np.random.default_rng(0).uniform(-0.5, 0.5, plate.shape).astype(np.float32)

    def frame(i):
        f = load(files[i])[..., :3]
        return (plate * (1 - mask) + f * mask) * (1 - t) + colour * t

    tmp = tempfile.mkdtemp(prefix="loop-")
    try:
        for j in range(n):
            out = frame(j)
            if j < OVERLAP:
                # the first frames fade in over the frames after the end, so frame n - 1 runs on into frame 0
                w = (j + 0.5) / OVERLAP
                w = w * w * (3 - 2 * w)
                out = out * w + frame(n + j) * (1 - w)
            im = Image.fromarray(np.clip(np.floor(out + dither + 0.5), 0, 255).astype(np.uint8))
            im.save(os.path.join(tmp, f"{j:04d}.png"))
            if j == 0:
                os.makedirs(a.out, exist_ok=True)
                im.save(os.path.join(a.out, "cooker.jpg"), quality=86, optimize=True, progressive=True)
        mp4 = os.path.join(a.out, "cooker.mp4")
        vf = "scale=out_color_matrix=bt709:out_range=tv"
        if a.width:
            vf = f"scale={a.width}:-2:flags=lanczos," + vf
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%04d.png"),
            "-vf", vf + ",format=yuv420p,setparams=color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709:range=tv",
            "-c:v", "libx264", "-preset", "veryslow", "-crf", str(a.crf),
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", "-color_range", "tv",
            "-movflags", "+faststart", "-an", mp4], check=True)
    finally:
        shutil.rmtree(tmp)
    hexc = "#" + "".join(f"{int(round(v)):02x}" for v in colour)
    print(f"{mp4}: {n} frames, {n / FPS:.1f} s, {os.path.getsize(mp4) // 1024} KB  page {hexc}")


if __name__ == "__main__":
    main()

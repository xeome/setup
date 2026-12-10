#!/usr/bin/env python3
"""Bakes graphite's grain into the tiles xeome/Surface.qml draws, into
hyprlock's background, and into the office wallpaper.

Graphite blends its noise as `overlay` at 30% (graphite-ui components.md).
QML has no blend modes, but every surface here is one flat, known colour. So
the overlay result is precomputed into a normal-blend tile: black where
overlay darkens, white where it lightens. Overlay depends on the colour
underneath, so each ground gets its own tile.

Needs rsvg-convert, numpy, scipy and pillow. Run it by hand after changing
`ground`, `panel`, `raised`, `hot` or `text` in infra/data.py, then apply
(the Qt theme rebuilds itself):

    ~/.local/share/dots/tools/grain.py
"""
import io
import pathlib
import runpy
import subprocess

import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import gaussian_filter, map_coordinates

# graphite's --grain, verbatim.
SVG = b"""<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/><feColorMatrix values='.33 .33 .33 0 0 .33 .33 .33 0 0 .33 .33 .33 0 0 0 0 0 0 1'/></filter><rect width='100%' height='100%' filter='url(#n)' opacity='.3'/></svg>"""

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "home"
OUT = SRC / ".config/quickshell/xeome"

# Quickshell never draws panel; the GTK and Discord themes put it under their
# views.
DARK = runpy.run_path(str(ROOT / "infra/data.py"))["PALETTE"]["dark"]
GROUNDS = {k: DARK[k] for k in ("ground", "panel", "raised")}
# panel's tile is not deployed: discord-theme.css embeds it.
TILES = {"ground": OUT, "panel": ROOT / "infra/templates", "raised": OUT}

# The Rice v4 Lock board's glow (Lock.dc.html): CSS ellipses under
# filter: blur(). Left, top, width and height in the board's 1440x1024 pixels,
# then colour, opacity and the blur's standard deviation. The two greys are
# the board's own, between dim and text.
BLOBS = [
    (-80, 520, 640, 560, DARK["hot"], 0.32, 170),
    (840, -60, 760, 460, DARK["text"], 0.11, 190),
    (520, 300, 620, 520, "#5a5d63", 0.26, 180),
    (880, 804, 380, 340, DARK["hot"], 0.15, 150),
    (220, -140, 300, 300, "#b4b8bf", 0.10, 120),
]


def render():
    png = subprocess.run(
        ["rsvg-convert"], input=SVG, capture_output=True, check=True
    ).stdout
    rgba = np.asarray(Image.open(io.BytesIO(png)).convert("RGBA"), float) / 255
    return rgba[..., 0], rgba[..., 3]  # grey value, layer alpha (.3)


def overlay(base, g):
    return np.where(base < 0.5, 2 * base * g, 1 - 2 * (1 - base) * (1 - g))


def bake(base, g, a):
    """Normal-blend RGBA tile that reproduces `overlay` of (g, a) over base."""
    d = a * (overlay(base, g) - base)  # what overlay adds to each pixel
    white = np.where(d > 0, d / (1 - base), 0)
    black = np.where(d < 0, -d / base, 0)
    tile = np.zeros(g.shape + (4,))
    tile[..., :3] = (white > 0)[..., None]
    tile[..., 3] = white + black
    return tile


def lock(g, a, w=2560, h=1440, bw=1440, bh=1024, step=4, pad=600):
    """hyprlock's background: the Lock board's blurred blobs over the shell
    ground under a 40% ground veil, then the grain. The board is scaled by one
    factor to cover the image and centred, so its top and bottom are cropped
    and no blob is stretched. Sized for the largest monitor; hyprlock scales it
    to the others. The blobs are blurred on a grid `step` board pixels apart,
    padded past three blur widths so a blob beyond the edge still bleeds in."""
    s = max(w / bw, h / bh)
    ys, xs = np.mgrid[-pad:bh + pad:step, -pad:bw + pad:step] + step / 2
    gy = (((np.arange(h) + 0.5 - (h - bh * s) / 2) / s) + pad - step / 2) / step
    gx = (((np.arange(w) + 0.5 - (w - bw * s) / 2) / s) + pad - step / 2) / step
    at = np.meshgrid(gy, gx, indexing="ij")
    ground = colour(GROUNDS["ground"])
    out = np.broadcast_to(ground, (h, w, 3)).copy()
    for x, y, ew, eh, c, opacity, blur in BLOBS:
        inside = ((xs - x - ew / 2) / (ew / 2)) ** 2 + ((ys - y - eh / 2) / (eh / 2)) ** 2 <= 1
        alpha = opacity * gaussian_filter(inside.astype(float), blur / step, mode="constant")
        al = map_coordinates(alpha, at, order=1)[..., None]
        out = out * (1 - al) + colour(c) * al
    return grained(out * 0.6 + ground * 0.4, g, a)


def office(g, a, w=2560, h=1440):
    """The office photo in grey, its black lifted to the shell ground, with the
    grain. Cropped to the largest monitor so the grain lands 1:1 on its pixels."""
    im = ImageOps.fit(Image.open(SRC / ".config/wallpapers/office.jpg"), (w, h), Image.LANCZOS)
    x = np.asarray(im.convert("L"), float)[..., None] / 255
    # An S-curve through 0 and 1. `c` is the contrast; `p` is the grey where it
    # turns from darkening to brightening. Tuned by eye.
    c, p = 2.0, 0.45
    lum = x**c * (1 + p**c) / (x**c + p**c)
    return grained(on_ground(lum), g, a)


def colour(h):
    return np.array([int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)])


def on_ground(lum):
    """Greys from lum, with black at graphite's shell ground instead of #000."""
    ground = colour(GROUNDS["ground"])
    return ground * (1 - lum) + lum


def grained(base, g, a):
    """base with the grain overlaid exactly, pixel by pixel."""
    h, w = base.shape[:2]
    reps = (h // g.shape[0] + 1, w // g.shape[1] + 1)
    gg = np.tile(g, reps)[:h, :w, None]
    aa = np.tile(a, reps)[:h, :w, None]
    return base + aa * (overlay(base, gg) - base)


if __name__ == "__main__":
    g, a = render()
    for name, hexc in GROUNDS.items():
        base = int(hexc[1:3], 16) / 255  # graphite's grounds are near-neutral
        tile = bake(base, g, a)
        Image.fromarray(np.round(tile * 255).astype(np.uint8), "RGBA").save(
            TILES[name] / f"grain-{name}.png", optimize=True
        )
        print(f"grain-{name}.png  max alpha {tile[..., 3].max():.3f}")
    # GTK's url() is relative to the stylesheet, so each dark one gets copies.
    for folder in (".config/gtk-4.0", ".local/share/themes/graphite-dark/gtk-3.0"):
        for name in ("ground", "panel"):
            (SRC / folder / f"grain-{name}.png").write_bytes((TILES[name] / f"grain-{name}.png").read_bytes())
    print("GTK tile copies")
    Image.fromarray(np.round(lock(g, a) * 255).astype(np.uint8), "RGB").save(
        SRC / ".config/hypr/graphite-lock.png", optimize=True
    )
    print("hypr/graphite-lock.png")
    Image.fromarray(np.round(office(g, a) * 255).astype(np.uint8), "RGB").save(
        SRC / ".config/wallpapers/office-graphite.jpg", quality=95
    )
    print("wallpapers/office-graphite.jpg")

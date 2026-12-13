#!/usr/bin/env python3
"""Bakes graphite's grain into the tiles xeome/Surface.qml draws.

Graphite blends its noise as `overlay` at 30% (graphite-ui components.md).
QML has no blend modes, but every surface here is one flat, known colour. So
the overlay result is precomputed into a normal-blend tile: black where
overlay darkens, white where it lightens. Overlay depends on the colour
underneath, so each ground gets its own tile.

Needs rsvg-convert, numpy and pillow. Run it by hand after changing `ground`,
`panel` or `raised` in infra/data.py, then apply (the Qt theme rebuilds itself):

    ~/.local/share/dots/tools/grain.py
"""
import io
import pathlib
import runpy
import subprocess

import numpy as np
from PIL import Image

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

"""Neon / topographic effects for 2D art.

Command line:  python neon_topo.py my_art.png
Browser page:  streamlit run app.py
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps
from scipy.ndimage import gaussian_filter, maximum_filter


@dataclass
class Settings:
    max_side: int = 900     # working size in pixels (lower = faster)
    levels: int = 14        # number of height levels (contour lines)
    glow: float = 1.0       # strength of the neon glow (0 = none)
    lift: float = 0.6       # 0 = your exact colors, 1 = full neon brightness
    relief: float = 0.12    # how tall the 3D-style versions are
    seed: int = 3           # change for a different liquid pattern
    original: float = 0.0   # opacity of your image under the effect (0-1)


def load_image(source, max_side):
    """Open a path or uploaded file as an (height, width, 3) array in 0-1."""
    img = Image.open(source)
    img = ImageOps.exif_transpose(img)              # fix rotated phone photos
    if img.mode.startswith("I"):                    # 16-bit grayscale
        img = Image.fromarray((np.asarray(img) / 257).astype(np.uint8))
    img = img.convert("RGBA")
    img.thumbnail((max_side, max_side))             # only ever shrinks
    black = Image.new("RGBA", img.size, "black")    # transparency -> black
    black.alpha_composite(img)
    return np.asarray(black.convert("RGB"), dtype=float) / 255


def blur(a, sigma):
    return gaussian_filter(a, sigma, mode="nearest")


def edges(level, thick):
    """1 wherever the level number changes, widened to `thick` pixels."""
    changed = np.zeros(level.shape, dtype=bool)
    changed[:, :-1] = level[:, 1:] != level[:, :-1]
    changed[:-1, :] |= level[1:, :] != level[:-1, :]
    return maximum_filter(changed, thick).astype(float)


def add_glow(lines, amount):
    """Add a tight and a wide blurred copy on top of the lines."""
    if amount <= 0:
        return np.clip(lines, 0, 1)
    small = Image.fromarray(np.rint(np.clip(lines, 0, 1) * 255).astype(np.uint8))
    tight = np.asarray(small.filter(ImageFilter.GaussianBlur(3)), dtype=float)
    wide = np.asarray(small.filter(ImageFilter.GaussianBlur(12)), dtype=float)
    return np.clip(lines + amount * (0.9 * tight + 0.8 * wide) / 255, 0, 1)


# Every effect takes the same inputs: image, elevation, neon colors, settings.

def neon_contours(img, height, neon, s):
    lines = edges(np.floor(height * s.levels), 2)
    return add_glow(neon * lines[..., None], s.glow)


def survey_map(img, height, neon, s):
    minor = edges(np.floor(height * s.levels * 2), 1)
    major = edges(np.floor(height * s.levels / 2), 3)
    lines = np.maximum(0.4 * minor, major)
    return add_glow(neon * lines[..., None] + 0.08 * img, 0.6 * s.glow)


def ridgelines(img, height, neon, s):
    """Stacked horizontal profiles; bright areas rise."""
    h, w = height.shape
    amp = s.relief * h
    gap = max(4, round(h / 70))
    canvas = np.zeros_like(img)
    rows = np.arange(h)[:, None]
    for base in range(gap - 1, h, gap):             # back (top) to front
        y = np.clip(np.rint(base - amp * height[base]), 0, h - 1).astype(int)
        previous = np.concatenate(([y[0]], y[:-1]))
        top = np.minimum(previous, y)
        bottom = np.minimum(np.maximum(previous, y) + 1, h - 1)
        canvas[(rows >= y) & (rows <= base + gap)] = 0      # hide lines behind
        line_y, line_x = np.nonzero((rows >= top) & (rows <= bottom))
        canvas[line_y, line_x] = neon[base, line_x]
    return add_glow(canvas, s.glow)


def terrain_mesh(img, height, neon, s):
    """A wire grid pushed up by brightness."""
    h, w = height.shape
    gap = max(6, round(max(h, w) / 80))
    x1, y1 = np.meshgrid(np.arange(0, w - 0.5, 0.5), np.arange(0, h, gap))
    x2, y2 = np.meshgrid(np.arange(0, w, gap), np.arange(0, h - 0.5, 0.5))
    x = np.rint(np.concatenate([x1.ravel(), x2.ravel()])).astype(int)
    y = np.rint(np.concatenate([y1.ravel(), y2.ravel()])).astype(int)
    x, y = np.minimum(x, w - 1), np.minimum(y, h - 1)
    lifted = np.clip(np.rint(y - s.relief * h * height[y, x]), 0, h - 1)
    canvas = np.zeros_like(img)
    canvas[lifted.astype(int), x] = neon[y, x]
    return add_glow(canvas, s.glow)


def stacked_layers(img, height, neon, s):
    """Each level is a sheet floating above the one below."""
    h, w = height.shape
    canvas = np.zeros_like(img)
    count = min(s.levels, 10)
    for n in range(count):
        mask = height >= n / count
        rim = (edges(mask, 2) > 0) & mask
        up = round(s.relief * h * n / count)        # how far this sheet rises
        keep = h - up
        sheet = canvas[:keep]                       # a view into the canvas
        color = neon[up:]
        sheet[mask[up:]] = 0.15 * color[mask[up:]]
        sheet[rim[up:]] = color[rim[up:]]
    return add_glow(canvas, s.glow)


def liquid_topo(img, height, neon, s):
    """Contours bent by smooth random noise."""
    noise = np.random.default_rng(s.seed).standard_normal(height.shape)
    noise = blur(noise, max(height.shape) / 40)
    noise /= noise.std() + 1e-9
    lines = edges(np.floor((height + 0.08 * noise) * s.levels), 2)
    return add_glow(neon * lines[..., None], s.glow)


EFFECTS = {
    "Neon contours": neon_contours,
    "Survey map": survey_map,
    "Ridgelines": ridgelines,
    "Terrain mesh": terrain_mesh,
    "Stacked layers": stacked_layers,
    "Liquid topo": liquid_topo,
}


def render(img, name, s):
    """Run one effect on a loaded image and return a PIL image."""
    brightness = img @ np.array([0.299, 0.587, 0.114])
    height = blur(brightness, 3)
    peak = np.maximum(img.max(axis=2, keepdims=True), 0.15)
    neon = img * ((1 - s.lift) + s.lift / peak)
    out = EFFECTS[name](img, height, neon, s)
    if s.original > 0:
        # soften the effect, then lay it over your image like light
        light = out * (1 - 0.5 * s.original)
        out = 1 - (1 - light) * (1 - s.original * img)
    return Image.fromarray(np.rint(out * 255).astype(np.uint8))


def main():
    parser = argparse.ArgumentParser(description="Neon topographic art effects")
    parser.add_argument("image")
    parser.add_argument("--out", default="output", help="folder for results")
    defaults = Settings()
    for name, value in vars(defaults).items():
        parser.add_argument("--" + name.replace("_", "-"),
                            type=type(value), default=value)
    args = vars(parser.parse_args())
    source, folder = Path(args.pop("image")), Path(args.pop("out"))
    s = Settings(**args)

    img = load_image(source, s.max_side)
    folder.mkdir(parents=True, exist_ok=True)
    for name in EFFECTS:
        path = folder / f"{source.stem}_{name.lower().replace(' ', '_')}.png"
        render(img, name, s).save(path)
        print("saved", path)


if __name__ == "__main__":
    main()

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
from scipy.signal import fftconvolve


@dataclass(frozen=True)
class Settings:
    max_side: int = 900     # working size in pixels (lower = faster)
    levels: int = 14        # number of height levels (contour lines)
    glow: float = 1.0       # strength of the neon glow (0 = none)
    lift: float = 0.6       # 0 = your exact colors, 1 = full neon brightness
    relief: float = 0.12    # how tall the 3D-style versions are
    seed: int = 3           # change for a different liquid pattern
    original: float = 0.0   # opacity of your image under the effect (0-1)
    softness: float = 0.0   # melts hard lines into soft light (0-1)
    haze: float = 0.0       # dreamy bloom in your image's colors (0-1)
    drift: float = 0.0      # light rising and swaying like smoke (0-1)
    apply_to: str = "everywhere"    # one of APPLY_TO
    texture: str = ""       # path to your own texture ("" = none)
    texture_mode: str = "glow through"      # one of TEXTURE_MODES
    texture_strength: float = 0.6           # how much the texture shows (0-1)
    texture_size: float = 0.35              # size compared to the picture
    texture_invert: int = 0                 # 1 for dark marks on light paper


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


def load_texture(path, long_side, invert):
    """A texture as a 0-1 map: bright marks show, black does nothing."""
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    if img.mode.startswith("I"):
        img = Image.fromarray((np.asarray(img) / 257).astype(np.uint8))
    img = img.convert("RGBA")
    scale = long_side / max(img.size)
    img = img.resize((max(1, round(img.width * scale)),
                      max(1, round(img.height * scale))), Image.LANCZOS)
    paper = Image.new("RGBA", img.size, "white" if invert else "black")
    paper.alpha_composite(img)
    gray = np.asarray(paper.convert("L"), dtype=float) / 255
    return 1 - gray if invert else gray


def tile(texture, h, w):
    """Repeat a texture to fill (h, w), mirrored so the seams do not show."""
    block = np.block([[texture, texture[:, ::-1]],
                      [texture[::-1], texture[::-1, ::-1]]])
    reps = (h // block.shape[0] + 1, w // block.shape[1] + 1)
    return np.tile(block, reps)[:h, :w]


def apply_texture(light, height, neon, s):
    """Use your own texture to shape the effect."""
    h, w = height.shape
    amount = s.texture_strength
    if s.texture_mode == "motes":           # scatter it like stardust
        stamp = load_texture(s.texture, max(4, round(s.texture_size * w * 0.25)),
                             s.texture_invert)
        rng = np.random.default_rng(s.seed)
        chance = (height ** 2 + 0.03).ravel()
        y, x = np.divmod(rng.choice(h * w, s.levels * 12, p=chance / chance.sum()), w)
        points = np.zeros_like(neon)
        points[y, x] = neon[y, x] * rng.uniform(0.3, 1, len(x))[:, None]
        stamped = np.stack([fftconvolve(points[..., c], stamp, mode="same")
                            for c in range(3)], axis=2)
        return screen(light, amount * stamped)

    pattern = tile(load_texture(s.texture, max(8, round(s.texture_size * w)),
                                s.texture_invert), h, w)
    if s.texture_mode == "overlay":         # lay it on top, in your colors
        return screen(light, amount * pattern[..., None] * neon)
    if s.texture_mode == "warp":            # let it bend the light
        soft = blur(pattern, 4) - pattern.mean()
        rows, cols = np.indices((h, w))
        push = np.rint(amount * 0.08 * w * soft).astype(int)
        return light[np.clip(rows + push, 0, h - 1), np.clip(cols + push, 0, w - 1)]
    # "glow through": the light only shines where the texture is bright
    return np.clip(light * (1 - amount + 2 * amount * pattern[..., None]), 0, 1)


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


def smudge(rgb, radius):
    """Fast blur of a color image."""
    small = Image.fromarray(np.rint(np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    blurred = small.filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(blurred, dtype=float) / 255


def screen(a, b):
    """Combine like two lights: brightens, never goes past white."""
    return 1 - (1 - np.clip(a, 0, 1)) * (1 - np.clip(b, 0, 1))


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


def silk_threads(img, height, neon, s):
    """Thousands of faint strands flowing along the contours."""
    h, w = height.shape
    rng = np.random.default_rng(s.seed)
    count, steps = s.levels * 450, 60

    # follow the contours where there are edges, drift on noise where flat
    gy, gx = np.gradient(blur(height, 4))
    strength = np.hypot(gx, gy)
    trust = strength / (strength + np.median(strength) + 1e-6)
    noise = blur(rng.standard_normal((h, w)), max(h, w) / 30)
    angle = noise / (noise.std() + 1e-9) * np.pi
    u = trust * -gy / (strength + 1e-9) + (1 - trust) * np.cos(angle)
    v = trust * gx / (strength + 1e-9) + (1 - trust) * np.sin(angle)
    size = np.hypot(u, v) + 1e-9
    u, v = u / size, v / size

    x, y = rng.uniform(0, w - 1, count), rng.uniform(0, h - 1, count)
    start = height[y.astype(int), x.astype(int)]
    total = np.zeros((h, w))
    color = np.zeros((h, w, 3))
    for k in range(steps):
        col = np.clip(np.rint(x), 0, w - 1).astype(int)
        row = np.clip(np.rint(y), 0, h - 1).astype(int)
        t = k / (steps - 1)
        up = np.clip(np.rint(row - s.relief * h * start * t ** 1.5), 0, h - 1)
        up = up.astype(int)
        weight = (0.08 + 0.5 * height[row, col]) * np.sin(np.pi * (t * 0.9 + 0.05))
        np.add.at(total, (up, col), weight)
        np.add.at(color, (up, col), neon[row, col] * weight[:, None])
        x, y = x + 1.3 * u[row, col], y + 1.3 * v[row, col]

    strands = color / (total[..., None] + 1e-9) * (1 - np.exp(-1.6 * total))[..., None]
    return add_glow(strands, 0.6 * s.glow)


def stardust(img, height, neon, s):
    """Soft floating motes, gathered where your art is bright."""
    h, w = height.shape
    rng = np.random.default_rng(s.seed)
    chance = (height ** 2 + 0.03).ravel()
    chance /= chance.sum()
    out = np.zeros_like(img)
    # (how many, blur radius, brightness): fine dust, motes, big soft orbs
    for count, radius, power in [(s.levels * 900, 0.6, 1.8),
                                 (s.levels * 60, 2.5, 9),
                                 (s.levels * 6, 9, 60)]:
        y, x = np.divmod(rng.choice(h * w, count, p=chance), w)
        lift = s.relief * h * height[y, x] * rng.random(count)
        up = np.clip(y - np.rint(lift), 0, h - 1).astype(int)
        layer = np.zeros_like(img)
        layer[up, x] = neon[y, x]
        layer = np.stack([blur(layer[..., c], radius) for c in range(3)], axis=2)
        out = screen(out, layer * power)
    return add_glow(out, 0.7 * s.glow)


TEXTURE_MODES = ["glow through", "overlay", "warp", "motes"]
APPLY_TO = ["everywhere", "bright areas", "dark areas", "outlines"]

EFFECTS = {
    "Silk threads": silk_threads,
    "Stardust": stardust,
    "Neon contours": neon_contours,
    "Survey map": survey_map,
    "Ridgelines": ridgelines,
    "Terrain mesh": terrain_mesh,
    "Stacked layers": stacked_layers,
    "Liquid topo": liquid_topo,
}


def soften(light, amount):
    """Melt hard lines into the light around them."""
    wide = smudge(light, 1 + 7 * amount)
    return screen(wide * (1 + amount), light * (1 - 0.85 * amount))


def rise(light, amount):
    """Trail the light upward and let it sway, like smoke."""
    h, w = light.shape[:2]
    reach = 0.15 * h * amount
    trail = light.copy()
    step = 1
    while step < 2 * reach:                 # doubling steps = smooth trail
        trail[:-step] = np.maximum(trail[:-step], trail[step:] * np.exp(-step / reach))
        step *= 2
    rows, cols = np.indices((h, w))
    wave = np.sin(2 * np.pi * (rows / (h / 4) + cols / (w / 2)))
    swayed = trail[rows, np.clip(cols + np.rint(0.015 * w * amount * wave), 0, w - 1).astype(int)]
    return screen(light, smudge(swayed, 1 + 3 * amount) * 0.75)


def region(brightness, apply_to):
    """A 0-1 map of where the effect goes."""
    if apply_to in ("bright areas", "dark areas"):
        t = np.clip((blur(brightness, 6) - 0.3) / 0.4, 0, 1)
        t = t * t * (3 - 2 * t)             # smooth fade between the two
        return t if apply_to == "bright areas" else 1 - t
    if apply_to == "outlines":
        gy, gx = np.gradient(blur(brightness, 2))
        near = maximum_filter(np.hypot(gx, gy), max(5, max(brightness.shape) // 40))
        near = np.clip(near / (np.percentile(near, 95) + 1e-9), 0, 1)
        return blur(near, 6)
    return np.ones_like(brightness)


def stylize(img, name, s):
    """The effect and its mood sliders, over the whole image, as an array."""
    brightness = img @ np.array([0.299, 0.587, 0.114])
    height = blur(brightness, 3)
    peak = np.maximum(img.max(axis=2, keepdims=True), 0.15)
    neon = img * ((1 - s.lift) + s.lift / peak)
    out = EFFECTS[name](img, height, neon, s)
    if s.texture:
        out = apply_texture(out, height, neon, s)
    if s.softness > 0:
        out = soften(out, s.softness)
    if s.drift > 0:
        out = rise(out, s.drift)
    if s.original > 0:
        # soften the effect, then lay it over your image like light
        out = screen(out * (1 - 0.5 * s.original), s.original * img)
    if s.haze > 0:
        bloom = smudge(img, max(img.shape) / 40)
        out = screen(out, bloom * 0.7 * s.haze)
    return out


def composite(img, styled, apply_to, painted=None):
    """Keep your untouched image wherever the effect is not applied."""
    if painted is not None:
        where = painted
    elif apply_to == "everywhere":
        where = None
    else:
        where = region(img @ np.array([0.299, 0.587, 0.114]), apply_to)
    if where is not None:
        styled = img + (styled - img) * where[..., None]
    return Image.fromarray(np.rint(np.clip(styled, 0, 1) * 255).astype(np.uint8))


def render(img, name, s):
    """Run one effect on a loaded image and return a PIL image."""
    return composite(img, stylize(img, name, s), s.apply_to)


def main():
    parser = argparse.ArgumentParser(description="Neon topographic art effects")
    parser.add_argument("image")
    parser.add_argument("--out", default="output", help="folder for results")
    defaults = Settings()
    for name, value in vars(defaults).items():
        parser.add_argument("--" + name.replace("_", "-"),
                            type=type(value), default=value,
                            choices={"apply_to": APPLY_TO,
                                     "texture_mode": TEXTURE_MODES}.get(name))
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

"""Desktop window with live sliders. Start with:  python window.py"""

import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageTk

from neon_topo import (APPLY_TO, EFFECTS, TEXTURE_MODES, Settings, composite,
                       load_image, stylize)

# label, Settings field, lowest, highest, step
LOOK = [
    ("Original image opacity", "original", 0, 1, 0.05),
    ("Contour levels / density", "levels", 4, 40, 1),
    ("Glow", "glow", 0, 3, 0.1),
    ("Neon lift (0 = your colors)", "lift", 0, 1, 0.05),
    ("Relief height", "relief", 0, 0.4, 0.01),
    ("Detail (lower = faster)", "max_side", 300, 2000, 100),
    ("Seed (reshuffle)", "seed", 0, 100, 1),
]
MOOD = [
    ("Softness", "softness", 0, 1, 0.05),
    ("Dream haze", "haze", 0, 1, 0.05),
    ("Smoke drift", "drift", 0, 1, 0.05),
]
TEXTURE = [
    ("Texture strength", "texture_strength", 0, 1, 0.05),
    ("Texture size", "texture_size", 0.05, 1, 0.05),
]
PAINT = "painted areas"

load_cached = lru_cache(maxsize=4)(load_image)


@lru_cache(maxsize=4)
def styled(path, name, settings):
    """Cached, so painting does not redo the whole effect."""
    return stylize(load_cached(path, settings.max_side), name, settings)


def paint_mask(strokes, width, height):
    """Turn brush strokes (stored as fractions of the image) into a soft mask."""
    mask = Image.new("L", (width, height), 0)
    pen = ImageDraw.Draw(mask)
    widest = 0
    for erase, size, points in strokes:
        r = size * max(width, height)
        widest = max(widest, r)
        fill = 0 if erase else 255
        dots = [(x * width, y * height) for x, y in points]
        pen.line(dots, fill=fill, width=int(2 * r))
        for x, y in dots:
            pen.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    mask = mask.filter(ImageFilter.GaussianBlur(widest * 0.5))     # feather
    return np.asarray(mask, dtype=float) / 255


def draw(path, name, settings, strokes=()):
    img = load_cached(path, settings.max_side)
    # where the effect goes is applied last, on top of the cached effect
    base = replace(settings, apply_to="everywhere")
    painted = None
    if settings.apply_to == PAINT:
        painted = paint_mask(strokes, img.shape[1], img.shape[0])
    return composite(img, styled(path, name, base), settings.apply_to, painted)


class App:
    def __init__(self, root):
        self.root = root
        self.path = None            # image being edited
        self.result = None          # latest rendered PIL image
        self.job = None             # render running in the background
        self.changed = False        # a control moved since the last render began
        self.strokes = []           # brush strokes: (erase, size, points)
        self.box = None             # where the picture sits on the canvas
        self.worker = ThreadPoolExecutor(max_workers=1)

        root.title("Neon Topo")
        root.geometry("1150x760")

        panel = ttk.Frame(root, padding=10)
        panel.pack(side="left", fill="y")
        ttk.Button(panel, text="Open image...", command=self.ask_open).pack(fill="x")

        ttk.Label(panel, text="Effect").pack(anchor="w", pady=(8, 0))
        self.effect = tk.StringVar(value=next(iter(EFFECTS)))
        self.dropdown(panel, self.effect, list(EFFECTS))

        tabs = ttk.Notebook(panel)
        tabs.pack(fill="x", pady=8)
        look = ttk.Frame(tabs, padding=4)
        mood = ttk.Frame(tabs, padding=4)
        tabs.add(look, text="Look")
        texture = ttk.Frame(tabs, padding=4)
        tabs.add(mood, text="Mood and brush")
        tabs.add(texture, text="Texture")

        self.values = {}
        self.sliders(look, LOOK)
        self.sliders(mood, MOOD)

        self.texture = ""
        ttk.Button(texture, text="Load texture...",
                   command=self.ask_texture).pack(fill="x")
        ttk.Button(texture, text="Remove texture",
                   command=self.remove_texture).pack(fill="x")
        self.texture_name = ttk.Label(texture, text="No texture", wraplength=220)
        self.texture_name.pack(anchor="w", pady=4)
        self.texture_mode = tk.StringVar(value=TEXTURE_MODES[0])
        self.dropdown(texture, self.texture_mode, TEXTURE_MODES)
        self.sliders(texture, TEXTURE)
        self.texture_invert = tk.IntVar(value=0)
        ttk.Checkbutton(texture, text="Dark marks on light paper",
                        variable=self.texture_invert,
                        command=self.mark_changed).pack(anchor="w")

        ttk.Label(mood, text="Apply effect to").pack(anchor="w", pady=(8, 0))
        self.apply_to = tk.StringVar(value=APPLY_TO[0])
        self.dropdown(mood, self.apply_to, APPLY_TO + [PAINT])
        self.brush = tk.DoubleVar(value=0.07)
        tk.Scale(mood, label="Brush size", variable=self.brush, from_=0.01, to=0.25,
                 resolution=0.01, orient="horizontal").pack(fill="x")
        self.erase = tk.BooleanVar(value=False)
        ttk.Checkbutton(mood, text="Eraser", variable=self.erase).pack(anchor="w")
        ttk.Button(mood, text="Undo stroke", command=self.undo).pack(fill="x")
        ttk.Button(mood, text="Clear paint", command=self.clear).pack(fill="x")

        ttk.Button(panel, text="Reset sliders", command=self.reset).pack(fill="x")
        ttk.Button(panel, text="Save PNG...", command=self.save).pack(fill="x", pady=4)
        self.status = ttk.Label(panel, text="Open an image to begin.", wraplength=230)
        self.status.pack(anchor="w")

        self.canvas = tk.Canvas(root, background="black", highlightthickness=0)
        self.canvas.pack(side="right", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.show())
        self.canvas.bind("<ButtonPress-1>", self.start_stroke)
        self.canvas.bind("<B1-Motion>", self.extend_stroke)
        self.poll()

    def dropdown(self, parent, variable, choices):
        menu = ttk.Combobox(parent, textvariable=variable, state="readonly",
                            values=choices)
        menu.pack(fill="x")
        menu.bind("<<ComboboxSelected>>", self.mark_changed)

    def sliders(self, parent, rows):
        defaults = Settings()
        for label, field, low, high, step in rows:
            kind = tk.IntVar if isinstance(step, int) else tk.DoubleVar
            var = kind(value=getattr(defaults, field))
            tk.Scale(parent, label=label, variable=var, from_=low, to=high,
                     resolution=step, orient="horizontal", length=230,
                     command=self.mark_changed).pack(fill="x")
            self.values[field] = var

    def settings(self):
        values = {field: var.get() for field, var in self.values.items()}
        return Settings(apply_to=self.apply_to.get(), texture=self.texture,
                        texture_mode=self.texture_mode.get(),
                        texture_invert=self.texture_invert.get(), **values)

    def mark_changed(self, *_):
        self.changed = True

    def reset(self):
        defaults = Settings()
        for field, var in self.values.items():
            var.set(getattr(defaults, field))
        self.changed = True

    # ---- texture ----

    def ask_texture(self):
        path = filedialog.askopenfilename(
            filetypes=[("Images", "*.png *.jpg *.jpeg *.tif *.tiff"),
                       ("All files", "*.*")])
        if path:
            self.set_texture(path)

    def set_texture(self, path):
        styled.cache_clear()        # so an edited file is read again
        self.texture = path
        self.texture_name.config(text=Path(path).name)
        self.changed = True

    def remove_texture(self):
        self.texture = ""
        self.texture_name.config(text="No texture")
        self.changed = True

    # ---- brush ----

    def where(self, event):
        """Mouse position as a fraction of the picture."""
        left, top, width, height = self.box
        return (event.x - left) / width, (event.y - top) / height

    def start_stroke(self, event):
        if self.apply_to.get() == PAINT and self.box:
            self.strokes.append((self.erase.get(), self.brush.get(), [self.where(event)]))
            self.extend_stroke(event)

    def extend_stroke(self, event):
        if self.apply_to.get() != PAINT or not self.box or not self.strokes:
            return
        self.strokes[-1][2].append(self.where(event))
        r = self.strokes[-1][1] * max(self.box[2:])
        self.canvas.create_oval(event.x - r, event.y - r, event.x + r, event.y + r,
                                outline="white")        # shows the brush
        self.changed = True

    def undo(self):
        if self.strokes:
            self.strokes.pop()
            self.changed = True

    def clear(self):
        self.strokes = []
        self.changed = True

    # ---- files and drawing ----

    def ask_open(self):
        path = filedialog.askopenfilename(
            filetypes=[("Images", "*.png *.jpg *.jpeg *.tif *.tiff"),
                       ("All files", "*.*")])
        if path:
            self.open(path)

    def open(self, path):
        load_cached.cache_clear()
        styled.cache_clear()
        self.strokes = []
        self.path = path
        self.changed = True
        self.status.config(text="Drawing...")

    def poll(self):
        """Every 30 ms: show a finished render, and start the next if needed."""
        if self.job and self.job.done():
            try:
                self.result = self.job.result()
                hint = Path(self.path).name
                if self.apply_to.get() == PAINT and not self.strokes:
                    hint = "Drag on the picture to paint the effect in."
                self.status.config(text=hint)
                self.show()
            except Exception as error:
                self.status.config(text=f"Could not draw: {error}")
            self.job = None
        if self.changed and self.path and not self.job:
            self.changed = False
            strokes = tuple((e, size, tuple(pts)) for e, size, pts in self.strokes)
            self.job = self.worker.submit(draw, self.path, self.effect.get(),
                                          self.settings(), strokes)
        self.root.after(30, self.poll)

    def show(self):
        """Fit the latest result inside the window."""
        if self.result is None:
            return
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        scale = min(width / self.result.width, height / self.result.height)
        size = (max(1, int(self.result.width * scale)),
                max(1, int(self.result.height * scale)))
        self.box = ((width - size[0]) // 2, (height - size[1]) // 2, *size)
        self.photo = ImageTk.PhotoImage(self.result.resize(size, Image.LANCZOS))
        self.canvas.delete("all")
        self.canvas.create_image(*self.box[:2], image=self.photo, anchor="nw")

    def save(self):
        if not self.path:
            return
        name = self.effect.get().lower().replace(" ", "_")
        target = filedialog.asksaveasfilename(
            defaultextension=".png", filetypes=[("PNG", "*.png")],
            initialfile=f"{Path(self.path).stem}_{name}.png")
        if not target:
            return
        try:
            draw(self.path, self.effect.get(), self.settings(),
                 self.strokes).save(target)
            self.status.config(text=f"Saved {Path(target).name}")
        except Exception as error:
            messagebox.showerror("Could not save", str(error))


def main():
    root = tk.Tk()
    app = App(root)
    if len(sys.argv) > 1:           # optional: python window.py my_art.png
        app.open(sys.argv[1])
    root.mainloop()


if __name__ == "__main__":
    main()

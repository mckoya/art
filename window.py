"""Desktop window with live sliders. Start with:  python window.py"""

import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from tkinter import filedialog, messagebox

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageTk

from neon_topo import APPLY_TO, EFFECTS, Settings, composite, load_image, stylize
from curves import Curves, CurveWindow
from ui import WIDTH, Panel, Theme

# label, Settings field, lowest, highest, step
LOOK = [
    ("Original image opacity", "original", 0, 1, 0.05),
    ("Contour levels / density", "levels", 4, 40, 1),
    ("Glow", "glow", 0, 3, 0.1),
    ("Neon lift", "lift", 0, 1, 0.05),
    ("Relief height", "relief", 0, 0.4, 0.01),
    ("Detail (lower = faster)", "max_side", 300, 2000, 100),
    ("Seed (reshuffle)", "seed", 0, 100, 1),
]
MOOD = [
    ("Softness", "softness", 0, 1, 0.05),
    ("Dream haze", "haze", 0, 1, 0.05),
    ("Smoke drift", "drift", 0, 1, 0.05),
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
        self.curves = Curves()      # color grading for the finished picture
        self.curve_window = None
        self.regrade = False        # curves moved since the picture was shown
        self.box = None             # where the picture sits on the canvas
        self.worker = ThreadPoolExecutor(max_workers=1)

        defaults = Settings()
        self.values = {}
        for _, field, _, _, step in LOOK + MOOD:
            kind = tk.IntVar if isinstance(step, int) else tk.DoubleVar
            self.values[field] = kind(value=getattr(defaults, field))
        self.effect = tk.StringVar(value=next(iter(EFFECTS)))
        self.apply_to = tk.StringVar(value=APPLY_TO[0])
        self.brush = tk.DoubleVar(value=0.07)
        self.erase = tk.BooleanVar(value=False)
        self.tab = "look"
        self.message = "Open an image to begin."
        self.status = None          # canvas text item showing the message

        root.title("possible worlds")
        root.geometry("1150x780")
        root.minsize(800, 720)

        self.side = tk.Canvas(root, width=WIDTH, highlightthickness=0, borderwidth=0)
        self.side.pack(side="left", fill="y")
        self.canvas = tk.Canvas(root, highlightthickness=0, borderwidth=0)
        self.canvas.pack(side="right", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.show())
        self.canvas.bind("<ButtonPress-1>", self.start_stroke)
        self.canvas.bind("<B1-Motion>", self.extend_stroke)
        self.panel = Panel(self.side)
        self.theme = None
        self.load_theme()
        self.side.bind("<Configure>", lambda event: self.build())
        self.poll()

    # ---- look of the window ----

    def load_theme(self):
        """Read the theme's files again and redraw everything."""
        try:
            theme = Theme()
            old, self.theme = self.theme, theme
            self.build()
            self.show()
            if self.curves_open():
                self.curve_window.build()
        except Exception as error:
            if old is None:
                raise
            self.theme = old
            self.build()
            self.say(f"Theme problem: {error}")

    def build(self):
        """Draw the side panel from the current settings."""
        panel, changed = self.panel, self.mark_changed
        height = self.side.winfo_height()
        height = height if height > 1 else 780      # 1 = not on screen yet
        panel.start(self.theme, height)
        panel.logo()
        panel.button("Open image...", self.ask_open)
        panel.chooser("Effect", self.effect, list(EFFECTS), self.rebuild_and_change)
        panel.y += 4
        panel.buttons([(name.capitalize(), lambda n=name: self.open_tab(n),
                        self.tab == name) for name in ("look", "mood")])

        for label, field, low, high, step in LOOK if self.tab == "look" else MOOD:
            panel.slider(label, self.values[field], low, high, step, changed)

        if self.tab == "mood":
            panel.chooser("Apply effect to", self.apply_to, APPLY_TO + [PAINT],
                          self.rebuild_and_change)
            panel.slider("Brush size", self.brush, 0.01, 0.25, 0.01, lambda: None)
            panel.buttons([("Paint", lambda: self.set_eraser(False), not self.erase.get()),
                           ("Erase", lambda: self.set_eraser(True), self.erase.get())])
            panel.buttons([("Undo", self.undo, False), ("Clear", self.clear, False)])

        panel.y += 6
        panel.button("Curves...", self.open_curves)
        panel.buttons([("Reset", self.reset, False), ("Save PNG", self.save, False)])
        panel.button("Reload theme", self.load_theme, height=28)
        self.status = panel.text(16, panel.y, self.message, size=11,
                                 anchor="nw", width=WIDTH - 32)

    def say(self, message):
        self.message = message
        self.side.itemconfig(self.status, text=message)

    def open_tab(self, name):
        self.tab = name
        self.build()

    def set_eraser(self, on):
        self.erase.set(on)
        self.build()

    def rebuild_and_change(self):
        self.build()
        self.mark_changed()

    def settings(self):
        values = {field: var.get() for field, var in self.values.items()}
        return Settings(apply_to=self.apply_to.get(), **values)

    def mark_changed(self, *_):
        self.changed = True

    def reset(self):
        defaults = Settings()
        for field, var in self.values.items():
            var.set(getattr(defaults, field))
        self.curves.reset()
        if self.curves_open():
            self.curve_window.build()
        self.regrade = True
        self.build()
        self.changed = True

    # ---- curves ----

    def curves_open(self):
        return (self.curve_window is not None
                and self.curve_window.window.winfo_exists())

    def open_curves(self):
        if self.curves_open():
            self.curve_window.window.deiconify()
            self.curve_window.window.lift()
        else:
            self.curve_window = CurveWindow(self)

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
        self.say("Drawing...")

    def poll(self):
        """Every 30 ms: show a finished render, and start the next if needed."""
        if self.job and self.job.done():
            try:
                self.result = self.job.result()
                hint = Path(self.path).name
                if self.apply_to.get() == PAINT and not self.strokes:
                    hint = "Drag on the picture to paint the effect in."
                self.say(hint)
                self.show()
                if self.curves_open():
                    self.curve_window.draw()        # new histogram
            except Exception as error:
                self.say(f"Could not draw: {error}")
            self.job = None
        if self.changed and self.path and not self.job:
            self.changed = False
            strokes = tuple((e, size, tuple(pts)) for e, size, pts in self.strokes)
            self.job = self.worker.submit(draw, self.path, self.effect.get(),
                                          self.settings(), strokes)
        if self.regrade:
            self.regrade = False
            self.show()
        self.root.after(30, self.poll)

    def show(self):
        """Draw the backdrop, then fit the latest result inside a frame."""
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw",
                                 image=self.theme.cover("wallpaper", "backdrop",
                                                      width, height))
        if self.result is None:
            return
        pad = self.theme["art_margin"]
        scale = min(max(width - 2 * pad, 1) / self.result.width,
                    max(height - 2 * pad, 1) / self.result.height)
        size = (max(1, int(self.result.width * scale)),
                max(1, int(self.result.height * scale)))
        self.box = ((width - size[0]) // 2, (height - size[1]) // 2, *size)
        left, top = self.box[:2]
        frame = self.theme["frame_width"]
        self.canvas.create_image(
            left - frame, top - frame, anchor="nw",
            image=self.theme.stretched("frame", size[0] + 2 * frame,
                                       size[1] + 2 * frame))
        graded = self.curves.apply(self.result)
        self.photo = ImageTk.PhotoImage(graded.resize(size, Image.LANCZOS))
        self.canvas.create_image(left, top, image=self.photo, anchor="nw")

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
            picture = draw(self.path, self.effect.get(), self.settings(),
                           self.strokes)
            self.curves.apply(picture).save(target)
            self.say(f"Saved {Path(target).name}")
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

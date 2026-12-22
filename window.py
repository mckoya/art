"""Desktop window with live sliders. Start with:  python window.py"""

import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from neon_topo import EFFECTS, Settings, load_image, render

# label, Settings field, lowest, highest, step
SLIDERS = [
    ("Original image opacity", "original", 0, 1, 0.05),
    ("Contour levels", "levels", 4, 40, 1),
    ("Glow", "glow", 0, 3, 0.1),
    ("Neon lift (0 = your colors)", "lift", 0, 1, 0.05),
    ("Relief height", "relief", 0, 0.4, 0.01),
    ("Detail (lower = faster)", "max_side", 300, 2000, 100),
    ("Seed (liquid topo)", "seed", 0, 100, 1),
]

load_cached = lru_cache(maxsize=4)(load_image)


def draw(path, name, settings):
    return render(load_cached(path, settings.max_side), name, settings)


class App:
    def __init__(self, root):
        self.root = root
        self.path = None            # image being edited
        self.result = None          # latest rendered PIL image
        self.job = None             # render running in the background
        self.changed = False        # a control moved since the last render began
        self.worker = ThreadPoolExecutor(max_workers=1)

        root.title("Neon Topo")
        root.geometry("1150x750")

        panel = ttk.Frame(root, padding=10)
        panel.pack(side="left", fill="y")
        ttk.Button(panel, text="Open image...", command=self.ask_open).pack(fill="x")

        ttk.Label(panel, text="Effect").pack(anchor="w", pady=(10, 0))
        self.effect = tk.StringVar(value=next(iter(EFFECTS)))
        menu = ttk.Combobox(panel, textvariable=self.effect, state="readonly",
                            values=list(EFFECTS))
        menu.pack(fill="x")
        menu.bind("<<ComboboxSelected>>", self.mark_changed)

        defaults = Settings()
        self.values = {}
        for label, field, low, high, step in SLIDERS:
            kind = tk.IntVar if isinstance(step, int) else tk.DoubleVar
            var = kind(value=getattr(defaults, field))
            tk.Scale(panel, label=label, variable=var, from_=low, to=high,
                     resolution=step, orient="horizontal", length=230,
                     command=self.mark_changed).pack(fill="x")
            self.values[field] = var

        ttk.Button(panel, text="Save PNG...", command=self.save).pack(fill="x", pady=10)
        self.status = ttk.Label(panel, text="Open an image to begin.", wraplength=230)
        self.status.pack(anchor="w")

        self.canvas = tk.Canvas(root, background="black", highlightthickness=0)
        self.canvas.pack(side="right", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.show())
        self.poll()

    def settings(self):
        return Settings(**{field: var.get() for field, var in self.values.items()})

    def mark_changed(self, *_):
        self.changed = True

    def ask_open(self):
        path = filedialog.askopenfilename(
            filetypes=[("Images", "*.png *.jpg *.jpeg *.tif *.tiff"),
                       ("All files", "*.*")])
        if path:
            self.open(path)

    def open(self, path):
        load_cached.cache_clear()
        self.path = path
        self.changed = True
        self.status.config(text="Drawing...")

    def poll(self):
        """Every 30 ms: show a finished render, and start the next if needed."""
        if self.job and self.job.done():
            try:
                self.result = self.job.result()
                self.status.config(text=Path(self.path).name)
                self.show()
            except Exception as error:
                self.status.config(text=f"Could not draw: {error}")
            self.job = None
        if self.changed and self.path and not self.job:
            self.changed = False
            self.job = self.worker.submit(draw, self.path, self.effect.get(),
                                          self.settings())
        self.root.after(30, self.poll)

    def show(self):
        """Fit the latest result inside the window."""
        if self.result is None:
            return
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        scale = min(width / self.result.width, height / self.result.height)
        size = (max(1, int(self.result.width * scale)),
                max(1, int(self.result.height * scale)))
        self.photo = ImageTk.PhotoImage(self.result.resize(size, Image.LANCZOS))
        self.canvas.delete("all")
        self.canvas.create_image(width // 2, height // 2, image=self.photo)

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
            draw(self.path, self.effect.get(), self.settings()).save(target)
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

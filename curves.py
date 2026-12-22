"""The Curves window: brightness and color grading for the finished picture."""

import tkinter as tk

import numpy as np
from scipy.interpolate import PchipInterpolator

from ui import WIDTH, Panel

CHANNELS = ["RGB", "R", "G", "B"]           # RGB = all colors together
LINE = {"RGB": "#ffffff", "R": "#ff6b6b", "G": "#6bea8a", "B": "#6ba8ff"}
LEFT, SIZE = 14, WIDTH - 28                 # where the graph sits


class Curves:
    """The numbers: a few points per channel, plus gamma."""

    def __init__(self):
        self.reset()

    def reset(self, channel=None):
        if channel is None:
            self.points = {name: [(0.0, 0.0), (1.0, 1.0)] for name in CHANNELS}
            self.gamma = 1.0
        else:
            self.points[channel] = [(0.0, 0.0), (1.0, 1.0)]

    def curve(self, channel, x):
        """Smooth line through the channel's points (no wobbly overshoot)."""
        px, py = zip(*self.points[channel])
        inside = np.clip(x, px[0], px[-1])          # flat beyond the end points
        return np.clip(PchipInterpolator(px, py)(inside), 0, 1)

    def apply(self, image):
        """Return a graded copy of a PIL RGB image."""
        x = np.linspace(0, 1, 256) ** (1 / self.gamma)
        table = []
        for name in ("R", "G", "B"):
            y = self.curve("RGB", self.curve(name, x))
            table += [int(v) for v in np.rint(y * 255)]
        return image.point(table)


class CurveWindow:
    def __init__(self, app):
        self.app = app
        self.curves = app.curves
        self.channel = "RGB"
        self.dragging = None            # index of the point being dragged

        self.window = tk.Toplevel(app.root)
        self.window.title("Curves")
        self.window.geometry(f"{WIDTH}x530")
        self.window.resizable(False, False)
        self.canvas = tk.Canvas(self.window, width=WIDTH, height=530,
                                highlightthickness=0, borderwidth=0)
        self.canvas.pack()
        self.panel = Panel(self.canvas)
        self.gamma = tk.DoubleVar()

        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Double-Button-1>", self.remove)
        self.canvas.bind("<Button-2>", self.remove)     # right click on Mac
        self.canvas.bind("<Button-3>", self.remove)     # right click elsewhere
        self.build()

    def build(self):
        panel = self.panel
        panel.start(self.app.theme, 530)
        panel.buttons([(name, lambda n=name: self.pick(n), self.channel == name)
                       for name in CHANNELS])
        self.top = panel.y
        panel.y += SIZE + 12
        self.gamma.set(round(self.curves.gamma, 2))
        panel.slider("Gamma", self.gamma, 0.2, 3.0, 0.05, self.gamma_moved)
        panel.buttons([("Reset curve", self.reset_one, False),
                       ("Reset all", self.reset_all, False)])
        panel.text(16, panel.y, "Click to add a point, drag to bend.\n"
                   "Double-click a point to remove it.", size=10,
                   color="muted", anchor="nw")
        self.draw()

    # ---- the graph ----

    def to_screen(self, x, y):
        return LEFT + x * SIZE, self.top + (1 - y) * SIZE

    def from_screen(self, event):
        x = (event.x - LEFT) / SIZE
        y = 1 - (event.y - self.top) / SIZE
        return min(max(x, 0), 1), min(max(y, 0), 1)

    def draw(self):
        canvas = self.canvas
        canvas.delete("graph")
        right, bottom = LEFT + SIZE, self.top + SIZE
        canvas.create_rectangle(LEFT, self.top, right, bottom, fill="#05080c",
                                outline="#35506e", tags="graph")
        self.histogram()
        for i in range(1, 4):
            x, y = self.to_screen(i / 4, i / 4)
            canvas.create_line(x, self.top, x, bottom, fill="#1c2a3a", tags="graph")
            canvas.create_line(LEFT, y, right, y, fill="#1c2a3a", tags="graph")
        canvas.create_line(LEFT, bottom, right, self.top, fill="#35506e",
                           dash=(3, 3), tags="graph")
        xs = np.linspace(0, 1, 100)
        line = [n for x, y in zip(xs, self.curves.curve(self.channel, xs))
                for n in self.to_screen(x, y)]
        canvas.create_line(*line, fill=LINE[self.channel], width=2, tags="graph")
        for point in self.curves.points[self.channel]:
            x, y = self.to_screen(*point)
            canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill=LINE[self.channel],
                               outline="black", tags="graph")

    def histogram(self):
        """Faint bars showing how much of the picture has each brightness."""
        if self.app.result is None:
            return
        counts = np.array(self.app.result.histogram(), dtype=float).reshape(3, 256)
        row = {"R": counts[0], "G": counts[1], "B": counts[2]}.get(
            self.channel, counts.mean(axis=0))
        bars = np.sqrt(row.reshape(64, 4).sum(axis=1))
        bars /= bars.max() + 1e-9
        width = SIZE / 64
        for i, tall in enumerate(bars):
            self.canvas.create_rectangle(
                LEFT + i * width, self.top + SIZE * (1 - 0.8 * tall),
                LEFT + (i + 1) * width, self.top + SIZE,
                fill="#16222f", outline="", tags="graph")

    # ---- mouse ----

    def inside(self, event):
        return (LEFT - 6 <= event.x <= LEFT + SIZE + 6
                and self.top - 6 <= event.y <= self.top + SIZE + 6)

    def nearest(self, event):
        """Index of the point under the mouse, or None."""
        for i, point in enumerate(self.curves.points[self.channel]):
            x, y = self.to_screen(*point)
            if abs(x - event.x) <= 9 and abs(y - event.y) <= 9:
                return i
        return None

    def press(self, event):
        if not self.inside(event):
            return
        self.dragging = self.nearest(event)
        if self.dragging is None:
            points = self.curves.points[self.channel]
            x, y = self.from_screen(event)
            if points[0][0] < x < points[-1][0]:
                self.dragging = sum(px < x for px, _ in points)
                points.insert(self.dragging, (x, y))
        self.drag(event)

    def drag(self, event):
        if self.dragging is None:
            return
        points, i = self.curves.points[self.channel], self.dragging
        x, y = self.from_screen(event)
        # a point cannot pass its neighbours
        low = points[i - 1][0] + 0.02 if i > 0 else 0
        high = points[i + 1][0] - 0.02 if i < len(points) - 1 else 1
        points[i] = (min(max(x, low), max(low, high)), y)
        self.changed()

    def release(self, event):
        self.dragging = None

    def remove(self, event):
        i = self.nearest(event) if self.inside(event) else None
        points = self.curves.points[self.channel]
        if i is not None and 0 < i < len(points) - 1:       # keep the two ends
            del points[i]
            self.dragging = None
            self.changed()

    # ---- buttons and slider ----

    def changed(self):
        self.draw()
        self.app.regrade = True         # the main window redraws shortly

    def pick(self, name):
        self.channel = name
        self.build()

    def gamma_moved(self):
        self.curves.gamma = self.gamma.get()
        self.changed()

    def reset_one(self):
        self.curves.reset(self.channel)
        self.changed()

    def reset_all(self):
        self.curves.reset()
        self.build()
        self.app.regrade = True

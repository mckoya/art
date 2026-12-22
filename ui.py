"""Skinnable side panel. Every picture it draws comes from a folder in themes/."""

import json
from pathlib import Path

from PIL import Image, ImageOps, ImageTk

THEMES = Path(__file__).parent / "themes"
FALLBACK = "dreamy"         # used for any file a theme does not include
WIDTH = 280                 # width of the side panel
LOGO_BOX = (252, 64)        # bigger logos are shrunk to fit inside this


def theme_names():
    return sorted(p.name for p in THEMES.iterdir() if p.is_dir())


class Theme:
    def __init__(self, name):
        self.name = name
        self.folder = THEMES / name
        base = json.loads((THEMES / FALLBACK / "theme.json").read_text())
        own = self.folder / "theme.json"
        if own.exists():
            base.update(json.loads(own.read_text()))
        self.data = base
        self.cache = {}

    def __getitem__(self, key):
        return self.data[key]

    def font(self, size):
        return (self["font"], size, "bold" if self["bold"] else "normal")

    def source(self, name):
        """A texture, scaled up by the theme's scale."""
        path = self.folder / f"{name}.png"
        if not path.exists():
            path, scale = THEMES / FALLBACK / f"{name}.png", 1
        else:
            scale = self["scale"]
        img = Image.open(path).convert("RGBA")
        if scale != 1:
            img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
        return img, scale

    def stretched(self, name, width, height):
        """Resize keeping the corners crisp (the game trick called 9-slice)."""
        key = (name, width, height)
        if key not in self.cache:
            img, scale = self.source(name)
            edge = min(self["border"] * scale, img.width // 2, img.height // 2,
                       width // 2, height // 2)
            out = Image.new("RGBA", (width, height))
            sx = [0, edge, img.width - edge, img.width]
            sy = [0, edge, img.height - edge, img.height]
            dx = [0, edge, width - edge, width]
            dy = [0, edge, height - edge, height]
            how = Image.BILINEAR if self["smooth"] else Image.NEAREST
            for i in range(3):
                for j in range(3):
                    size = (dx[i + 1] - dx[i], dy[j + 1] - dy[j])
                    if min(size) > 0 and sx[i + 1] > sx[i] and sy[j + 1] > sy[j]:
                        part = img.crop((sx[i], sy[j], sx[i + 1], sy[j + 1]))
                        out.paste(part.resize(size, how), (dx[i], dy[j]))
            self.cache[key] = ImageTk.PhotoImage(out)
        return self.cache[key]

    def logo(self):
        """Any size of logo.png works: big ones are shrunk, keeping their shape."""
        if "logo" not in self.cache:
            path, scale = self.folder / "logo.png", self["scale"]
            if not path.exists():
                path, scale = THEMES / FALLBACK / "logo.png", 1
            img = Image.open(path).convert("RGBA")
            fit = min(scale, LOGO_BOX[0] / img.width, LOGO_BOX[1] / img.height)
            size = (max(1, round(img.width * fit)), max(1, round(img.height * fit)))
            # enlarged pixel art stays crisp; shrunk pictures are smoothed
            how = Image.NEAREST if fit == scale else Image.LANCZOS
            self.cache["logo"] = ImageTk.PhotoImage(img.resize(size, how))
        return self.cache["logo"]

    def picture(self, name):
        """A texture at its own size."""
        if name not in self.cache:
            self.cache[name] = ImageTk.PhotoImage(self.source(name)[0])
        return self.cache[name]

    def cover(self, picture, tile, width, height):
        """One whole picture (png or jpg) if the theme has it, else a repeated tile."""
        for end in ("png", "jpg", "jpeg"):
            path = self.folder / f"{picture}.{end}"
            if path.exists():
                key = (picture, width, height)
                if key not in self.cache:
                    img = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
                    # scale to cover the whole area, trimming what hangs over
                    img = ImageOps.fit(img, (width, height), Image.LANCZOS)
                    for old in [k for k in self.cache if k[0] == picture]:
                        del self.cache[old]             # keep only one size
                    self.cache[key] = ImageTk.PhotoImage(img)
                return self.cache[key]
        return self.tiled(tile, width, height)

    def tiled(self, name, width, height):
        """A texture repeated to cover an area."""
        key = ("tiled", name, width, height)
        if key not in self.cache:
            tile = self.source(name)[0]
            out = Image.new("RGBA", (width, height))
            for x in range(0, width, tile.width):
                for y in range(0, height, tile.height):
                    out.paste(tile, (x, y))
            self.cache[key] = ImageTk.PhotoImage(out)
        return self.cache[key]


class Panel:
    """Draws buttons and sliders on a canvas, top to bottom."""

    def __init__(self, canvas):
        self.canvas = canvas
        self.theme = None
        self.y = 0
        self.count = 0

    def start(self, theme, height):
        self.theme, self.y, self.count = theme, 10, 0
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw",
                                 image=theme.cover("panel_wallpaper", "background",
                                                   WIDTH, height))

    def tag(self):
        self.count += 1
        return f"widget{self.count}"

    def text(self, x, y, words, size=12, color="text", **options):
        return self.canvas.create_text(x, y, text=words, fill=self.theme[color],
                                       font=self.theme.font(size), **options)

    def logo(self):
        image = self.theme.logo()
        self.canvas.create_image(WIDTH // 2, self.y, anchor="n", image=image)
        self.y += image.height() + 8

    def button(self, words, command, x=14, width=WIDTH - 28, height=34,
               selected=False, advance=True):
        theme, canvas, tag, y = self.theme, self.canvas, self.tag(), self.y
        rest = "button_down" if selected else "button"
        face = canvas.create_image(x, y, anchor="nw", tags=tag,
                                   image=theme.stretched(rest, width, height))
        self.text(x + width // 2, y + height // 2, words, tags=tag,
                  color="selected_text" if selected else "text")

        def look(name):
            if canvas.find_withtag(face):
                canvas.itemconfig(face, image=theme.stretched(name, width, height))

        def release(event):
            look(rest)
            if x <= event.x <= x + width and y <= event.y <= y + height:
                command()

        canvas.tag_bind(tag, "<Enter>", lambda e: look("button_hover"))
        canvas.tag_bind(tag, "<Leave>", lambda e: look(rest))
        canvas.tag_bind(tag, "<ButtonPress-1>", lambda e: look("button_down"))
        canvas.tag_bind(tag, "<ButtonRelease-1>", release)
        if advance:
            self.y += height + 6

    def buttons(self, choices):
        """A row of (words, command, selected) buttons of equal width."""
        gap = 6
        width = (WIDTH - 28 - gap * (len(choices) - 1)) // len(choices)
        for i, (words, command, selected) in enumerate(choices):
            self.button(words, command, x=14 + i * (width + gap), width=width,
                        selected=selected, advance=False)
        self.y += 40

    def chooser(self, label, variable, choices, changed):
        """ <  current choice  >  """
        self.text(16, self.y, label, size=11, color="muted", anchor="nw")
        self.y += 18

        def step(by):
            i = choices.index(variable.get())
            variable.set(choices[(i + by) % len(choices)])
            changed()

        self.button("<", lambda: step(-1), width=34, advance=False)
        self.button(variable.get().capitalize(), lambda: step(1), x=52,
                    width=WIDTH - 104, advance=False)
        self.button(">", lambda: step(1), x=WIDTH - 48, width=34)

    def slider(self, label, variable, low, high, step, changed):
        theme, canvas, tag, y = self.theme, self.canvas, self.tag(), self.y
        left, width = 16, WIDTH - 32
        knob = theme.picture("knob")
        middle = y + 18 + knob.height() // 2
        half = knob.width() // 2
        self.text(left, y, label, size=11, color="muted", anchor="nw")
        value = self.text(left + width, y, "", size=11, anchor="ne")
        track_height = theme.source("track")[0].height
        canvas.create_image(left, middle, anchor="w", tags=tag,
                            image=theme.stretched("track", width, track_height))
        fill = canvas.create_image(left, middle, anchor="w", tags=tag)
        handle = canvas.create_image(left, middle, image=knob, tags=tag)

        def draw():
            share = (variable.get() - low) / (high - low)
            x = left + half + share * (width - 2 * half)
            canvas.coords(handle, x, middle)
            canvas.itemconfig(fill, image=theme.stretched(
                "fill", max(1, int(x - left)), track_height))
            number = variable.get()
            canvas.itemconfig(value, text=f"{number:.2f}" if step < 1 else f"{number}")

        def drag(event):
            share = (event.x - left - half) / (width - 2 * half)
            number = low + round(min(max(share, 0), 1) * (high - low) / step) * step
            number = int(number) if isinstance(step, int) else round(number, 2)
            if number != variable.get():
                variable.set(number)
                draw()
                changed()

        canvas.tag_bind(tag, "<ButtonPress-1>", drag)
        canvas.tag_bind(tag, "<B1-Motion>", drag)
        draw()
        self.y += 24 + knob.height()

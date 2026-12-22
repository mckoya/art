# The app's look

Everything in `original` draws the window. Replace a picture, keep its file name,
then press **Reload theme** in the app to see it. Only `wallpaper` and
`panel_wallpaper` are optional.

| File | What it is |
|---|---|
| `logo.png` | Title at the top. Any size: large ones shrink to fit 252 x 64 |
| `background.png` | Side panel, repeated to fill it |
| `backdrop.png` | Area behind your art, repeated to fill it |
| `wallpaper.png` or `.jpg` | One full picture behind your art, used instead of `backdrop.png`. The window starts at 870 x 780 for this area; other sizes are scaled and trimmed to fit |
| `panel_wallpaper.png` or `.jpg` | One full picture behind the sliders, used instead of `background.png`. The panel starts at 280 x 780 |
| `frame.png` | Border around your art (keep the middle transparent) |
| `button.png` | Button at rest |
| `button_hover.png` | Button with the mouse over it |
| `button_down.png` | Button being clicked, or the selected one |
| `track.png` | Slider groove |
| `fill.png` | Filled part of the groove |
| `knob.png` | The thing you drag |

Buttons, grooves and the frame stretch to fit. Their corners (`border` pixels) stay
as you drew them, and only the edges and middle stretch.

## theme.json

| Setting | Meaning |
|---|---|
| `scale` | How much to blow up your pixels. `3` turns a 16 px drawing into 48 px. |
| `smooth` | `false` keeps pixel art crisp. |
| `border` | Corner size, in the pixels you drew. |
| `art_margin` | Space around your art. Raise it to see more of the background. |
| `frame_width` | Thickness of the frame around your art, on screen. |
| `font`, `bold` | Any font installed on your computer. |
| `text`, `muted`, `selected_text` | Text colors. |

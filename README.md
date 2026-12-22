# Art

welcome to my vibecoded slop repo that i made to see if i could make some cool stuff out of my art. feel free to use however you want add suggestions yada yada yada i'll see where this goes. 
anyways heres the claude slop that explains how to use it for all my friends in the #world

## Setup

```bash
pip install -r requirements.txt
```

## Use it in a window (live sliders)

```bash
python window.py
```

Click **Open image...**, then drag the sliders and watch it redraw. **Save PNG...** saves what you see.

## Use it in the browser

```bash
streamlit run app.py
```

Upload an image, pick an effect, drag the sliders, download the PNG.

## Use it from the command line

```bash
python neon_topo.py examples/sunset.png
```

All six effects are saved to `output/`. Run `python neon_topo.py --help` for the settings.

## Effects

![The six effects on a sample sunset](examples/preview.png)

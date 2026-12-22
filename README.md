# Art

Neon and topographic effects for 2D art. Brightness sets the shape; color comes from your image.

## Setup

```bash
pip install -r requirements.txt
```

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

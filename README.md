# Art

welcome to my vibecoded slop repo that i made to see if i could make some cool stuff out of my art. feel free to use however you want add suggestions yada yada yada i'll see where this goes. 
anyways heres the claude slop that explains how to use it for all my friends in the #world
everything written in this guide onwards is slop i must admit. but its a good guide for any of yall who just wanna tinker around w this for fun
pls lmk if you have any suggestions plsplsplsplslpslpslpslps 
insta: @brsb0

![Some of the effects on a sample sunset](examples/preview.png)

You pick a picture, pick an effect, drag some sliders, and save the result. No coding needed, just a few copy and pastes. Your pictures stay on your computer.

## 1. Download it

[**Click here to download the ZIP**](https://github.com/mckoya/art/archive/refs/heads/main.zip), then unzip it (on Windows: right-click it and choose **Extract All**). You get a folder called `art-main`.

## 2. Set it up (only once)

Follow the part for your computer. Paste the commands one line at a time and press Enter after each. Installing can take a few minutes.

### Windows

1. Install Python from [python.org/downloads](https://www.python.org/downloads/). If the installer shows **Add Python to PATH**, tick it.
2. Open the `art-main` folder until you can see `window.py`. Click the address bar at the top of the window, type `cmd` and press Enter. A black box opens.
3. Paste these:

```
py -m venv .venv
```

```
.venv\Scripts\activate
```

```
python -m pip install -r requirements.txt
```

```
python window.py
```

### Mac

1. Install Python from [python.org/downloads/macos](https://www.python.org/downloads/macos/).
2. Open the **Terminal** app. Type `cd ` (with a space after it), drag the `art-main` folder into the Terminal window, and press Enter.
3. Paste these:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
python -m pip install -r requirements.txt
```

```bash
python window.py
```

### Linux

1. Install Python and the window toolkit. On Ubuntu, Debian or Mint:

```bash
sudo apt install python3 python3-venv python3-tk
```

On Fedora:

```bash
sudo dnf install python3 python3-tkinter
```

2. Right-click inside the `art-main` folder and choose **Open in Terminal**.
3. Paste these:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
python -m pip install -r requirements.txt
```

```bash
python window.py
```

## 3. Make art

1. Click **Open image...** and pick a picture (PNG, JPG or TIF). There's a test one in the `examples` folder.
2. Choose an **Effect**.
3. Drag the sliders and watch it change.
4. Click **Save PNG...** when you like it.

| Slider | What it does |
|---|---|
| Original image opacity | Fades your picture in under the effect. Slide up for a softer look. |
| Contour levels / density | More or fewer lines, threads or dust (some effects ignore it). |
| Glow | How strong the neon glow is. |
| Neon lift | 0 keeps your exact colors, 1 makes them as bright as possible. |
| Relief height | How tall Ridgelines, Terrain mesh and Stacked layers get. |
| Detail | Lower is faster. Higher saves a bigger picture, up to the size of your original. |
| Seed | Reshuffles Silk threads, Stardust and Liquid topo. |

For a softer, dreamier look, open the **Mood and brush** tab:

![Softer looks and painted areas](examples/ethereal.png)

| Control | What it does |
|---|---|
| Softness | Melts hard lines into soft light. |
| Dream haze | Adds a misty bloom in your picture's colors. |
| Smoke drift | Makes the light rise and sway. |
| Apply effect to | Keeps the effect to bright areas, dark areas or outlines. Choose **painted areas** to drag it onto your picture with a brush. |

## Make your own textures

A texture is any picture you use to shape an effect. **Bright marks show, black does nothing**, and the colors still come from your art.

- **Draw one:** in Procreate, Photoshop, Krita or similar, make a square canvas (about 1000 x 1000), fill it black and paint in white. Soft brushes give the most ethereal results. Save as PNG.
- **Use paper:** draw with ink or pencil, splatter paint or make a rubbing, then photograph it in even light. Tick **Dark marks on light paper**.
- **Photograph things:** frost, smoke, water reflections, lace, leaves against the sky.

In the window, open the **Texture** tab and click **Load texture...**. There are three to try in the `textures` folder.

| Mode | What it does | Try drawing |
|---|---|---|
| glow through | The effect only shines where your texture is bright. | brush strokes, mist, lace |
| overlay | Adds your marks as light, in your art's colors. | grain, scratches, speckles |
| warp | Your texture bends the effect. | soft blurry waves |
| motes | Scatters copies of your texture around bright areas. | one small shape: a star, petal or feather |

## Opening it again later

Open a terminal in the `art-main` folder the same way as before, then paste two lines.

Windows:

```
.venv\Scripts\activate
```

```
python window.py
```

Mac and Linux:

```bash
source .venv/bin/activate
```

```bash
python window.py
```

## If something goes wrong

| You see | Try this |
|---|---|
| `py` or `python3` is not recognized / not found | Install Python (step 2), then close the terminal and open a new one. |
| `No module named 'tkinter'` | Windows: run the Python installer again, choose **Modify**, tick **tcl/tk**. Mac with Homebrew: `brew install python-tk`. Linux: see the install line above. Then delete the `.venv` folder and set up again. |
| `No module named` something else | You skipped the `activate` line, or the install line didn't finish. Run them again. |
| `externally-managed-environment` | Run the `activate` line first. |
| `can't open file ... window.py` | The terminal is in the wrong folder. It needs to be the one with `window.py` in it. |
| Mac: blank or grey window | Install Python from python.org, delete the `.venv` folder and set up again. |

## Extras

Run these after the `activate` line.

A version that runs in your web browser:

```bash
streamlit run app.py
```

Save every effect at once into an `output` folder:

```bash
python neon_topo.py examples/sunset.png
```

Run `python neon_topo.py --help` to see the settings.

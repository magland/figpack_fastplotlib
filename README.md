# figpack_fastplotlib

A [figpack](https://github.com/flatironinstitute/figpack) extension that embeds interactive
[fastplotlib](https://github.com/fastplotlib/fastplotlib) figures, including `NDWidget`, in a figpack figure.
The fastplotlib script runs in the viewer's browser with Pyodide and WebGPU, so no Python kernel is needed.

## Live examples

Open in Chrome or Edge 137+ (WebGPU and WebAssembly JSPI are required; Safari and Firefox are not supported yet). The very first visit can take 10–20 s
while the browser compiles GPU shaders; later visits load in a few seconds.

| Example | What it shows | Source |
|---|---|---|
| [NDWidget: movie + traces](https://figures.figpack.org/figures/default/08470a5373d7edb33b1b1be8/index.html) | A movie `[time, m, n]` linked to 12 traces; time slider, play/pause, scrolling trace window | [ndwidget_movie_traces.py](examples/ndwidget_movie_traces.py) |
| [NDWidget: 4D volume](https://figures.figpack.org/figures/default/592ff98a5458f1404ecc2b8b/index.html) | A `[time, depth, m, n]` array with a slider for each of time and depth | [ndwidget_4d_volume.py](examples/ndwidget_4d_volume.py) |
| [Figure gallery](https://figures.figpack.org/figures/default/535038ff5e72ab3c3b00ec90/index.html) | A plain 2×2 `fpl.Figure`: colormapped line, scatter, image, line stack | [figure_gallery.py](examples/figure_gallery.py) |
| [3D Lorenz attractor](https://figures.figpack.org/figures/default/f873f14a29f8dfc58e29357a/index.html) | 3D lines with an orbit camera, computed in the browser | [lorenz_3d.py](examples/lorenz_3d.py) |

## Install

```bash
pip install git+https://github.com/magland/figpack_fastplotlib
```

You don't need fastplotlib installed locally; it is installed in the browser.

## Usage

```python
import numpy as np
import figpack_fastplotlib as ffp

movie = np.random.rand(200, 128, 128).astype(np.float32)

def script():  # runs in the browser; only its body is used
    ndw = fpl.NDWidget(ranges={"time": (0, data["movie"].shape[0], 1)}, canvas=canvas)
    ndw[0, 0].add_nd_image(data["movie"], ("time", "m", "n"), ("m", "n"))
    ndw.show()

ffp.FastplotlibView(script, data={"movie": movie}).show(title="NDWidget", open_in_browser=True)
```

Names available to the script: `fpl`, `np`, `canvas` (pass it as `canvas=canvas`), `data`
(the numpy arrays you passed) and `params` (the JSON values you passed). The script can't see
variables from your local Python session.

A `FastplotlibView` is an ordinary figpack view, so it can go inside `figpack.views.Box`, tabs, and other layouts.
Pass `show_log=True` to show the script's printed output under the plot.

## Reproducing the examples

```bash
git clone https://github.com/magland/figpack_fastplotlib
cd figpack_fastplotlib
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Each script in `examples/` runs in one of three ways:

```bash
python examples/ndwidget_movie_traces.py                   # open locally with figpack's server
python examples/ndwidget_movie_traces.py --save out_dir    # save a static figure folder
python -m http.server -d out_dir                           # ...and serve it, then open http://localhost:8000
FIGPACK_API_KEY=<your key> python examples/ndwidget_movie_traces.py --upload   # upload to figpack
```

`--upload` prints the figure URL. Uploaded figures expire after 24 hours unless you pin them with
"Manage Figure" → Pin on the figure page. The example data is synthetic and seeded, so each script
reproduces the same figure.

## How it works

- **Python side:** `FastplotlibView` stores the script, `params`, package lists, and each array in
  `data` in the figure's zarr store. int64, float16 and bool are converted for storage and restored in the browser.
- **Browser side** (`fastplotlib_view.js`): loads Pyodide once per page from jsDelivr and installs the
  WebGPU-capable wgpu, pygfx and rendercanvas wheels, then `fastplotlib==0.7.0`. Each view runs in its own
  namespace with its own `<div class="renderview-wrapper">` canvas.
- **`pyodide_shim.py`:** fastplotlib 0.7.0's NDWidget uses a thread pool, and Pyodide has no threads.
  The shim replaces those helpers with inline versions (upstream issue fastplotlib#1103).

## Caveats

- Needs WebGPU plus WebAssembly JSPI (stack switching): Chrome or Edge 137+. Safari has WebGPU but no JSPI,
  and Firefox has JSPI only behind a flag, so neither works yet; the view says so instead of failing with a traceback.
- WebGPU-in-Pyodide isn't released yet. The default `base_packages` are preview wheels from wgpu-py PR #753,
  pygfx PR #1273 and rendercanvas PR #258, the same ones fastplotlib's "browser" docs use. They could disappear;
  override `base_packages` / `packages` once releases land.
- First load downloads Pyodide and the packages (tens of MB). The arrays are stored in the figure itself,
  so large movies make large figures.

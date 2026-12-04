# figpack_fastplotlib

A [figpack](https://github.com/flatironinstitute/figpack) extension that embeds interactive
[fastplotlib](https://github.com/fastplotlib/fastplotlib) figures, including `NDWidget`, in a figpack figure.
The fastplotlib script runs in the viewer's browser with Pyodide and WebGPU, so no Python kernel is needed.

```bash
pip install git+https://github.com/magland/figpack_fastplotlib
```

You don't need fastplotlib installed locally; it is installed in the browser.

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

See `examples/example_ndwidget.py` for an NDWidget (movie linked to traces) next to a plain `fpl.Figure`:

```bash
python examples/example_ndwidget.py            # open with figpack's local server
python examples/example_ndwidget.py out_dir    # or save a static figure; serve it with python -m http.server -d out_dir
```

## How it works

- **Python side:** `FastplotlibView` stores the script, `params`, package lists, and each array in
  `data` in the figure's zarr store. int64, float16 and bool are converted for storage and restored in the browser.
- **Browser side** (`fastplotlib_view.js`): loads Pyodide once per page from jsDelivr and installs the
  WebGPU-capable wgpu, pygfx and rendercanvas wheels, then `fastplotlib==0.7.0`. Each view runs in its own
  namespace with its own `<div class="renderview-wrapper">` canvas.
- **`pyodide_shim.py`:** fastplotlib 0.7.0's NDWidget uses a thread pool, and Pyodide has no threads.
  The shim replaces those helpers with inline versions (upstream issue fastplotlib#1103).

## Caveats

- Needs WebGPU plus JSPI, so a recent Chromium-based browser.
- WebGPU-in-Pyodide isn't released yet. The default `base_packages` are preview wheels from wgpu-py PR #753,
  pygfx PR #1273 and rendercanvas PR #258, the same ones fastplotlib's "browser" docs use. They could disappear;
  override `base_packages` / `packages` once releases land.
- First load downloads Pyodide and the packages (tens of MB). The arrays are stored in the figure itself,
  so large movies make large figures.

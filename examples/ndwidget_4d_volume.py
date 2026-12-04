"""
NDWidget with two slider dims: a 4D array [time, depth, m, n] of drifting blobs.
NDWidget makes a slider for each non-displayed dim, so you get both "time" and "depth".
"""

import numpy as np
from figpack_fastplotlib import FastplotlibView
from _common import publish


def make_volume(T=60, Z=16, N=112, n_blobs=6, seed=0):
    rng = np.random.default_rng(seed)
    z, y, x = np.meshgrid(
        np.linspace(0, 1, Z), np.linspace(0, 1, N), np.linspace(0, 1, N), indexing="ij"
    )
    start = rng.uniform(0.2, 0.8, size=(n_blobs, 3))
    vel = rng.uniform(-0.005, 0.005, size=(n_blobs, 3))
    vol = np.zeros((T, Z, N, N), dtype=np.float32)
    for t in range(T):
        for c in np.clip(start + t * vel, 0.05, 0.95):
            vol[t] += np.exp(-((z - c[0]) ** 2 / 0.02 + (y - c[1]) ** 2 / 0.004 + (x - c[2]) ** 2 / 0.004))
    vol /= vol.max()
    return (vol * 255).astype(np.uint8)  # uint8 keeps the figure small


def script():
    vol = data["volume"]  # [time, depth, m, n]
    T, Z = vol.shape[:2]
    ndw = fpl.NDWidget(ranges={"time": (0, T, 1), "depth": (0, Z, 1)}, canvas=canvas)
    ndw[0, 0].add_nd_image(
        vol,
        ("time", "depth", "m", "n"),  # names of all dims, in array order
        ("m", "n"),  # displayed dims; the rest become sliders
        name="volume",
        graphic_kwargs={"vmin": 0, "vmax": 255},  # fixed contrast for all slices
    )
    ndw.indices = {"time": 0, "depth": Z // 2}
    ndw.show()


if __name__ == "__main__":
    view = FastplotlibView(script, data={"volume": make_volume()})
    publish(
        view,
        title="fastplotlib NDWidget: 4D volume",
        description=__doc__.strip()
        + "\n\nRendered in your browser with Pyodide + WebGPU (needs a Chromium-based browser).",
    )

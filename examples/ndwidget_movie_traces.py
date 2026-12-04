"""
NDWidget: a movie [time, m, n] linked to traces [cell, time]. Dragging the time slider
or pressing play moves both, and the traces scroll with a cursor at the current time.
"""

import numpy as np
from figpack_fastplotlib import FastplotlibView
from _common import publish


def make_data(T=200, N=160, n_cells=12, seed=0):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:N, 0:N] / N
    movie = np.stack(
        [
            np.sin(12 * xx + k / 15) * np.cos(9 * yy - k / 25)
            + 0.2 * np.sin(30 * xx * yy - k / 10)
            for k in range(T)
        ]
    ).astype(np.float32)
    t = np.arange(T, dtype=np.float32)
    traces = np.stack(
        [np.sin(t / (6 + 2 * i)) + 0.1 * rng.standard_normal(T) for i in range(n_cells)]
    ).astype(np.float32)
    return movie, traces


def script():
    # Runs in the browser. `data`, `params`, `canvas`, `fpl` and `np` are provided.
    movie = data["movie"]  # [time, m, n]
    ys = data["traces"]  # [cell, time]
    T = movie.shape[0]
    xs = np.broadcast_to(np.arange(T, dtype=np.float32), ys.shape)
    traces = np.stack([xs, ys], axis=-1)  # [cell, time, xy]

    ndw = fpl.NDWidget(
        ranges={"time": (0, T, 1)},
        shape=(1, 2),
        names=["movie", "traces"],
        canvas=canvas,
    )
    ndw["movie"].add_nd_image(movie, ("time", "m", "n"), ("m", "n"), name="movie")
    ndw["traces"].add_nd_timeseries(
        traces,
        ("cell", "time", "xy"),
        ("cell", "time", "xy"),
        display_window=params["display_window"],
        name="traces",
    )
    ndw.show()


if __name__ == "__main__":
    movie, traces = make_data()
    view = FastplotlibView(
        script,
        data={"movie": movie, "traces": traces},
        params={"display_window": 80},
    )
    publish(
        view,
        title="fastplotlib NDWidget: movie + traces",
        description=__doc__.strip()
        + "\n\nRendered in your browser with Pyodide + WebGPU (needs a Chromium-based browser).",
    )

"""
figpack + fastplotlib: an NDWidget (movie linked to traces) and a plain fastplotlib Figure,
both running in the viewer's browser via Pyodide + WebGPU.

    python example_ndwidget.py            # open with figpack's local server
    python example_ndwidget.py out_dir    # save a static figure folder instead
"""

import sys

import numpy as np
import figpack.views as vv
from figpack_fastplotlib import FastplotlibView


def make_data(T=300, N=256, n_cells=12, seed=0):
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
        [np.sin(t / (10 + 3 * i)) + 0.1 * rng.standard_normal(T) for i in range(n_cells)]
    ).astype(np.float32)
    return movie, traces


def ndwidget_script():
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
    print("NDWidget ready:", ndw.indices)


def figure_script():
    x = np.linspace(0, 4 * np.pi, 500, dtype=np.float32)
    fig = fpl.Figure(shape=(1, 2), names=[["sine", "scatter"]], canvas=canvas)
    fig["sine"].add_line(np.column_stack([x, np.sin(x)]), thickness=3, cmap="viridis")
    pts = data["points"]
    fig["scatter"].add_scatter(pts, sizes=4, cmap="plasma", cmap_transform=pts[:, 1])
    fig.show()


def main():
    movie, traces = make_data()
    rng = np.random.default_rng(1)
    points = rng.standard_normal((2000, 2)).astype(np.float32)

    view = vv.Box(
        direction="vertical",
        show_titles=True,
        items=[
            vv.LayoutItem(
                FastplotlibView(
                    ndwidget_script,
                    data={"movie": movie, "traces": traces},
                    params={"display_window": 100},
                    show_log=True,
                ),
                title="NDWidget: movie linked to traces",
                stretch=3,
            ),
            vv.LayoutItem(
                FastplotlibView(figure_script, data={"points": points}),
                title="fastplotlib Figure",
                stretch=2,
            ),
        ],
    )
    title = "fastplotlib in figpack"
    description = (
        "fastplotlib running in your browser via Pyodide + WebGPU "
        "(needs a Chromium-based browser)."
    )
    if len(sys.argv) > 1:
        view.save(sys.argv[1], title=title, description=description)
        print(f"Saved to {sys.argv[1]}")
    else:
        view.show(title=title, description=description, open_in_browser=True)


if __name__ == "__main__":
    main()

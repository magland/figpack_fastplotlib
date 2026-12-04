"""
A plain fastplotlib Figure (no NDWidget): a colormapped line, a scatter plot,
an image, and a line stack, each in its own pan/zoom subplot.
"""

import numpy as np
from figpack_fastplotlib import FastplotlibView
from _common import publish


def script():
    fig = fpl.Figure(
        shape=(2, 2),
        names=[["line", "scatter"], ["image", "line stack"]],
        canvas=canvas,
    )

    x = np.linspace(0, 4 * np.pi, 500, dtype=np.float32)
    fig["line"].add_line(np.column_stack([x, np.sin(x) * np.exp(-x / 8)]), thickness=4, cmap="viridis")

    pts = data["points"]
    fig["scatter"].add_scatter(pts, sizes=4, cmap="plasma", cmap_transform=np.hypot(pts[:, 0], pts[:, 1]))

    fig["image"].add_image(data["image"], cmap="magma")

    fig["line stack"].add_line_stack(data["waves"], cmap="tab10", separation=(0, 2.5, 0), thickness=2)

    fig.show()


if __name__ == "__main__":
    rng = np.random.default_rng(1)
    points = rng.standard_normal((3000, 2)).astype(np.float32)
    yy, xx = np.mgrid[-3:3:256j, -3:3:256j]
    image = (np.sin(xx * yy * 2) * np.exp(-(xx**2 + yy**2) / 6)).astype(np.float32)
    t = np.linspace(0, 10, 400, dtype=np.float32)
    ys = np.stack([np.sin(t * (1 + i / 3)) + 0.15 * rng.standard_normal(t.size) for i in range(8)])
    waves = np.stack([np.broadcast_to(t, ys.shape), ys], axis=-1).astype(np.float32)  # [line, point, xy]

    view = FastplotlibView(script, data={"points": points, "image": image, "waves": waves})
    publish(
        view,
        title="fastplotlib Figure gallery",
        description=__doc__.strip()
        + "\n\nRendered in your browser with Pyodide + WebGPU (needs a Chromium-based browser).",
    )

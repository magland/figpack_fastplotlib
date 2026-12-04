"""
A 3D fastplotlib plot: three Lorenz attractor trajectories with an orbit camera
(drag to rotate, scroll to zoom). The trajectories are computed in the browser.
"""

from figpack_fastplotlib import FastplotlibView
from _common import publish


def script():
    def lorenz(p, n, dt=0.005, s=10.0, r=28.0, b=8 / 3):
        out = np.empty((n, 3), dtype=np.float32)
        x, y, z = p
        for i in range(n):
            x, y, z = x + dt * s * (y - x), y + dt * (x * (r - z) - y), z + dt * (x * y - b * z)
            out[i] = (x, y, z)
        return out

    fig = fpl.Figure(cameras="3d", controller_types="orbit", canvas=canvas)
    for p0, cmap in zip(params["starts"], ["viridis", "plasma", "cool"]):
        fig[0, 0].add_line(lorenz(p0, params["n_steps"]), thickness=2, cmap=cmap)
    fig.show()


if __name__ == "__main__":
    view = FastplotlibView(
        script,
        params={"starts": [[0.0, 1.0, 1.05], [0.0, 1.0, 1.06], [0.0, 1.0, 1.07]], "n_steps": 6000},
    )
    publish(
        view,
        title="fastplotlib 3D: Lorenz attractor",
        description=__doc__.strip()
        + "\n\nRendered in your browser with Pyodide + WebGPU (needs a Chromium-based browser).",
    )

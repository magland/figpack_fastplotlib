"""
FastplotlibView - run a fastplotlib script in the browser (Pyodide + WebGPU) inside a figpack figure
"""

import inspect
import json
import os
import textwrap
from typing import Any, Callable, Dict, List, Optional, Union

import numpy as np

import figpack

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))

DEFAULT_PYODIDE_VERSION = "314.0.7"

# WebGPU-in-Pyodide support is not in any released wgpu-py / pygfx / rendercanvas yet.
# These are the preview wheels used by fastplotlib's own "browser" docs build.
# They must be installed before fastplotlib so micropip doesn't try the desktop wgpu wheels.
DEFAULT_BASE_PACKAGES = [
    "https://rendercanvas--258.org.readthedocs.build/258/_static/rendercanvas-2.7.2-py3-none-any.whl",
    "https://wgpu-py--753.org.readthedocs.build/en/753/_static/wgpu-0.32.0-py3-none-any.whl",
    "https://pygfx--1273.org.readthedocs.build/1273/_static/pygfx-0.17.0-py3-none-any.whl",
    "imgui-bundle",
    "uharfbuzz",
    "hsluv",
    "pylinalg",
    "jinja2",
    "httpx",
    "trimesh",
    "gltflib",
    "imageio",
]

DEFAULT_PACKAGES = ["fastplotlib==0.7.0"]


def _read(name: str) -> str:
    with open(os.path.join(_THIS_DIR, name), "r", encoding="utf-8") as f:
        return f.read()


_extension = figpack.FigpackExtension(
    name="figpack-fastplotlib",
    javascript_code=_read("fastplotlib_view.js"),
    version="0.1.0",
)


def _to_browser_array(arr: Any) -> np.ndarray:
    """Convert to a dtype the figpack frontend can read (no 64-bit ints, float16 or bool)."""
    a = np.ascontiguousarray(np.asarray(arr))
    if a.dtype == np.bool_:
        return a.astype(np.uint8)
    if a.dtype == np.float16:
        return a.astype(np.float32)
    if a.dtype in (np.int64, np.uint64):
        info = np.iinfo(np.int32) if a.dtype == np.int64 else np.iinfo(np.uint32)
        if a.size == 0 or (a.min() >= info.min and a.max() <= info.max):
            return a.astype(np.int32 if a.dtype == np.int64 else np.uint32)
        return a.astype(np.float64)
    if a.dtype.kind not in "fiu":
        raise TypeError(f"Unsupported dtype for FastplotlibView data: {a.dtype}")
    return a


class FastplotlibView(figpack.ExtensionView):
    """
    A figpack view that runs a fastplotlib script in the viewer's browser.

    The script runs in Pyodide and renders with WebGPU, so the figure stays fully
    interactive (pan/zoom, imgui controls, NDWidget sliders and playback) without a
    Python kernel. The script cannot see variables from your Python session; pass
    numpy arrays through ``data`` and JSON-serializable values through ``params``.

    Names available to the script:
        fpl      -- the fastplotlib module
        np       -- numpy
        canvas   -- a RenderCanvas bound to this view; pass it as ``canvas=canvas``
                    to ``fpl.Figure(...)`` / ``fpl.NDWidget(...)``
        data     -- dict of numpy arrays (original dtypes and shapes)
        params   -- dict of JSON values

    The script should create a figure/widget with ``canvas=canvas`` and call ``.show()``.

    Requires a browser with WebGPU and WebAssembly JSPI: Chrome or Edge 137+. Safari and Firefox are not supported yet.
    """

    def __init__(
        self,
        script: Union[str, Callable[[], Any]],
        *,
        data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        extra_packages: Optional[List[str]] = None,
        packages: Optional[List[str]] = None,
        base_packages: Optional[List[str]] = None,
        pyodide_version: str = DEFAULT_PYODIDE_VERSION,
        show_log: bool = False,
    ):
        """
        Args:
            script: Python source to run in the browser, or a function whose *body* is used
                (the function is never called locally).
            data: Named numpy arrays made available to the script as ``data[name]``.
            params: JSON-serializable values made available as ``params[name]``.
            extra_packages: Additional micropip requirements (e.g. ``["scipy"]``).
            packages: Override the fastplotlib requirement (default ``["fastplotlib==0.7.0"]``).
            base_packages: Override the WebGPU-capable wgpu/pygfx/rendercanvas wheels and
                their dependencies, installed before ``packages``.
            pyodide_version: Pyodide release loaded from the jsDelivr CDN.
            show_log: Show a log strip with the script's stdout/stderr under the plot.
        """
        super().__init__(extension=_extension, view_type="fastplotlib.FastplotlibView")
        self.script = _script_source(script)
        self.data = {k: np.asarray(v) for k, v in (data or {}).items()}
        self.params = dict(params or {})
        json.dumps(self.params)  # fail early if not JSON-serializable
        self.extra_packages = list(extra_packages or [])
        self.packages = list(packages) if packages is not None else list(DEFAULT_PACKAGES)
        self.base_packages = (
            list(base_packages) if base_packages is not None else list(DEFAULT_BASE_PACKAGES)
        )
        self.pyodide_version = pyodide_version
        self.show_log = show_log

    def write_to_zarr_group(self, group: figpack.Group) -> None:
        super().write_to_zarr_group(group)

        group.attrs["fpl_script"] = self.script
        group.attrs["fpl_params"] = json.dumps(self.params)
        group.attrs["fpl_base_packages"] = json.dumps(self.base_packages)
        group.attrs["fpl_packages"] = json.dumps(self.packages + self.extra_packages)
        group.attrs["fpl_pyodide_version"] = self.pyodide_version
        group.attrs["fpl_show_log"] = bool(self.show_log)
        group.attrs["fpl_pyodide_shim"] = _read("pyodide_shim.py")

        data_info = {}
        data_group = group.create_group("data")
        for name, arr in self.data.items():
            stored = _to_browser_array(arr)
            data_group.create_dataset(name, data=stored)
            data_info[name] = {
                "shape": list(arr.shape),
                "dtype": str(arr.dtype),  # original dtype, restored in the browser
                "stored_dtype": str(stored.dtype),
            }
        group.attrs["fpl_data_info"] = json.dumps(data_info)


def _script_source(script: Union[str, Callable[[], Any]]) -> str:
    if isinstance(script, str):
        return textwrap.dedent(script)
    if callable(script):
        src = textwrap.dedent(inspect.getsource(script))
        lines = src.splitlines()
        # drop decorators and the def line(s), keep the body
        i = 0
        while not lines[i].lstrip().startswith("def "):
            i += 1
        while not lines[i].rstrip().endswith(":"):
            i += 1
        return textwrap.dedent("\n".join(lines[i + 1 :]))
    raise TypeError("script must be a string or a function")

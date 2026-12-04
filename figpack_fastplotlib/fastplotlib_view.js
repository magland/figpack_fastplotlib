/**
 * figpack-fastplotlib: runs a fastplotlib script in Pyodide (WebGPU) inside a figpack view.
 *
 * One Pyodide instance is shared by every FastplotlibView on the page; each view gets
 * its own Python namespace and its own <div class="renderview-wrapper"> canvas.
 */

(() => {
  const VIEW_TYPE = "fastplotlib.FastplotlibView";
  const EXTENSION_NAME = "figpack-fastplotlib";

  let pyodidePromise = null; // shared across views
  let pyodideVersionLoaded = null;
  let queue = Promise.resolve(); // serialize Python work between views
  let viewCounter = 0;
  let activeLog = null; // log sink of the view whose Python is running

  const serialized = (fn) => {
    const p = queue.then(fn, fn);
    queue = p.catch(() => {});
    return p;
  };

  const loadScript = (src) =>
    new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = () => resolve();
      s.onerror = () => reject(new Error(`Failed to load ${src}`));
      document.head.appendChild(s);
    });

  const getPyodide = (version, basePackages, onStatus) => {
    if (pyodidePromise) {
      if (version !== pyodideVersionLoaded)
        console.warn(
          `[${EXTENSION_NAME}] Pyodide ${pyodideVersionLoaded} already loaded; ignoring request for ${version}`,
        );
      return pyodidePromise;
    }
    pyodideVersionLoaded = version;
    pyodidePromise = (async () => {
      if (!window.loadPyodide) {
        onStatus(`Loading Pyodide ${version}...`);
        await loadScript(`https://cdn.jsdelivr.net/pyodide/v${version}/full/pyodide.js`);
      }
      const pyodide = await window.loadPyodide();
      const route = (isErr) => (s) => {
        (isErr ? console.warn : console.log)(`[fastplotlib] ${s}`);
        if (activeLog) activeLog(s, isErr);
      };
      pyodide.setStdout({ batched: route(false) });
      pyodide.setStderr({ batched: route(true) });
      onStatus("Installing wgpu / pygfx / rendercanvas...");
      await pyodide.loadPackage("micropip");
      await pyodide.pyimport("micropip").install(basePackages);
      return pyodide;
    })();
    pyodidePromise.catch(() => {
      pyodidePromise = null; // allow a retry on the next render
    });
    return pyodidePromise;
  };

  let shimApplied = false;

  const el = (tag, style, text) => {
    const e = document.createElement(tag);
    if (style) e.style.cssText = style;
    if (text !== undefined) e.textContent = text;
    return e;
  };

  const render = (params) => {
    const { container, zarrGroup, width, height, onResize } = params;
    const attrs = zarrGroup.attrs;
    const showLog = !!attrs.fpl_show_log;
    const logHeight = showLog ? 90 : 0;
    const viewId = `figpack-fastplotlib-${++viewCounter}`;
    let destroyed = false;
    let ns = null;

    container.innerHTML = "";
    container.style.position = "relative";
    container.style.overflow = "hidden";

    const wrapper = el("div", `width:${width}px;height:${height - logHeight}px;`);
    wrapper.id = viewId;
    wrapper.className = "renderview-wrapper";
    container.appendChild(wrapper);

    const status = el(
      "div",
      "position:absolute;inset:0;display:flex;align-items:center;justify-content:center;" +
        "font:13px system-ui,sans-serif;color:#666;background:#f7f7f7;text-align:center;padding:16px;",
      "Starting fastplotlib...",
    );
    container.appendChild(status);
    const setStatus = (s) => {
      if (!destroyed) status.textContent = s;
    };

    let logEl = null;
    if (showLog) {
      logEl = el(
        "div",
        `height:${logHeight}px;overflow:auto;white-space:pre-wrap;font:11px ui-monospace,monospace;` +
          "background:#f3f3f3;border-top:1px solid #ccc;padding:4px 6px;box-sizing:border-box;",
      );
      container.appendChild(logEl);
    }
    const log = (s, isErr) => {
      if (!logEl) return;
      const line = el("div", isErr ? "color:#b00020" : "", s);
      logEl.appendChild(line);
      logEl.scrollTop = logEl.scrollHeight;
    };

    const showError = (msg) => {
      if (destroyed) return;
      status.style.alignItems = "flex-start";
      status.style.justifyContent = "flex-start";
      status.style.overflow = "auto";
      status.innerHTML = "";
      status.appendChild(el("div", "font-weight:600;margin-bottom:6px;color:#b00020;", "fastplotlib view failed"));
      status.appendChild(el("pre", "margin:0;font:11px ui-monospace,monospace;white-space:pre-wrap;text-align:left;", msg));
    };

    // Shown instead of a traceback when the browser can't run the view at all.
    const showUnsupported = (missing) => {
      if (destroyed) return;
      status.innerHTML = "";
      const box = el("div", "max-width:440px;line-height:1.5;color:#333;");
      box.appendChild(el("div", "font-weight:600;font-size:15px;margin-bottom:8px;", "This browser can't run this figure"));
      box.appendChild(
        el(
          "div",
          "",
          `This figure runs fastplotlib in your browser and needs WebGPU and WebAssembly ` +
            `JSPI (stack switching). Your browser is missing ${missing}. ` +
            `Please open this page in Chrome or Edge, version 137 or later. ` +
            `Safari and Firefox aren't supported yet.`,
        ),
      );
      status.appendChild(box);
    };

    const missingFeatures = () => {
      const missing = [];
      if (!navigator.gpu) missing.push("WebGPU");
      // JSPI: Pyodide needs it for the synchronous WebGPU calls wgpu/pygfx make
      if (typeof WebAssembly === "undefined" || typeof WebAssembly.Suspending !== "function")
        missing.push("JSPI");
      return missing;
    };

    (async () => {
      const missing = missingFeatures();
      if (missing.length > 0) {
        showUnsupported(missing.join(" and "));
        return;
      }
      const version = attrs.fpl_pyodide_version;
      const basePackages = JSON.parse(attrs.fpl_base_packages || "[]");
      const packages = JSON.parse(attrs.fpl_packages || "[]");
      const dataInfo = JSON.parse(attrs.fpl_data_info || "{}");

      // fetch data while Pyodide loads
      const dataPromise = (async () => {
        const out = {};
        const names = Object.keys(dataInfo);
        if (names.length === 0) return out;
        const dg = await zarrGroup.getGroup("data");
        for (const name of names) {
          const arr = await dg.getDatasetData(name, {});
          if (!arr) throw new Error(`Could not load data array '${name}'`);
          out[name] = arr;
        }
        return out;
      })();

      const pyodide = await getPyodide(version, basePackages, setStatus);
      if (destroyed) return;

      await serialized(async () => {
        if (destroyed) return;
        activeLog = log;
        try {
          setStatus("Installing fastplotlib...");
          await pyodide.pyimport("micropip").install(packages);
          if (!shimApplied) {
            await pyodide.runPythonAsync(attrs.fpl_pyodide_shim);
            shimApplied = true;
          }
          setStatus("Loading data...");
          const arrays = await dataPromise;
          if (destroyed) return;

          ns = pyodide.globals.get("dict")();
          ns.set("_fp_arrays", pyodide.toPy(arrays, { depth: 1 }));
          ns.set("_fp_info", attrs.fpl_data_info || "{}");
          ns.set("_fp_params", attrs.fpl_params || "{}");
          ns.set("_fp_canvas_id", viewId);
          await pyodide.runPythonAsync(
            `
import json as _json
import numpy as np
import fastplotlib as fpl
from rendercanvas.pyodide import RenderCanvas as _RenderCanvas

def _fp_load():
    out = {}
    for name, info in _json.loads(_fp_info).items():
        a = np.frombuffer(_fp_arrays[name].to_bytes(), dtype=np.dtype(info["stored_dtype"]))
        a = a.reshape(info["shape"])
        if info["dtype"] != info["stored_dtype"]:
            a = a.astype(info["dtype"])
        out[name] = a
    return out

data = _fp_load()
params = _json.loads(_fp_params)
canvas = _RenderCanvas(canvas_element=_fp_canvas_id)
del _fp_arrays, _fp_load
`,
            { globals: ns },
          );
          setStatus("Running script...");
          await pyodide.runPythonAsync(attrs.fpl_script, { globals: ns });
          // The first frame can take seconds (WebGPU pipeline setup), so keep the
          // overlay until it has been drawn instead of showing an empty box.
          setStatus("Drawing first frame...");
          let removed = false;
          const removeStatus = () => {
            if (removed) return;
            removed = true;
            status.remove();
            // Lay out once more after the first frame, in case it was drawn
            // before the layout had settled (e.g. stacked subplot titles).
            setTimeout(() => {
              try {
                if (ns && !destroyed) ns.get("_fp_relayout")();
              } catch (e) {
                console.warn(`[${EXTENSION_NAME}] relayout failed`, e);
              }
            }, 0);
          };
          ns.set("_fp_on_first_frame", removeStatus);
          await pyodide.runPythonAsync(
            `
def _fp_relayout():
    # In Pyodide some subplot frames (e.g. titles) can keep a stale position after
    # show(); recompute the layout of every figure drawn on this view's canvas.
    figs = []
    for v in list(globals().values()):
        f = v if isinstance(v, fpl.Figure) else getattr(v, "figure", None)
        if isinstance(f, fpl.Figure) and f.canvas is canvas and f not in figs:
            figs.append(f)
    for f in figs:
        try:
            f._fpl_reset_layout()
        except Exception as e:
            print("relayout failed:", e)
    canvas.request_draw()

def _fp_hook_first_frame():
    _fp_relayout()
    if "_draw_frame" not in vars(canvas):  # the script registered no draw function
        _fp_on_first_frame()
        return
    draw = canvas._draw_frame
    def first_frame():
        try:
            return draw()
        finally:
            if canvas._draw_frame is first_frame:
                canvas._draw_frame = draw
            _fp_on_first_frame()
    canvas._draw_frame = first_frame
    canvas.request_draw()

_fp_hook_first_frame()
del _fp_hook_first_frame
`,
            { globals: ns },
          );
          setTimeout(removeStatus, 30000); // never leave the overlay up forever
        } finally {
          activeLog = null;
        }
      });
    })().catch((err) => {
      console.error(`[${EXTENSION_NAME}]`, err);
      const msg = String((err && err.message) || err);
      if (/stack switching not supported/i.test(msg)) {
        showUnsupported("working JSPI");
        return;
      }
      // keep the end of Python tracebacks, which has the actual error
      showError(msg.length > 4000 ? "..." + msg.slice(-4000) : msg);
    });

    onResize((w, h) => {
      wrapper.style.width = `${w}px`;
      wrapper.style.height = `${h - logHeight}px`;
    });

    return {
      destroy: () => {
        destroyed = true;
        if (ns) {
          try {
            ns.get("canvas").close();
          } catch (e) {
            /* canvas may not exist */
          }
          ns.destroy();
          ns = null;
        }
        container.innerHTML = "";
      },
    };
  };

  const fp = window.figpack_p1;
  fp.registerFPViewComponent({ name: VIEW_TYPE, render });
  fp.registerFPExtension({ name: EXTENSION_NAME });
})();

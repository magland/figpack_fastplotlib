"""
Runs once in Pyodide after fastplotlib is installed, before any user script.

fastplotlib 0.7.0's NDWidget uses a ThreadPoolExecutor and run_sync() (asyncio.run in a
helper thread). Pyodide can't start threads, so swap those helpers for inline versions.
Upstream: fastplotlib issue #1103 ("NDWidget without ThreadPoolExecutor for pyodide").
"""

import sys
import concurrent.futures as _cf
from concurrent.futures import Future as _Future


class _SyncExecutor(_cf.Executor):
    def __init__(self, *args, **kwargs):
        pass

    def submit(self, fn, /, *args, **kwargs):
        f = _Future()
        try:
            f.set_result(fn(*args, **kwargs))
        except BaseException as e:
            f.set_exception(e)
        return f

    def shutdown(self, wait=True, *, cancel_futures=False):
        pass


async def _run_in_thread_pool(executor, fn, *args, **kwargs):
    return fn(*args, **kwargs)


async def _wait_for_future(future):
    if future.done():
        return future.result()
    import asyncio

    return await asyncio.wrap_future(future)


def _run_sync(coro):
    # With the helpers above NDWidget's coroutines never suspend, so drive them inline.
    try:
        while True:
            yielded = coro.send(None)
            if yielded is not None:
                coro.close()
                raise RuntimeError(f"run_sync: coroutine tried to suspend on {yielded!r}")
    except StopIteration as e:
        return e.value


def _apply():
    import fastplotlib  # noqa: F401

    replacements = {
        "ThreadPoolExecutor": _SyncExecutor,
        "run_in_thread_pool": _run_in_thread_pool,
        "wait_for_future": _wait_for_future,
        "run_sync": _run_sync,
    }
    n = 0
    for name, mod in list(sys.modules.items()):
        if name.startswith("fastplotlib.widgets.nd_widget"):
            for attr, val in replacements.items():
                if hasattr(mod, attr):
                    setattr(mod, attr, val)
                    n += 1
    print(f"[figpack-fastplotlib] patched {n} NDWidget thread helpers for Pyodide")


_apply()

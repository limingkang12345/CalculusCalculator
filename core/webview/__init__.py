import importlib
import os
import sys


def backend_name():
    forced = os.environ.get("CALC_WEBVIEW_BACKEND", "").strip().lower()
    if forced in ("linux", "webengine", "qtwebengine"):
        return "linux"
    if forced in ("win", "windows", "webview2", "qtwebview2"):
        return "win"
    return "win" if sys.platform.startswith("win") else "linux"


def create_webview(parent=None, title="", hint="", reveal_delay_ms=80, show_loading=True):
    module = importlib.import_module("." + backend_name(), __package__)
    try:
        from core.preload import defer_webview_creation

        pending = defer_webview_creation(
            parent, module, title=title, hint=hint, reveal_delay_ms=reveal_delay_ms
        )
        if pending is not None:
            return pending
    except Exception:
        pass
    return module.create_webview(
        parent,
        title=title,
        hint=hint,
        reveal_delay_ms=reveal_delay_ms,
        show_loading=show_loading,
    )


__all__ = ["backend_name", "create_webview"]

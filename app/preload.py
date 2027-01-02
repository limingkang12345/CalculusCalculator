import importlib
import os
import sys
import threading

from PySide6.QtCore import QCoreApplication, QTimer, Qt

os.environ["MPLBACKEND"] = "Agg"

_PRELOAD_MODULES = ("ui.pages.expr", "ui.dialogs.math_input", "ui.pages.blockly", "ui.pages.functions")
_RENDER_PRELOAD_MODULES = ("core.sympify", "matplotlib", "matplotlib.pyplot")
_STATE = {
    "scheduled": False,
    "cancelled": False,
    "started": False,
    "creating": False,
    "initializing": False,
    "armed": False,
    "ready": False,
    "webview": False,
    "imports": False,
    "host": None,
    "view": None,
    "waiters": [],
    "render_go": threading.Event(),
    "lock": threading.Lock(),
}


def enabled():
    return os.environ.get("CALC_PRELOAD", "1").strip().lower() not in (
        "0",
        "false",
        "off",
    )


def schedule_preload(window=None, delay_ms=350):
    if not enabled():
        return False
    if _STATE["scheduled"]:
        return True
    _STATE["scheduled"] = True
    QTimer.singleShot(max(0, int(delay_ms)), lambda: _start(window))
    return True


def defer_webview_creation(parent, backend, title="", hint="", reveal_delay_ms=80):
    if _STATE["creating"]:
        return None
    if _STATE["initializing"] or (_STATE["armed"] and not _STATE["ready"]):
        from infra.webview.pending import PendingWebView

        view = PendingWebView(
            parent,
            backend,
            title=title,
            hint=hint,
            reveal_delay_ms=reveal_delay_ms,
        )
        _STATE["waiters"].append(view.materialize)
        return view
    if not _STATE["started"] and not _STATE["cancelled"]:
        _STATE["cancelled"] = True
    return None


def _start(window=None):
    if not enabled():
        return
    if _STATE["cancelled"]:
        _release_render(3000)
        _preload_imports()
        return
    _STATE["started"] = True
    if window is not None:
        try:
            window.destroyed.connect(_cleanup)
        except Exception:
            pass
    _preload_imports()
    _warm_webview()


def _flush_waiters():
    waiters = _STATE["waiters"]
    _STATE["waiters"] = []
    for callback in waiters:
        try:
            callback()
        except Exception:
            pass


def _release_render(delay_ms=0):
    if delay_ms > 0:
        QTimer.singleShot(int(delay_ms), _STATE["render_go"].set)
    else:
        _STATE["render_go"].set()


def _on_warm_initialized():
    _STATE["ready"] = True
    _STATE["armed"] = False
    _release_render(700)
    QTimer.singleShot(0, _flush_waiters)


def _on_warm_loaded(ok):
    _STATE["ready"] = bool(ok)
    _STATE["armed"] = False
    _release_render(0)
    QTimer.singleShot(0, _flush_waiters)


def _on_warm_failed(*_args):
    _STATE["ready"] = False
    _STATE["armed"] = False
    _release_render(0)
    QTimer.singleShot(0, _flush_waiters)


def _warm_webview():
    if _STATE["webview"]:
        return
    _STATE["webview"] = True
    host = None
    try:
        from infra.webview import backend_name, create_webview

        if backend_name() != "win":
            _release_render(1200)
            return
        from PySide6.QtWidgets import QVBoxLayout, QWidget

        host = QWidget(None)
        host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        host.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        host.resize(16, 16)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        _STATE["creating"] = True
        try:
            view = create_webview(host)
        finally:
            _STATE["creating"] = False
        layout.addWidget(view)
        view.load_finished.connect(_on_warm_loaded)
        view.load_html("<!DOCTYPE html><html><body></body></html>")
        widget = getattr(view, "_widget", None)
        if widget is not None:
            widget.signals.initialization_done.connect(_on_warm_initialized)
            widget.init_failed.connect(_on_warm_failed)
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(_cleanup)
        _STATE["host"] = host
        _STATE["view"] = view
        _STATE["armed"] = True
        if widget is not None and hasattr(widget, "_start_webview"):
            _STATE["initializing"] = True
            try:
                widget._start_webview()
            finally:
                _STATE["initializing"] = False
        else:
            host.show()
    except Exception:
        _STATE["armed"] = False
        _STATE["ready"] = False
        _STATE["host"] = None
        _STATE["view"] = None
        _release_render(0)
        if host is not None:
            try:
                host.close()
                host.deleteLater()
            except Exception:
                pass


def _preload_imports():
    with _STATE["lock"]:
        if _STATE["imports"]:
            return
        _STATE["imports"] = True
    thread = threading.Thread(
        target=_import_worker, name="calc-preload", daemon=True
    )
    thread.start()


def _import_one(name):
    if name in sys.modules:
        return
    try:
        importlib.import_module(name)
    except Exception:
        pass


def _import_worker():
    for name in _PRELOAD_MODULES:
        _import_one(name)
    _STATE["render_go"].wait(12.0)
    for name in _RENDER_PRELOAD_MODULES:
        _import_one(name)


def _cleanup(*_args):
    host = _STATE.get("host")
    _STATE["host"] = None
    _STATE["view"] = None
    _STATE["armed"] = False
    if host is None:
        return
    try:
        host.hide()
        host.close()
        host.deleteLater()
    except Exception:
        pass

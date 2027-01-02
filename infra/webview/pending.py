from shiboken6 import isValid
from PySide6.QtCore import QEvent, QPoint, QTimer
from PySide6.QtWidgets import QVBoxLayout

from infra.webview.base import BaseWebView
from infra.webview.loading import LoadingPage


class PendingWebView(BaseWebView):
    def __init__(self, parent=None, backend=None, title="", hint="", reveal_delay_ms=80):
        super().__init__(parent)
        self._backend = backend
        self._title = title
        self._hint = hint
        self._reveal_delay_ms = max(0, int(reveal_delay_ms))
        self._real = None
        self._queue = []
        self._revealed = False
        self._failure_emitted = False
        self._loading_active = True
        self._stage = "start"
        self._watch_window = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._loading = LoadingPage(
            self, title=title, hint=hint, retry_callback=self.retry
        )
        self._loading.installEventFilter(self)
        self.installEventFilter(self)
        self._timeout_timer = QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.setInterval(12000)
        self._timeout_timer.timeout.connect(self._on_timeout)

    def showEvent(self, event):
        super().showEvent(event)
        self._watch_top_window()
        if not self._revealed and self._loading_active:
            self._present_overlay()
            QTimer.singleShot(0, self._position_overlay)

    def hideEvent(self, event):
        self._loading.hide()
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        kind = event.type()
        if watched is self:
            if kind in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show):
                if self._loading.isVisible():
                    self._position_overlay()
            elif kind == QEvent.Type.Hide:
                self._loading.hide()
        if watched is self._loading:
            if kind == QEvent.Type.WindowBlocked:
                self._loading.hide()
            elif kind == QEvent.Type.WindowUnblocked:
                if self._loading_active and not self._revealed and self.isVisible():
                    QTimer.singleShot(0, self._present_overlay)
        if watched is self._watch_window:
            if kind in (QEvent.Type.Move, QEvent.Type.Resize):
                if self._loading.isVisible():
                    self._position_overlay()
            elif kind == QEvent.Type.WindowDeactivate:
                self._loading.hide()
            elif kind == QEvent.Type.WindowActivate:
                if self._loading_active and not self._revealed and self.isVisible():
                    self._present_overlay()
            elif kind == QEvent.Type.WindowStateChange:
                if self._watch_window.isMinimized():
                    self._loading.hide()
                elif self._loading_active and not self._revealed and self.isVisible():
                    self._present_overlay()
        return super().eventFilter(watched, event)

    def _watch_top_window(self):
        top = self.window()
        if top is self._watch_window:
            return
        if self._watch_window is not None:
            try:
                self._watch_window.removeEventFilter(self)
            except Exception:
                pass
        self._watch_window = top
        if top is not self:
            top.installEventFilter(self)

    def _position_overlay(self):
        top_left = self.mapToGlobal(QPoint(0, 0))
        self._loading.setGeometry(
            top_left.x(), top_left.y(), max(1, self.width()), max(1, self.height())
        )

    def _present_overlay(self):
        if not self.isVisible():
            return
        top = self.window()
        if not top.isVisible() or top.isMinimized():
            return
        self._position_overlay()
        self._loading.show()
        self._loading.raise_()

    def set_bridge(self, obj, name, signals=()):
        self._call("set_bridge", obj, name, signals)

    def load_url(self, url):
        self._call("load_url", url)
        if self._real is None:
            self._timeout_timer.start()

    def load_html(self, html, base_url=None):
        self._call("load_html", html, base_url)
        if self._real is None:
            self._timeout_timer.start()

    def runJavaScript(self, script, callback=None):
        if callback is None:
            self._call("runJavaScript", script)
        else:
            self._call("runJavaScript", script, callback)

    def eval_js(self, script, callback=None):
        return self.runJavaScript(script, callback)

    def set_zoom(self, scale):
        self._call("set_zoom", scale)

    def set_context_menu_enabled(self, enabled):
        self._call("set_context_menu_enabled", enabled)

    def _call(self, name, *args):
        if self._real is not None:
            return getattr(self._real, name)(*args)
        self._queue.append((name, args))
        return None

    def materialize(self):
        if self._real is not None or not isValid(self):
            return
        self._timeout_timer.stop()
        try:
            real = self._backend.create_webview(
                self,
                title=self._title,
                hint=self._hint,
                reveal_delay_ms=self._reveal_delay_ms,
                show_loading=False,
            )
        except Exception:
            self._on_failed("init")
            return
        self._real = real
        self.layout().addWidget(real)
        real.stage_changed.connect(self._on_stage)
        real.load_failed.connect(self._on_failed)
        real.load_finished.connect(self._on_finished)
        real.content_shown.connect(self._on_content_shown)
        if self._failure_emitted:
            self._failure_emitted = False
            self._stage = "resources"
            self._loading.set_loading("resources")
        queue = self._queue
        self._queue = []
        for name, args in queue:
            try:
                getattr(real, name)(*args)
            except Exception:
                pass
        if self.isVisible() and not self._revealed:
            self._present_overlay()

    def _on_stage(self, stage):
        if self._revealed or self._failure_emitted:
            return
        self._stage = stage
        self._loading.set_stage(stage)
        if self._loading.isVisible():
            self._loading.raise_()
        self.stage_changed.emit(stage)

    def _on_failed(self, kind):
        self._timeout_timer.stop()
        if self._failure_emitted:
            return
        self._failure_emitted = True
        self._loading_active = True
        self._loading.set_error(kind)
        self._present_overlay()
        self.load_failed.emit(kind)
        self.load_finished.emit(False)

    def _on_finished(self, ok):
        if ok:
            if not self._failure_emitted:
                self.load_finished.emit(True)
        elif not self._failure_emitted:
            self._on_failed("load")

    def _on_content_shown(self):
        if self._revealed or self._real is None or not isValid(self):
            return
        self._revealed = True
        self._loading_active = False
        self._timeout_timer.stop()
        self._loading.stop()
        self._loading.hide()
        self.content_shown.emit()

    def _on_timeout(self):
        if self._real is not None or self._revealed:
            return
        self._on_failed("timeout")

    def retry(self):
        self._timeout_timer.stop()
        self._failure_emitted = False
        self._loading_active = True
        if self._real is not None:
            self._stage = "resources"
            self._loading.set_loading("resources")
            self.stage_changed.emit("resources")
            self._present_overlay()
            self._real.retry()
            return
        self._stage = "start"
        self._loading.set_loading("start")
        self.stage_changed.emit("start")
        self._present_overlay()
        self._timeout_timer.start()

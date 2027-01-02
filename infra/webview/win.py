import json
import mimetypes
import secrets
import sys
import threading
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import count
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from PySide6.QtCore import QEvent, QPoint, QTimer, QUrl, Signal
from PySide6.QtWidgets import QVBoxLayout
from qtwebview2 import DictJsBridge, PageLoadEvent, QtWebViewWidget
from qtwebview2._bridge import BRIDGE_SCRIPT

from infra.webview.base import BaseWebView
from infra.webview.bridge import BridgeBinding, build_shim_script
from infra.webview.loading import LoadingPage

_SERVER = None
_SERVER_LOCK = threading.Lock()
_PAGE_IDS = count(1)
_PAGES = {}


class _HTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        del request, client_address


def _ensure_server():
    global _SERVER
    with _SERVER_LOCK:
        if _SERVER is not None:
            return _SERVER
        server = _HTTPServer(("127.0.0.1", 0), _LocalHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        _SERVER = {
            "server": server,
            "port": server.server_address[1],
            "token": secrets.token_hex(8),
            "pages": _PAGES,
        }
        return _SERVER


def _store_page(key, html):
    with _SERVER_LOCK:
        _PAGES[key] = html.encode("utf-8")


def _drop_page(key):
    with _SERVER_LOCK:
        _PAGES.pop(key, None)


def _local_url(key, query=""):
    state = _ensure_server()
    url = "http://127.0.0.1:{}/local/{}/{}".format(
        state["port"], state["token"], quote(key.replace("\\", "/"), safe="/:")
    )
    if query:
        url += "?" + query
    return url


class _LocalHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30

    def handle(self):
        try:
            super().handle()
        except (ConnectionError, OSError):
            pass

    def do_GET(self):
        self._serve(False)

    def do_HEAD(self):
        self._serve(True)

    def log_message(self, *args):
        del args

    @staticmethod
    def _content_type(key):
        ctype = mimetypes.guess_type(key)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in (
            "application/javascript",
            "application/json",
            "image/svg+xml",
        ):
            ctype += "; charset=utf-8"
        return ctype

    def _respond(self, status, headers, body=None):
        try:
            self.send_response(status)
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            if body:
                self.wfile.write(body)
        except (ConnectionError, OSError):
            pass

    def _serve(self, head_only):
        state = _SERVER
        if state is None:
            self.send_error(404)
            return
        path = urlsplit(self.path).path
        prefix = "/local/{}/".format(state["token"])
        if not path.startswith(prefix):
            self.send_error(404)
            return
        key = unquote(path[len(prefix):])
        with _SERVER_LOCK:
            data = state["pages"].get(key)
        if data is not None:
            self._respond(
                200,
                [
                    ("Content-Type", self._content_type(key)),
                    ("Content-Length", str(len(data))),
                    ("Cache-Control", "no-store"),
                ],
                None if head_only else data,
            )
            return
        local = Path(key)
        try:
            if not local.is_file():
                raise OSError
            info = local.stat()
        except OSError:
            self.send_error(404)
            return
        etag = '"{:x}-{:x}"'.format(info.st_mtime_ns, info.st_size)
        last_modified = formatdate(info.st_mtime, usegmt=True)
        cache_control = "public, max-age=31536000, immutable"
        if_none_match = self.headers.get("If-None-Match", "")
        tags = [item.strip() for item in if_none_match.split(",")] if if_none_match else []
        if etag in tags or ("W/" + etag) in tags or "*" in tags:
            self._respond(
                304,
                [
                    ("Cache-Control", cache_control),
                    ("ETag", etag),
                    ("Last-Modified", last_modified),
                ],
            )
            return
        body = None
        if head_only:
            length = info.st_size
        else:
            try:
                body = local.read_bytes()
            except OSError:
                self.send_error(404)
                return
            length = len(body)
        self._respond(
            200,
            [
                ("Content-Type", self._content_type(key)),
                ("Content-Length", str(length)),
                ("Cache-Control", cache_control),
                ("ETag", etag),
                ("Last-Modified", last_modified),
            ],
            body,
        )


def _decode_result(result):
    if not isinstance(result, str):
        return result
    stripped = result.strip()
    if not stripped:
        return result
    if stripped[0] in ("\"", "[", "{"):
        try:
            return json.loads(stripped)
        except Exception:
            return result
    if stripped in ("null", "true", "false"):
        return json.loads(stripped)
    return result


class _WebViewWidget(QtWebViewWidget):
    init_failed = Signal(str)

    def _start_webview(self):
        try:
            super()._start_webview()
        except Exception as exc:
            self.init_failed.emit(str(exc))
        else:
            QTimer.singleShot(0, self._resize_webview)

    def _resize_webview(self):
        if not self.is_ready:
            return
        if self._native_child:
            width, height = self.width(), self.height()
        else:
            if self._container is None:
                return
            width, height = self._container.width(), self._container.height()
        if width > 0 and height > 0:
            scale = self.devicePixelRatioF()
            self._webview.set_bounds(
                0, 0, int(round(width * scale)), int(round(height * scale))
            )


class WebView(BaseWebView):
    def __init__(self, parent=None, title="", hint="", reveal_delay_ms=80, show_loading=True):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._widget = None
        self._bindings = []
        self._zoom = None
        self._base_dpr = None
        self._context_menus = True
        self._page_key = None
        self._error = ""
        self._error_reported = False
        self._last_target = None
        self._content_shown = False
        self._failure_emitted = False
        self._init_failed = False
        self._stage = "start"
        self._reveal_delay_ms = max(0, int(reveal_delay_ms))
        self._loading_enabled = bool(show_loading)
        self._loading_active = self._loading_enabled
        self._overlay = None
        self._watch_window = None
        if self._loading_enabled:
            self._overlay = LoadingPage(
                self, title=title, hint=hint, retry_callback=self.retry
            )
            self._overlay.installEventFilter(self)
            self.installEventFilter(self)
        self._reveal_timer = QTimer(self)
        self._reveal_timer.setSingleShot(True)
        self._reveal_timer.timeout.connect(self._reveal_content)
        self._timeout_timer = QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.setInterval(12000)
        self._timeout_timer.timeout.connect(self._on_timeout)

    def showEvent(self, event):
        super().showEvent(event)
        self._watch_top_window()
        if self._overlay is not None:
            if self._content_shown:
                self._overlay.hide()
            elif self._loading_active:
                self._present_overlay()
                QTimer.singleShot(0, self._position_overlay)

    def hideEvent(self, event):
        if self._overlay is not None:
            self._overlay.hide()
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        if self._overlay is not None:
            kind = event.type()
            if watched is self:
                if kind in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show):
                    if self._overlay.isVisible():
                        self._position_overlay()
                elif kind == QEvent.Type.Hide:
                    self._overlay.hide()
            if watched is self._overlay:
                if kind == QEvent.Type.WindowBlocked:
                    self._overlay.hide()
                elif kind == QEvent.Type.WindowUnblocked:
                    if self._loading_active and not self._content_shown and self.isVisible():
                        QTimer.singleShot(0, self._present_overlay)
            if watched is self._watch_window:
                if kind in (QEvent.Type.Move, QEvent.Type.Resize):
                    if self._overlay.isVisible():
                        self._position_overlay()
                elif kind == QEvent.Type.WindowDeactivate:
                    self._overlay.hide()
                elif kind == QEvent.Type.WindowActivate:
                    if self._loading_active and not self._content_shown and self.isVisible():
                        self._present_overlay()
                elif kind == QEvent.Type.WindowStateChange:
                    if self._watch_window.isMinimized():
                        self._overlay.hide()
                    elif self._loading_active and not self._content_shown and self.isVisible():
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
        if self._overlay is None:
            return
        top_left = self.mapToGlobal(QPoint(0, 0))
        self._overlay.setGeometry(
            top_left.x(), top_left.y(), max(1, self.width()), max(1, self.height())
        )

    def _present_overlay(self):
        if self._overlay is None or not self.isVisible():
            return
        top = self.window()
        if not top.isVisible() or top.isMinimized():
            return
        self._position_overlay()
        self._overlay.show()
        self._overlay.raise_()

    def set_bridge(self, obj, name, signals=()):
        if self._widget is not None:
            raise RuntimeError("bridge must be registered before loading a page")
        self._bindings.append(BridgeBinding(self, name, obj, signals))

    def _ensure_widget(self):
        if self._widget is not None:
            return self._widget
        js_apis = {}
        definitions = {}
        for binding in self._bindings:
            js_apis.update(binding.collect_api())
            definitions[binding.name] = {
                "methods": list(binding.methods),
                "signals": list(binding.signals),
            }
        script = BRIDGE_SCRIPT + build_shim_script(definitions)
        widget = _WebViewWidget(
            parent=self,
            js_apis=DictJsBridge(js_apis),
            initialization_script=script,
            lazyload=True,
            context_menus=self._context_menus,
        )
        widget.signals.page_loaded.connect(self._on_page_loaded)
        widget.signals.initialization_done.connect(self._on_initialized)
        widget.init_failed.connect(self._on_init_failed)
        self._layout.addWidget(widget)
        self._widget = widget
        for binding in self._bindings:
            binding.bind_signals()
        if self._overlay is not None and self._loading_active and self.isVisible():
            QTimer.singleShot(0, self._present_overlay)
        return widget

    def _set_stage(self, stage):
        if self._content_shown or self._failure_emitted:
            return
        self._stage = stage
        if self._overlay is not None:
            self._overlay.set_stage(stage)
            if self._overlay.isVisible():
                self._overlay.raise_()
        self.stage_changed.emit(stage)

    def _show_loading(self, stage):
        self._reveal_timer.stop()
        self._timeout_timer.stop()
        self._content_shown = False
        self._failure_emitted = False
        self._loading_active = self._loading_enabled
        self._stage = stage
        if self._overlay is not None:
            self._overlay.set_loading(stage)
            self._present_overlay()
        self.stage_changed.emit(stage)
        self._timeout_timer.start()

    def _on_initialized(self):
        widget = self._widget
        if widget is None:
            return
        widget._resize_webview()
        self._set_stage("resources")

        def _got(result):
            value = _decode_result(result)
            try:
                base = float(value)
            except (TypeError, ValueError):
                base = 1.0
            if base <= 0:
                base = 1.0
            self._base_dpr = base
            self._apply_zoom()

        try:
            widget.evaluate_js("window.devicePixelRatio", _got)
        except Exception:
            pass

    def _apply_zoom(self):
        if self._widget is None or self._base_dpr is None:
            return
        desired = 1.0 if self._zoom is None else float(self._zoom)
        qt_dpr = self.devicePixelRatioF() or 1.0
        factor = desired * qt_dpr / self._base_dpr
        if factor > 0:
            self._widget.zoom(factor)

    def _on_init_failed(self, message):
        self._error = message
        self._init_failed = True
        if not self._error_reported:
            self._error_reported = True
            sys.stderr.write("QtWebView2 init failed: {}\n".format(message))
        self._timeout_timer.stop()
        self._reveal_timer.stop()
        if self._failure_emitted:
            return
        self._failure_emitted = True
        self._loading_active = self._loading_enabled
        if self._overlay is not None:
            self._overlay.set_error("init", message)
            self._present_overlay()
        self.load_failed.emit("init")
        self.load_finished.emit(False)

    def _on_timeout(self):
        if self._content_shown or self._failure_emitted:
            return
        self._failure_emitted = True
        self._reveal_timer.stop()
        self._loading_active = self._loading_enabled
        if self._overlay is not None:
            self._overlay.set_error("timeout")
            self._present_overlay()
        self.load_failed.emit("timeout")
        self.load_finished.emit(False)

    def _on_page_loaded(self, event, url):
        del url
        if event == PageLoadEvent.Started:
            self._set_stage("workspace")
        elif event == PageLoadEvent.Finished:
            self._timeout_timer.stop()
            self._apply_zoom()
            self._set_stage("finish")
            if self._overlay is not None and self._overlay.isVisible():
                self._overlay.raise_()
            if not self._failure_emitted:
                self.load_finished.emit(True)
                self._reveal_timer.start(self._reveal_delay_ms)

    def _reveal_content(self):
        if self._widget is None or self._failure_emitted:
            return
        self._content_shown = True
        self._loading_active = False
        if self._overlay is not None:
            self._overlay.stop()
            self._overlay.hide()
        self._apply_zoom()
        QTimer.singleShot(0, self._widget._resize_webview)
        self.content_shown.emit()

    def retry(self):
        if self._last_target is None:
            return
        self._timeout_timer.stop()
        self._reveal_timer.stop()
        self._failure_emitted = False
        self._error = ""
        self._content_shown = False
        widget = self._widget
        if widget is not None and not widget.is_ready:
            self._discard_widget()
            widget = None
        if widget is None:
            widget = self._ensure_widget()
        if widget.is_ready:
            self._show_loading("resources")
            widget.load_url(self._last_target)
            return
        self._show_loading("start")
        widget._url = self._last_target
        widget._pending_calls = [
            item for item in widget._pending_calls if item[0] != "load_url"
        ]

    def _discard_widget(self):
        old = self._widget
        self._widget = None
        if old is not None:
            try:
                self._layout.removeWidget(old)
                old.hide()
                old.deleteLater()
            except Exception:
                pass
        self._base_dpr = None
        self._init_failed = False

    def emit_bridge_signal(self, object_name, signal_name, args):
        payload = json.dumps(args, ensure_ascii=False, default=str)
        script = (
            "window.__ccBridgeEmit && window.__ccBridgeEmit("
            + json.dumps(object_name)
            + ", "
            + json.dumps(signal_name)
            + ", "
            + payload
            + ");"
        )
        try:
            self.runJavaScript(script)
        except Exception:
            pass

    def _prepare_html(self, html):
        return html.replace(
            '<script src="qrc:///qtwebchannel/qwebchannel.js"></script>', ""
        )

    def _virtual_page_path(self, base_url):
        base_dir = ""
        if base_url is not None:
            qurl = base_url if isinstance(base_url, QUrl) else QUrl(str(base_url))
            if qurl.scheme().lower() == "file":
                base_dir = qurl.toLocalFile()
        base_dir = base_dir.replace("\\", "/").rstrip("/")
        if not base_dir:
            base_dir = "__virtual__"
        with _SERVER_LOCK:
            page_id = next(_PAGE_IDS)
        return "{}/__cc_page_{}.html".format(base_dir, page_id)

    def _navigate(self, target):
        self._last_target = target
        if self._content_shown or self._failure_emitted:
            self._show_loading("resources")
        else:
            self._timeout_timer.start()
        widget = self._ensure_widget()
        if widget.is_ready:
            if self._stage == "start":
                self._set_stage("resources")
            widget.load_url(target)
        else:
            widget._url = target
            widget._pending_calls = [
                item for item in widget._pending_calls if item[0] != "load_url"
            ]

    def load_url(self, url):
        if not isinstance(url, QUrl):
            url = QUrl(str(url))
        if url.scheme().lower() == "file":
            local = url.toLocalFile()
            if local:
                query = url.query(QUrl.ComponentFormattingOption.FullyEncoded)
                target = _local_url(local, query)
            else:
                target = url.toString(QUrl.ComponentFormattingOption.FullyEncoded)
        else:
            target = url.toString(QUrl.ComponentFormattingOption.FullyEncoded)
        self._navigate(target)

    def load_html(self, html, base_url=None):
        prepared = self._prepare_html(html)
        key = self._virtual_page_path(base_url)
        previous = self._page_key
        self._page_key = key
        _store_page(key, prepared)
        if previous and previous != key:
            _drop_page(previous)
        self._navigate(_local_url(key))

    def runJavaScript(self, script, callback=None):
        widget = self._ensure_widget()
        if callback is None:
            widget.evaluate_js(script)
            return

        def _done(result):
            callback(_decode_result(result))

        widget.evaluate_js(script, _done)

    def eval_js(self, script, callback=None):
        return self.runJavaScript(script, callback)

    def set_zoom(self, scale):
        self._zoom = float(scale)
        self._apply_zoom()

    def set_context_menu_enabled(self, enabled):
        self._context_menus = bool(enabled)


def create_webview(parent=None, title="", hint="", reveal_delay_ms=80, show_loading=True):
    return WebView(
        parent,
        title=title,
        hint=hint,
        reveal_delay_ms=reveal_delay_ms,
        show_loading=show_loading,
    )

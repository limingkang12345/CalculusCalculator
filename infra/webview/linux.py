from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QVBoxLayout

from infra.webengine import ensure_webengine_ready
from infra.webview.base import BaseWebView


class WebView(BaseWebView):
    def __init__(self, parent=None):
        super().__init__(parent)
        ensure_webengine_ready()
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._view = QWebEngineView(self)
        self._layout.addWidget(self._view)
        self._view.loadFinished.connect(self.load_finished.emit)
        self._channel = None

    def load_url(self, url):
        if not isinstance(url, QUrl):
            url = QUrl(str(url))
        self._view.setUrl(url)

    def load_html(self, html, base_url=None):
        if base_url is None:
            base = QUrl()
        elif isinstance(base_url, QUrl):
            base = base_url
        else:
            base = QUrl(str(base_url))
        self._view.setHtml(html, base)

    def runJavaScript(self, script, callback=None):
        if callback is None:
            self._view.page().runJavaScript(script)
        else:
            self._view.page().runJavaScript(script, callback)

    def eval_js(self, script, callback=None):
        return self.runJavaScript(script, callback)

    def set_bridge(self, obj, name, signals=()):
        del signals
        if self._channel is None:
            self._channel = QWebChannel(self._view.page())
            self._view.page().setWebChannel(self._channel)
        self._channel.registerObject(name, obj)

    def set_zoom(self, scale):
        self._view.setZoomFactor(float(scale))

    def set_context_menu_enabled(self, enabled):
        self._view.setContextMenuPolicy(
            Qt.DefaultContextMenu if enabled else Qt.NoContextMenu
        )


def create_webview(parent=None, title="", hint="", reveal_delay_ms=80, show_loading=True):
    del title, hint, reveal_delay_ms, show_loading
    return WebView(parent)

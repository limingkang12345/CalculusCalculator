from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget


class BaseWebView(QWidget):
    load_finished = Signal(bool)
    load_failed = Signal(str)
    stage_changed = Signal(str)
    content_shown = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

    def load_url(self, url):
        raise NotImplementedError

    def load_html(self, html, base_url=None):
        raise NotImplementedError

    def runJavaScript(self, script, callback=None):
        raise NotImplementedError

    def eval_js(self, script, callback=None):
        return self.runJavaScript(script, callback)

    def set_bridge(self, obj, name, signals=()):
        raise NotImplementedError

    def set_zoom(self, scale):
        raise NotImplementedError

    def set_context_menu_enabled(self, enabled):
        pass

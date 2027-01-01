from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

_STAGE_TEXT = {
    "start": ("正在启动界面引擎…", "Starting interface engine…"),
    "resources": ("正在加载界面资源…", "Loading interface resources…"),
    "workspace": ("正在准备工作区…", "Preparing workspace…"),
    "finish": ("即将完成…", "Almost ready…"),
}
_ERROR_TEXT = {
    "timeout": ("加载超时，请重试", "Loading timed out. Please try again."),
    "init": ("界面引擎启动失败，请重试", "Failed to start the interface engine. Please try again."),
    "load": ("页面加载失败，请重试", "Failed to load the page. Please try again."),
}
_DEFAULT_TITLE = ("正在加载…", "Loading…")
_RETRY_TEXT = ("重试", "Retry")


def _english():
    try:
        from core.settings import current_language

        return str(current_language()).lower().startswith("en")
    except Exception:
        return False


def _pick(pair):
    return pair[1] if _english() else pair[0]


def _dark_theme():
    try:
        from core.settings import current_theme

        return current_theme() == "dark"
    except Exception:
        return False


class _Spinner(QWidget):
    def __init__(self, parent=None, dark=False):
        super().__init__(parent)
        self._angle = 0
        self._color = QColor("#6d9dc3" if dark else "#0969da")
        self._track = QColor(109, 157, 195, 70) if dark else QColor(9, 105, 218, 48)
        self.setFixedSize(46, 46)
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._advance)

    def start(self):
        if not self._timer.isActive():
            self._timer.start()

    def stop(self):
        self._timer.stop()

    def _advance(self):
        self._angle = (self._angle + 24) % 360
        self.update()

    def paintEvent(self, event):
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(7, 7, self.width() - 14, self.height() - 14)
        track_pen = QPen(self._track, 3.6)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawEllipse(rect)
        arc_pen = QPen(self._color, 3.6)
        arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arc_pen)
        painter.drawArc(rect, int(-self._angle * 16), int(104 * 16))
        painter.end()


class LoadingPage(QWidget):
    def __init__(self, parent=None, title="", hint="", retry_callback=None):
        super().__init__(parent)
        self.setObjectName("webviewLoadingPage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self._dark = _dark_theme()
        self._hint = hint
        self._retry_callback = retry_callback
        self._error_kind = ""
        self._stage = "start"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(10)
        layout.addStretch(1)
        self._spinner = _Spinner(self, dark=self._dark)
        layout.addWidget(self._spinner, 0, Qt.AlignmentFlag.AlignHCenter)
        self._title = QLabel(title or _pick(_DEFAULT_TITLE), self)
        self._title.setObjectName("loadingTitle")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setWordWrap(True)
        layout.addWidget(self._title)
        self._stage_label = QLabel("", self)
        self._stage_label.setObjectName("loadingStage")
        self._stage_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stage_label.setWordWrap(True)
        layout.addWidget(self._stage_label)
        self._hint_label = QLabel(self._hint, self)
        self._hint_label.setObjectName("loadingHint")
        self._hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hint_label.setWordWrap(True)
        layout.addWidget(self._hint_label)
        self._retry_button = QPushButton(_pick(_RETRY_TEXT), self)
        self._retry_button.setObjectName("loadingRetry")
        self._retry_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._retry_button.clicked.connect(self._retry_clicked)
        layout.addWidget(self._retry_button, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        self._apply_style()
        self.set_loading("start")

    def _apply_style(self):
        if self._dark:
            bg, title, stage, hint = "#1e1e1e", "#e6e6e6", "#a8a8a8", "#8a8a8a"
            btn_bg, btn_border, btn_text, btn_hover = "#333333", "#555555", "#e6e6e6", "#3d3d3d"
        else:
            bg, title, stage, hint = "#ffffff", "#1f2328", "#57606a", "#8c959f"
            btn_bg, btn_border, btn_text, btn_hover = "#f6f8fa", "#d0d7de", "#24292f", "#eaeef2"
        self._error_color = "#ff7b72" if self._dark else "#cf222e"
        self.setStyleSheet(
            "QWidget#webviewLoadingPage {background-color: %s;}"
            "QLabel#loadingTitle {color: %s; font-size: 16px; font-weight: 600;}"
            "QLabel#loadingStage {color: %s; font-size: 13px;}"
            "QLabel#loadingHint {color: %s; font-size: 12px;}"
            "QPushButton#loadingRetry {"
            " color: %s; background-color: %s; border: 1px solid %s;"
            " border-radius: 6px; padding: 5px 18px; font-size: 13px;}"
            "QPushButton#loadingRetry:hover {background-color: %s;}"
            % (bg, title, stage, hint, btn_text, btn_bg, btn_border, btn_hover)
        )

    def set_loading(self, stage="start"):
        self._error_kind = ""
        self._stage = stage
        self._spinner.show()
        self._spinner.start()
        self._title.show()
        self._stage_label.setStyleSheet("")
        self._stage_label.setText(_pick(_STAGE_TEXT.get(stage, _STAGE_TEXT["start"])))
        self._stage_label.show()
        self._hint_label.setText(self._hint)
        self._hint_label.setToolTip("")
        self._hint_label.setVisible(bool(self._hint))
        self._retry_button.hide()

    def set_stage(self, stage):
        if self._error_kind:
            return
        self._stage = stage
        self._stage_label.setText(_pick(_STAGE_TEXT.get(stage, _STAGE_TEXT["start"])))

    def set_error(self, kind="timeout", detail=""):
        self._error_kind = kind
        self._spinner.stop()
        self._spinner.hide()
        self._title.show()
        self._stage_label.setStyleSheet("color: %s;" % self._error_color)
        self._stage_label.setText(_pick(_ERROR_TEXT.get(kind, _ERROR_TEXT["load"])))
        self._stage_label.show()
        self._hint_label.setText(self._hint)
        self._hint_label.setVisible(bool(self._hint))
        self._hint_label.setToolTip(detail or "")
        self._retry_button.show()
        self._retry_button.setEnabled(True)

    def stop(self):
        self._spinner.stop()

    def _retry_clicked(self):
        if callable(self._retry_callback):
            self._retry_callback()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._error_kind:
            self._spinner.start()

    def hideEvent(self, event):
        self._spinner.stop()
        super().hideEvent(event)

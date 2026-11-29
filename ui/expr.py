from PySide6.QtWidgets import QVBoxLayout, QWidget

from core.webengine import ensure_webengine_ready
from expr_calculator.expr_viewer import MainWindow as ExprCanvas


class Expr(QWidget):
    def __init__(self, parent, fs):
        super().__init__(parent)
        ensure_webengine_ready()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.viewer = ExprCanvas()
        layout.addWidget(self.viewer)

    def retranslateUi(self, widget=None):
        del widget
        self.viewer.retranslate()

    def export_state(self):
        return self.viewer.export_state()

    def import_state(self, state):
        self.viewer.import_state(state)

    def set_theme(self, theme):
        self.viewer.set_theme(theme)

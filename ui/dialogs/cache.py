"""缓存区选择对话框。"""

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout

from ui.widgets.cache_list import CacheListWidget, find_main_window


_CACHE_TITLE = lambda: QCoreApplication.translate("huancun", "缓存区（双击选择）")
_PLACEHOLDER = lambda: QCoreApplication.translate("huancun", "[暂无缓存项]")


class CachePickerDialog(QDialog):
    """从缓存区挑一条表达式填回输入框的对话框。"""

    def __init__(self, parent, fs):
        super().__init__(parent)
        self.setWindowTitle(_CACHE_TITLE())
        self.resize(500, 400)
        self.selected_text = ""
        layout = QVBoxLayout(self)
        self.cache_widget = CacheListWidget(self, fs)
        self.cache_widget.groupBox.setTitle("")
        layout.addWidget(self.cache_widget)
        main = find_main_window(self)
        self.cache_widget.set_items(main.cache if main else [])
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.cache_widget.huancunqu.itemDoubleClicked.connect(self._on_double_click)

    @staticmethod
    def _pick_text(item):
        if item is None:
            return ""
        text = item.text()
        return "" if text == _PLACEHOLDER() else text

    def _on_accept(self):
        self.selected_text = self._pick_text(self.cache_widget.huancunqu.currentItem())
        self.accept()

    def _on_double_click(self, item):
        self.selected_text = self._pick_text(item)
        self.accept()


def open_cache(parent):
    """打开缓存区对话框，从 MainWindow.cache 加载所有缓存项。

    用户双击某一缓存项后，其文本将被填入触发此操作的 QLineEdit，
    对话框自动关闭。也可点击"确定"不选任何项关闭。

    Args:
        parent: 触发此操作的 QLineEdit 实例，作为对话框父窗口。
    """
    main = find_main_window(parent)
    dlg = CachePickerDialog(parent, main.fs if main else {})
    if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_text:
        try:
            parent.setText(dlg.selected_text)
        except Exception:
            pass

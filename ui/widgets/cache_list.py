"""缓存区列表控件：展示主窗口缓存内容，双击复制到剪贴板。"""

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QApplication, QWidget

from ui.generated.ui_huancun import Ui_huancun


_PLACEHOLDER = lambda: QCoreApplication.translate("huancun", "[暂无缓存项]")


def find_main_window(widget):
    """向上遍历父级链，查找拥有 cache 和 fs 属性的 MainWindow 实例。"""
    w = widget
    while w is not None:
        if hasattr(w, 'cache') and hasattr(w, 'fs'):
            return w
        w = w.parentWidget()
    return None


class CacheListWidget(QWidget, Ui_huancun):
    def __init__(self, parent, fs):
        super(CacheListWidget, self).__init__(parent)
        del fs
        self.setupUi(self)
        self.refresh_cache_list()
        self.huancunqu.itemDoubleClicked.connect(self._on_item_double_clicked)

    def set_items(self, items):
        self.huancunqu.clear()
        if items:
            self.huancunqu.addItems(items)
            self.huancunqu.setCurrentRow(0)
        else:
            self.huancunqu.addItem(_PLACEHOLDER())

    def refresh_cache_list(self):
        """刷新缓存区列表。从 MainWindow.cache 同步最新数据。"""
        main = find_main_window(self)
        items = list(main.cache) if (main and main.cache) else []
        self.set_items(items)

    def retranslateUi(self, *args):
        Ui_huancun.retranslateUi(self, self)
        old = _PLACEHOLDER()
        items = self.huancunqu.findItems(old, Qt.MatchExactly)
        if items:
            for it in items:
                it.setText(_PLACEHOLDER())
        elif self.huancunqu.count() == 0:
            self.refresh_cache_list()

    def _on_item_double_clicked(self, item):
        text = item.text()
        if text and text != _PLACEHOLDER():
            QApplication.clipboard().setText(text)

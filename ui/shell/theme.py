"""主窗口与全局样式表。"""

from qdarktheme import setup_theme


qss_light = """QWidget { color: #1f2329; }

/* 输入框：白底 + 清晰边框 + 聚焦蓝色高亮 */
QLineEdit, QComboBox, QSpinBox, QTextEdit, QPlainTextEdit {
    border: 1px solid #7a8089;
    border-radius: 4px;
    padding: 3px 6px;
    background-color: #ffffff;
    selection-background-color: #b9d8f5;
    selection-color: #1f2329;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QTextEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #0078d4;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {
    color: #8a9099;
    background-color: #f2f3f5;
    border: 1px solid #c6cad0;
}

/* 下拉框下拉列表 */
QComboBox QAbstractItemView {
    background-color: #ffffff;
    border: 1px solid #7a8089;
    selection-background-color: #0078d4;
    selection-color: #ffffff;
    outline: none;
}

/* 列表与表格 */
QListWidget, QTreeWidget, QTableWidget {
    border: 1px solid #8a9099;
    border-radius: 4px;
    background-color: #ffffff;
    alternate-background-color: #f2f5fa;
}
QListWidget::item:hover, QTreeWidget::item:hover, QTableWidget::item:hover,
QListView::item:hover, QTableView::item:hover {
    background-color: #e3effb;
}
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected,
QListView::item:selected, QTableView::item:selected,
/* 窗口激活时选中项：蓝底白字 */
QListWidget::item:selected, QTreeWidget::item:selected,
QTableWidget::item:selected, QListView::item:selected,
QTableView::item:selected,
QComboBox QAbstractItemView::item:selected {
    background-color: #0078d4;
    color: #ffffff;
}

/* 窗口非激活时选中项：浅灰底 + 深色文字（清晰可见） */
QListWidget::item:selected:!active, QTreeWidget::item:selected:!active,
QTableWidget::item:selected:!active, QListView::item:selected:!active,
QTableView::item:selected:!active,
QComboBox QAbstractItemView::item:selected:!active {
    background-color: #d0d4dc;   /* 浅灰色背景 */
    color: #1f2329;              /* 深色文字（与正常文本颜色一致） */
}
QComboBox QAbstractItemView::item:selected {
    background-color: #0078d4;
    color: #ffffff;
}
/* 下拉框：弹出列表与主显示区选中项统一为不透明深蓝底 + 白字，
   避免 qdarktheme 的半透明浅蓝背景与白色文字叠加导致难以分辨 */
QComboBox::item:selected {
    background-color: #0078d4;
    color: #ffffff;
}

/* 分组框：浅灰卡片 + 蓝色标题 */
QGroupBox {
    border: 1px solid #b4bac2;
    border-radius: 6px;
    margin-top: 12px;
    padding: 8px;
    background-color: #fbfcfe;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: #005a9e;
    font-weight: bold;
}

/* 按钮：主按钮品牌蓝填充，普通按钮白底 */
QPushButton {
    border: 1px solid #7a8089;
    border-radius: 4px;
    padding: 5px 12px;
    background-color: #ffffff;
    color: #1f2329;
}
QPushButton:hover { background-color: #e3effb; border: 1px solid #0078d4; }
QPushButton:pressed { background-color: #cfe3f7; }
QPushButton:disabled { color: #8a9099; background-color: #f2f3f5; border: 1px solid #c6cad0; }
QPushButton:default {
    background-color: #0078d4;
    border: 1px solid #0078d4;
    color: #ffffff;
}
QPushButton:default:hover { background-color: #006cbd; }
QPushButton:default:pressed { background-color: #005a9e; }

/* 菜单 */
QMenu { background-color: #ffffff; border: 1px solid #8a9099; }
QMenu::item { padding: 4px 20px 4px 12px; }
QMenu::item:selected { background-color: #0078d4; color: #ffffff; }
QMenu::separator { height: 1px; background: #d0d4dc; margin: 4px 8px; }

/* 滚动条 */
QScrollBar:vertical { background: #eef0f2; width: 10px; border-radius: 5px; }
QScrollBar::handle:vertical { background: #9aa0aa; border-radius: 5px; min-height: 20px; }
QScrollBar::handle:vertical:hover { background: #6c727c; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar:horizontal { background: #eef0f2; height: 10px; border-radius: 5px; }
QScrollBar::handle:horizontal { background: #9aa0aa; border-radius: 5px; min-width: 20px; }
QScrollBar::handle:horizontal:hover { background: #6c727c; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }

/* 复选框 / 单选 */
QCheckBox, QRadioButton { spacing: 5px; color: #1f2329; }
QCheckBox:hover, QRadioButton:hover { color: #0078d4; }
QCheckBox:disabled, QRadioButton:disabled { color: #9aa0aa; }

/* 表头 */
QHeaderView::section {
    background-color: #e7ebf0;
    border: 1px solid #b4bac2;
    padding: 4px 6px;
    color: #1f2329;
    font-weight: bold;
}
QHeaderView::section:hover { background-color: #dde4ee; }

/* 工具提示 */
QToolTip {
    background-color: #ffffff;
    color: #1f2329;
    border: 1px solid #7a8089;
    padding: 4px 6px;
}

/* 进度条 */
QProgressBar {
    border: 1px solid #8a9099;
    border-radius: 4px;
    text-align: center;
    background-color: #ffffff;
}
QProgressBar::chunk {
    background-color: #0078d4;
    border-radius: 3px;
}"""

qss_dark = """QWidget { color: white; }
QGroupBox { border: 1px solid gray;}
/* 深色主题列表项选中样式 */
QListWidget::item:selected, QTreeWidget::item:selected,
QTableWidget::item:selected, QListView::item:selected,
QTableView::item:selected,
QComboBox QAbstractItemView::item:selected {
    background-color: #2a6ea5;   /* 深蓝色底 */
    color: #ffffff;              /* 白色文字 */
}

/* 窗口非激活时：深灰背景 + 浅色文字 */
QListWidget::item:selected:!active, QTreeWidget::item:selected:!active,
QTableWidget::item:selected:!active, QListView::item:selected:!active,
QTableView::item:selected:!active,
QComboBox QAbstractItemView::item:selected:!active {
    background-color: #3c4043;   /* 深灰色 */
    color: #e8eaed;              /* 浅色文字 */
}"""

_APPLIED_QSS = None


def apply_qss(theme):
    global _APPLIED_QSS
    theme = "dark" if theme == "dark" else "light"
    if _APPLIED_QSS == theme:
        return
    setup_theme(theme=theme, additional_qss=qss_dark if theme == "dark" else qss_light)
    _APPLIED_QSS = theme

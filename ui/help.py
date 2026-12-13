from ui.ui_help import *
import os
import re
import sys
import html as html_lib
from PySide6.QtWidgets import QWidget, QApplication, QListWidgetItem
from PySide6.QtCore import QUrl, Qt, QPoint
from PySide6.QtGui import QPalette, QFont, QColor
from core.settings import current_language, assets_dir


def _help_filename():
    """根据当前界面语言返回对应的帮助文档文件名。

    en / en_US 等以 en 开头的语言代码使用英文版 help_en.html，其余使用中文版 help.html。
    """
    lang = current_language() or ""
    if lang.lower().startswith("en"):
        return "help_en.html"
    return "help.html"


def _help_path():
    """定位帮助文档，兼容开发环境与冻结后的目录布局。

    文档统一放在 assets/ 下（开发环境为项目根，冻结后为 lib/assets 或 exe 同级），
    由 core.settings.assets_dir() 解析目录，这里再兜底相邻目录。
    """
    name = _help_filename()
    base = os.path.dirname(os.path.abspath(__file__))
    candidates = [os.path.join(assets_dir(), name),
                  os.path.join(base, '..', name), os.path.join(base, name)]
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates.append(os.path.join(exe_dir, name))
        candidates.append(os.path.join(exe_dir, 'lib', name))
    for path in candidates:
        if os.path.isfile(path):
            return os.path.abspath(path)
    return os.path.abspath(candidates[0])

# 暗色主题样式。
# 注意：Qt 富文本引擎对 <style> 中的“类型选择器”（如 th / code）支持不稳定，
# 但对“类选择器”可靠。因此这里统一使用类选择器（.hc_*），
# 并在 load_help 中通过正则给原始 HTML 的 th/td/code/.note 注入对应 class。
_DARK_STYLE = """
<style id="help-theme-style">
body { color: #e6e6e6; background-color: #202020; }
h2 { border-left: 4px solid #4aa3ff; }
.hc_th, .hc_td { border: 1px solid #5a5a5a; }
.hc_th { background-color: #3a3a3a; color: #e6e6e6; }
.hc_td { color: #e6e6e6; }
.hc_code { background-color: #3a3a3a; color: #e6e6e6; }
.note.hc_note { background-color: #4a4030; border-left: 4px solid #ffc107; color: #e6e6e6; }
a { color: #4aa3ff; }
</style>
"""

# 浅色主题样式：显式指定深色文字与白色背景，保证可读
_LIGHT_STYLE = """
<style id="help-theme-style">
body { color: #1a1a1a; background-color: #ffffff; }
</style>
"""

# 左侧导航栏配色：与文档正文同底色，用右侧细分隔线与正文区分
_NAV_STYLE = {
    'light': """
QLabel#nav_title, QListWidget#nav_list {
    background-color: #fbfcfd; border-right: 1px solid #e5e7eb;
}
QLabel#nav_title { color: #57606a; font-size: 12px; font-weight: 600; }
QListWidget#nav_list { padding: 4px 10px 10px 10px; }
QListWidget#nav_list::item {
    color: #1f2328; font-size: 12px; padding: 5px 4px; border-radius: 5px;
}
QListWidget#nav_list::item:hover { background-color: #eef2f7; }
QListWidget#nav_list::item:selected { background-color: #ddf4ff; color: #0969da; }
""",
    'dark': """
QLabel#nav_title, QListWidget#nav_list {
    background-color: #262626; border-right: 1px solid #3a3a3a;
}
QLabel#nav_title { color: #a8a8a8; font-size: 12px; font-weight: 600; }
QListWidget#nav_list { padding: 4px 10px 10px 10px; }
QListWidget#nav_list::item {
    color: #e6e6e6; font-size: 12px; padding: 5px 4px; border-radius: 5px;
}
QListWidget#nav_list::item:hover { background-color: #333333; }
QListWidget#nav_list::item:selected { background-color: #2a4a66; color: #9fc4e0; }
""",
}

# 给原始 HTML 中的 th/td/code 增加主题 class（仅匹配无 class 的元素，避免重复注入）
_RE_TH = re.compile(r"<th(?=[\s>])")
_RE_TD = re.compile(r"<td(?=[\s>])")
_RE_CODE = re.compile(r"<code(?=[\s>])")
_RE_NOTE = re.compile(r'<div class="note"(?=[\s>])')
# 章节标题：二、三级标题进入侧边导航；h1 是文档题名，不重复列出
_RE_HEADING = re.compile(r"<(h[23])([^>]*)>(.*?)</\1>", re.S | re.I)
_RE_TAG = re.compile(r"<[^>]+>")


def _heading_text(markup):
    """把标题内的富文本去掉，只留纯文本用于导航项。"""

    text = _RE_TAG.sub("", markup)
    return html_lib.unescape(text).replace("\n", " ").strip()


def _inject_anchors(html):
    """为每个 h2/h3 注入锚点，返回注入后的 HTML 与导航条目列表。

    导航完全由文档标题生成：以后在 help.html 里加章节，侧边栏自动跟着变，
    不需要另外维护目录。
    """

    entries = []

    def replace(match):
        tag, attrs, inner = match.group(1), match.group(2), match.group(3)
        name = "help-sec-{}".format(len(entries) + 1)
        entries.append({"level": tag.lower(), "title": _heading_text(inner), "anchor": name})
        return '<{0}{1}><a name="{2}"></a>{3}</{0}>'.format(tag, attrs, name, inner)

    return _RE_HEADING.sub(replace, html), entries


class Help(QWidget, Ui_help):
    def __init__(self, parent, fs):
        super(Help, self).__init__(parent)
        self.setupUi(self)

        self._nav_blocks = {}
        self._nav_rows = {}
        self.gridLayout.setColumnStretch(0, 0)
        self.gridLayout.setColumnStretch(1, 1)
        self.gridLayout.setRowStretch(0, 0)
        self.gridLayout.setRowStretch(1, 1)
        self.nav_list.itemClicked.connect(self._jump_to)
        self.textBrowser.verticalScrollBar().valueChanged.connect(self._sync_nav)

        self.load_help()

    def _is_dark(self):
        # 优先读取主窗口记录的当前主题；否则依据调色板推断
        mw = self.window()
        if hasattr(mw, "theme"):
            return mw.theme == "dark"
        app = QApplication.instance()
        if app is not None:
            return app.palette().color(QPalette.WindowText).lightness() > 128
        return False

    def retranslateUi(self, widget):
        """语言切换后重新读取对应语种的帮助文档（标题与导航一并更新）。"""

        super().retranslateUi(widget)
        if hasattr(self, "_nav_blocks"):
            self.load_help()

    def load_help(self):
        """根据当前界面语言读取对应的帮助文档（help.html / help_en.html），注入主题 class 与适配样式后显示。"""
        help_path = _help_path()
        dark = self._is_dark()
        try:
            with open(help_path, 'r', encoding='utf-8') as fp:
                html = fp.read()
        except Exception:
            self.textBrowser.setSource(QUrl.fromLocalFile(help_path))
            self._fill_nav([], dark)
            return

        # 为原始元素注入主题 class，使类选择器样式生效
        html = _RE_TH.sub('<th class="hc_th"', html)
        html = _RE_TD.sub('<td class="hc_td"', html)
        html = _RE_CODE.sub('<code class="hc_code"', html)
        html = _RE_NOTE.sub('<div class="note hc_note"', html)
        html, entries = _inject_anchors(html)

        style = _DARK_STYLE if dark else _LIGHT_STYLE
        if "</head>" in html:
            html = html.replace("</head>", style + "</head>", 1)
        else:
            html = html + style

        # 同时设置视口背景，确保页面留白区域（body 外边距）也随主题变色
        if dark:
            self.textBrowser.setStyleSheet(
                "QTextBrowser { background-color: #202020; color: #e6e6e6; border: none; }"
            )
        else:
            self.textBrowser.setStyleSheet(
                "QTextBrowser { background-color: #ffffff; color: #1a1a1a; border: none; }"
            )

        self.textBrowser.setHtml(html)
        self._fill_nav(entries, dark)
        self._index_anchors()

    def _fill_nav(self, entries, dark):
        """按章节列表重建侧边导航；h3 缩进一层，h2 用强调色区分层级。"""

        self.nav_list.clear()
        base_font = QFont(self.nav_list.font())
        base_font.setPointSizeF(9.5)
        section_color = QColor('#0969da' if not dark else '#9fc4e0')
        item_color = QColor('#1f2328' if not dark else '#e6e6e6')
        for entry in entries:
            indent = "　" if entry["level"] == "h3" else ""
            item = QListWidgetItem(indent + entry["title"])
            item.setData(Qt.UserRole, entry["anchor"])
            item.setFont(base_font)
            item.setForeground(section_color if entry["level"] == "h2" else item_color)
            self.nav_list.addItem(item)
        self.nav_title.setStyleSheet(_NAV_STYLE['dark' if dark else 'light'])
        self.nav_list.setStyleSheet(_NAV_STYLE['dark' if dark else 'light'])

    def _index_anchors(self):
        """记录每个锚点所在段号，供滚动时反查当前章节。"""

        document = self.textBrowser.document()
        blocks = {}
        block = document.begin()
        while block.isValid():
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                if fragment.isValid():
                    for name in fragment.charFormat().anchorNames():
                        blocks.setdefault(name, block.blockNumber())
                iterator += 1
            block = block.next()
        self._nav_blocks = blocks
        rows = {}
        for row in range(self.nav_list.count()):
            anchor = self.nav_list.item(row).data(Qt.UserRole)
            if anchor in blocks:
                rows[row] = blocks[anchor]
        self._nav_rows = rows
        if rows and self.nav_list.currentRow() < 0:
            self.nav_list.setCurrentRow(0)

    def _jump_to(self, item):
        """点击导航项跳到对应章节。"""

        anchor = item.data(Qt.UserRole)
        if anchor:
            self.textBrowser.scrollToAnchor(anchor)

    def _sync_nav(self, *_args):
        """正文滚动时把导航高亮同步到当前章节。"""

        if not self._nav_rows:
            return
        position = self.textBrowser.cursorForPosition(QPoint(2, 2)).blockNumber()
        current = min(self._nav_rows)
        for row in sorted(self._nav_rows):
            if self._nav_rows[row] <= position:
                current = row
        if self.nav_list.currentRow() != current:
            self.nav_list.setCurrentRow(current)

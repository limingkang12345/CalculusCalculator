"""把主窗口当前状态采集为存档字典。"""

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGraphicsView, QLineEdit, QTableWidget

from infra.i18n import current_language
from infra.render import _svg_cache
from infra.settings import APP_VERSION


def _table_cell_key(lineedit):
    """表格单元格输入框的稳定键（表名#行号）；不属于表格时返回 None。

    表格单元格控件没有 objectName，且会随数量行变化重建，按控件创建顺序编号
    会因重建而错位，故以所在表名与行号定位。
    """
    return _table_widget_key(lineedit)


def _table_widget_key(widget):
    """表格单元格控件的稳定键（表名#行号）；不在单元格首列时返回 None。"""
    table = widget.parentWidget()
    while table is not None and not isinstance(table, QTableWidget):
        table = table.parentWidget()
    if table is None:
        return None
    for row in range(table.rowCount()):
        if table.cellWidget(row, 0) is widget:
            return "{}#{}".format(table.objectName() or "table", row)
    return None


def _lineedit_key(lineedit):
    """输入框的存档键：objectName → 表格单元格（表名#行号）→ 父控件内序号。"""
    if getattr(lineedit, "no_save", False):
        return None
    name = lineedit.objectName()
    if name:
        return name
    cell_key = _table_cell_key(lineedit)
    if cell_key:
        return cell_key
    parent = lineedit.parentWidget()
    if parent is None:
        return None
    table = parent
    while table is not None and not isinstance(table, QTableWidget):
        table = table.parentWidget()
    if table is not None:
        return None
    siblings = [w for w in parent.findChildren(QLineEdit) if w.parentWidget() is parent]
    for index, candidate in enumerate(siblings):
        if candidate is lineedit:
            return "{}#{}".format(parent.objectName() or type(parent).__name__, index)
    return None


def _restore_lineedit_texts(tab_widget, saved_texts):
    """恢复标签页内的输入框文本：命名控件按名称，表格单元格按 表名#行号。"""
    for lineedit in tab_widget.findChildren(QLineEdit):
        if _table_cell_key(lineedit) is not None:
            continue
        key = _lineedit_key(lineedit)
        if key and key in saved_texts:
            try:
                lineedit.setText(saved_texts[key])
            except RuntimeError:
                pass
    for table in tab_widget.findChildren(QTableWidget):
        prefix = table.objectName() or "table"
        for row in range(table.rowCount()):
            key = "{}#{}".format(prefix, row)
            if key not in saved_texts or row >= table.rowCount():
                continue
            widget = table.cellWidget(row, 0)
            if isinstance(widget, QLineEdit):
                try:
                    widget.setText(saved_texts[key])
                except RuntimeError:
                    pass


def collect_project(main_class):
    """把主窗口当前状态整理为存档字典（不含写盘与交互）。

    元数据 version / saved_at 总是写入：打开存档的列表要靠它们显示
    保存时的版本号与时间，早期存档没有这两项时按旧版本处理。
    """
    output = {}
    filters = getattr(main_class, 'save_filters', None)

    def _save(key):
        """检查 key 对应的存档项是否应保存。filters 为 None 时全存。"""
        if filters is None:
            return True
        return filters.get(key, True)

    output["version"] = APP_VERSION
    output["saved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

    output["tabs"] = list(main_class.tabs.keys())

    if _save("texts"):
        item_output = {}
        for i in main_class.tabs.items():
            item_output[i[0]] = {}
            children = i[1].findChildren(QLineEdit, options=Qt.FindChildrenRecursively)
            for lineedit in children:
                key = _lineedit_key(lineedit)
                if key:
                    item_output[i[0]][key] = lineedit.text()
        output["texts"] = item_output

    if _save("views"):
        item_views = {}
        for tab_name, tab_widget in main_class.tabs.items():
            views = {}
            for view in tab_widget.findChildren(QGraphicsView, options=Qt.FindChildrenRecursively):
                name = view.objectName()
                if name and view in _svg_cache:
                    n, l, _ = _svg_cache[view]
                    views[name] = [n, l]
            item_views[tab_name] = views
        output["views"] = item_views

    if _save("combos"):
        item_combos = {}
        for tab_name, tab_widget in main_class.tabs.items():
            combos = {}
            for combo in tab_widget.findChildren(QComboBox, options=Qt.FindChildrenRecursively):
                name = combo.objectName()
                if name and combo.count() > 0:
                    combos[name] = combo.currentIndex()
                    continue
                if combo.count() > 0:
                    cell_key = _table_widget_key(combo)
                    if cell_key:
                        combos[cell_key] = combo.currentIndex()
            item_combos[tab_name] = combos
        output["combos"] = item_combos

    if _save("fs"):
        output["fs"] = main_class.fs

    if _save("save_settings"):
        output["tabs_n"] = main_class.tabs_n
        output["language"] = current_language()
        output["theme"] = getattr(main_class, "theme", "light")

    if _save("eqs"):
        output["eqs"] = list(main_class.eqs.keys())

    if _save("rels"):
        output["rels"] = list(main_class.rels.keys())

    if _save("vs"):
        output["vs"] = main_class.vs

    if _save("cache") and hasattr(main_class, 'cache'):
        output["cache"] = [item for item in main_class.cache]

    if _save("pjs") and hasattr(main_class, 'pjs'):
        pjs_save = {}
        for k, v in main_class.pjs.items():
            cat = v[0]
            pjs_save[k] = [cat, repr(v[1])]
        output["pjs"] = pjs_save

    if _save("ljs") and hasattr(main_class, 'ljs'):
        ljs_save = {}
        for k, v in main_class.ljs.items():
            cat = v[0]
            ljs_save[k] = [cat, repr(v[1])]
        output["ljs"] = ljs_save

    if _save("blockly"):
        blockly_states = {}
        blockly_fs = {}
        for tab_name, tab_widget in main_class.tabs.items():
            if hasattr(tab_widget, 'state') and hasattr(tab_widget, 'restore_state'):
                blockly_states[tab_name] = tab_widget.state
            bridge = getattr(tab_widget, 'bridge', None)
            bridge_fs = getattr(bridge, 'fs', None)
            if isinstance(bridge_fs, dict) and bridge_fs:
                blockly_fs[tab_name] = bridge_fs
        if blockly_states:
            output["blockly"] = blockly_states
        if blockly_fs:
            output["blockly_fs"] = blockly_fs

    if _save("expr"):
        expr_states = {}
        for tab_name, tab_widget in main_class.tabs.items():
            if hasattr(tab_widget, 'export_state'):
                try:
                    state = tab_widget.export_state()
                except Exception:
                    continue
                if isinstance(state, dict):
                    expr_states[tab_name] = state
        if expr_states:
            output["expr"] = expr_states

    return output

"""把存档字典解析并应用回主窗口。"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGraphicsView, QLineEdit, QTableWidget
from sympy import latex

import ui
from core.sympify import sympify
from infra.render import setGraphicsView
from ui.project.capture import _restore_lineedit_texts
from ui.project.compat import _fix_old_format, _fix_old_format_3d


def _prepare_objects(raw, fs, fix):
    """把存档中的几何对象条目解析为目标结构；键缺失或类型不符时返回 None。"""
    if not isinstance(raw, dict):
        return None
    result = {}
    for key, value in raw.items():
        if not isinstance(value, (list, tuple)) or len(value) < 2:
            continue
        cat, val_str = value[0], value[1]
        try:
            obj = sympify(val_str, fs)
        except Exception:
            obj = None
        if obj is not None:
            obj = fix(obj, cat, val_str, fs)
        result[key] = (cat, obj)
    return result


def _prepare_load(main_class, json_data):
    """解析并校验存档中的数据，全部成功后再由 _apply_load 应用到界面。

    任何一项解析失败都在这一阶段抛出，此时尚未关闭任何标签页，
    界面保持打开存档前的状态。
    """
    fs = json_data.get("fs")
    if not isinstance(fs, dict):
        fs = None
    base_fs = fs if fs is not None else main_class.fs

    tabs_n = None
    raw_tabs = json_data.get("tabs_n")
    if isinstance(raw_tabs, list):
        tabs_n = list(raw_tabs)[:len(ui.tabs_list)]
        tabs_n.extend([1] * (len(ui.tabs_list) - len(tabs_n)))

    prepared = {"fs": fs, "tabs_n": tabs_n}

    def _expr_map(key):
        items = json_data.get(key)
        if not isinstance(items, list):
            return None
        return {item: sympify(item, base_fs) for item in items}

    prepared["eqs"] = _expr_map("eqs")
    prepared["rels"] = _expr_map("rels")

    vs = json_data.get("vs")
    prepared["vs"] = dict(vs) if isinstance(vs, dict) else None

    cache = json_data.get("cache")
    prepared["cache"] = list(cache) if isinstance(cache, list) else None

    prepared["pjs"] = _prepare_objects(json_data.get("pjs"), base_fs, _fix_old_format)
    prepared["ljs"] = _prepare_objects(json_data.get("ljs"), base_fs, _fix_old_format_3d)
    return prepared


def _rebuild_tabs(main_class, json_data):
    """关闭现有标签页并按存档重建，恢复文本、公式视图与下拉框的选中状态。"""
    for i in range(main_class.ui.tabWidget.count() - 1, -1, -1):
        main_class.close_tab(i, auto_create=False)

    saved_texts_all = json_data.get("texts")
    if not isinstance(saved_texts_all, dict):
        saved_texts_all = {}
    saved_views = json_data.get("views")
    if not isinstance(saved_views, dict):
        saved_views = {}
    saved_combos = json_data.get("combos")
    if not isinstance(saved_combos, dict):
        saved_combos = {}

    # 标签页结构单独记录：取消勾选「所有文本框文本」时仍能还原现场，
    # 旧存档没有该键，回退到按文本条目推断。
    tab_names = json_data.get("tabs")
    if not isinstance(tab_names, list) or not tab_names:
        tab_names = list(saved_texts_all.keys())

    for tab_name in tab_names:
        if not isinstance(tab_name, str):
            continue
        name_str = ''.join([c for c in tab_name if not c.isdigit()])
        n_str = ''.join([c for c in tab_name if c.isdigit()])
        idx = ui.tabs_dict.get(name_str)
        if idx is None:
            # 存档来自含已移除独立标签页的旧版本，跳过该页
            continue
        main_class.create_tab(idx, n=int(n_str) if n_str else 0)
        if tab_name not in main_class.tabs:
            continue
        tab_widget = main_class.tabs[tab_name]
        # 先恢复 QComboBox 的选中项：功能集成页的计算/定义类型切换会重建输入表，
        # 若放在文本之后恢复，刚填好的单元格会被重建成默认值（类型非默认时必现）。
        if tab_name in saved_combos and isinstance(saved_combos[tab_name], dict):
            saved_combos_tab = saved_combos[tab_name]
            for combo in tab_widget.findChildren(QComboBox, options=Qt.FindChildrenRecursively):
                name = combo.objectName()
                if name and name in saved_combos_tab:
                    saved_index = saved_combos_tab[name]
                    if isinstance(saved_index, int) and 0 <= saved_index < combo.count():
                        combo.setCurrentIndex(saved_index)
            # 表格单元格内的下拉框（如「变形」方法、解三角形的已知条件）同样要恢复
            for table in tab_widget.findChildren(QTableWidget):
                prefix = table.objectName() or "table"
                for row in range(table.rowCount()):
                    saved_index = saved_combos_tab.get("{}#{}".format(prefix, row))
                    widget = table.cellWidget(row, 0)
                    if (isinstance(widget, QComboBox) and isinstance(saved_index, int)
                            and 0 <= saved_index < widget.count()):
                        widget.setCurrentIndex(saved_index)
        # 将保存的文本框文本自动填入对应的 QLineEdit
        saved_texts = saved_texts_all.get(tab_name)
        if isinstance(saved_texts, dict):
            _restore_lineedit_texts(tab_widget, saved_texts)
        # 自动渲染数学公式：文本框名称后缀为"_lineedit"则去掉该后缀即为对应的图形视图对象名
        for lineedit in tab_widget.findChildren(QLineEdit):
            if lineedit.objectName().endswith('_lineedit') and lineedit.text():
                view_name = lineedit.objectName()[:-9]
                view = tab_widget.findChild(QGraphicsView, view_name)
                if view is not None:
                    try:
                        expr = sympify(lineedit.text(), main_class.fs)
                        setGraphicsView('', latex(expr), view)
                    except Exception:
                        pass
        # 恢复所有 QGraphicsView 的公式内容（包括非 _lineedit 驱动的视图）
        if tab_name in saved_views and isinstance(saved_views[tab_name], dict):
            for view in tab_widget.findChildren(QGraphicsView, options=Qt.FindChildrenRecursively):
                name = view.objectName()
                entry = saved_views[tab_name].get(name) if name else None
                if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                    n, l = entry[0], entry[1]
                    if l:
                        try:
                            setGraphicsView(n, l, view)
                        except Exception:
                            pass


def _restore_blockly(main_class, json_data):
    """恢复积木编辑器的工作区状态与积木编辑器独立 fs（函数定义）。"""
    saved_blockly = json_data.get("blockly")
    if isinstance(saved_blockly, dict) and saved_blockly:
        for tab_name, state_str in saved_blockly.items():
            tab_widget = main_class.tabs.get(tab_name)
            if tab_widget is None:
                # 存档中未记录该 tab 时按名称重建
                name_str = ''.join([c for c in tab_name if not c.isdigit()])
                n_str = ''.join([c for c in tab_name if c.isdigit()])
                idx = ui.tabs_dict.get(name_str)
                if idx is not None:
                    main_class.create_tab(idx, n=int(n_str) if n_str else 0)
                    tab_widget = main_class.tabs.get(tab_name)
            if tab_widget is not None and hasattr(tab_widget, 'restore_state'):
                tab_widget.restore_state(state_str)

    saved_fs = json_data.get("blockly_fs")
    if not isinstance(saved_fs, dict):
        return
    for tab_name, fs_data in saved_fs.items():
        tab_widget = main_class.tabs.get(tab_name)
        bridge = getattr(tab_widget, 'bridge', None)
        if bridge is None or not isinstance(fs_data, dict):
            continue
        bridge.fs = {k: v for k, v in fs_data.items()
                     if isinstance(v, list) and len(v) >= 4}
        try:
            tab_widget.view.runJavaScript('window.refreshFunctionList();')
        except Exception:
            pass


def _restore_expr(main_class, json_data):
    """恢复表达式画布的卡片与解题步骤。"""
    saved = json_data.get("expr")
    if not isinstance(saved, dict):
        return
    for tab_name, state in saved.items():
        tab_widget = main_class.tabs.get(tab_name)
        if tab_widget is None:
            name_str = ''.join([c for c in tab_name if not c.isdigit()])
            n_str = ''.join([c for c in tab_name if c.isdigit()])
            idx = ui.tabs_dict.get(name_str)
            if idx is not None:
                main_class.create_tab(idx, n=int(n_str) if n_str else 0)
                tab_widget = main_class.tabs.get(tab_name)
        if tab_widget is not None and hasattr(tab_widget, 'import_state'):
            tab_widget.import_state(state)


def _apply_load(main_class, json_data, prepared):
    """把已解析的数据应用到主窗口（此阶段不再做可能失败的重解析）。"""
    if prepared["fs"] is not None:
        main_class.fs = prepared["fs"]
    if prepared["tabs_n"] is not None:
        main_class.tabs_n = prepared["tabs_n"]
    if prepared["eqs"] is not None:
        main_class.eqs = prepared["eqs"]
    if prepared["rels"] is not None:
        main_class.rels = prepared["rels"]
    if prepared["vs"] is not None:
        main_class.vs = prepared["vs"]
    if prepared["cache"] is not None:
        main_class.cache = prepared["cache"]
    if prepared["pjs"] is not None:
        main_class.pjs = prepared["pjs"]
    if prepared["ljs"] is not None:
        main_class.ljs = prepared["ljs"]

    _rebuild_tabs(main_class, json_data)
    if main_class.ui.tabWidget.count() == 0:
        main_class.create_tab(0)
    _restore_blockly(main_class, json_data)
    _restore_expr(main_class, json_data)

    # 仅当存档中显式包含语言/主题设置时才恢复，
    # 避免用户未勾选"所有设置选项"时当前设置被默认值覆盖
    if "language" in json_data:
        lang = json_data["language"]
        if hasattr(main_class, "change_language"):
            main_class.change_language(lang)
    if "theme" in json_data:
        theme = json_data["theme"]
        if hasattr(main_class, "dark") and hasattr(main_class, "light"):
            if theme == "dark":
                main_class.dark()
            else:
                main_class.light()

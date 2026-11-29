from PySide6.QtWidgets import (QFileDialog, QLineEdit, QMessageBox, QGraphicsView,
                               QComboBox, QTableWidget)
from PySide6.QtCore import Qt
from sympy import latex
from core.sympify import sympify
from core.render import setGraphicsView, _svg_cache
import ui
import json
import os
import tempfile
from core.settings import current_language


def _fix_old_format(obj, cat, val_str, fs):
    """向后兼容：旧格式用 equation() 存了线和圆的方程字符串，需从方程重建对象"""
    from sympy import Line, Circle
    if cat == "直线" and not isinstance(obj, Line):
        try:
            obj = Line(sympify(val_str, fs))
        except Exception: pass
    elif cat == "圆" and not isinstance(obj, Circle):
        try:
            obj = Circle(sympify(val_str, fs))
        except Exception: pass
    return obj


def _fix_old_format_3d(obj, cat, val_str, fs):
    """向后兼容：3D 旧格式用 equation() 存了平面方程"""
    from sympy.geometry import Line3D, Plane
    if cat == "直线" and not isinstance(obj, Line3D):
        try:
            obj = Line3D(sympify(val_str, fs))
        except Exception: pass
    elif cat == "平面" and not isinstance(obj, Plane):
        try:
            obj = Plane(sympify(val_str, fs))
        except Exception: pass
    return obj


def _table_cell_key(lineedit):
    """表格单元格输入框的稳定键（表名#行号）；不属于表格时返回 None。

    表格单元格控件没有 objectName，且会随数量行变化重建，按控件创建顺序编号
    会因重建而错位，故以所在表名与行号定位。
    """
    table = lineedit.parentWidget()
    while table is not None and not isinstance(table, QTableWidget):
        table = table.parentWidget()
    if table is None:
        return None
    for row in range(table.rowCount()):
        if table.cellWidget(row, 0) is lineedit:
            return "{}#{}".format(table.objectName() or "table", row)
    return None


def _lineedit_key(lineedit):
    """输入框的存档键：objectName → 表格单元格（表名#行号）→ 父控件内序号。"""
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


def _write_json(main_class, filename, data):
    """写入 JSON：先写同目录临时文件再原子替换，避免中途失败损坏原存档。"""
    directory = os.path.dirname(os.path.abspath(filename)) or os.getcwd()
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".cca-", suffix=".tmp")
        with os.fdopen(fd, mode="w", encoding="utf-8") as file:
            file.write(json.dumps(data))
        os.replace(tmp_path, filename)
        tmp_path = None
    except Exception as exc:
        QMessageBox.warning(main_class, "警告", "保存文件失败：{}".format(exc))
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def savefile(main_class):
    # 保存项目
    # main_class(class):主窗口类
    # 默认使用 .cca（CalculusCalculator 缩写）后缀，仍可显式保存为 .json 以保持兼容
    filename, selected_filter = QFileDialog.getSaveFileName(
        main_class, "Save File", "Project",
        "CalculusCalculator 存档 (*.cca);;JSON 文件 (*.json)")
    if filename and not filename.lower().endswith(('.cca', '.json')):
        filename += '.cca' if 'cca' in selected_filter else '.json'
    if not filename:
        return

    output = {}
    # 读取存档过滤设置（若从未设置，默认全部保存）
    filters = getattr(main_class, 'save_filters', None)

    def _save(key):
        """检查 key 对应的存档项是否应保存。filters 为 None 时全存。"""
        if filters is None:
            return True
        return filters.get(key, True)

    # ---- 文本框文本 ----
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

    # ---- QGraphicsView 公式渲染参数 ----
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

    # ---- QComboBox 选中项索引 ----
    if _save("combos"):
        item_combos = {}
        for tab_name, tab_widget in main_class.tabs.items():
            combos = {}
            for combo in tab_widget.findChildren(QComboBox, options=Qt.FindChildrenRecursively):
                name = combo.objectName()
                if name and combo.count() > 0:
                    combos[name] = combo.currentIndex()
            item_combos[tab_name] = combos
        output["combos"] = item_combos

    # ---- 函数列表（fs） ----
    if _save("fs"):
        output["fs"] = main_class.fs

    # ---- 框架与设置选项（tabs_n, 语言, 主题） ----
    if _save("save_settings"):
        output["tabs_n"] = main_class.tabs_n
        output["language"] = current_language()
        output["theme"] = getattr(main_class, "theme", "light")

    # ---- 方程列表（方程组） ----
    if _save("eqs"):
        output["eqs"] = list(main_class.eqs.keys())

    # ---- 不等式列表（不等式组） ----
    if _save("rels"):
        output["rels"] = list(main_class.rels.keys())

    # ---- 向量列表 ----
    if _save("vs"):
        output["vs"] = main_class.vs

    # ---- 所有缓存区内容 ----
    if _save("cache") and hasattr(main_class, 'cache'):
        output["cache"] = [item for item in main_class.cache]

    # ---- 平面几何对象数据 ----
    if _save("pjs") and hasattr(main_class, 'pjs'):
        pjs_save = {}
        for k, v in main_class.pjs.items():
            cat = v[0]
            pjs_save[k] = [cat, repr(v[1])]
        output["pjs"] = pjs_save

    # ---- 立体几何对象数据 ----
    if _save("ljs") and hasattr(main_class, 'ljs'):
        ljs_save = {}
        for k, v in main_class.ljs.items():
            cat = v[0]
            ljs_save[k] = [cat, repr(v[1])]
        output["ljs"] = ljs_save

    # ---- 积木编辑器内容（工作区序列化结果 + 积木编辑器独立 fs） ----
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

    expr_states = {}
    for tab_name, tab_widget in main_class.tabs.items():
        if hasattr(tab_widget, 'export_state'):
            try:
                state = tab_widget.export_state()
            except Exception:
                continue
            if isinstance(state, dict) and state.get("items"):
                expr_states[tab_name] = state
    if expr_states:
        output["expr"] = expr_states

    _write_json(main_class, filename, output)


def openfile(main_class):
    # 打开项目（对话框选择 .cca 或 .json 存档）
    # main_class(class):主窗口类
    filename = QFileDialog.getOpenFileName(
        main_class, "Open File", "",
        "CalculusCalculator 存档 (*.cca);;JSON 文件 (*.json)")[0]

    if filename:
        load_from_path(main_class, filename)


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
        return
    saved_views = json_data.get("views")
    if not isinstance(saved_views, dict):
        saved_views = {}
    saved_combos = json_data.get("combos")
    if not isinstance(saved_combos, dict):
        saved_combos = {}

    for tab_name in saved_texts_all.keys():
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
        # 恢复所有 QComboBox 的选中项
        if tab_name in saved_combos and isinstance(saved_combos[tab_name], dict):
            for combo in tab_widget.findChildren(QComboBox, options=Qt.FindChildrenRecursively):
                name = combo.objectName()
                if name and name in saved_combos[tab_name]:
                    idx_value = saved_combos[tab_name][name]
                    if isinstance(idx_value, int) and 0 <= idx_value < combo.count():
                        combo.setCurrentIndex(idx_value)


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
            tab_widget.view.page().runJavaScript('window.refreshFunctionList();')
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


def load_from_path(main_class, filename):
    """从指定路径加载存档（.cca / .json，内容均为 JSON 格式）。

    供文件对话框（openfile）与启动时命令行参数（run.py）共用。
    读取与解析失败时给出具体原因，界面保持打开前的状态。
    """
    try:
        with open(filename, mode="r", encoding="utf-8") as file:
            json_data = json.loads(file.read())
    except OSError as exc:
        QMessageBox.warning(main_class, "警告", "无法读取存档文件：{}".format(exc))
        return
    except ValueError as exc:
        QMessageBox.warning(main_class, "警告", "存档内容不是有效的 JSON：{}".format(exc))
        return
    if not isinstance(json_data, dict):
        QMessageBox.warning(main_class, "警告", "存档内容格式错误")
        return

    try:
        prepared = _prepare_load(main_class, json_data)
    except Exception as exc:
        QMessageBox.warning(main_class, "警告", "提供的配置文件错误：{}".format(exc))
        return

    try:
        _apply_load(main_class, json_data, prepared)
    except Exception as exc:
        QMessageBox.warning(main_class, "警告", "读档过程中出现错误：{}".format(exc))
        if main_class.ui.tabWidget.count() == 0:
            main_class.create_tab(0)

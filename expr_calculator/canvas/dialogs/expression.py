"""表达式与变形对话框。"""

from __future__ import annotations

from functools import partial
import html as html_lib
import json

from PySide6.QtCore import QT_TRANSLATE_NOOP, QTimer, QUrl, Qt, Slot
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)
import sympy

from infra.webview import create_webview
from expr_calculator.expr_tree import (
    Add,
    Div,
    Expr,
    Integer,
    LatexPrinter,
    Mul,
    Pow,
    from_sympy,
    parse_sympy,
)


class ExpressionDialog(QDialog):
    """在对话框内对表达式做节点级操作。"""

    BASE_OPERATIONS = (
        ("replace", QT_TRANSLATE_NOOP("expr_calculator", "替换")),
        ("add", QT_TRANSLATE_NOOP("expr_calculator", "加")),
        ("sub", QT_TRANSLATE_NOOP("expr_calculator", "减")),
        ("mul", QT_TRANSLATE_NOOP("expr_calculator", "乘")),
        ("div", QT_TRANSLATE_NOOP("expr_calculator", "除")),
        ("pow", QT_TRANSLATE_NOOP("expr_calculator", "乘方")),
    )
    DIV_OPERATIONS = (
        ("div_mul", QT_TRANSLATE_NOOP("expr_calculator", "上下同乘")),
        ("div_div", QT_TRANSLATE_NOOP("expr_calculator", "上下同除")),
    )

    def __init__(self, tree: Expr, source: Expr, parent=None) -> None:
        super().__init__(parent)
        self.tree = tree.copy()
        self.source = source.copy()
        self.result_tree = None
        self.node_map: dict = {}
        self.node_info: dict = {}
        self.selected_node = None
        self.operation = None
        self._loaded = False
        self._theme = _normalize_theme()
        self._lang = _page_language()

        self.setWindowTitle(_t("重叠的表达式"))
        self.resize(980, 580)
        self.setModal(True)

        main = QVBoxLayout(self)
        main.setContentsMargins(12, 12, 12, 10)
        main.setSpacing(8)

        body = QHBoxLayout()
        body.setSpacing(10)

        english = self._lang == "en"
        loading_title = "Preparing formula view…" if english else "正在准备公式视图…"
        loading_hint = ("Rendering expression nodes…" if english
                        else "正在渲染表达式节点…")
        self.view = create_webview(
            self, title=loading_title, hint=loading_hint, reveal_delay_ms=450
        )
        self.view.set_context_menu_enabled(False)
        body.addWidget(self.view, 1)

        panel = QWidget(self)
        panel.setFixedWidth(270)
        right = QVBoxLayout(panel)
        right.setContentsMargins(6, 0, 0, 0)
        right.setSpacing(7)

        title = QLabel(_t("可用操作"))
        title.setObjectName("panelTitle")
        right.addWidget(title)

        self.selection_label = QLabel(_t("在左侧点击选择节点"))
        self.selection_label.setObjectName("panelInfo")
        self.selection_label.setWordWrap(True)
        self.selection_label.setTextFormat(Qt.RichText)
        right.addWidget(self.selection_label)

        source_text = str(self.source)
        if len(source_text) > 48:
            source_text = source_text[:45] + "..."
        self.source_label = QLabel(_t("拖拽节点：") + type(self.source).__name__ + "\n" + source_text)
        self.source_label.setObjectName("panelHint")
        self.source_label.setWordWrap(True)
        right.addWidget(self.source_label)

        hint = QLabel(_t("运算顺序：选中节点 运算 拖拽节点"))
        hint.setObjectName("panelHint")
        hint.setWordWrap(True)
        right.addWidget(hint)

        self.ops_box = QWidget(panel)
        ops_layout = QVBoxLayout(self.ops_box)
        ops_layout.setContentsMargins(0, 4, 0, 0)
        ops_layout.setSpacing(6)
        self._ops = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for key, label in self.BASE_OPERATIONS:
            self._add_operation(ops_layout, key, _t(label))
        divider = QLabel(_t("Div 专用"))
        divider.setObjectName("panelHint")
        ops_layout.addWidget(divider)
        for key, label in self.DIV_OPERATIONS:
            self._add_operation(ops_layout, key, _t(label))
        self.ops_box.setVisible(False)
        right.addWidget(self.ops_box)
        right.addStretch(1)
        body.addWidget(panel)
        main.addLayout(body, 1)

        box = QDialogButtonBox(self)
        self.confirm_button = box.addButton(_t("确认"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        self.confirm_button.setEnabled(False)
        box.accepted.connect(self._confirm)
        box.rejected.connect(self.reject)
        main.addWidget(box)

        self._style = """
            QLabel#panelTitle {font-size: 14px; font-weight: 600; color: @ink@;}
            QLabel#panelInfo {color: @ink@; font-size: 12px;}
            QLabel#panelHint {color: @hint-ink@; font-size: 11px;}
            QPushButton#op {
                border: 1px solid @btn-border@; border-radius: 6px;
                padding: 5px 10px; background: @btn-bg@; color: @btn-ink@;
                text-align: left;
                font-size: 12px;
            }
            QPushButton#op:hover {background: @btn-hover@;}
            QPushButton#op:checked {
                background: @checked-bg@; border-color: @accent@; color: @checked-ink@;
            }
            QPushButton#op:disabled {color: @op-disabled@; background: @bg@;}
            """
        self.setStyleSheet(_qss(self._style, self._theme))

        self._bridge = DialogBridge(self)
        self._bridge.selected.connect(self._on_selected)
        self.view.set_bridge(self._bridge, "bridge")
        self.view.load_finished.connect(self._on_loaded)
        self.view.load_html(page_html(DIALOG_PAGE, self._theme), QUrl.fromLocalFile(str(BASE_DIR) + "/"))

    def done(self, result: int) -> None:
        self.setResult(result)
        self.hide()
        if result == QDialog.DialogCode.Accepted:
            self.accepted.emit()
        else:
            self.rejected.emit()
        self.finished.emit(result)

    def prepare(self, tree, source):
        self.tree = tree.copy()
        self.source = source.copy()
        self.result_tree = None
        self.node_map = {}
        self.node_info = {}
        self.selected_node = None
        self.setResult(0)
        self.selection_label.setText(_t("在左侧点击选择节点"))
        self.ops_box.setVisible(False)
        self._set_buttons_enabled(False, False)
        self._reset_operation()
        source_text = str(self.source)
        if len(source_text) > 48:
            source_text = source_text[:45] + "..."
        self.source_label.setText(
            _t("拖拽节点：") + type(self.source).__name__ + "\n" + source_text)
        if self._loaded:
            self._render_current()

    def set_theme(self, theme):
        self._theme = _normalize_theme(theme)
        self.setStyleSheet(_qss(self._style, self._theme))
        if self._loaded:
            self.view.runJavaScript("setTheme(" + json.dumps(self._theme) + ")")

    def _render_current(self):
        printer = LatexPrinter(colorize=True, id_prefix="dlg__")
        colored = printer.doprint(self.tree)
        self.node_map = printer.node_map
        self.node_info = printer.node_info
        script = (
            "renderFormula(" + json.dumps(colored) + ", "
            + json.dumps(printer.node_info, ensure_ascii=False) + ")"
        )
        self.view.runJavaScript(script)

    def _add_operation(self, layout, key: str, label: str) -> None:
        button = QPushButton(label)
        button.setObjectName("op")
        button.setCheckable(True)
        button.setEnabled(False)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(partial(self._choose_operation, key))
        self._group.addButton(button)
        layout.addWidget(button)
        self._ops[key] = button

    @Slot(bool)
    def _on_loaded(self, ok: bool) -> None:
        if not ok:
            return
        self._loaded = True
        self._render_current()

    def _on_selected(self, node_id: str) -> None:
        if not node_id:
            self.selected_node = None
            self.selection_label.setText(_t("在左侧点击选择节点"))
            self.ops_box.setVisible(False)
            self._set_buttons_enabled(False, False)
            self._reset_operation()
            return
        node = self.node_map.get(node_id)
        if node is None:
            return
        self.selected_node = node
        info = self.node_info.get(node_id, {})
        text = info.get("text", str(node))
        if len(text) > 60:
            text = text[:57] + "..."
        self.selection_label.setText(
            _t("已选中：<b>{type}</b> · 第 {depth} 层<br>{text}").format(
                type=html_lib.escape(info.get("type", type(node).__name__)),
                depth=info.get("depth", "?"),
                text=html_lib.escape(text),
            )
        )
        is_div = isinstance(node, Div)
        self.ops_box.setVisible(True)
        self._set_buttons_enabled(True, is_div)
        if self.operation in dict(self.DIV_OPERATIONS) and not is_div:
            self._reset_operation()
        else:
            self.confirm_button.setEnabled(self.operation is not None)

    def _set_buttons_enabled(self, base: bool, div: bool) -> None:
        for key, _ in self.BASE_OPERATIONS:
            self._ops[key].setEnabled(base)
        for key, _ in self.DIV_OPERATIONS:
            self._ops[key].setEnabled(div)

    def _choose_operation(self, key: str) -> None:
        if self.selected_node is None:
            return
        if not self._ops[key].isEnabled():
            return
        self.operation = key
        self.confirm_button.setEnabled(True)

    def _reset_operation(self) -> None:
        self.operation = None
        self._group.setExclusive(False)
        for button in self._ops.values():
            button.setChecked(False)
        self._group.setExclusive(True)
        self.confirm_button.setEnabled(False)

    def _confirm(self) -> None:
        if self.selected_node is None or self.operation is None:
            return
        try:
            self._apply(self.selected_node, self.operation)
        except ZeroDivisionError:
            QMessageBox.warning(self, _t("无法执行"), _t("拖拽节点为零，不能作为除数或乘数。"))
            return
        except Exception as exc:
            QMessageBox.warning(self, _t("无法执行"), str(exc))
            return
        self.result_tree = self.tree
        self.accept()

    def _apply(self, node: Expr, kind: str) -> None:
        if kind in ("div_mul", "div_div") and getattr(self.source, "is_zero", False):
            raise ZeroDivisionError("zero")
        source = self.source.copy()
        if kind == "replace":
            new = source
        elif kind == "add":
            new = Add(node.copy(), source)
        elif kind == "sub":
            new = Add(node.copy(), Mul(Integer(-1), source))
        elif kind == "mul":
            new = Mul(node.copy(), source)
        elif kind == "div":
            new = Div(node.copy(), source)
        elif kind == "pow":
            new = Pow(node.copy(), source)
        elif kind == "div_mul":
            if not isinstance(node, Div):
                return
            new = Div(
                Mul(node.numerator.copy(), source),
                Mul(node.denominator.copy(), self.source.copy()),
            )
        elif kind == "div_div":
            if not isinstance(node, Div):
                return
            new = Div(
                Div(node.numerator.copy(), source),
                Div(node.denominator.copy(), self.source.copy()),
            )
        else:
            return
        parent = node.parent
        if parent is None:
            self.tree = new
            return
        index = next((i for i, child in enumerate(parent.args) if child is node), None)
        if index is None:
            return
        if isinstance(parent, Add) and isinstance(new, Add):
            parent.remove(index)
            for offset, term in enumerate(new.args):
                parent.insert(index + offset, term)
            return
        if isinstance(parent, Mul) and isinstance(new, Mul):
            parent.remove(index)
            for offset, factor in enumerate(new.args):
                parent.insert(index + offset, factor)
            return
        node.replace_with(new)


class TransformDialog(QDialog):
    """选择 SymPy 变形或节点操作方式。"""

    TRANSFORMS = (
        ("simplify", QT_TRANSLATE_NOOP("expr_calculator", "化简 simplify"), QT_TRANSLATE_NOOP("expr_calculator", "通用化简，尝试多种化简策略")),
        ("expand", QT_TRANSLATE_NOOP("expr_calculator", "展开 expand"), QT_TRANSLATE_NOOP("expr_calculator", "展开括号、幂与乘积")),
        ("factor", QT_TRANSLATE_NOOP("expr_calculator", "因式分解 factor"), QT_TRANSLATE_NOOP("expr_calculator", "把多项式分解为因式乘积")),
        ("cancel", QT_TRANSLATE_NOOP("expr_calculator", "约分 cancel"), QT_TRANSLATE_NOOP("expr_calculator", "约去分子与分母的公因式")),
        ("together", QT_TRANSLATE_NOOP("expr_calculator", "通分 together"), QT_TRANSLATE_NOOP("expr_calculator", "把和式合并为单个分式")),
        ("apart", QT_TRANSLATE_NOOP("expr_calculator", "拆分 apart"), QT_TRANSLATE_NOOP("expr_calculator", "部分分式分解")),
        ("trigsimp", QT_TRANSLATE_NOOP("expr_calculator", "三角化简 trigsimp"), QT_TRANSLATE_NOOP("expr_calculator", "使用三角恒等式化简")),
        ("radsimp", QT_TRANSLATE_NOOP("expr_calculator", "有理化 radsimp"), QT_TRANSLATE_NOOP("expr_calculator", "化简含根式的分母")),
    )
    OPERATIONS = (
        ("op_replace", QT_TRANSLATE_NOOP("expr_calculator", "替换"), QT_TRANSLATE_NOOP("expr_calculator", "用输入的表达式替换选中节点")),
        ("op_add", QT_TRANSLATE_NOOP("expr_calculator", "追加（选中 + 输入）"), QT_TRANSLATE_NOOP("expr_calculator", "在选中节点后追加输入表达式，即相加")),
        ("op_mul", QT_TRANSLATE_NOOP("expr_calculator", "追乘（选中 × 输入）"), QT_TRANSLATE_NOOP("expr_calculator", "在选中节点后乘上输入表达式")),
        ("op_recip", QT_TRANSLATE_NOOP("expr_calculator", "倒数（1 / 选中）"), QT_TRANSLATE_NOOP("expr_calculator", "把选中节点取倒数")),
        ("op_div", QT_TRANSLATE_NOOP("expr_calculator", "除以（选中 ÷ 输入）"), QT_TRANSLATE_NOOP("expr_calculator", "用选中节点除以输入表达式")),
        ("op_square", QT_TRANSLATE_NOOP("expr_calculator", "平方（选中²）"), QT_TRANSLATE_NOOP("expr_calculator", "把选中节点平方")),
        ("op_sqrt", QT_TRANSLATE_NOOP("expr_calculator", "算术平方根（√选中）"), QT_TRANSLATE_NOOP("expr_calculator", "对选中节点取算术平方根")),
        ("op_pow", QT_TRANSLATE_NOOP("expr_calculator", "乘方（选中 ^ 输入）"), QT_TRANSLATE_NOOP("expr_calculator", "以输入表达式为指数")),
        ("op_subs", QT_TRANSLATE_NOOP("expr_calculator", "换元"), QT_TRANSLATE_NOOP("expr_calculator", "输入换元符号 t 与换元式（如 x+1，即令 t = x+1），把整张卡片中的 x 换成 t 的表达式")),
    )
    NEEDS_INPUT = {"op_replace", "op_add", "op_mul", "op_div", "op_pow", "op_subs"}

    def __init__(self, node: Expr, info: dict, parent=None) -> None:
        super().__init__(parent)
        self.method = None
        self.input_tree = None
        self.replace_tree = None
        self.as_copy = False
        self.setWindowTitle(_t("选择变形方式"))
        self.resize(500, 580)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(8)

        text = info.get("text", str(node))
        if len(text) > 60:
            text = text[:57] + "..."
        info_label = QLabel(
            _t("选中节点：<b>{type}</b> · 第 {depth} 层<br>{text}").format(
                type=html_lib.escape(info.get("type", type(node).__name__)),
                depth=info.get("depth", "?"),
                text=html_lib.escape(text),
            )
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        self.list = QListWidget(self)
        self._add_group(_t("改写表达式"), self.TRANSFORMS)
        self._add_group(_t("节点运算"), self.OPERATIONS)
        self.list.currentItemChanged.connect(self._on_current_changed)
        self.list.itemDoubleClicked.connect(lambda *_: self.accept())
        layout.addWidget(self.list, 1)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.input_label = QLabel(_t("输入表达式"))
        self.input_label.setFixedWidth(72)
        self.input_edit = QLineEdit(self)
        self.input_edit.setPlaceholderText(_t("例如：x+1"))
        self.input_edit.setEnabled(False)
        input_row.addWidget(self.input_label)
        input_row.addWidget(self.input_edit, 1)
        layout.addLayout(input_row)

        self.replace_row = QWidget(self)
        replace_layout = QHBoxLayout(self.replace_row)
        replace_layout.setContentsMargins(0, 0, 0, 0)
        replace_layout.setSpacing(8)
        replace_label = QLabel(_t("换元式"))
        replace_label.setFixedWidth(72)
        self.replace_edit = QLineEdit(self.replace_row)
        self.replace_edit.setPlaceholderText(_t("例如：x+1（令 t = x+1）"))
        replace_layout.addWidget(replace_label)
        replace_layout.addWidget(self.replace_edit, 1)
        self.replace_row.setVisible(False)
        layout.addWidget(self.replace_row)

        self.desc_label = QLabel("")
        self.desc_label.setObjectName("transformDesc")
        self.desc_label.setWordWrap(True)
        layout.addWidget(self.desc_label)

        result_row = QHBoxLayout()
        result_row.setSpacing(10)
        result_row.addWidget(QLabel(_t("结果")))
        self.replace_radio = QRadioButton(_t("覆盖原表达式"))
        self.copy_radio = QRadioButton(_t("保存为副本"))
        self.replace_radio.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.replace_radio)
        group.addButton(self.copy_radio)
        result_row.addWidget(self.replace_radio)
        result_row.addWidget(self.copy_radio)
        result_row.addStretch(1)
        layout.addLayout(result_row)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

        self.setStyleSheet(_qss(
            "QLabel#transformDesc {color: @hint-ink@; font-size: 12px;}"
        ))
        self.list.setCurrentRow(1)
        _wire_line_edits(self, parent if parent is not None else self)

    def _add_group(self, title: str, entries) -> None:
        header = QListWidgetItem("— " + title + " —")
        header.setFlags(Qt.NoItemFlags)
        self.list.addItem(header)
        for key, label, description in entries:
            item = QListWidgetItem(_t(label))
            item.setData(Qt.UserRole, key)
            item.setData(Qt.UserRole + 1, _t(description))
            self.list.addItem(item)

    def _on_current_changed(self, current, _previous) -> None:
        if current is None:
            self.desc_label.setText("")
            self.input_edit.setEnabled(False)
            return
        key = current.data(Qt.UserRole)
        self.desc_label.setText(current.data(Qt.UserRole + 1) or "")
        self.input_edit.setEnabled(key in self.NEEDS_INPUT)
        substituting = key == "op_subs"
        self.input_label.setText(_t("换元符号") if substituting else _t("输入表达式"))
        self.input_edit.setPlaceholderText(_t("例如：t") if substituting else _t("例如：x+1"))
        self.replace_row.setVisible(substituting)

    def accept(self) -> None:
        item = self.list.currentItem()
        if item is None:
            return
        key = item.data(Qt.UserRole)
        if not key:
            return
        self.replace_tree = None
        if key in self.NEEDS_INPUT:
            text = self.input_edit.text().strip()
            if not text:
                QMessageBox.warning(self, _t("缺少表达式"), _t("当前操作需要输入一个表达式。"))
                return
            try:
                expression = parse_sympy(text)
                self.input_tree = from_sympy(expression, ordered=False)
            except Exception as exc:
                QMessageBox.warning(self, _t("表达式无效"), str(exc))
                return
            if key == "op_subs":
                replace_text = self.replace_edit.text().strip()
                if not replace_text:
                    QMessageBox.warning(self, _t("缺少换元式"), _t("请填写换元表达式，例如 x+1。"))
                    return
                try:
                    self.replace_tree = from_sympy(parse_sympy(replace_text), ordered=False)
                except Exception as exc:
                    QMessageBox.warning(self, _t("换元式无效"), str(exc))
                    return
        else:
            self.input_tree = None
        self.method = key
        self.as_copy = self.copy_radio.isChecked()
        super().accept()


def _normalize_equation_text(edit) -> None:
    """MathLive 返回 Eq(...) 时改写成 a = b，方便解析。"""
    text = edit.text().strip()
    if not text.startswith("Eq("):
        return
    try:
        expression = sympy.sympify(text)
    except Exception:
        return
    if isinstance(expression, sympy.Eq):
        edit.setText(str(expression.lhs) + " = " + str(expression.rhs))


def _open_formula_editor(edit) -> None:
    try:
        from ui.dialogs.math_input import open_formula_dialog
    except Exception as exc:
        QMessageBox.warning(edit.window(), _t("无法打开公式编辑器"), str(exc))
        return
    open_formula_dialog(edit)
    _normalize_equation_text(edit)


def _open_cache_dialog(edit) -> None:
    try:
        from ui.dialogs.cache import open_cache
    except Exception as exc:
        QMessageBox.warning(edit.window(), _t("无法打开缓存区"), str(exc))
        return
    open_cache(edit)


def _insert_into_cache(window, edit) -> None:
    text = edit.text().strip()
    if not text:
        return
    cache = getattr(window, "cache", None)
    if cache is None:
        return
    if text in cache:
        cache.remove(text)
    cache.insert(0, text)
    action = getattr(edit, "insert_action", None)
    if action is None:
        return
    original = action.icon()
    action.setIcon(QApplication.style().standardIcon(QStyle.SP_DialogApplyButton))
    QTimer.singleShot(800, lambda a=action, o=original: a.setIcon(o))


def _wire_line_edits(root, window) -> None:
    """与主程序一致：给每个文本框加可视化输入 / 打开缓存区 / 存入缓存区。"""
    for edit in root.findChildren(QLineEdit):
        if getattr(edit, "actions_wired", False):
            continue
        edit.actions_wired = True
        edit.input_action = QAction(QIcon.fromTheme("input-keyboard"), _t("可视化输入"), edit)
        edit.input_action.triggered.connect(
            lambda *_args, target=edit: _open_formula_editor(target)
        )
        edit.addAction(edit.input_action, QLineEdit.TrailingPosition)
        edit.cache_action = QAction(QIcon.fromTheme("document-open"), _t("打开缓存区"), edit)
        edit.cache_action.triggered.connect(
            lambda *_args, target=edit: _open_cache_dialog(target)
        )
        edit.addAction(edit.cache_action, QLineEdit.TrailingPosition)
        edit.insert_action = QAction(QIcon.fromTheme("list-add"), _t("存入缓存区"), edit)
        edit.insert_action.triggered.connect(
            lambda *_args, target=edit: _insert_into_cache(window, target)
        )
        edit.addAction(edit.insert_action, QLineEdit.TrailingPosition)


from expr_calculator.canvas.bridges import DialogBridge
from expr_calculator.canvas.theme import _normalize_theme, _qss
from expr_calculator.canvas.tokens import _t
from expr_calculator.canvas.web import BASE_DIR, DIALOG_PAGE, _page_language, page_html

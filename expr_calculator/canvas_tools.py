"""画布上的解几工具：韦达代入与含参直线定点。"""

from __future__ import annotations

import sympy
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from expr_calculator.conic import (
    Chord,
    Conic,
    ConicError,
    Line,
    NonSymmetricExpression,
    X as CX,
    X1,
    X2,
    Y as CY,
    Y1,
    Y2,
    fixed_points_from_relation,
)
from expr_calculator.expr_tree import Eq, Point, from_sympy

CTX = "expr_calculator"


def _t(text: str) -> str:
    return QCoreApplication.translate(CTX, text)


def _card_label(item, index: int) -> str:
    text = str(item.tree)
    if len(text) > 46:
        text = text[:44] + "…"
    return "{}. {}".format(index + 1, text)


def _expression_text(item) -> str:
    return str(item.tree)


def _suggestion(message: str) -> str:
    text = message or ""
    if "不对称" in text:
        return _t("建议：补一条条件式（如 k₁=λk₂），再与目标式一起判定")
    if "一次式" in text or "二次方程" in text or "不是关于交点" in text:
        return _t("建议：改用 x=my+t 设法，避免斜率不存在时退化")
    if "规模过大" in text or "超出预算" in text:
        return _t("建议：先把它化为对称式，或固定其中一个参数")
    if "没有交点" in text or "没有可行" in text or "矛盾" in text:
        return _t("建议：检查判别式 Δ>0 是否成立")
    if "共二次部分" in text:
        return _t("建议：先用「二次曲线系」生成 F₁+λF₂，再与其中一条联立求交")
    if "不相切" in text or "不在曲线" in text:
        return _t("建议：确认点在曲线上的位置，或用极线代替切线")
    return ""


def _preview_text(expression) -> str:
    try:
        if isinstance(expression, sympy.Eq):
            text = "{} = {}".format(expression.lhs, expression.rhs)
        else:
            text = str(expression)
    except Exception:
        text = str(expression)
    return text if len(text) <= 70 else text[:68] + "…"


def _is_line(item) -> bool:
    try:
        Line.from_text(_expression_text(item))
        return True
    except Exception:
        return False


def _is_conic(item) -> bool:
    try:
        Conic.from_text(_expression_text(item))
        return True
    except Exception:
        return False


class ActionDialog(QDialog):
    """按当前选择执行一项圆锥曲线操作，结果可勾选后生成卡片。"""

    def __init__(self, spec, items, parent=None, catalog=None) -> None:
        super().__init__(parent)
        self.spec = spec
        self.items = list(items)
        self.catalog = list(catalog or [])
        self.selected = []
        self.widgets = {}
        self.options = {}
        self.setWindowTitle(_t(spec.label))
        self.resize(580, 430)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        hint = QLabel(_t("已选：{items}").format(
            items="、".join(_expression_text(item)[:34] for item in self.items)), self)
        hint.setWordWrap(True)
        layout.addWidget(hint)

        fields = spec.build_fields(self.items)
        if fields:
            form = QFormLayout()
            form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            form.setSpacing(8)
            for field in fields:
                if field.kind == "constraints":
                    editor = ConstraintEditor(self.catalog, self)
                    editor.parameter_provider = lambda: (
                        self.widgets["parameter"].currentText()
                        if "parameter" in self.widgets else "")
                    editor.refresh_preview()
                    self.widgets[field.key] = editor
                    form.addRow(QLabel(_t(field.label), self))
                    layout.addWidget(editor)
                    continue
                if field.kind == "text":
                    edit = QLineEdit(self)
                    edit.setText(str(field.default))
                    edit.textChanged.connect(self._refresh)
                    self.widgets[field.key] = edit
                    form.addRow(_t(field.label), edit)
                    continue
                if field.kind == "multi":
                    widget = QListWidget(self)
                    widget.setMaximumHeight(min(28 * max(len(field.choices), 1) + 12, 150))
                    for choice in field.choices:
                        entry = QListWidgetItem(choice)
                        entry.setFlags(entry.flags() | Qt.ItemIsUserCheckable)
                        entry.setCheckState(Qt.Checked if choice in (field.default or ())
                                            else Qt.Unchecked)
                        widget.addItem(entry)
                    widget.itemChanged.connect(self._refresh)
                    self.widgets[field.key] = widget
                    form.addRow(_t(field.label), widget)
                    continue
                combo = QComboBox(self)
                combo.addItems(field.choices)
                if field.default in field.choices:
                    combo.setCurrentText(field.default)
                combo.currentTextChanged.connect(self._refresh)
                if field.key == "parameter":
                    combo.currentTextChanged.connect(self._on_parameter_changed)
                self.widgets[field.key] = combo
                form.addRow(_t(field.label), combo)
            layout.addLayout(form)

        self.list = QListWidget(self)
        layout.addWidget(self.list, 1)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setObjectName("status")
        layout.addWidget(self.status)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setObjectName("count")
        layout.addWidget(self.hint)

        box = QDialogButtonBox(self)
        box.addButton(_t("生成卡片"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self._refresh()

    def _options(self) -> dict:
        options = {}
        for key, widget in self.widgets.items():
            if isinstance(widget, ConstraintEditor):
                options[key] = widget.constraints()
            elif isinstance(widget, QComboBox):
                options[key] = widget.currentText()
            elif isinstance(widget, QListWidget):
                options[key] = [widget.item(index).text()
                                for index in range(widget.count())
                                if widget.item(index).checkState() == Qt.Checked]
            else:
                options[key] = widget.text()
        return options

    def _on_parameter_changed(self, _text: str) -> None:
        for widget in self.widgets.values():
            if isinstance(widget, ConstraintEditor):
                widget.refresh_preview()

    def _refresh(self, *_args) -> None:
        self.list.clear()
        self.selected = []
        try:
            results = self.spec.run(self.items, self._options())
        except Exception as exc:
            message = str(exc)
            self.status.setText(message)
            self.hint.setText(_suggestion(message))
            return
        self.hint.setText("")
        for result in results:
            expression, title = result.expression, result.title
            entry = QListWidgetItem("{} ｜ {}".format(title, _preview_text(expression)))
            entry.setFlags(entry.flags() | Qt.ItemIsUserCheckable)
            entry.setCheckState(Qt.Checked)
            entry.setData(Qt.UserRole, result)
            self.list.addItem(entry)
        self.status.setText(_t("共 {count} 项结果，勾选后生成卡片").format(count=len(results)))

    def accept(self) -> None:
        chosen = []
        for index in range(self.list.count()):
            entry = self.list.item(index)
            if entry.checkState() == Qt.Checked:
                chosen.append(entry.data(Qt.UserRole))
        if not chosen:
            QMessageBox.information(self, _t("没有结果"), _t("请至少勾选一项结果"))
            return
        self.selected = chosen
        self.options = self._options()
        super().accept()


class ConstraintEditor(QWidget):
    """约束列表：预置类型 + 添加/删除 + 参数范围预览。"""

    TYPES = ("变量范围", "直线与曲线有交点", "参数为正")

    def __init__(self, catalog=(), parent=None) -> None:
        super().__init__(parent)
        self.catalog = list(catalog)
        self.entries = []
        self.parameter_provider = lambda: ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(6)
        self.kind_combo = QComboBox(self)
        self.kind_combo.addItems([_t(name) for name in self.TYPES])
        head.addWidget(self.kind_combo, 1)
        self.add_button = QPushButton(_t("添加"), self)
        self.add_button.clicked.connect(self._add_entry)
        head.addWidget(self.add_button)
        layout.addLayout(head)

        self.stack = QStackedWidget(self)
        page_range = QWidget(self.stack)
        range_layout = QVBoxLayout(page_range)
        range_layout.setContentsMargins(0, 0, 0, 0)
        self.range_edit = QLineEdit(page_range)
        self.range_edit.setPlaceholderText(_t("例如 x0>=2；或 0<k<1"))
        range_layout.addWidget(self.range_edit)
        self.stack.addWidget(page_range)

        page_hit = QWidget(self.stack)
        hit_layout = QVBoxLayout(page_hit)
        hit_layout.setContentsMargins(0, 0, 0, 0)
        hit_layout.setSpacing(4)
        self.curve_combo = QComboBox(page_hit)
        self.line_combo = QComboBox(page_hit)
        self.fixed_edit = QLineEdit(page_hit)
        self.fixed_edit.setPlaceholderText(_t("其余参数取值，如 k=1"))
        for widget, label in ((self.curve_combo, _t("曲线")),
                              (self.line_combo, _t("直线")),
                              (self.fixed_edit, _t("其余参数"))):
            hit_layout.addWidget(QLabel(label, page_hit))
            hit_layout.addWidget(widget)
        self.stack.addWidget(page_hit)

        page_positive = QWidget(self.stack)
        positive_layout = QVBoxLayout(page_positive)
        positive_layout.setContentsMargins(0, 0, 0, 0)
        self.positive_edit = QLineEdit(page_positive)
        self.positive_edit.setPlaceholderText(_t("参数名，如 a"))
        positive_layout.addWidget(self.positive_edit)
        self.stack.addWidget(page_positive)

        self.kind_combo.currentIndexChanged.connect(self.stack.setCurrentIndex)
        layout.addWidget(self.stack)

        self.list = QListWidget(self)
        self.list.setMaximumHeight(74)
        layout.addWidget(self.list)
        self.remove_button = QPushButton(_t("删除选中约束"), self)
        self.remove_button.clicked.connect(self._remove_entry)
        layout.addWidget(self.remove_button)

        self.preview = QLabel("")
        self.preview.setObjectName("count")
        self.preview.setWordWrap(True)
        layout.addWidget(self.preview)
        self._reload_catalog()

    def _reload_catalog(self) -> None:
        self.curve_combo.clear()
        self.line_combo.clear()
        for item_id, text, role in self.catalog:
            label = "#{} {}".format(item_id[1:], text[:24])
            if role == "curve":
                self.curve_combo.addItem(label, text)
            elif role == "line":
                self.line_combo.addItem(label, text)

    def _add_entry(self) -> None:
        kind = self.kind_combo.currentText()
        if kind == _t("变量范围"):
            text = self.range_edit.text().strip()
            if not text:
                self.preview.setText(_t("请填写不等式"))
                return
            self.entries.append({"kind": "range", "text": text})
            self.range_edit.clear()
        elif kind == _t("直线与曲线有交点"):
            if self.curve_combo.count() == 0 or self.line_combo.count() == 0:
                self.preview.setText(_t("画布上需要至少一张曲线卡和一张直线卡"))
                return
            self.entries.append({
                "kind": "intersect",
                "curve": self.curve_combo.currentData(),
                "line": self.line_combo.currentData(),
                "fixed": self.fixed_edit.text().strip(),
            })
        else:
            name = self.positive_edit.text().strip()
            if not name:
                self.preview.setText(_t("请填写参数名"))
                return
            self.entries.append({"kind": "positive", "name": name})
            self.positive_edit.clear()
        self._refresh_list()

    def _remove_entry(self) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self.entries):
            self.entries.pop(row)
        self._refresh_list()

    def _refresh_list(self) -> None:
        self.list.clear()
        for entry in self.entries:
            self.list.addItem(QListWidgetItem(self._describe(entry)))
        self.refresh_preview()

    def _describe(self, entry) -> str:
        if entry["kind"] == "range":
            return _t("变量范围：{text}").format(text=entry["text"])
        if entry["kind"] == "intersect":
            return _t("交点条件：{curve} ∩ {line}").format(
                curve=str(entry["curve"])[:18], line=str(entry["line"])[:18])
        return _t("参数为正：{name} > 0").format(name=entry["name"])

    def _fixed_values(self, entry) -> dict:
        table = {}
        for piece in str(entry.get("fixed") or "").replace("；", ";").replace("，", ";").split(";"):
            piece = piece.strip()
            if "=" not in piece:
                continue
            name, value = piece.split("=", 1)
            try:
                table[sympy.Symbol(name.strip())] = sympy.sympify(value.strip())
            except Exception:
                continue
        return table

    def constraints(self):
        import sympy as _sympy
        from expr_calculator.conic import Chord, Conic, Line

        relations = []
        for entry in self.entries:
            if entry["kind"] == "range":
                for piece in entry["text"].replace("；", ";").replace("，", ";").split(";"):
                    piece = piece.strip()
                    if not piece:
                        continue
                    try:
                        relations.append(_sympy.sympify(piece))
                    except Exception:
                        continue
            elif entry["kind"] == "intersect":
                try:
                    conic = Conic.from_text(str(entry["curve"]))
                    line = Line.from_text(str(entry["line"]))
                    chord = Chord(conic, line)
                    values = self._fixed_values(entry)
                    for guard in chord.guards():
                        relation = guard.relation()
                        if values:
                            relation = relation.subs(values)
                        relations.append(relation)
                except Exception:
                    continue
            else:
                try:
                    relations.append(_sympy.Symbol(entry["name"]) > 0)
                except Exception:
                    continue
        return relations

    @staticmethod
    def _format_set(value) -> str:
        import sympy as _sympy

        if value == _sympy.S.Reals:
            return _t("全体实数")
        if value == _sympy.S.EmptySet:
            return _t("空集")
        if isinstance(value, _sympy.Interval):
            low = "-\u221e" if value.inf == -_sympy.oo else _sympy.sstr(value.inf)
            high = "+\u221e" if value.sup == _sympy.oo else _sympy.sstr(value.sup)
            left = "(" if value.left_open else "["
            right = ")" if value.right_open else "]"
            return "{}{}, {}{}".format(left, low, high, right)
        if isinstance(value, _sympy.Union):
            return " \u222a ".join(
                ConstraintEditor._format_set(part) for part in value.args)
        return _sympy.sstr(value)

    def refresh_preview(self) -> None:
        from expr_calculator.conic_core import range_of

        relations = self.constraints()
        if not relations:
            self.preview.setText(_t("尚未添加约束"))
            return
        name = (self.parameter_provider() or "").strip()
        if not name:
            self.preview.setText(_t("已添加 {count} 条约束").format(count=len(relations)))
            return
        try:
            allowed = range_of(sympy.Symbol(name), relations)
        except Exception as exc:
            self.preview.setText(_t("范围无法解析：{text}").format(text=str(exc)[:40]))
            return
        self.preview.setText(_t("参数 {name} 的可取范围：{value}").format(
            name=name, value=self._format_set(allowed)))


class ActionCatalogDialog(QDialog):
    """全部操作总览：按名称、别名与说明搜索，并标出缺哪类卡片。"""

    def __init__(self, entries, parent=None) -> None:
        super().__init__(parent)
        self.entries = list(entries)
        self.result_key = None
        self.setWindowTitle(_t("全部操作"))
        self.resize(620, 520)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(8)

        self.search = QLineEdit(self)
        self.search.setPlaceholderText(_t("搜索：名称、学名或说明，如 通径、韦达、弦长、轨迹"))
        self.search.textChanged.connect(self._refresh)
        layout.addWidget(self.search)

        self.list = QListWidget(self)
        self.list.itemDoubleClicked.connect(lambda *_: self.accept())
        layout.addWidget(self.list, 1)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        box = QDialogButtonBox(self)
        box.addButton(_t("执行"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("关闭"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self._refresh()

    def _match(self, entry, keyword: str) -> bool:
        if not keyword:
            return True
        haystack = " ".join([entry["label"], entry["hint"], entry["group"],
                             entry["key"], " ".join(entry.get("aliases") or ())]).lower()
        return keyword.lower() in haystack

    def _refresh(self, *_args) -> None:
        keyword = self.search.text().strip()
        self.list.clear()
        current_group = None
        for entry in self.entries:
            if not self._match(entry, keyword):
                continue
            if entry["group"] != current_group and not keyword:
                current_group = entry["group"]
                heading = QListWidgetItem(current_group)
                heading.setFlags(Qt.NoItemFlags)
                heading.setData(Qt.UserRole, None)
                self.list.addItem(heading)
            text = entry["label"]
            if entry.get("missing"):
                text += _t("（缺 {}）").format("、".join(entry["missing"]))
            elif entry.get("hint"):
                text += " — " + entry["hint"]
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, entry["key"])
            if entry.get("missing"):
                item.setForeground(Qt.gray)
            self.list.addItem(item)
        self.status.setText(_t("共计 {count} 项操作；选中后回车或双击执行").format(
            count=len(self.entries)))

    def accept(self) -> None:
        item = self.list.currentItem()
        key = item.data(Qt.UserRole) if item is not None else None
        if not key:
            self.status.setText(_t("请先选中一项操作"))
            return
        entry = next((row for row in self.entries if row["key"] == key), None)
        if entry is not None and entry.get("missing"):
            self.status.setText(_t("画布上还缺 {items}，先添加这类卡片再执行").format(
                items="、".join(entry["missing"])))
            return
        self.result_key = key
        super().accept()

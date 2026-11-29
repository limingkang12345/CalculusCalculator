"""画布上的解几工具：韦达代入与含参直线定点。"""

from __future__ import annotations

import sympy
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QMessageBox,
    QRadioButton,
    QVBoxLayout,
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


class VietaDialog(QDialog):
    """把卡片中的交点坐标用韦达定理消去。"""

    def __init__(self, items, target, parent=None) -> None:
        super().__init__(parent)
        self.items = list(items)
        self.target_item = target
        self.result_tree = None
        self.replace = False
        self.line_item = None
        self.curve_item = None
        self.setWindowTitle(_t("韦达代入"))
        self.resize(620, 340)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        hint = QLabel(
            _t("用直线与曲线的两个交点满足的韦达关系，消去卡片中的 x1、y1、x2、y2。"
               "直线与曲线请选择对应的方程卡片。"), self)
        hint.setWordWrap(True)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setSpacing(8)

        self.target_combo = QComboBox(self)
        for index, item in enumerate(self.items):
            self.target_combo.addItem(_card_label(item, index), item.item_id)
        if target is not None:
            position = self.target_combo.findData(target.item_id)
            if position >= 0:
                self.target_combo.setCurrentIndex(position)
        form.addRow(_t("目标卡片"), self.target_combo)

        self.line_combo = QComboBox(self)
        self.curve_combo = QComboBox(self)
        for index, item in enumerate(self.items):
            if not isinstance(item.tree, Point):
                self.line_combo.addItem(_card_label(item, index), item.item_id)
                self.curve_combo.addItem(_card_label(item, index), item.item_id)
        form.addRow(_t("直线卡片"), self.line_combo)
        form.addRow(_t("曲线卡片"), self.curve_combo)
        layout.addLayout(form)

        for item in self.items:
            if _is_line(item) and item.item_id != (target.item_id if target else ""):
                position = self.line_combo.findData(item.item_id)
                if position >= 0:
                    self.line_combo.setCurrentIndex(position)
                    break
        for item in self.items:
            if _is_conic(item) and item.item_id != (target.item_id if target else ""):
                position = self.curve_combo.findData(item.item_id)
                if position >= 0:
                    self.curve_combo.setCurrentIndex(position)
                    break

        result_row = QVBoxLayout()
        self.replace_radio = QRadioButton(_t("覆盖原卡片"), self)
        self.copy_radio = QRadioButton(_t("保存为新卡片"), self)
        self.replace_radio.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.replace_radio)
        group.addButton(self.copy_radio)
        result_row.addWidget(self.replace_radio)
        result_row.addWidget(self.copy_radio)
        layout.addLayout(result_row)
        layout.addStretch(1)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

    def _item_at(self, combo):
        item_id = combo.currentData()
        return next((item for item in self.items if item.item_id == item_id), None)

    def accept(self) -> None:
        target = self._item_at(self.target_combo)
        line_item = self._item_at(self.line_combo)
        curve_item = self._item_at(self.curve_combo)
        if target is None or line_item is None or curve_item is None:
            QMessageBox.warning(self, _t("缺少卡片"), _t("请选择目标、直线与曲线卡片。"))
            return
        if line_item.item_id == curve_item.item_id:
            QMessageBox.warning(self, _t("卡片重复"), _t("直线与曲线不能是同一张卡片。"))
            return
        try:
            line = Line.from_text(_expression_text(line_item))
            conic = Conic.from_text(_expression_text(curve_item))
            chord = Chord(conic, line)
            expression = target.tree.to_sympy()
            symbols = {X1, Y1, X2, Y2}
            if not (expression.free_symbols & symbols):
                raise ConicError(_t("目标卡片不含 x1、y1、x2、y2"))
            if isinstance(expression, sympy.Eq):
                numerator, _denominator = chord.relation(expression.lhs - expression.rhs)
                result = sympy.Eq(numerator, 0, evaluate=False)
            else:
                result = chord.reduce(expression)
            self.result_tree = from_sympy(result, ordered=True)
        except NonSymmetricExpression as exc:
            QMessageBox.warning(self, _t("无法代入"), str(exc))
            return
        except Exception as exc:
            QMessageBox.warning(self, _t("无法代入"), str(exc))
            return
        self.replace = self.replace_radio.isChecked()
        self.line_item = line_item
        self.curve_item = curve_item
        super().accept()


class FixedPointDialog(QDialog):
    """由含参直线的参数关系求定点。"""

    def __init__(self, items, parent=None, preselect=None) -> None:
        super().__init__(parent)
        self.items = list(items)
        self.results = []
        self.points = []
        self.lines = []
        self.line_item = None
        self.relation_item = None
        self.setWindowTitle(_t("含参直线定点"))
        self.resize(620, 360)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        hint = QLabel(
            _t("选择含参直线卡片与参数关系卡片（可含多个因式），自动分解关系并求出各分支的定点；"
               "可排除已知点（如题目中的 P）。"), self)
        hint.setWordWrap(True)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setSpacing(8)

        self.line_combo = QComboBox(self)
        self.relation_combo = QComboBox(self)
        self.exclude_combo = QComboBox(self)
        for index, item in enumerate(self.items):
            if isinstance(item.tree, Point):
                self.exclude_combo.addItem(_card_label(item, index), item.item_id)
            else:
                self.line_combo.addItem(_card_label(item, index), item.item_id)
                self.relation_combo.addItem(_card_label(item, index), item.item_id)
        self.exclude_combo.insertItem(0, _t("不排除"), "")

        form.addRow(_t("直线卡片"), self.line_combo)
        form.addRow(_t("参数关系"), self.relation_combo)
        self.parameter_combo = QComboBox(self)
        self.solved_combo = QComboBox(self)
        form.addRow(_t("参数"), self.parameter_combo)
        form.addRow(_t("消去参数"), self.solved_combo)
        form.addRow(_t("排除点"), self.exclude_combo)
        layout.addLayout(form)
        layout.addStretch(1)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

        is_line = preselect is not None and _is_line(preselect)
        if preselect is not None:
            combo = self.line_combo if is_line else self.relation_combo
            position = combo.findData(preselect.item_id)
            if position >= 0:
                combo.setCurrentIndex(position)
        chosen_line = preselect.item_id if is_line else ""
        if not chosen_line:
            for item in self.items:
                if _is_line(item) and item.item_id != (preselect.item_id if preselect else ""):
                    position = self.line_combo.findData(item.item_id)
                    if position >= 0:
                        self.line_combo.setCurrentIndex(position)
                    break
        if preselect is None or is_line:
            for item in self.items:
                if item.item_id in (self.line_combo.currentData(), ""):
                    continue
                if isinstance(item.tree, Point):
                    continue
                position = self.relation_combo.findData(item.item_id)
                if position >= 0:
                    self.relation_combo.setCurrentIndex(position)
                    break
        self.line_combo.currentIndexChanged.connect(self._update_parameters)
        self._update_parameters()

    def _item_at(self, combo):
        item_id = combo.currentData()
        return next((item for item in self.items if item.item_id == item_id), None)

    def _update_parameters(self, *_args) -> None:
        self.parameter_combo.clear()
        self.solved_combo.clear()
        item = self._item_at(self.line_combo)
        if item is None:
            return
        try:
            line = Line.from_text(_expression_text(item))
        except Exception:
            return
        names = [symbol.name for symbol in line.parameters()]
        self.parameter_combo.addItems(names)
        self.solved_combo.addItems(names)
        if len(names) > 1:
            self.solved_combo.setCurrentIndex(1)

    def accept(self) -> None:
        line_item = self._item_at(self.line_combo)
        relation_item = self._item_at(self.relation_combo)
        if line_item is None or relation_item is None:
            QMessageBox.warning(self, _t("缺少卡片"), _t("请选择直线与参数关系卡片。"))
            return
        if line_item.item_id == relation_item.item_id:
            QMessageBox.warning(self, _t("卡片重复"), _t("直线与参数关系不能是同一张卡片。"))
            return
        parameter_name = self.parameter_combo.currentText().strip()
        solved_name = self.solved_combo.currentText().strip()
        if not parameter_name:
            QMessageBox.warning(self, _t("缺少参数"), _t("请选择直线中的参数。"))
            return
        try:
            line = Line.from_text(_expression_text(line_item))
            relation = relation_item.tree.to_sympy()
            if isinstance(relation, sympy.Eq):
                relation = relation.lhs - relation.rhs
            exclude_point = self._item_at(self.exclude_combo)
            excluded = []
            if exclude_point is not None:
                excluded.append((exclude_point.tree.x.to_sympy(),
                                 exclude_point.tree.y.to_sympy()))
            parameter = sympy.Symbol(parameter_name)
            solved = sympy.Symbol(solved_name) if solved_name else None
            self.results = fixed_points_from_relation(
                line, relation, parameter, solved, excluded)
        except Exception as exc:
            QMessageBox.warning(self, _t("无法求定点"), str(exc))
            return
        if not self.results:
            QMessageBox.information(self, _t("没有定点"), _t("当前参数关系下没有找到定点。"))
            return
        self.points = [item["point"] for item in self.results]
        self.lines = [item["line"] for item in self.results]
        self.line_item = line_item
        self.relation_item = relation_item
        super().accept()


class PointPairDialog(QDialog):
    """两张点卡片重叠时的快捷计算。"""

    def __init__(self, first, second, parent=None) -> None:
        super().__init__(parent)
        self.first = first
        self.second = second
        self.result_trees: list = []
        self.result_titles: list = []
        self.setWindowTitle(_t("两点操作"))
        self.resize(420, 260)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(8)
        layout.addWidget(QLabel(
            _t("点 A = ({}, {})，点 B = ({}, {})").format(
                first[0], first[1], second[0], second[1])))

        group = QButtonGroup(self)
        self.distance_radio = QRadioButton(_t("两点距离"), self)
        self.slope_radio = QRadioButton(_t("过两点直线的斜率"), self)
        self.line_radio = QRadioButton(_t("过两点直线方程"), self)
        for button in (self.distance_radio, self.slope_radio, self.line_radio):
            group.addButton(button)
            layout.addWidget(button)
        self.distance_radio.setChecked(True)
        layout.addStretch(1)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

    def accept(self) -> None:
        x1, y1 = self.first
        x2, y2 = self.second
        try:
            if self.distance_radio.isChecked():
                value = sympy.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
                title = _t("两点距离")
            elif self.slope_radio.isChecked():
                delta_x = sympy.simplify(x2 - x1)
                if delta_x == 0:
                    raise ValueError(_t("两点横坐标相同，斜率不存在"))
                value = sympy.simplify((y2 - y1) / delta_x)
                title = _t("过两点直线的斜率")
            else:
                value = sympy.expand(
                    (y1 - y2) * CX + (x2 - x1) * CY + (x1 * y2 - x2 * y1))
                title = _t("过两点直线方程")
                value = sympy.Eq(value, 0, evaluate=False)
            self.result_trees = [from_sympy(value, ordered=True)]
            self.result_titles = [title]
        except Exception as exc:
            QMessageBox.warning(self, _t("无法创建"), str(exc))
            return
        super().accept()


class PointLineDialog(QDialog):
    """点与直线卡片重叠时的快捷计算。"""

    def __init__(self, point, line_text: str, parent=None) -> None:
        super().__init__(parent)
        self.point = point
        self.line_text = line_text
        self.result_trees: list = []
        self.result_titles: list = []
        self.setWindowTitle(_t("点与直线操作"))
        self.resize(460, 300)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(8)
        layout.addWidget(QLabel(_t("点：{}，直线：{}").format(point, line_text)))

        self.distance_check = QCheckBox(_t("点到直线距离表达式"), self)
        self.perpendicular_check = QCheckBox(_t("过该点作已知直线垂线的方程"), self)
        self.substitute_y_check = QCheckBox(_t("用直线方程替换点的 y 坐标"), self)
        self.substitute_x_check = QCheckBox(_t("用直线方程替换点的 x 坐标"), self)
        self.distance_check.setChecked(True)
        for check in (self.distance_check, self.perpendicular_check,
                      self.substitute_y_check, self.substitute_x_check):
            layout.addWidget(check)
        layout.addStretch(1)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

    def accept(self) -> None:
        x0, y0 = self.point
        try:
            line = Line.from_text(self.line_text)
            polynomial = sympy.Poly(line.expression, CX, CY)
            coefficient_x = polynomial.coeff_monomial(CX)
            coefficient_y = polynomial.coeff_monomial(CY)
            results = []
            if self.distance_check.isChecked():
                results.append((line.distance_to(self.point), _t("点到直线距离")))
            if self.perpendicular_check.isChecked():
                expression = (coefficient_y * CX - coefficient_x * CY
                              + coefficient_x * y0 - coefficient_y * x0)
                results.append((sympy.Eq(expression, 0, evaluate=False),
                                _t("垂线方程")))
            if self.substitute_y_check.isChecked():
                roots = sympy.solve(line.expression, CY)
                if not roots:
                    raise ValueError(_t("直线方程无法解出 y"))
                value = sympy.simplify(roots[0].subs(CX, x0))
                results.append((sympy.Tuple(x0, value), _t("替换 y 坐标")))
            if self.substitute_x_check.isChecked():
                roots = sympy.solve(line.expression, CX)
                if not roots:
                    raise ValueError(_t("直线方程无法解出 x"))
                value = sympy.simplify(roots[0].subs(CY, y0))
                results.append((sympy.Tuple(value, y0), _t("替换 x 坐标")))
            if not results:
                raise ValueError(_t("请至少选择一项"))
            self.result_trees = [from_sympy(value, ordered=True)
                                 for value, _title in results]
            self.result_titles = [title for _value, title in results]
        except Exception as exc:
            QMessageBox.warning(self, _t("无法创建"), str(exc))
            return
        super().accept()

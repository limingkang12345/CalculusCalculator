"""添加对象对话框与直线、曲线解析辅助。"""

from __future__ import annotations

from PySide6.QtCore import QT_TRANSLATE_NOOP, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
import sympy

from expr_calculator.expr_tree import LatexPrinter, Point, from_sympy, parse_sympy


class AddObjectDialog(QDialog):
    """两个标签页：直接输入表达式/方程/函数，或按常用几何对象创建。"""

    def __init__(self, parent=None, geometry_sources=None) -> None:
        super().__init__(parent)
        self.result_trees: list = []
        self.result_titles: list = []
        self.setWindowTitle(_t("添加"))
        self.resize(840, 560)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        self.tabs = QTabWidget(self)
        first = QWidget(self)
        first_layout = QVBoxLayout(first)
        first_layout.setContentsMargins(16, 16, 16, 16)
        first_layout.setSpacing(8)

        hint = QLabel(
            _t("输入表达式、方程或含函数的表达式，例如 2*(x+1)、x^2=4、sin(x)+1；"
               "输入 (a, b) 添加点。"), first)
        hint.setWordWrap(True)
        first_layout.addWidget(hint)

        self.input_edit = QLineEdit(first)
        self.input_edit.setPlaceholderText(_t("例如：2*(x+1) + 1/(x-1) 或 x^2=4"))
        self.input_edit.returnPressed.connect(self.accept)
        first_layout.addWidget(self.input_edit)

        self.preview_label = QLabel("")
        self.preview_label.setWordWrap(True)
        self.preview_label.setObjectName("addPreview")
        first_layout.addWidget(self.preview_label)
        first_layout.addStretch(1)
        self.object_page = CommonEquationDialog(self, embedded=True)
        self.object_page.setWindowFlags(Qt.Widget)
        self.tabs.addTab(self.object_page, _t("常用几何对象"))
        self.tabs.addTab(first, _t("表达式 / 方程 / 函数"))

        sources = geometry_sources or {}
        self.geometry_page = GeometryDialog(
            sources.get("points", []), sources.get("equations", []),
            sources.get("expressions", []), self, embedded=True)
        self.geometry_page.setWindowFlags(Qt.Widget)
        self.tabs.addTab(self.geometry_page, _t("几何表达式"))
        layout.addWidget(self.tabs)

        self.input_edit.textChanged.connect(self._update_preview)
        _wire_line_edits(self, self)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

    def _parse_input(self):
        text = self.input_edit.text().strip()
        if not text:
            raise ValueError(_t("请输入表达式或方程"))
        coordinates = _parse_point_text(text)
        if coordinates is not None:
            return [Point(coordinates[0], coordinates[1])], [""]
        return [from_sympy(parse_sympy(text), ordered=False)], [""]

    def _update_preview(self, *_args) -> None:
        try:
            trees, _titles = self._parse_input()
            previews = []
            for tree in trees:
                latex = LatexPrinter(colorize=False).doprint(tree)
                previews.append(str(tree) + ("  |  " + latex if latex != str(tree) else ""))
            self.preview_label.setText(_t("预览：") + "、".join(previews))
        except Exception as exc:
            self.preview_label.setText(str(exc))

    def accept(self) -> None:
        try:
            index = self.tabs.currentIndex()
            if index == 0:
                self.result_trees = self.object_page.build_trees()
                name_edit = self.object_page._edits.get("name")
                title = name_edit.text().strip() if name_edit is not None else ""
                self.result_titles = [title] if title else []
            elif index == 1:
                self.result_trees, self.result_titles = self._parse_input()
            else:
                self.result_trees = [self.geometry_page._compute()]
                self.result_titles = [""]
        except Exception as exc:
            QMessageBox.warning(self, _t("无法添加"), str(exc))
            return
        super().accept()


GEOMETRY_TYPES = (
    (
        "distance",
        QT_TRANSLATE_NOOP("expr_calculator", "点到直线距离"),
        QT_TRANSLATE_NOOP("expr_calculator", "点 P 到直线的距离"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P"), "point", "p"),
            (QT_TRANSLATE_NOOP("expr_calculator", "直线"), "line", "line"),
        ),
    ),
    (
        "intersection",
        QT_TRANSLATE_NOOP("expr_calculator", "两直线交点"),
        QT_TRANSLATE_NOOP("expr_calculator", "两条直线的交点坐标"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "直线 1"), "line", "line1"),
            (QT_TRANSLATE_NOOP("expr_calculator", "直线 2"), "line", "line2"),
        ),
    ),
    (
        "midpoint",
        QT_TRANSLATE_NOOP("expr_calculator", "交点线段中点"),
        QT_TRANSLATE_NOOP("expr_calculator", "直线与二次曲线的两个交点为端点的线段中点"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "直线"), "line", "line"),
            (QT_TRANSLATE_NOOP("expr_calculator", "二次曲线"), "curve", "curve"),
        ),
    ),
    (
        "area3",
        QT_TRANSLATE_NOOP("expr_calculator", "三角形面积（三点）"),
        QT_TRANSLATE_NOOP("expr_calculator", "三个点围成的三角形面积"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P1"), "point", "p1"),
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P2"), "point", "p2"),
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P3"), "point", "p3"),
        ),
    ),
    (
        "area_lc",
        QT_TRANSLATE_NOOP("expr_calculator", "三角形面积（直线+曲线+点）"),
        QT_TRANSLATE_NOOP("expr_calculator", "直线与曲线的两个交点，再与给定点围成三角形"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "直线"), "line", "line"),
            (QT_TRANSLATE_NOOP("expr_calculator", "二次曲线"), "curve", "curve"),
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P"), "point", "p"),
        ),
    ),
    (
        "slope",
        QT_TRANSLATE_NOOP("expr_calculator", "两点斜率"),
        QT_TRANSLATE_NOOP("expr_calculator", "两点连线的斜率，坐标可含符号（如 (x1, y1)）"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P"), "point", "p"),
            (QT_TRANSLATE_NOOP("expr_calculator", "点 Q"), "point", "q"),
        ),
    ),
)


def _line_expression(text: str):
    expression = parse_sympy(text.strip())
    if isinstance(expression, sympy.Eq):
        expression = expression.lhs - expression.rhs
    if not isinstance(expression, sympy.Expr):
        raise ValueError(_t("直线方程无法解析"))
    expression = sympy.expand(expression)
    x, y = sympy.Symbol("x"), sympy.Symbol("y")
    try:
        polynomial = sympy.Poly(expression, x, y)
    except sympy.PolynomialError:
        raise ValueError(_t("直线方程必须是 x、y 的一次式")) from None
    if polynomial.total_degree() > 1:
        raise ValueError(_t("直线方程必须是 x、y 的一次式"))
    if polynomial.total_degree() == 0:
        raise ValueError(_t("直线方程不能是常数"))
    return expression


def _line_coefficients(text: str):
    x, y = sympy.Symbol("x"), sympy.Symbol("y")
    expression = _line_expression(text)
    polynomial = sympy.Poly(expression, x, y)
    return (
        polynomial.coeff_monomial(x),
        polynomial.coeff_monomial(y),
        polynomial.coeff_monomial(1),
    )


def _curve_expression(text: str):
    expression = parse_sympy(text.strip())
    if isinstance(expression, sympy.Eq):
        expression = expression.lhs - expression.rhs
    if not isinstance(expression, sympy.Expr):
        raise ValueError(_t("曲线方程无法解析"))
    return sympy.expand(expression)


def _intersections(first, second, x, y):
    try:
        solutions = sympy.solve([first, second], [x, y], dict=True)
    except Exception as exc:
        raise ValueError(_t("求解交点失败：") + str(exc)) from None
    points = []
    seen = set()
    for solution in solutions:
        if x not in solution or y not in solution:
            continue
        key = (sympy.srepr(solution[x]), sympy.srepr(solution[y]))
        if key in seen:
            continue
        seen.add(key)
        points.append((sympy.simplify(solution[x]), sympy.simplify(solution[y])))
    return points


def _point_line_distance(point, line_text: str):
    a, b, c = _line_coefficients(line_text)
    x0, y0 = point
    return sympy.simplify(sympy.Abs(a * x0 + b * y0 + c) / sympy.sqrt(a ** 2 + b ** 2))


def _triangle_area(first, second, third):
    value = (
        first[0] * (second[1] - third[1])
        + second[0] * (third[1] - first[1])
        + third[0] * (first[1] - second[1])
    ) / 2
    return sympy.simplify(sympy.Abs(value))


from expr_calculator.canvas.dialogs.equation import CommonEquationDialog
from expr_calculator.canvas.dialogs.expression import _wire_line_edits
from expr_calculator.canvas.dialogs.geometry import GeometryDialog
from expr_calculator.canvas.dialogs.solve import _parse_point_text
from expr_calculator.canvas.tokens import _t

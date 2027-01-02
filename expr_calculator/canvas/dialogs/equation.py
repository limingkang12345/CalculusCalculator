"""常见曲线方程与条件对话框。"""

from __future__ import annotations

from PySide6.QtCore import QT_TRANSLATE_NOOP, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
import sympy

from expr_calculator.conic import Conic, Line
from expr_calculator.expr_tree import Expr, from_sympy, parse_sympy


COMMON_EQUATIONS = (
    (
        QT_TRANSLATE_NOOP("expr_calculator", "点"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "坐标点 P(x₀, y₀)"),
                "({x0}, {y0})",
                ("name", "x0", "y0"),
                QT_TRANSLATE_NOOP("expr_calculator", "name 用于卡片标题；x₀、y₀ 可为数值或符号，如 x1、y1"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "圆"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "标准方程 (x−a)²+(y−b)²=r²"),
                "(x-({a}))**2+(y-({b}))**2=({r})**2",
                ("a", "b", "r"),
                QT_TRANSLATE_NOOP("expr_calculator", "a、b 为圆心坐标，r 为半径"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "直线"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "一般式 Ax+By+C=0"),
                "({A})*x+({B})*y+({C})=0",
                ("A", "B", "C"),
                QT_TRANSLATE_NOOP("expr_calculator", "A、B 不同时为 0"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "斜截式 y=kx+m"),
                "y=({k})*x+({m})",
                ("k", "m"),
                QT_TRANSLATE_NOOP("expr_calculator", "k 为斜率，m 为纵截距"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "椭圆"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "横轴 x²/a²+y²/b²=1"),
                "x**2/(({a})**2)+y**2/(({b})**2)=1",
                ("a", "b"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为长半轴，b 为短半轴，焦点在 x 轴上"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "纵轴 y²/a²+x²/b²=1"),
                "y**2/(({a})**2)+x**2/(({b})**2)=1",
                ("a", "b"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为长半轴，b 为短半轴，焦点在 y 轴上"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "双曲线"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "横轴 x²/a²−y²/b²=1"),
                "x**2/(({a})**2)-y**2/(({b})**2)=1",
                ("a", "b"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为实半轴，b 为虚半轴"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "纵轴 y²/a²−x²/b²=1"),
                "y**2/(({a})**2)-x**2/(({b})**2)=1",
                ("a", "b"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为实半轴，b 为虚半轴"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "抛物线"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "开口向右 y²=2px"),
                "y**2=2*({p})*x",
                ("p",),
                QT_TRANSLATE_NOOP("expr_calculator", "p 为焦点参数"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "开口向左 y²=−2px"),
                "y**2=-2*({p})*x",
                ("p",),
                QT_TRANSLATE_NOOP("expr_calculator", "p 为焦点参数"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "开口向上 x²=2py"),
                "x**2=2*({p})*y",
                ("p",),
                QT_TRANSLATE_NOOP("expr_calculator", "p 为焦点参数"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "开口向下 x²=−2py"),
                "x**2=-2*({p})*y",
                ("p",),
                QT_TRANSLATE_NOOP("expr_calculator", "p 为焦点参数"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "顶点式 y=a(x−h)²+k"),
                "y=({a})*(x-({h}))**2+({k})",
                ("a", "h", "k"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为开口系数，顶点为 (h, k)"),
            ),
        ),
    ),
)


GENERAL_CONDITIONS = (
    (
        QT_TRANSLATE_NOOP("expr_calculator", "通过点"),
        (
            ("x0", QT_TRANSLATE_NOOP("expr_calculator", "横坐标"), QT_TRANSLATE_NOOP("expr_calculator", "例如 2")),
            ("y0", QT_TRANSLATE_NOOP("expr_calculator", "纵坐标"), QT_TRANSLATE_NOOP("expr_calculator", "例如 3")),
        ),
        QT_TRANSLATE_NOOP("expr_calculator", "曲线经过该点"),
        QT_TRANSLATE_NOOP("expr_calculator", "通过点 ({x0}, {y0})"),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "参数关系"),
        (("relation", QT_TRANSLATE_NOOP("expr_calculator", "方程"), QT_TRANSLATE_NOOP("expr_calculator", "例如 a=2b")),),
        QT_TRANSLATE_NOOP("expr_calculator", "参数之间的关系式"),
        QT_TRANSLATE_NOOP("expr_calculator", "参数关系 {relation}"),
    ),
)

TYPE_CONDITIONS = {
    QT_TRANSLATE_NOOP("expr_calculator", "直线"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "斜率"),
            (("k", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 2")),),
            QT_TRANSLATE_NOOP("expr_calculator", "留空即保留参数 k"),
            QT_TRANSLATE_NOOP("expr_calculator", "斜率 = {k}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "截距"),
            (("m", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 -1")),),
            QT_TRANSLATE_NOOP("expr_calculator", "在 y 轴上的截距"),
            QT_TRANSLATE_NOOP("expr_calculator", "截距 = {m}"),
        ),
    ),
    QT_TRANSLATE_NOOP("expr_calculator", "圆"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "圆心所在直线"),
            (("line", QT_TRANSLATE_NOOP("expr_calculator", "方程"), QT_TRANSLATE_NOOP("expr_calculator", "例如 x=1")),),
            QT_TRANSLATE_NOOP("expr_calculator", "圆心 (a, b) 在这条直线上"),
            QT_TRANSLATE_NOOP("expr_calculator", "圆心在 {line}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "半径"),
            (("r", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 3")),),
            QT_TRANSLATE_NOOP("expr_calculator", "留空即保留参数 r"),
            QT_TRANSLATE_NOOP("expr_calculator", "半径 = {r}"),
        ),
    ),
    QT_TRANSLATE_NOOP("expr_calculator", "椭圆"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "离心率"),
            (("e", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 1/2")),),
            QT_TRANSLATE_NOOP("expr_calculator", "0 < e < 1"),
            QT_TRANSLATE_NOOP("expr_calculator", "离心率 = {e}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "长轴长"),
            (("L", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 6")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2a"),
            QT_TRANSLATE_NOOP("expr_calculator", "长轴长 = {L}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "短轴长"),
            (("S", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2b"),
            QT_TRANSLATE_NOOP("expr_calculator", "短轴长 = {S}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "焦距"),
            (("F", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2c，且 c² = a² − b²"),
            QT_TRANSLATE_NOOP("expr_calculator", "焦距 = {F}"),
        ),
    ),
    QT_TRANSLATE_NOOP("expr_calculator", "双曲线"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "离心率"),
            (("e", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 2")),),
            QT_TRANSLATE_NOOP("expr_calculator", "e > 1"),
            QT_TRANSLATE_NOOP("expr_calculator", "离心率 = {e}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "实轴长"),
            (("L", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2a"),
            QT_TRANSLATE_NOOP("expr_calculator", "实轴长 = {L}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "虚轴长"),
            (("S", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2b"),
            QT_TRANSLATE_NOOP("expr_calculator", "虚轴长 = {S}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "焦距"),
            (("F", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2c，且 c² = a² + b²"),
            QT_TRANSLATE_NOOP("expr_calculator", "焦距 = {F}"),
        ),
    ),
    QT_TRANSLATE_NOOP("expr_calculator", "抛物线"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "准线"),
            (("d", QT_TRANSLATE_NOOP("expr_calculator", "方程或数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 x=-2")),),
            QT_TRANSLATE_NOOP("expr_calculator", "标准形式下使用"),
            QT_TRANSLATE_NOOP("expr_calculator", "准线 {d}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "焦点坐标"),
            (("f", QT_TRANSLATE_NOOP("expr_calculator", "坐标"), QT_TRANSLATE_NOOP("expr_calculator", "例如 (1, 0)")),),
            QT_TRANSLATE_NOOP("expr_calculator", "标准形式下使用"),
            QT_TRANSLATE_NOOP("expr_calculator", "焦点 {f}"),
        ),
    ),
}

STANDARD_PARABOLA_VARIANTS = (0, 1, 2, 3)


def _condition_equations(type_name, name, variant, param_names, base_expression, values):
    x, y = sympy.Symbol("x"), sympy.Symbol("y")
    params = {key: sympy.Symbol(key) for key in param_names}
    if name == "通过点":
        point = {x: _numeric_value(values["x0"]), y: _numeric_value(values["y0"])}
        return [base_expression.subs(point)]
    if name == "参数关系":
        expression = parse_sympy(values["relation"].strip())
        if isinstance(expression, sympy.Eq):
            expression = expression.lhs - expression.rhs
        if not isinstance(expression, sympy.Expr):
            raise ValueError(_t("关系式无法解析"))
        extra = expression.free_symbols - set(params.values())
        if extra:
            raise ValueError(_t("关系式只能包含参数：") + "、".join(param_names))
        return [expression]
    if name == "斜率":
        value = _numeric_value(values["k"])
        if "k" in params:
            return [params["k"] - value]
        return [-params["A"] - value * params["B"]]
    if name == "截距":
        value = _numeric_value(values["m"])
        if "m" in params:
            return [params["m"] - value]
        return [-params["C"] - value * params["B"]]
    if name == "圆心所在直线":
        line = parse_sympy(values["line"].strip())
        if isinstance(line, sympy.Eq):
            line = line.lhs - line.rhs
        if not isinstance(line, sympy.Expr):
            raise ValueError(_t("直线方程无法解析"))
        return [line.subs({x: params["a"], y: params["b"]})]
    if name == "半径":
        value = _numeric_value(values["r"])
        if not value > 0:
            raise ValueError(_t("半径必须是正数"))
        return [params["r"] - value]
    if name == "离心率":
        value = _numeric_value(values["e"])
        if type_name == "椭圆":
            if not 0 < value < 1:
                raise ValueError(_t("椭圆的离心率需满足 0 < e < 1"))
            return [params["a"] ** 2 * (1 - value ** 2) - params["b"] ** 2]
        if not value > 1:
            raise ValueError(_t("双曲线的离心率需大于 1"))
        return [params["a"] ** 2 * (value ** 2 - 1) - params["b"] ** 2]
    if name in ("长轴长", "实轴长"):
        value = _numeric_value(values["L"])
        if not value > 0:
            raise ValueError(_t("轴长必须是正数"))
        return [2 * params["a"] - value]
    if name in ("短轴长", "虚轴长"):
        value = _numeric_value(values["S"])
        if not value > 0:
            raise ValueError(_t("轴长必须是正数"))
        return [2 * params["b"] - value]
    if name == "焦距":
        value = _numeric_value(values["F"])
        if not value > 0:
            raise ValueError(_t("焦距必须是正数"))
        if type_name == "椭圆":
            return [params["a"] ** 2 - params["b"] ** 2 - (value / 2) ** 2]
        return [params["a"] ** 2 + params["b"] ** 2 - (value / 2) ** 2]
    if name == "准线":
        distance = _directrix_value(values["d"])
        sign = -2 if variant in (0, 2) else 2
        return [params["p"] - sign * distance]
    if name == "焦点坐标":
        horizontal = variant in (0, 1)
        value = _coordinate_value(values["f"], horizontal)
        sign = 2 if variant in (0, 2) else -2
        return [params["p"] - sign * value]
    raise ValueError(_t("未知条件：") + name)


PARABOLA_OPENINGS = {0: "+x", 1: "-x", 2: "+y", 3: "-y"}


def _check_curve_equation(equation, type_name, variant) -> None:
    if not isinstance(equation, sympy.Eq):
        return
    expression = sympy.expand(equation.lhs - equation.rhs)
    if expression.has(sympy.zoo, sympy.nan, sympy.oo):
        raise ValueError(_t("参数取值使分母为 0，请检查 a、b、r、p 等参数"))
    if type_name == "直线":
        try:
            Line.from_expression(expression)
        except Exception:
            raise ValueError(_t("A、B 不能同时为 0，否则不是直线")) from None
        return
    if type_name not in ("圆", "椭圆", "双曲线", "抛物线"):
        return
    try:
        conic = Conic(expression)
    except Exception as exc:
        raise ValueError(_t("生成的方程不是二次曲线：") + str(exc)) from None
    if type_name == "圆":
        if sympy.simplify(conic.a) == 0:
            raise ValueError(_t("半径必须大于 0"))
        return
    if type_name == "抛物线":
        if conic.p is None or sympy.simplify(conic.p) == 0:
            raise ValueError(_t("p 不能为 0，否则曲线退化成一条直线"))
        expected = PARABOLA_OPENINGS.get(variant)
        parameter = sympy.simplify(conic.p)
        if expected is not None and parameter.is_number and parameter.is_real is not False:
            try:
                opening = conic.focal_elements()["opening"]
            except Exception:
                opening = None
            if opening is not None and opening != expected:
                raise ValueError(
                    _t("条件解出的 p 为负，与所选开口方向相反：准线、焦点要与开口同侧"))
        return
    axis_a = sympy.simplify(conic.a)
    axis_b = sympy.simplify(conic.b)
    if axis_a == 0 or axis_b == 0:
        raise ValueError(_t("半轴不能为 0，请检查 a、b"))
    if type_name != "椭圆":
        return
    if axis_a == axis_b:
        raise ValueError(_t("a = b 时曲线是圆，请改用「圆」的方程形式"))
    long_axis, short_axis = (axis_a, axis_b) if variant == 0 else (axis_b, axis_a)
    difference = sympy.simplify(long_axis - short_axis)
    if difference.is_number and difference.is_negative:
        raise ValueError(_t("椭圆的 a 是长半轴，需要 a ≥ b；长轴在 y 轴时请选「纵轴」形式"))


def _tidy_expression(expression):
    """把模板解析出的数值项折叠：去掉 0 项、1 系数，并算出数值幂。"""
    if isinstance(expression, sympy.Eq):
        return sympy.Eq(
            _tidy_expression(expression.lhs),
            _tidy_expression(expression.rhs),
            evaluate=False,
        )
    if isinstance(expression, sympy.Add):
        terms = []
        for child in expression.args:
            child = _tidy_expression(child)
            if child.is_number and child == 0:
                continue
            terms.append(child)
        if not terms:
            return sympy.Integer(0)
        if len(terms) == 1:
            return terms[0]
        return sympy.Add(*terms, evaluate=False)
    if isinstance(expression, sympy.Mul):
        coefficient = sympy.Integer(1)
        factors = []
        for child in expression.args:
            child = _tidy_expression(child)
            if child.is_number and child.is_rational:
                coefficient = coefficient * child
                continue
            factors.append(child)
        if coefficient == 0:
            return sympy.Integer(0)
        if coefficient != 1:
            factors.insert(0, coefficient)
        if not factors:
            return sympy.Integer(1)
        if len(factors) == 1:
            return factors[0]
        return sympy.Mul(*factors, evaluate=False)
    if isinstance(expression, sympy.Pow):
        base = _tidy_expression(expression.base)
        exponent = _tidy_expression(expression.exp)
        if base.is_number and exponent.is_number:
            return base ** exponent
        return sympy.Pow(base, exponent, evaluate=False)
    return expression


class CommonEquationDialog(QDialog):
    """按三栏选择添加方式与对象：直接填参数，或用几何条件反推参数。"""

    def __init__(self, parent=None, embedded: bool = False) -> None:
        super().__init__(parent)
        self._embedded = embedded
        if not embedded:
            self.setWindowTitle(_t("添加常用方程"))
            self.resize(820, 520)
            self.setModal(True)

        self.result_trees: list = []
        self._values: dict = {}
        self._edits: dict = {}
        self._conditions: list = []
        self._condition_edits: dict = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(10)

        columns = QHBoxLayout()
        columns.setSpacing(10)

        method_box = QGroupBox(_t("添加方式"), self)
        method_layout = QVBoxLayout(method_box)
        method_layout.setContentsMargins(8, 8, 8, 8)
        self.method_list = QListWidget(method_box)
        self.method_list.addItem(QListWidgetItem(_t("直接输入参数")))
        self.method_list.addItem(QListWidgetItem(_t("通过条件创建")))
        self.method_list.setCurrentRow(0)
        method_layout.addWidget(self.method_list, 1)
        self.method_hint = self._hint_label(_t("直接填写参数数值"))
        method_layout.addWidget(self.method_hint)
        method_box.setFixedWidth(150)

        self.type_box = QGroupBox(_t("方程类型"), self)
        type_layout = QVBoxLayout(self.type_box)
        type_layout.setContentsMargins(8, 8, 8, 8)
        self.type_list = QListWidget(self.type_box)
        for name, _variants in COMMON_EQUATIONS:
            self.type_list.addItem(QListWidgetItem(_t(name)))
        type_layout.addWidget(self.type_list, 1)
        self.type_box.setFixedWidth(150)

        self.param_box = QGroupBox(_t("参数"), self)
        param_layout = QVBoxLayout(self.param_box)
        param_layout.setContentsMargins(10, 8, 10, 8)
        param_layout.setSpacing(8)

        form_row = QHBoxLayout()
        form_row.setSpacing(8)
        form_row.addWidget(QLabel(_t("形式")))
        self.variant_combo = QComboBox(self.param_box)
        form_row.addWidget(self.variant_combo, 1)
        param_layout.addLayout(form_row)

        self.stack = QStackedWidget(self.param_box)

        self.param_page = QWidget(self.stack)
        param_page_layout = QVBoxLayout(self.param_page)
        param_page_layout.setContentsMargins(0, 0, 0, 0)
        param_page_layout.setSpacing(8)
        self.param_area = QWidget(self.param_page)
        self.param_form = QFormLayout(self.param_area)
        self.param_form.setContentsMargins(0, 0, 0, 0)
        self.param_form.setSpacing(8)
        self.param_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        param_page_layout.addWidget(self.param_area)
        self.hint_label = self._hint_label("")
        param_page_layout.addWidget(self.hint_label)
        param_page_layout.addStretch(1)
        self.stack.addWidget(self.param_page)

        self.condition_page = QWidget(self.stack)
        condition_layout = QVBoxLayout(self.condition_page)
        condition_layout.setContentsMargins(0, 0, 0, 0)
        condition_layout.setSpacing(8)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(6)
        pick_row.addWidget(QLabel(_t("条件")))
        self.condition_combo = QComboBox(self.condition_page)
        pick_row.addWidget(self.condition_combo, 1)
        self.add_condition_button = QPushButton(_t("添加"), self.condition_page)
        self.add_condition_button.setFixedHeight(24)
        self.add_condition_button.clicked.connect(self._add_condition)
        pick_row.addWidget(self.add_condition_button)
        condition_layout.addLayout(pick_row)

        self.condition_area = QWidget(self.condition_page)
        self.condition_form = QFormLayout(self.condition_area)
        self.condition_form.setContentsMargins(0, 0, 0, 0)
        self.condition_form.setSpacing(6)
        self.condition_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.condition_area.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        condition_layout.addWidget(self.condition_area)

        self.condition_list = QListWidget(self.condition_page)
        self.condition_list.setMinimumHeight(96)
        condition_layout.addWidget(self.condition_list, 1)

        remove_row = QHBoxLayout()
        remove_row.setSpacing(6)
        self.remove_condition_button = QPushButton(_t("删除选中条件"), self.condition_page)
        self.remove_condition_button.setFixedHeight(24)
        self.remove_condition_button.clicked.connect(self._remove_condition)
        remove_row.addWidget(self.remove_condition_button)
        remove_row.addStretch(1)
        condition_layout.addLayout(remove_row)

        self.condition_hint = self._hint_label(_t("添加一个或多个条件，确定后联立求解参数"))
        condition_layout.addWidget(self.condition_hint)
        self.stack.addWidget(self.condition_page)

        param_layout.addWidget(self.stack, 1)

        columns.addWidget(method_box)
        columns.addWidget(self.type_box)
        columns.addWidget(self.param_box, 1)
        layout.addLayout(columns, 1)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        if self._embedded:
            box.hide()

        self.method_list.currentRowChanged.connect(self._on_method_changed)
        self.type_list.currentRowChanged.connect(self._on_type_changed)
        self.variant_combo.currentIndexChanged.connect(self._on_variant_changed)
        self.condition_combo.currentIndexChanged.connect(self._on_condition_changed)
        self.type_list.setCurrentRow(0)

    def _hint_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("commonHint")
        label.setWordWrap(True)
        label.setStyleSheet(_qss("QLabel#commonHint {color: @hint-ink@; font-size: 12px;}"))
        return label

    def _cache_owner(self):
        parent = self.parent()
        return parent if parent is not None and hasattr(parent, "cache") else self

    def _method_row(self) -> int:
        return max(self.method_list.currentRow(), 0)

    def _variant_index(self) -> int:
        return max(self.variant_combo.currentIndex(), 0)

    def _current_type(self) -> str:
        return COMMON_EQUATIONS[max(self.type_list.currentRow(), 0)][0]

    def _current_variant(self):
        return COMMON_EQUATIONS[max(self.type_list.currentRow(), 0)][1][self._variant_index()]

    def _on_method_changed(self, row: int) -> None:
        if row < 0:
            return
        if row == 1 and self._current_type() == "点":
            self.method_list.blockSignals(True)
            self.method_list.setCurrentRow(0)
            self.method_list.blockSignals(False)
            row = 0
        if row == 0:
            self.type_box.setTitle(_t("方程类型"))
            self.param_box.setTitle(_t("参数"))
            self.method_hint.setText(_t("直接填写参数数值"))
            self.stack.setCurrentWidget(self.param_page)
            return
        self.type_box.setTitle(_t("创建对象"))
        self.param_box.setTitle(_t("条件"))
        self.method_hint.setText(_t("用条件反推参数"))
        self.stack.setCurrentWidget(self.condition_page)
        self._rebuild_condition_combo()

    def _on_type_changed(self, row: int) -> None:
        if row < 0:
            return
        self._store_values()
        self.variant_combo.blockSignals(True)
        self.variant_combo.clear()
        for label, _template, _names, _hint in COMMON_EQUATIONS[row][1]:
            self.variant_combo.addItem(_t(label))
        self.variant_combo.setCurrentIndex(0)
        self.variant_combo.blockSignals(False)
        if self._current_type() == "点":
            self.method_list.item(1).setFlags(
                self.method_list.item(1).flags() & ~Qt.ItemIsEnabled)
            self.method_list.blockSignals(True)
            self.method_list.setCurrentRow(0)
            self.method_list.blockSignals(False)
            self._on_method_changed(0)
        else:
            self.method_list.item(1).setFlags(
                self.method_list.item(1).flags() | Qt.ItemIsEnabled)
        self._conditions = []
        self._refresh_condition_list()
        self._rebuild_fields()
        self._rebuild_condition_combo()

    def _on_variant_changed(self, _index: int) -> None:
        self._store_values()
        self._rebuild_fields()
        if self._method_row() == 1:
            self._prune_conditions()
            self._rebuild_condition_combo()

    def _store_values(self) -> None:
        for name, edit in self._edits.items():
            self._values[name] = edit.text()

    def _rebuild_fields(self) -> None:
        while self.param_form.rowCount():
            self.param_form.removeRow(0)
        self._edits = {}
        self._index_spin = None
        _label, _template, names, hint = self._current_variant()
        for name in names:
            edit = QLineEdit(self.param_area)
            edit.setPlaceholderText(_t("留空保留 {name}").format(name=name))
            edit.setText(self._values.get(name, ""))
            edit.returnPressed.connect(self.accept)
            self.param_form.addRow(self._field_label(name) + " =", edit)
            self._edits[name] = edit
        if "name" in names and "x0" in names and "y0" in names:
            spin = QSpinBox(self.param_area)
            spin.setRange(1, 99)
            spin.setValue(1)
            spin.valueChanged.connect(self._on_index_changed)
            self.param_form.insertRow(0, _t("编号"), spin)
            self._index_spin = spin
            if not self._edits["x0"].text():
                self._edits["x0"].setText("x1")
            if not self._edits["y0"].text():
                self._edits["y0"].setText("y1")
            hint = hint + _t("；调节编号会自动填入 xₙ、yₙ，也可直接输入坐标")
        self.hint_label.setText(_t(hint) + _t("；留空表示保留该参数符号。"))
        _wire_line_edits(self.param_area, self._cache_owner())
        if self._edits:
            next(iter(self._edits.values())).setFocus()

    def _field_label(self, name: str) -> str:
        return name

    def _on_index_changed(self, value: int) -> None:
        if "x0" in self._edits:
            self._edits["x0"].setText("x{}".format(value))
        if "y0" in self._edits:
            self._edits["y0"].setText("y{}".format(value))

    def _available_conditions(self) -> list:
        entries = list(GENERAL_CONDITIONS)
        entries.extend(TYPE_CONDITIONS.get(self._current_type(), ()))
        if self._current_type() == "抛物线" and self._variant_index() not in STANDARD_PARABOLA_VARIANTS:
            entries = [entry for entry in entries if entry[0] not in ("准线", "焦点坐标")]
        return entries

    def _condition_spec(self, name: str):
        for entry in self._available_conditions():
            if entry[0] == name:
                return entry
        return None

    def _rebuild_condition_combo(self) -> None:
        self.condition_combo.blockSignals(True)
        self.condition_combo.clear()
        for entry in self._available_conditions():
            self.condition_combo.addItem(_t(entry[0]), entry[0])
        self.condition_combo.blockSignals(False)
        self._rebuild_condition_fields()

    def _on_condition_changed(self, _index: int) -> None:
        self._rebuild_condition_fields()

    def _rebuild_condition_fields(self) -> None:
        while self.condition_form.rowCount():
            self.condition_form.removeRow(0)
        self._condition_edits = {}
        entry = self._condition_spec(self.condition_combo.currentData())
        if entry is None:
            return
        _name, fields, hint, _template = entry
        for key, label, placeholder in fields:
            edit = QLineEdit(self.condition_area)
            edit.setPlaceholderText(_t(placeholder))
            self.condition_form.addRow(_t(label), edit)
            self._condition_edits[key] = edit
        _wire_line_edits(self.condition_area, self._cache_owner())
        if self._condition_edits:
            next(iter(self._condition_edits.values())).setFocus()
        if not self._conditions:
            self.condition_hint.setText(_t(hint))

    def _condition_preview(self, name: str, values: dict):
        _label, template, names, _hint = self._current_variant()
        base = parse_sympy(template.format(**{key: key for key in names}), evaluate=False)
        return _condition_equations(
            self._current_type(),
            name,
            self._variant_index(),
            names,
            base.lhs - base.rhs,
            values,
        )

    def _add_condition(self) -> None:
        entry = self._condition_spec(self.condition_combo.currentData())
        if entry is None:
            return
        name, fields, hint, _template = entry
        values = {key: edit.text().strip() for key, edit in self._condition_edits.items()}
        if not any(values.values()):
            self.condition_hint.setText(_t("请先填写条件数值"))
            return
        if any(not text for text in values.values()):
            self.condition_hint.setText(_t("条件填写不完整，请补全或清空"))
            return
        try:
            self._condition_preview(name, values)
        except Exception as exc:
            self.condition_hint.setText(_t("条件不可用：") + str(exc))
            return
        self._conditions.append({"name": name, "values": values})
        for edit in self._condition_edits.values():
            edit.clear()
        self._refresh_condition_list()
        self.condition_hint.setText(_t(hint))

    def _refresh_condition_list(self) -> None:
        self.condition_list.clear()
        for item in self._conditions:
            entry = self._condition_spec(item["name"])
            if entry is None:
                continue
            self.condition_list.addItem(QListWidgetItem(_t(entry[3]).format(**item["values"])))

    def _remove_condition(self) -> None:
        row = self.condition_list.currentRow()
        if row < 0 or row >= len(self._conditions):
            return
        self._conditions.pop(row)
        self._refresh_condition_list()

    def _prune_conditions(self) -> None:
        available = {entry[0] for entry in self._available_conditions()}
        self._conditions = [item for item in self._conditions if item["name"] in available]
        self._refresh_condition_list()

    def build_text(self) -> str:
        _label, template, names, _hint = self._current_variant()
        mapping = {}
        for name in names:
            edit = self._edits.get(name)
            text = edit.text().strip() if edit is not None else ""
            mapping[name] = text or name
        return template.format(**mapping)

    def build_tree(self) -> Expr:
        expression = parse_sympy(self.build_text(), evaluate=False)
        if isinstance(expression, sympy.Eq):
            _check_curve_equation(expression, self._current_type(), self._variant_index())
            try:
                return from_sympy(_tidy_expression(expression), ordered=False)
            except ZeroDivisionError:
                raise ValueError(_t("参数取值使分母为 0，请检查 a、b 等分母参数")) from None
        if isinstance(expression, (tuple, list, sympy.Tuple)) and len(expression) == 2:
            coordinates = sympy.Tuple(*[sympy.sympify(item) for item in expression])
            return from_sympy(coordinates, ordered=False)
        raise ValueError(_t("生成的不是方程或点，请检查参数"))

    def build_condition_trees(self) -> list:
        if not self._conditions:
            raise ValueError(_t("请至少添加一个条件"))
        _label, template, names, _hint = self._current_variant()
        base_equation = parse_sympy(template.format(**{key: key for key in names}), evaluate=False)
        if not isinstance(base_equation, sympy.Eq):
            raise ValueError(_t("方程形式无法解析"))
        equations = []
        for item in self._conditions:
            equations.extend(self._condition_preview(item["name"], item["values"]))
        unknowns = [sympy.Symbol(key) for key in names]
        try:
            solutions = sympy.solve(equations, unknowns, dict=True)
        except Exception as exc:
            raise ValueError(_t("联立求解失败：") + str(exc)) from None
        if not solutions:
            raise ValueError(_t("这些条件互相矛盾，或不足以确定参数"))
        is_general_line = self._current_type() == "直线" and self._variant_index() == 0
        protected = {"a", "b", "r", "p"}
        trees = []
        seen = set()
        rejected = 0
        for solution in solutions:
            left = base_equation.lhs.subs(solution)
            right = base_equation.rhs.subs(solution)
            if not _solution_is_real(solution, left, right, protected):
                rejected += 1
                continue
            _check_curve_equation(sympy.Eq(left, right), self._current_type(),
                                  self._variant_index())
            if is_general_line:
                left = _normalize_line(left)
            left = _order_terms(left)
            right = _order_terms(right)
            key = sympy.srepr(left) + "|" + sympy.srepr(right)
            if key in seen:
                continue
            seen.add(key)
            equation = _tidy_expression(sympy.Eq(left, right, evaluate=False))
            trees.append(from_sympy(equation, ordered=False))
        if not trees:
            if rejected:
                hints = {
                    "椭圆": _t("椭圆需要 焦距 < 长轴长 且 0 < e < 1。"),
                    "双曲线": _t("双曲线需要 焦距 > 实轴长 且 e > 1。"),
                    "抛物线": _t("抛物线需要 p > 0，且准线、焦点与所选开口方向同侧。"),
                    "圆": _t("圆需要半径大于 0。"),
                }
                raise ValueError(
                    _t("这些条件在实数范围内无解：解出的参数为虚数、零或与图形不符。")
                    + hints.get(self._current_type(), ""))
            raise ValueError(_t("条件没有产生新的方程"))
        return trees

    def build_trees(self) -> list:
        if self._method_row() == 0:
            return [self.build_tree()]
        return self.build_condition_trees()

    def accept(self) -> None:
        try:
            self.result_trees = self.build_trees()
            name_edit = self._edits.get("name")
            title = name_edit.text().strip() if name_edit is not None else ""
            self.result_titles = [title] if title else []
        except Exception as exc:
            QMessageBox.warning(self, _t("无法生成对象"), str(exc))
            return
        if self._embedded:
            return
        super().accept()


from expr_calculator.canvas.dialogs.expression import _wire_line_edits
from expr_calculator.canvas.dialogs.solve import (
    _coordinate_value,
    _directrix_value,
    _normalize_line,
    _numeric_value,
    _order_terms,
    _solution_is_real,
)
from expr_calculator.canvas.theme import _qss
from expr_calculator.canvas.tokens import _t

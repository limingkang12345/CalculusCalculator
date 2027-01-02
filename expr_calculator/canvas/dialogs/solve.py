"""方程求解对话框与数值辅助。"""

from __future__ import annotations

import html as html_lib

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)
import sympy

from expr_calculator.expr_tree import Eq, from_sympy, parse_sympy


def _parse_point_text(text: str):
    """把 "(a, b)" 解析成 (x 树, y 树)，不是点则返回 None。"""
    text = text.strip()
    if not (text.startswith("(") and text.endswith(")")):
        return None
    inner = text[1:-1]
    depth = 0
    for index, char in enumerate(inner):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            left = inner[:index].strip()
            right = inner[index + 1:].strip()
            if not left or not right:
                return None
            try:
                return (
                    from_sympy(parse_sympy(left), ordered=False),
                    from_sympy(parse_sympy(right), ordered=False),
                )
            except Exception:
                return None
    return None


def _format_number(value) -> str:
    if value is sympy.oo:
        return "∞"
    if value is -sympy.oo:
        return "-∞"
    return str(value)


def _format_range(value) -> str:
    if isinstance(value, sympy.Interval):
        left = "(" if value.left_open else "["
        right = ")" if value.right_open else "]"
        return left + _format_number(value.start) + ", " + _format_number(value.end) + right
    if isinstance(value, sympy.Union):
        return " ∪ ".join(_format_range(argument) for argument in value.args)
    if isinstance(value, sympy.FiniteSet):
        if not value.args:
            return "∅"
        return "{" + ", ".join(_format_number(item) for item in value.args) + "}"
    return str(value)


def _finite_solution_roots(solutions):
    """从 solveset 的结果中提取有限个根；无限解集返回 None。"""
    if solutions is sympy.S.EmptySet or solutions == sympy.EmptySet:
        return []
    if getattr(solutions, "is_FiniteSet", False):
        return list(solutions)
    if isinstance(solutions, sympy.Intersection):
        roots = []
        for part in solutions.args:
            if getattr(part, "is_FiniteSet", False):
                roots.extend(list(part))
        return roots
    if isinstance(solutions, sympy.Union):
        roots = []
        for part in solutions.args:
            subset = _finite_solution_roots(part)
            if subset is None:
                return None
            roots.extend(subset)
        return roots
    return None


class SolveDialog(QDialog):
    """选择变量与求解范围，对方程节点求解。"""

    def __init__(self, node: Eq, info: dict, parent=None) -> None:
        super().__init__(parent)
        self.node = node
        self.roots = []
        self.setWindowTitle(_t("求解方程"))
        self.resize(520, 340)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        text = info.get("text", str(node))
        if len(text) > 80:
            text = text[:77] + "..."
        info_label = QLabel(
            _t("方程：<b>{text}</b>").format(text=html_lib.escape(text))
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        variables = sorted(node.free_symbols, key=lambda item: item.name)
        variable_row = QHBoxLayout()
        variable_row.addWidget(QLabel(_t("求解变量")))
        self.variable_box = QComboBox(self)
        for variable in variables:
            self.variable_box.addItem(variable.name)
        variable_row.addWidget(self.variable_box, 1)
        layout.addLayout(variable_row)

        domain_row = QHBoxLayout()
        domain_row.addWidget(QLabel(_t("求解范围")))
        self.domain_edit = QLineEdit("Reals", self)
        self.domain_edit.setPlaceholderText("Reals / Complexes / Interval(0, 1)")
        domain_row.addWidget(self.domain_edit, 1)
        layout.addLayout(domain_row)

        hint = QLabel(_t("范围使用 SymPy 集合：Reals（默认）、Complexes、Integers、Interval(a, b) 等"))
        hint.setObjectName("solveHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.preview_label = QLabel("")
        self.preview_label.setObjectName("solveHint")
        self.preview_label.setWordWrap(True)
        layout.addWidget(self.preview_label)

        box = QDialogButtonBox(self)
        self.solve_button = box.addButton(_t("求解"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

        self.setStyleSheet(_qss("QLabel#solveHint {color: @hint-ink@; font-size: 11px;}"))
        if not variables:
            self.solve_button.setEnabled(False)
            self.preview_label.setText(_t("方程中没有自由变量，无法求解。"))

    def _parse_domain(self, text: str):
        from sympy.parsing.sympy_parser import parse_expr
        locals_dict = {
            "S": sympy.S,
            "Reals": sympy.S.Reals,
            "Complexes": sympy.S.Complexes,
            "Integers": sympy.S.Integers,
            "Naturals": sympy.S.Naturals,
            "Naturals0": sympy.S.Naturals0,
            "Interval": sympy.Interval,
            "FiniteSet": sympy.FiniteSet,
            "Union": sympy.Union,
            "EmptySet": sympy.S.EmptySet,
            "oo": sympy.oo,
            "pi": sympy.pi,
            "E": sympy.E,
        }
        global_dict = {
            "__builtins__": {},
            "Symbol": sympy.Symbol,
            "Integer": sympy.Integer,
            "Float": sympy.Float,
            "Rational": sympy.Rational,
        }
        try:
            domain = parse_expr(text, local_dict=locals_dict,
                                global_dict=global_dict, evaluate=True)
        except Exception as exc:
            raise TypeError(
                _t("无法解析求解范围：{text}").format(text=text)) from exc
        if not isinstance(domain, sympy.Set):
            raise TypeError(_t("求解范围必须是一个 SymPy 集合"))
        return domain

    def _solve(self) -> bool:
        name = self.variable_box.currentText()
        if not name:
            QMessageBox.warning(self, _t("无法求解"), _t("请选择一个求解变量。"))
            return False
        try:
            domain = self._parse_domain(self.domain_edit.text().strip() or "Reals")
            equation = self.node.to_sympy()
            solutions = sympy.solveset(equation, sympy.Symbol(name), domain)
        except Exception as exc:
            QMessageBox.warning(self, _t("求解失败"), str(exc))
            return False
        roots = _finite_solution_roots(solutions)
        if roots is None:
            QMessageBox.information(
                self,
                _t("解集不是有限集"),
                _t("解集为：\n{solutions}\n\n当前只能把有限个根添加为卡片。").format(solutions=solutions),
            )
            return False
        if not roots:
            QMessageBox.information(self, _t("无解"), _t("方程在指定范围内没有解。"))
            return False
        seen = set()
        unique = []
        for value in roots:
            key = sympy.srepr(value)
            if key not in seen:
                seen.add(key)
                unique.append(value)
        trees = []
        for value in sorted(unique, key=sympy.default_sort_key):
            try:
                trees.append(from_sympy(value, ordered=True))
            except Exception as exc:
                QMessageBox.warning(self, _t("根转换失败"), str(exc))
                return False
        self.roots = trees
        return True

    def accept(self) -> None:
        if self._solve():
            super().accept()


def _numeric_value(text: str):
    value = parse_sympy(text.strip())
    if not isinstance(value, sympy.Expr) or value.free_symbols:
        raise ValueError(_t("“{value}”不是有效数值").format(value=text.strip()))
    if value.is_real is False:
        raise ValueError(_t("“{value}”不是实数").format(value=text.strip()))
    return value


def _coordinate_value(text: str, horizontal: bool):
    cleaned = text.strip().strip("()（）").replace("，", ",")
    parts = [part for part in cleaned.split(",") if part.strip()]
    if not parts:
        raise ValueError(_t("请填写坐标，例如 (1, 0)"))
    values = [_numeric_value(part) for part in parts]
    if len(values) == 1:
        return values[0]
    return values[0] if horizontal else values[1]


def _directrix_value(text: str):
    expression = parse_sympy(text.strip())
    if isinstance(expression, sympy.Eq):
        left, right = expression.lhs, expression.rhs
        if left.free_symbols:
            left, right = right, left
        expression = left
    if expression.free_symbols:
        raise ValueError(_t("准线应写成 x=-2 或 y=1 这样的形式"))
    return expression


def _normalize_line(expression):
    x, y = sympy.Symbol("x"), sympy.Symbol("y")
    for _round in range(2):
        try:
            polynomial = sympy.Poly(expression, x, y)
        except sympy.PolynomialError:
            return expression
        if polynomial.total_degree() > 1:
            return expression
        coefficients = [item for item in polynomial.coeffs() if item != 0]
        if not coefficients:
            return expression
        factor = coefficients[0]
        for item in coefficients[1:]:
            factor = sympy.gcd(factor, item)
        if factor in (0, 1):
            return expression
        expression = sympy.expand(expression / factor)
    return expression


def _solution_is_real(solution, left, right, protected) -> bool:
    """过滤复参数解与退化解：半轴必须是实数且非零。"""
    for symbol, value in solution.items():
        if value.is_real is False:
            return False
        if symbol.name in protected and value.is_zero is True:
            return False
    for expression in (left, right):
        if expression.has(sympy.I) or expression.has(sympy.zoo) or expression.has(sympy.nan):
            return False
    return True


def _term_degree(term) -> int:
    try:
        return sympy.Poly(term, sympy.Symbol("x"), sympy.Symbol("y")).total_degree()
    except sympy.PolynomialError:
        return 1


def _order_terms(expression):
    """把负项排到后面、高次项排到前面，让解出的方程更接近书写习惯。"""
    if isinstance(expression, sympy.Add):
        terms = [_order_terms(child) for child in expression.args]
        indexed = list(enumerate(terms))
        indexed.sort(key=lambda pair: (
            -_term_degree(pair[1]),
            1 if pair[1].could_extract_minus_sign() else 0,
            0 if sympy.Symbol("x") in pair[1].free_symbols else 1,
            pair[0],
        ))
        return sympy.Add(*[term for _index, term in indexed], evaluate=False)
    if isinstance(expression, sympy.Mul):
        return sympy.Mul(*[_order_terms(child) for child in expression.args], evaluate=False)
    if isinstance(expression, sympy.Pow):
        return sympy.Pow(_order_terms(expression.base), _order_terms(expression.exp), evaluate=False)
    return expression


from expr_calculator.canvas.theme import _qss
from expr_calculator.canvas.tokens import _t

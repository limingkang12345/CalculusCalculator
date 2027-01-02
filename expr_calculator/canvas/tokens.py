"""画布卡片角色判定与文本辅助。"""

from __future__ import annotations

import html as html_lib

from PySide6.QtCore import QCoreApplication
import sympy

from expr_calculator.conic import Conic, Line
from expr_calculator.conic_actions import INTENT_ORDER
from expr_calculator.expr_tree import Eq, Point


CTX = "expr_calculator"

_INTERSECTION_SYMBOLS = {"x1", "y1", "x2", "y2"}
_ROLE_LABELS = {"point": "点", "line": "直线", "curve": "曲线",
                "equation": "方程", "expression": "表达式"}
_CONIC_LABELS = {"ellipse": "椭圆", "hyperbola": "双曲线", "parabola": "抛物线",
                 "circle": "圆", "quadratic": "二次曲线"}


_ROLE_TEXT_LIMIT = 240


def _card_role(tree) -> str:
    if isinstance(tree, Point) or isinstance(tree, tuple) or isinstance(tree, sympy.Tuple):
        return "point"
    text = str(tree)
    if len(text) > _ROLE_TEXT_LIMIT:
        return "equation" if isinstance(tree, Eq) else "expression"
    try:
        Line.from_text(text)
        return "line"
    except Exception:
        pass
    try:
        Conic.from_text(text)
        return "curve"
    except Exception:
        pass
    if isinstance(tree, Eq):
        return "equation"
    return "expression"


def _conic_label(tree) -> str:
    try:
        return _CONIC_LABELS.get(Conic.from_text(str(tree)).kind, "")
    except Exception:
        return ""


def _tree_symbols(tree) -> set:
    try:
        expression = tree.to_sympy() if hasattr(tree, "to_sympy") else tree
        return {item.name for item in sympy.sympify(expression).free_symbols}
    except Exception:
        return set()


def _expression_symbols(item) -> set:
    return _tree_symbols(item.tree) - _INTERSECTION_SYMBOLS


def _shared_symbols(items) -> list:
    names = None
    for item in items:
        current = _tree_symbols(item.tree) - _INTERSECTION_SYMBOLS
        names = current if names is None else names & current
    return sorted(names or [])


def _has_free_parameters(tree) -> bool:
    try:
        expression = tree.to_sympy() if hasattr(tree, "to_sympy") else tree
        symbols = sympy.sympify(expression).free_symbols
    except Exception:
        return False
    return bool(symbols - {sympy.Symbol("x"), sympy.Symbol("y")})


def _gate_role(role: str) -> str:
    return "expression" if role == "equation" else role


_INTENT_RANK = {intent: index for index, intent in enumerate(INTENT_ORDER)}


def _sort_actions(actions: list) -> list:
    order = {_t(intent): index for index, intent in enumerate(INTENT_ORDER)}
    return sorted(actions, key=lambda entry: order.get(entry.get("group", ""), len(order)))


def _is_coordinate_card(tree) -> bool:
    if not isinstance(tree, Eq):
        return False
    try:
        expression = tree.to_sympy()
    except Exception:
        return False
    return expression.lhs in (sympy.Symbol("x"), sympy.Symbol("y"))


def _has_intersection_symbols(tree) -> bool:
    try:
        expression = tree.to_sympy() if hasattr(tree, "to_sympy") else tree
        symbols = sympy.sympify(expression).free_symbols
    except Exception:
        return False
    return bool({item.name for item in symbols} & _INTERSECTION_SYMBOLS)


def _t(text: str) -> str:
    return QCoreApplication.translate(CTX, text)


def _html_text(text: str) -> str:
    return "<br>".join(html_lib.escape(line) for line in text.split("\n"))


def _css_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')

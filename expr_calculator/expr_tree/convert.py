"""表达式树与 SymPy、字符串之间的转换。"""

from __future__ import annotations

from fractions import Fraction
import re

import sympy


def function(name: str, *args) -> Function:
    """按函数名创建函数节点，未注册的名称会自动生成函数类。"""
    cls = _FUNCTION_REGISTRY.get(name)
    if cls is None:
        cls = type(name.capitalize(), (Function,), {"function_name": name, "__slots__": ()})
        _register(cls)
    return cls(*args)


def as_expr(value) -> Expr:
    """把 Expr、Python 数值、字符串或 SymPy 对象转换为表达式节点。"""
    if isinstance(value, Expr):
        return value
    if isinstance(value, bool):
        raise TypeError("布尔值不能作为表达式节点")
    if isinstance(value, int):
        return Integer(value)
    if isinstance(value, Fraction):
        return Rational(value)
    if isinstance(value, float):
        return Float(value)
    if isinstance(value, str):
        return Symbol(value)
    if isinstance(value, sympy.Basic):
        return from_sympy(value)
    raise TypeError(f"无法转换为表达式节点: {type(value).__name__}")


def _build_mul(items, ordered: bool = False) -> Expr:
    coefficient = Fraction(1)
    factors = []
    for item in items:
        if isinstance(item, (sympy.Integer, sympy.Rational)):
            coefficient *= Fraction(int(item.p), int(item.q))
        else:
            factors.append(item)
    numerator = []
    denominator = []
    if coefficient != 1:
        numerator.append(Integer(coefficient.numerator))
        if coefficient.denominator != 1:
            denominator.append(Integer(coefficient.denominator))
    for item in factors:
        if isinstance(item, sympy.Pow) and isinstance(item.exp, sympy.Integer) and item.exp < 0:
            value = -int(item.exp)
            inner = item.base if value == 1 else sympy.Pow(item.base, value)
            denominator.append(_from_sympy(inner, ordered))
        else:
            numerator.append(_from_sympy(item, ordered))
    if not denominator:
        return _mul_of(numerator)
    return Div(_mul_of(numerator), _mul_of(denominator))


def _flatten_args(expr, cls) -> list:
    items = []
    for item in expr.args:
        if isinstance(item, cls):
            items.extend(_flatten_args(item, cls))
        else:
            items.append(item)
    return items


def from_sympy(expr, ordered: bool = True) -> Expr:
    """把 SymPy 表达式转换为表达式树。

    ordered=False 时沿用传入表达式的参数顺序，配合 evaluate=False 保留输入写法；
    ordered=True 时按 SymPy 的显示顺序排列，用于化简或展开后的结果。
    """
    if isinstance(expr, (tuple, list)):
        expr = sympy.Tuple(*expr)
    return _from_sympy(expr, ordered)


def _from_sympy(expr, ordered: bool) -> Expr:
    if isinstance(expr, Expr):
        return expr
    if isinstance(expr, sympy.Symbol):
        return Symbol(expr.name)
    if isinstance(expr, sympy.Integer):
        return Integer(int(expr))
    if isinstance(expr, sympy.Rational):
        return Rational(int(expr.p), int(expr.q))
    if isinstance(expr, sympy.Float):
        return Float(float(expr))
    name = _CONSTANT_NAMES.get(expr) if isinstance(expr, sympy.Basic) else None
    if name is not None:
        return Constant(name)
    if expr is sympy.nan or isinstance(expr, type(sympy.nan)):
        return Constant("NaN")
    if isinstance(expr, sympy.Eq):
        return Eq(
            _from_sympy(expr.lhs, ordered),
            _from_sympy(expr.rhs, ordered),
        )
    relation = _RELATION_KEYS.get(type(expr).__name__)
    if relation is not None:
        return Relational(
            _from_sympy(expr.lhs, ordered),
            _from_sympy(expr.rhs, ordered),
            relation,
        )
    logic = _LOGIC_KEYS.get(type(expr).__name__)
    if logic is not None:
        return LogicalOp(
            *[_from_sympy(item, ordered) for item in expr.args],
            operator=logic,
        )
    if isinstance(expr, sympy.Derivative):
        return Derivative(_from_sympy(expr.expr, ordered), expr.variables)
    if isinstance(expr, sympy.Integral):
        node = _from_sympy(expr.function, ordered)
        for limit in reversed(expr.limits):
            symbol = limit[0]
            if len(limit) == 1:
                node = Integral(node, symbol.name)
            else:
                node = Integral(
                    node,
                    symbol.name,
                    _from_sympy(limit[1], ordered),
                    _from_sympy(limit[2], ordered),
                )
        return node
    if isinstance(expr, sympy.Piecewise):
        items = []
        for pair in expr.args:
            items.append(_from_sympy(pair.expr, ordered))
            items.append(_from_sympy(pair.cond, ordered))
        return Piecewise(*items)
    if isinstance(expr, sympy.FiniteSet) or expr is sympy.S.EmptySet:
        return FiniteSet(*[_from_sympy(item, ordered) for item in expr.args])
    if isinstance(expr, sympy.Tuple):
        if len(expr.args) != 2:
            raise TypeError("只支持二维点坐标")
        return Point(_from_sympy(expr.args[0], ordered), _from_sympy(expr.args[1], ordered))
    if isinstance(expr, sympy.Add):
        items = expr.as_ordered_terms() if ordered else _flatten_args(expr, sympy.Add)
        nodes = [_from_sympy(item, ordered) for item in items]
        if len(nodes) == 1:
            return nodes[0]
        return Add(*nodes)
    if isinstance(expr, sympy.Mul):
        items = expr.as_ordered_factors() if ordered else _flatten_args(expr, sympy.Mul)
        return _build_mul(items, ordered)
    if isinstance(expr, sympy.Pow):
        return Pow(_from_sympy(expr.base, ordered), _from_sympy(expr.exp, ordered))
    if isinstance(expr, sympy.log):
        args = [_from_sympy(item, ordered) for item in expr.args]
        if len(args) == 1:
            return Ln(args[0])
        return Log(*args)
    if isinstance(expr, sympy.Function):
        args = [_from_sympy(item, ordered) for item in expr.args]
        cls = _SYMPY_REGISTRY.get(type(expr).__name__)
        if cls is not None and cls.min_args <= len(args) <= (cls.max_args or len(args)):
            return cls(*args)
        return function(type(expr).__name__, *args)
    if isinstance(expr, sympy.Basic) and expr.args and not expr.is_Matrix:
        args = []
        for item in expr.args:
            try:
                args.append(_from_sympy(item, ordered))
            except Exception as exc:
                raise TypeError(
                    f"不支持的 SymPy 类型: {type(expr).__name__}") from exc
        return function(type(expr).__name__, *args)
    raise TypeError(f"不支持的 SymPy 类型: {type(expr).__name__}")


def _strip_outer_parens(text: str) -> str:
    text = text.strip()
    while text.startswith("(") and text.endswith(")"):
        depth = 0
        closes_at_end = False
        for index, char in enumerate(text):
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    closes_at_end = index == len(text) - 1
                    break
        if not closes_at_end:
            break
        text = text[1:-1].strip()
    return text


def _find_equation_equal(text: str):
    depth = 0
    found = None
    for index, char in enumerate(text):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        elif char == "=" and depth == 0:
            previous = text[index - 1] if index > 0 else ""
            following = text[index + 1] if index + 1 < len(text) else ""
            if previous in "=<>!" or following == "=":
                continue
            if found is not None:
                raise ValueError("一个输入中只能包含一个等号")
            found = index
    return found


def parse_sympy(text: str, symbols=None, evaluate: bool = False):
    """把字符串解析为 SymPy 表达式（支持 ^ 与隐式乘法）。

    evaluate=False 时保留输入的括号与运算顺序，不做展开与合并。
    """
    from sympy.parsing.sympy_parser import (
        convert_xor,
        implicit_multiplication_application,
        parse_expr,
        standard_transformations,
    )

    local = {"ln": sympy.log, "log": sympy.log}
    if symbols:
        local.update(symbols)
    transformations = standard_transformations + (convert_xor, implicit_multiplication_application)

    protected = {}

    def protect(part: str) -> str:
        def replace(match):
            name = match.group(0)
            if name in local:
                return name
            key = "__ccsym{}__".format(len(protected))
            protected[key] = name
            if match.start() > 0 and part[match.start() - 1].isdigit():
                return "*" + key
            return key
        return re.sub(r"(?<![A-Za-z_])[A-Za-z]+[0-9]+\b", replace, part)

    def parse_part(part: str):
        return parse_expr(
            protect(part),
            local_dict=local,
            transformations=transformations,
            evaluate=evaluate,
        )

    def restore(expression):
        if not protected:
            return expression
        if isinstance(expression, (tuple, list)):
            return type(expression)(restore(item) for item in expression)
        if isinstance(expression, sympy.Tuple):
            return sympy.Tuple(*[restore(item) for item in expression.args])
        mapping = {sympy.Symbol(key): sympy.Symbol(name)
                   for key, name in protected.items()}
        return expression.xreplace(mapping)

    text = _strip_outer_parens(text)
    index = _find_equation_equal(text)
    if index is not None:
        left_text = text[:index].strip()
        right_text = text[index + 1:].strip()
        if not left_text or not right_text:
            raise ValueError("方程两侧都不能为空")
        return restore(sympy.Eq(
            parse_part(left_text),
            parse_part(right_text),
            evaluate=False,
        ))
    return restore(parse_part(text))


def from_string(text: str, symbols=None, evaluate: bool = False) -> Expr:
    """解析字符串并构造表达式树。"""
    return from_sympy(parse_sympy(text, symbols, evaluate), ordered=evaluate)


from expr_calculator.expr_tree.nodes import (
    Add,
    Constant,
    Derivative,
    Div,
    Eq,
    Expr,
    FiniteSet,
    Float,
    Function,
    Integer,
    Integral,
    Ln,
    Log,
    LogicalOp,
    Piecewise,
    Point,
    Pow,
    Rational,
    Relational,
    Symbol,
    _CONSTANT_NAMES,
    _FUNCTION_REGISTRY,
    _LOGIC_KEYS,
    _RELATION_KEYS,
    _SYMPY_REGISTRY,
    _register,
)
from expr_calculator.expr_tree.normalize import _mul_of

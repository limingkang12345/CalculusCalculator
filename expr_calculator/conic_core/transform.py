"""代数变换：坐标平移、齐次化与齐次二次式的斜率关系。"""

from __future__ import annotations

import sympy

X = sympy.Symbol("x")
Y = sympy.Symbol("y")


class TransformError(Exception):
    """表达式无法完成平移、齐次化或斜率关系提取。"""


def translate(expression, origin, variables=(X, Y)):
    """把原点平移到 origin：x → x + x0、y → y + y0。"""
    x0, y0 = origin
    x, y = variables
    table = {x: x + x0, y: y + y0}
    return sympy.expand(sympy.sympify(expression).subs(table, simultaneous=True))


def homogenize(expression, linear_form, variables=(X, Y), degree=2):
    """用一次式把低次项补成 degree 次齐次式（“化 1 法”）。"""
    expr = sympy.expand(sympy.sympify(expression))
    form = sympy.expand(sympy.sympify(linear_form))
    result = sympy.Integer(0)
    for term in sympy.Add.make_args(expr):
        try:
            total = sympy.Poly(term, *variables).total_degree()
        except sympy.PolynomialError as exc:
            raise TransformError("表达式不是坐标的多项式") from exc
        if total > degree:
            raise TransformError("表达式的次数超过 {}".format(degree))
        result += term if total == degree else term * form ** (degree - total)
    return sympy.expand(result)


def slope_relations(expression, variables=(X, Y)):
    """从二次齐次式读斜率的两根之和与两根之积。"""
    x, y = variables
    slope = sympy.Symbol("k")
    substituted = sympy.expand(sympy.sympify(expression).subs(y, slope * x))
    try:
        poly = sympy.Poly(substituted, x)
    except sympy.PolynomialError as exc:
        raise TransformError("齐次式无法按 {} 整理".format(x)) from exc
    if poly.total_degree() != 2:
        raise TransformError("齐次化结果不是二次齐次式")
    quadratic = sympy.expand(poly.coeff_monomial(x**2))
    coefficient = sympy.Poly(quadratic, slope)
    constant = coefficient.coeff_monomial(1)
    linear = coefficient.coeff_monomial(slope)
    square = coefficient.coeff_monomial(slope**2)
    if sympy.simplify(square) == 0:
        raise TransformError("斜率的二次项系数为 0，斜率关系退化")
    return {
        "form": quadratic,
        "sum": sympy.simplify(-linear / square),
        "product": sympy.simplify(constant / square),
    }

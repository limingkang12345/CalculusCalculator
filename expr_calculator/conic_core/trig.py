"""三角有理化：万能代换与参数方程代入后的化简。"""

from __future__ import annotations

import sympy


class TrigError(Exception):
    """三角式无法有理化或化简。"""


def tangent_half_substitution(expression, angle):
    """万能代换：sinθ = 2t/(1+t²)、cosθ = (1−t²)/(1+t²)、tanθ = 2t/(1−t²)。"""
    t = sympy.Symbol("t")
    table = {
        sympy.sin(angle): 2 * t / (1 + t**2),
        sympy.cos(angle): (1 - t**2) / (1 + t**2),
        sympy.tan(angle): 2 * t / (1 - t**2),
    }
    result = sympy.sympify(expression).subs(table, simultaneous=True)
    try:
        return sympy.cancel(sympy.together(result))
    except Exception:
        return result


def simplify_trig(expression):
    expr = sympy.sympify(expression)
    try:
        return sympy.simplify(sympy.trigsimp(expr))
    except Exception as exc:
        raise TrigError("三角化简失败：{}".format(exc)) from exc


def rationalize(expression, angle):
    """先三角化简，再用万能代换化为有理式。"""
    return tangent_half_substitution(simplify_trig(expression), angle)

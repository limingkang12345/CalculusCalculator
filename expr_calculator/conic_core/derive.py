"""圆锥曲线的派生量：极线、点差法弦、焦点与准线、曲线系。"""

from __future__ import annotations

import sympy

X = sympy.Symbol("x")
Y = sympy.Symbol("y")


class DeriveError(Exception):
    """派生量无法由当前曲线求出，例如含 xy 项需要先旋转。"""


def _is_zero(expression) -> bool:
    try:
        return sympy.simplify(expression) == 0
    except Exception:
        return False


def _sign(expression):
    value = sympy.simplify(expression)
    if getattr(value, "is_positive", None) is True:
        return 1
    if getattr(value, "is_negative", None) is True:
        return -1
    if getattr(value, "is_number", False):
        try:
            number = complex(value.evalf())
        except Exception:
            return None
        if abs(number.imag) > 1e-12:
            return None
        return 1 if number.real > 0 else (-1 if number.real < 0 else 0)
    return None


def _at_least(first, second) -> bool:
    difference = sympy.simplify(first - second)
    sign = _sign(difference)
    return sign != -1


def coefficients(conic):
    return conic.A, conic.B, conic.C, conic.D, conic.E, conic.F


def is_on_conic(conic, point) -> bool:
    x0, y0 = point
    return _is_zero(conic.expression.subs({X: x0, Y: y0}))


def polar_expression(conic, point):
    """极线：点在曲线上为切线，在曲线外为切点弦，在内部为无实交点的极线。"""
    x0, y0 = point
    A, B, C, D, E, F = coefficients(conic)
    return sympy.expand(A * X * x0 + B * (X * y0 + x0 * Y) / 2 + C * Y * y0
                        + D * (X + x0) / 2 + E * (Y + y0) / 2 + F)


def chord_through_midpoint_expression(conic, midpoint):
    """点差法：以给定点为中点的弦所在直线。"""
    x0, y0 = midpoint
    A, B, C, D, E, F = coefficients(conic)
    horizontal = 2 * A * x0 + B * y0 + D
    vertical = B * x0 + 2 * C * y0 + E
    if _is_zero(horizontal) and _is_zero(vertical):
        raise DeriveError("该点是曲线中心，以中心为中点的弦不唯一")
    return sympy.expand(horizontal * (X - x0) + vertical * (Y - y0))


def _circle_elements(conic):
    center = conic.center
    radius = conic.a
    return {
        "kind": "circle",
        "center": center,
        "a": radius,
        "b": radius,
        "c": sympy.Integer(0),
        "e": sympy.Integer(0),
        "foci": [],
        "directrices": [],
        "asymptotes": [],
        "latus_rectum": sympy.simplify(2 * radius),
        "axis": "x",
        "vertex": center,
    }


def _ellipse_elements(conic):
    center = conic.center
    cx, cy = center
    a, b = conic.a, conic.b
    major = "x" if _at_least(a, b) else "y"
    first = a if major == "x" else b
    second = b if major == "x" else a
    c = sympy.sqrt(sympy.simplify(first ** 2 - second ** 2))
    e = sympy.simplify(c / first)
    if major == "x":
        foci = [(sympy.simplify(cx - c), cy), (sympy.simplify(cx + c), cy)]
        directrices = [sympy.Eq(X, sympy.simplify(cx - first ** 2 / c), evaluate=False),
                       sympy.Eq(X, sympy.simplify(cx + first ** 2 / c), evaluate=False)]
    else:
        foci = [(cx, sympy.simplify(cy - c)), (cx, sympy.simplify(cy + c))]
        directrices = [sympy.Eq(Y, sympy.simplify(cy - first ** 2 / c), evaluate=False),
                       sympy.Eq(Y, sympy.simplify(cy + first ** 2 / c), evaluate=False)]
    return {
        "kind": "ellipse",
        "center": center,
        "a": first,
        "b": second,
        "c": c,
        "e": e,
        "foci": foci,
        "directrices": directrices,
        "asymptotes": [],
        "latus_rectum": sympy.simplify(2 * second ** 2 / first),
        "axis": major,
        "vertex": center,
    }


def _hyperbola_elements(conic):
    center = conic.center
    cx, cy = center
    a, b = conic.a, conic.b
    transverse = "x" if _sign(conic.A) == 1 else "y"
    first = a if transverse == "x" else b
    second = b if transverse == "x" else a
    c = sympy.sqrt(sympy.simplify(first ** 2 + second ** 2))
    e = sympy.simplify(c / first)
    if transverse == "x":
        foci = [(sympy.simplify(cx - c), cy), (sympy.simplify(cx + c), cy)]
        directrices = [sympy.Eq(X, sympy.simplify(cx - first ** 2 / c), evaluate=False),
                       sympy.Eq(X, sympy.simplify(cx + first ** 2 / c), evaluate=False)]
        asymptotes = [sympy.Eq(sympy.simplify(first * (Y - cy) - second * (X - cx)), 0,
                               evaluate=False),
                      sympy.Eq(sympy.simplify(first * (Y - cy) + second * (X - cx)), 0,
                               evaluate=False)]
    else:
        foci = [(cx, sympy.simplify(cy - c)), (cx, sympy.simplify(cy + c))]
        directrices = [sympy.Eq(Y, sympy.simplify(cy - first ** 2 / c), evaluate=False),
                       sympy.Eq(Y, sympy.simplify(cy + first ** 2 / c), evaluate=False)]
        asymptotes = [sympy.Eq(sympy.simplify(first * (X - cx) - second * (Y - cy)), 0,
                               evaluate=False),
                      sympy.Eq(sympy.simplify(first * (X - cx) + second * (Y - cy)), 0,
                               evaluate=False)]
    return {
        "kind": "hyperbola",
        "center": center,
        "a": first,
        "b": second,
        "c": c,
        "e": e,
        "foci": foci,
        "directrices": directrices,
        "asymptotes": asymptotes,
        "latus_rectum": sympy.simplify(2 * second ** 2 / first),
        "axis": transverse,
        "vertex": center,
    }


def _parabola_elements(A, C, D, E, F):
    if _is_zero(A):
        if _is_zero(D):
            raise DeriveError("方程不含 x 项的一次部分，无法确定抛物线开口方向")
        vertex_y = sympy.simplify(-E / (2 * C))
        remainder = sympy.simplify(C * vertex_y ** 2 + E * vertex_y + F)
        vertex_x = sympy.simplify(-remainder / D)
        parameter = sympy.simplify(-D / (4 * C))
        vertex = (vertex_x, vertex_y)
        axis = "x"
        focus = (sympy.simplify(vertex_x + parameter), vertex_y)
        directrix = sympy.Eq(X, sympy.simplify(vertex_x - parameter), evaluate=False)
        opening = "+x" if _sign(parameter) == 1 else "-x"
    else:
        if _is_zero(E):
            raise DeriveError("方程不含 y 项的一次部分，无法确定抛物线开口方向")
        vertex_x = sympy.simplify(-D / (2 * A))
        remainder = sympy.simplify(A * vertex_x ** 2 + D * vertex_x + F)
        vertex_y = sympy.simplify(-remainder / E)
        parameter = sympy.simplify(-E / (4 * A))
        vertex = (vertex_x, vertex_y)
        axis = "y"
        focus = (vertex_x, sympy.simplify(vertex_y + parameter))
        directrix = sympy.Eq(Y, sympy.simplify(vertex_y - parameter), evaluate=False)
        opening = "+y" if _sign(parameter) == 1 else "-y"
    return {
        "kind": "parabola",
        "center": None,
        "a": None,
        "b": None,
        "c": None,
        "e": sympy.Integer(1),
        "foci": [focus],
        "directrices": [directrix],
        "asymptotes": [],
        "latus_rectum": sympy.simplify(sympy.Abs(4 * parameter)),
        "axis": axis,
        "vertex": vertex,
        "parameter": parameter,
        "opening": opening,
    }


def focal_elements(conic):
    A, B, C, D, E, F = coefficients(conic)
    if not _is_zero(B):
        raise DeriveError("曲线含 xy 项，焦点、准线与离心率需先旋转消项")
    if _is_zero(A) or _is_zero(C):
        if _is_zero(A) and _is_zero(C):
            raise DeriveError("方程不是二次曲线")
        return _parabola_elements(A, C, D, E, F)
    kind = conic.kind
    if kind == "circle":
        return _circle_elements(conic)
    if kind == "hyperbola":
        return _hyperbola_elements(conic)
    if kind == "ellipse":
        return _ellipse_elements(conic)
    raise DeriveError("当前曲线类型不支持焦点与准线")


def focal_radius(conic, point):
    """焦半径：椭圆与抛物线给线性形式，双曲线按分支取绝对值。"""
    data = focal_elements(conic)
    x0, y0 = point
    kind = data["kind"]
    if kind == "circle":
        return [sympy.simplify(sympy.sqrt((x0 - data["center"][0]) ** 2
                                          + (y0 - data["center"][1]) ** 2))]
    if kind == "parabola":
        parameter = data["parameter"]
        offset = x0 - data["vertex"][0] if data["axis"] == "x" else y0 - data["vertex"][1]
        if _sign(parameter) == 1:
            return [sympy.simplify(offset + parameter)]
        return [sympy.simplify(-offset - parameter)]
    center = data["center"]
    a, e = data["a"], data["e"]
    axis = data["axis"]
    offset = (x0 - center[0]) if axis == "x" else (y0 - center[1])
    if kind == "ellipse":
        return [sympy.simplify(a + e * offset), sympy.simplify(a - e * offset)]
    return [sympy.simplify(sympy.Abs(e * offset + a)),
            sympy.simplify(sympy.Abs(e * offset - a))]


def parametrization(conic):
    """常用参数方程：椭圆/圆用 cos、sin，抛物线用 t，双曲线用 sec、tan。"""
    data = focal_elements(conic)
    parameter = sympy.Symbol("t")
    kind = data["kind"]
    if kind in ("circle", "ellipse"):
        cx, cy = data["center"]
        return {
            "kind": kind,
            "parameter": parameter,
            "point": (sympy.simplify(cx + conic.a * sympy.cos(parameter)),
                      sympy.simplify(cy + conic.b * sympy.sin(parameter))),
        }
    if kind == "hyperbola":
        cx, cy = data["center"]
        if data["axis"] == "x":
            first, second = conic.a, conic.b
            return {
                "kind": kind,
                "parameter": parameter,
                "point": (sympy.simplify(cx + first / sympy.cos(parameter)),
                          sympy.simplify(cy + second * sympy.tan(parameter))),
            }
        return {
            "kind": kind,
            "parameter": parameter,
            "point": (sympy.simplify(cx + conic.a * sympy.tan(parameter)),
                      sympy.simplify(cy + conic.b / sympy.cos(parameter))),
        }
    if kind == "parabola":
        x0, y0 = data["vertex"]
        value = data["parameter"]
        if data["axis"] == "x":
            return {
                "kind": kind,
                "parameter": parameter,
                "point": (sympy.simplify(x0 + value * parameter**2),
                          sympy.simplify(y0 + 2 * value * parameter)),
            }
        return {
            "kind": kind,
            "parameter": parameter,
            "point": (sympy.simplify(x0 + 2 * value * parameter),
                      sympy.simplify(y0 + value * parameter**2)),
        }
    raise DeriveError("当前曲线类型不支持参数方程")


def combination(first, second, lam):
    """二次曲线系 F1 + λ·F2。"""
    return sympy.expand(first.expression + lam * second.expression)


def lambda_through(first, second, point):
    """求使 F1 + λ·F2 过给定点的 λ。"""
    x0, y0 = point
    lam = sympy.Symbol("lam")
    combined = combination(first, second, lam).subs({X: x0, Y: y0})
    try:
        roots = sympy.solve(sympy.Eq(combined, 0), lam)
    except Exception as exc:
        raise DeriveError("曲线系参数求解失败") from exc
    return [sympy.simplify(root) for root in roots]

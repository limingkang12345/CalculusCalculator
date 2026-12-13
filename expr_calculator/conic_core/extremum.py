"""极值、参数范围与存在性判定。"""

from __future__ import annotations

import sympy

from expr_calculator.conic_core.guards import guard_holds


class ExtremumError(Exception):
    """极值或参数范围无法求出。"""


def _real(value):
    try:
        number = complex(sympy.N(value))
    except Exception:
        return None
    if abs(number.imag) > 1e-9:
        return None
    return number.real


def _holds(guards, values):
    for guard in guards:
        if guard_holds(guard, values) is False:
            return False
    return True


def _probe_values(interval, count=6):
    if interval is None:
        return []
    low, high = interval
    if low is None or high is None:
        return []
    if low != -sympy.oo and high != sympy.oo:
        step = sympy.Rational(1, count - 1)
        return [low + (high - low) * step * index for index in range(count)]
    if low != -sympy.oo:
        return [low + offset for offset in (0, 1, 2, 5, 10, 100)]
    if high != sympy.oo:
        return [high - offset for offset in (0, 1, 2, 5, 10, 100)]
    return []


def resolve_abs(expression, parameter, interval, guards=()):
    """若绝对值内的表达式在可行区间上符号不变，就去掉绝对值。"""
    expr = sympy.sympify(expression)
    if not expr.has(sympy.Abs):
        return expr
    probes = _probe_values(interval)
    if not probes:
        return expr
    result = expr
    for atom in expr.atoms(sympy.Abs):
        argument = atom.args[0]
        values = []
        usable = True
        for point in probes:
            assignment = {parameter: point}
            if any(guard_holds(guard, assignment) is False for guard in guards):
                continue
            try:
                values.append(complex(sympy.N(argument.subs(parameter, point))).real)
            except Exception:
                usable = False
                break
        if not usable or not values:
            return expr
        if all(value >= -1e-9 for value in values):
            result = result.subs(atom, argument)
        elif all(value <= 1e-9 for value in values):
            result = result.subs(atom, -argument)
        else:
            return expr
    return result


def candidates(expression, parameter, guards=(), interval=None):
    """驻点、区间端点的候选值，附所在位置与类型。"""
    expr = sympy.sympify(expression)
    entries = []
    derivative = sympy.simplify(sympy.diff(expr, parameter))
    try:
        roots = sympy.solve(sympy.Eq(derivative, 0), parameter)
    except Exception:
        roots = []
    for root in roots:
        if _real(root) is None:
            continue
        values = {parameter: root}
        if not _holds(guards, values):
            continue
        value = sympy.simplify(expr.subs(parameter, root))
        if _real(value) is None:
            continue
        entries.append((value, sympy.simplify(root), "stationary"))
    if interval is not None:
        left, right = interval
        for point, tag in ((left, "endpoint-left"), (right, "endpoint-right")):
            try:
                value = sympy.limit(expr, parameter, point)
            except Exception:
                continue
            if _real(value) is None:
                continue
            if not _holds(guards, {parameter: point}):
                continue
            entries.append((sympy.simplify(value), sympy.sympify(point), tag))
    return entries


def _diverges(expression, parameter, direction):
    try:
        limit = sympy.limit(sympy.sympify(expression), parameter, direction)
    except Exception:
        return False
    return limit in (sympy.oo, -sympy.oo)


def _unbounded(expression, parameter, interval, mode):
    low = interval[0] if interval is not None else None
    high = interval[1] if interval is not None else None
    growing = low is None or low == -sympy.oo
    shrinking = high is None or high == sympy.oo
    if mode == "max" and shrinking and _diverges(expression, parameter, sympy.oo):
        raise ExtremumError("该式在参数增大时无上界，没有最大值（可加约束限定范围）")
    if mode == "min" and growing and _diverges(expression, parameter, -sympy.oo):
        raise ExtremumError("该式在参数减小时无下界，没有最小值（可加约束限定范围）")


def extremum(expression, parameter, guards=(), interval=None, mode="max"):
    expression = sympy.sympify(resolve_abs(sympy.sympify(expression), parameter, interval, guards))
    _unbounded(expression, parameter, interval, mode)
    entries = candidates(expression, parameter, guards, interval)
    if not entries:
        raise ExtremumError("没有找到满足条件的候选点")

    def key(item):
        number = _real(item[0])
        return number if number is not None else float("-inf")

    chosen = max(entries, key=key) if mode == "max" else min(entries, key=key)
    return {
        "value": chosen[0],
        "at": {parameter: chosen[1]},
        "kind": chosen[2],
        "candidates": entries,
        "expression": sympy.sympify(expression),
        "parameter": parameter,
    }


def range_of(parameter, guards=(), values=None):
    """让所有前提同时成立的参数取值范围。"""
    table = dict(values or {})
    current = sympy.S.Reals
    for guard in guards:
        relation = guard.relation() if hasattr(guard, "relation") else sympy.sympify(guard)
        relation = relation.subs(table)
        if isinstance(relation, sympy.Ne):
            try:
                removed = sympy.solve(sympy.Eq(relation.lhs - relation.rhs, 0), parameter)
            except Exception as exc:
                raise ExtremumError("参数范围求解失败：{}".format(exc)) from exc
            points = [sympy.simplify(item) for item in removed
                      if _real(item) is not None]
            if points:
                current = sympy.Complement(current, sympy.FiniteSet(*points))
            continue
        try:
            solution = sympy.solve_univariate_inequality(relation, parameter,
                                                         relational=False)
        except Exception as exc:
            raise ExtremumError("参数范围求解失败：{}".format(exc)) from exc
        current = sympy.Intersection(current, solution)
    return sympy.simplify(current)


def existence(condition, parameter, guards=(), values=None):
    """是否存在满足条件的参数取值，并给出可行实例。"""
    expr = sympy.sympify(condition)
    if isinstance(expr, sympy.Eq):
        expr = expr.lhs - expr.rhs
    try:
        roots = sympy.solve(sympy.Eq(expr, 0), parameter)
    except Exception as exc:
        raise ExtremumError("存在性求解失败：{}".format(exc)) from exc
    feasible = []
    for root in roots:
        if _real(root) is None:
            continue
        candidates_values = dict(values or {})
        candidates_values[parameter] = root
        if not _holds(guards, candidates_values):
            continue
        feasible.append(sympy.simplify(root))
    return {
        "exists": bool(feasible),
        "examples": feasible,
        "roots": roots,
        "condition": expr,
        "parameter": parameter,
    }

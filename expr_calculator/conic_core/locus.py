"""轨迹：由参数式消参得 x、y 的方程，并列出被挖掉的点。"""

from __future__ import annotations

import sympy

X = sympy.Symbol("x")
Y = sympy.Symbol("y")


class LocusError(Exception):
    """轨迹方程无法求出。"""


def _strip_number(expression):
    value = sympy.expand(expression)
    if isinstance(value, sympy.Mul):
        coefficient, rest = value.as_coeff_Mul()
        if coefficient != 1:
            value = rest
    elif isinstance(value, sympy.Number) and value != 0:
        value = sympy.Integer(1)
    return sympy.factor(value)


def _as_parameters(parameter):
    if isinstance(parameter, (list, tuple, set)):
        return list(parameter)
    return [parameter]


def _trig_table(expressions):
    table = {}
    relations = []
    angles = set()
    for expression in expressions:
        for atom in expression.atoms(sympy.sin, sympy.cos, sympy.tan):
            angles.add(atom.args[0])
    for index, angle in enumerate(sorted(angles, key=str)):
        sine = sympy.Symbol("_s{}".format(index))
        cosine = sympy.Symbol("_c{}".format(index))
        table[(sympy.sin, angle)] = sine
        table[(sympy.cos, angle)] = cosine
        table[(sympy.tan, angle)] = sine / cosine
        relations.append(sine**2 + cosine**2 - 1)
    return table, relations


def _rewrite_trig(expression, table):
    result = expression
    for (function, angle), value in table.items():
        if function is sympy.tan:
            result = result.subs(function(angle), value)
    for (function, angle), value in table.items():
        if function is not sympy.tan:
            result = result.subs(function(angle), value)
    return sympy.expand(result)


def _radical_table(expressions, parameters):
    """把 √(参数多项式) 换成辅助符号，并补上它的平方关系。"""
    table = {}
    relations = []
    for expression in expressions:
        for atom in expression.atoms(sympy.Pow):
            if atom.exp != sympy.Rational(1, 2):
                continue
            base = sympy.expand(atom.base)
            if not base.free_symbols or not base.free_symbols.issubset(set(parameters)):
                continue
            try:
                sympy.Poly(base, *parameters)
            except Exception:
                continue
            if atom in table:
                continue
            symbol = sympy.Symbol("_r{}".format(len(table)))
            table[atom] = symbol
            relations.append(symbol**2 - base)
    return table, relations


def _saturate(polys, factor, generators):
    if factor in (0, 1):
        return polys
    marker = sympy.Symbol("_sat")
    try:
        table = [sympy.Poly(item.as_expr(), marker, *generators) for item in polys]
        table.append(sympy.Poly(1 - marker * sympy.expand(factor), marker, *generators))
        basis = sympy.groebner(table, marker, *generators, order="lex")
    except Exception:
        return polys
    survivors = [item for item in basis.exprs if not item.has(marker)]
    if not survivors:
        return polys
    return [sympy.Poly(item, *generators) for item in survivors]


def eliminate(curve_x, curve_y, parameter, variables=(X, Y), constraints=()):
    """由 x = f(t)、y = g(t)（可带参数约束）消参得到轨迹方程左端。"""
    x, y = variables
    parameters = _as_parameters(parameter)
    first = sympy.expand(sympy.sympify(curve_x) - x)
    second = sympy.expand(sympy.sympify(curve_y) - y)
    extra = []
    for item in constraints:
        relation = sympy.sympify(item)
        if isinstance(relation, sympy.Eq):
            extra.append(sympy.expand(relation.lhs - relation.rhs))
        elif isinstance(relation, sympy.core.relational.Relational):
            continue
        else:
            extra.append(sympy.expand(relation))
    equations = [first, second] + extra

    trig_table, trig_relations = _trig_table(equations)
    if trig_table:
        equations = [_rewrite_trig(item, trig_table) for item in equations]
    radical_table, radical_relations = _radical_table(equations, parameters)
    if radical_table:
        equations = [item.subs(radical_table) for item in equations]

    denominators = []
    cleared = []
    for item in equations:
        numerator, denominator = sympy.fraction(sympy.together(item))
        cleared.append(sympy.expand(numerator))
        if denominator != 1 and denominator.free_symbols:
            if denominator not in denominators:
                denominators.append(denominator)

    auxiliary = sorted({value for key, value in trig_table.items()
                        if key[0] is not sympy.tan}, key=str)
    auxiliary += sorted({value for key, value in trig_table.items()
                         if key[0] is sympy.tan}, key=str)
    auxiliary += list(radical_table.values())
    auxiliary = sorted(set(auxiliary), key=str)
    relations = trig_relations + radical_relations

    if not auxiliary and len(parameters) == 1 and not denominators:
        try:
            result = sympy.resultant(cleared[0], cleared[1], parameters[0])
        except Exception as exc:
            raise LocusError("消参失败：{}".format(exc)) from exc
        if result == 0:
            raise LocusError("参数式恒等，无法消参")
        return _strip_number(sympy.simplify(result))

    generators = auxiliary + parameters + [x, y]
    try:
        polys = [sympy.Poly(item, *generators) for item in cleared + relations]
    except Exception as exc:
        raise LocusError("消参失败：{}".format(exc)) from exc
    for factor in denominators:
        polys = _saturate(polys, factor, generators)
    try:
        basis = sympy.groebner(polys, *generators, order="lex")
    except Exception as exc:
        raise LocusError("消参失败：{}".format(exc)) from exc
    hidden = auxiliary + parameters
    found = [item.as_expr() for item in basis.exprs
             if not any(item.has(symbol) for symbol in hidden)]
    if not found:
        raise LocusError("消参失败：参数无法消去")
    chosen = min(found, key=lambda item: sympy.Poly(item, x, y).total_degree())
    return _strip_number(sympy.simplify(chosen))


def excluded_points(curve_x, curve_y, parameter, variables=(X, Y)):
    """参数式分母为零处对应的轨迹极限点，这些点通常要从轨迹里挖掉。"""
    parameters = _as_parameters(parameter)
    exprs = [sympy.sympify(curve_x), sympy.sympify(curve_y)]
    roots = set()
    for expr in exprs:
        _numerator, denominator = sympy.fraction(sympy.together(expr))
        if denominator == 1:
            continue
        for symbol in parameters:
            try:
                found = sympy.solve(sympy.Eq(denominator, 0), symbol)
            except Exception:
                continue
            for root in found:
                if root.free_symbols:
                    continue
                roots.add((symbol, root))
    points = []
    for symbol, root in roots:
        try:
            number = complex(sympy.N(root))
        except Exception:
            continue
        if abs(number.imag) > 1e-9:
            continue
        try:
            px = sympy.limit(exprs[0], symbol, root)
            py = sympy.limit(exprs[1], symbol, root)
        except Exception:
            continue
        if getattr(px, "is_finite", None) is False or getattr(py, "is_finite", None) is False:
            continue
        if any(value.has(sympy.oo, sympy.zoo, sympy.nan, sympy.I) for value in (px, py)):
            continue
        point = (sympy.simplify(px), sympy.simplify(py))
        if point not in points:
            points.append(point)
    return points


def locus(curve_x, curve_y, parameter, variables=(X, Y), constraints=()):
    return {
        "expression": eliminate(curve_x, curve_y, parameter, variables, constraints),
        "excluded": excluded_points(curve_x, curve_y, parameter, variables),
        "parameter": parameter,
        "variables": variables,
    }

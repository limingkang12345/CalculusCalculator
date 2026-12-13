"""联立方程组的纯计算：直接求解与应用韦达定理。"""

from __future__ import annotations

import sympy


class SystemError(Exception):
    """联立求解失败。"""


def _polynomial(equation):
    expression = sympy.together(equation.lhs - equation.rhs)
    return sympy.expand(sympy.fraction(expression)[0])


def _poly_in(expression, variable):
    try:
        numerator = sympy.fraction(sympy.together(expression))[0]
        return sympy.Poly(sympy.expand(numerator), variable, extension=True)
    except Exception:
        return None


def _factor_candidates(expression, variable):
    candidates = [expression]
    try:
        _coefficient, factors = sympy.factor_list(expression, variable)
        candidates.extend(factor for factor, _power in factors)
    except Exception:
        try:
            _coefficient, factors = sympy.factor_list(expression)
            candidates.extend(factor for factor, _power in factors)
        except Exception:
            pass
    return candidates


def _quadratic_candidates(expressions, variable):
    found = []
    diagnostics = []

    def collect(expression, label):
        for candidate in _factor_candidates(expression, variable):
            polynomial = _poly_in(candidate, variable)
            if polynomial is None or polynomial.degree() != 2:
                continue
            coefficients = polynomial.all_coeffs()
            if len(coefficients) != 3 or sympy.simplify(coefficients[0]) == 0:
                continue
            found.append(polynomial)
            return True
        diagnostics.append(label + ": " + str(expression))
        return False

    def collect_resultants(others):
        for other in others:
            for first in range(len(expressions)):
                for second in range(first + 1, len(expressions)):
                    try:
                        resultant = sympy.simplify(sympy.resultant(
                            expressions[first], expressions[second], other))
                    except Exception:
                        continue
                    if not resultant:
                        continue
                    if collect(resultant, "resultant(" + str(other) + ")"):
                        return True
        return False

    if len(expressions) >= 2:
        shared = expressions[0].free_symbols & expressions[1].free_symbols
        collect_resultants(sorted((symbol for symbol in shared if symbol != variable),
                                  key=str))
    for expression in expressions:
        collect(expression, "equation")
    return found, diagnostics


def _normalize(equations):
    normalized = []
    for item in equations:
        if hasattr(item, "to_sympy"):
            value = item.to_sympy()
        elif isinstance(item, str):
            from expr_calculator.expr_tree import parse_sympy

            value = parse_sympy(item)
        else:
            value = sympy.sympify(item)
        if not isinstance(value, sympy.Eq):
            value = sympy.Eq(value, 0, evaluate=False)
        normalized.append(value)
    return normalized


def solve_roots(equations, names):
    """直接求解：返回 [(表达式, 标题)]。"""
    equations = _normalize(equations)
    symbols = [sympy.Symbol(name) for name in names]
    if not symbols:
        raise SystemError("请至少选择一个求解变量")
    try:
        solutions = sympy.solve([item.lhs - item.rhs for item in equations], symbols,
                                dict=True)
    except Exception as exc:
        raise SystemError("求解失败：{}".format(exc)) from exc
    if not solutions:
        raise SystemError("联立方程组没有找到解")
    results = []
    for index, solution in enumerate(solutions, 1):
        if not isinstance(solution, dict):
            continue
        for name in names:
            symbol = sympy.Symbol(name)
            if symbol not in solution:
                continue
            results.append((sympy.Eq(symbol, solution[symbol], evaluate=False),
                            "解 {}：{}".format(index, name)))
    if not results:
        raise SystemError("求解结果中没有可生成卡片的变量赋值")
    return results


def solve_eliminated(equations, main_name):
    """联立消元：把其余变量逐个消去后解出主变量，返回 [(表达式, 标题)]。"""
    equations = _normalize(equations)
    variable = sympy.Symbol(main_name)
    expressions = [_polynomial(item) for item in equations]
    free = sorted({symbol for expression in expressions
                   for symbol in expression.free_symbols if symbol != variable},
                  key=lambda symbol: (0 if symbol.name in ("x", "y") else 1, str(symbol)))
    for first in range(len(expressions)):
        for second in range(first + 1, len(expressions)):
            for other in free:
                try:
                    resultant = sympy.simplify(sympy.resultant(
                        expressions[first], expressions[second], other))
                except Exception:
                    continue
                if not resultant:
                    continue
                try:
                    roots = sympy.solve(sympy.Eq(resultant, 0), variable)
                except Exception:
                    continue
                rows = []
                for root in roots:
                    if not root.free_symbols <= {main_name}:
                        root = sympy.simplify(root)
                    rows.append((sympy.Eq(variable, sympy.simplify(root), evaluate=False),
                                 "解 {}（消去 {}）".format(main_name, other)))
                if rows:
                    return rows
    return []


def solve_vieta(equations, main_name, other_names=()):
    """应用韦达定理：返回两根之和、两根之积、判别式三张结果。"""
    equations = _normalize(equations)
    if len(equations) < 2:
        raise SystemError("韦达定理需要至少两条方程")
    variable = sympy.Symbol(main_name)
    expressions = [_polynomial(item) for item in equations]
    polynomials, diagnostics = _quadratic_candidates(expressions, variable)
    if not polynomials:
        detail = "\n".join(diagnostics[:4])
        raise SystemError(
            "未找到关于 {} 的二次多项式。\n{}\n其余自由变量会作为参数保留，"
            "请确认主变量选择是否正确。".format(main_name, detail))
    polynomial = polynomials[0]
    coefficients = polynomial.all_coeffs()
    if len(coefficients) != 3:
        raise SystemError("消元多项式不是标准二次式")
    first, second, third = coefficients
    if sympy.simplify(first) == 0:
        raise SystemError("二次项系数为 0")
    total = sympy.simplify(-second / first)
    product = sympy.simplify(third / first)
    try:
        discriminant = sympy.simplify(second ** 2 - 4 * first * third)
    except Exception:
        discriminant = second ** 2 - 4 * first * third
    name = main_name
    return [
        (total, "{}₁ + {}₂".format(name, name)),
        (product, "{}₁·{}₂".format(name, name)),
        (discriminant, "判别式 Δ"),
    ]

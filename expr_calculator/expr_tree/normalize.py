"""表达式树的规范化辅助函数。"""

from __future__ import annotations

from fractions import Fraction
import math


def _wrap(node: Expr, precedence: int) -> str:
    text = str(node)
    if node.precedence < precedence:
        return f"({text})"
    return text


def _fraction_text(node: Expr, denominator: bool = False) -> str:
    text = str(node)
    if not denominator and isinstance(node, Mul) and text.startswith("-"):
        return text
    if isinstance(node, (Add, Mul, Div, Rational)):
        return f"({text})"
    if denominator and text.startswith("-"):
        return f"({text})"
    return text


def _factors(node: Expr) -> list:
    if isinstance(node, Mul):
        result = []
        for child in node.args:
            result.extend(_factors(child))
        return result
    return [node]


def _base_exponent(factor: Expr) -> tuple:
    if isinstance(factor, Pow):
        base, exponent = factor.args
        if isinstance(exponent, Integer):
            return base, exponent.value
    return factor, 1


def _base_key(factor: Expr) -> tuple:
    base, _ = _base_exponent(factor)
    return base._key()


def _power(base: Expr, exponent: int) -> Expr:
    if exponent == 1:
        return base
    if exponent == 0:
        return Integer(1)
    return Pow(base, Integer(exponent))


def _detached(node: Expr) -> Expr:
    if node.parent is None:
        return node
    return node.copy()


def _fold_numbers(node: Expr) -> Expr:
    if node.is_atom:
        return node
    if all(item.is_number for item in node.walk("pre") if item.is_atom):
        return from_sympy(node.to_sympy())
    return node


def _mul_of(items) -> Expr:
    nodes = []
    for item in items:
        if item is None:
            continue
        if isinstance(item, Mul):
            nodes.extend(item.args)
        else:
            nodes.append(item)
    if len(nodes) > 1:
        nodes = [item for item in nodes if not (isinstance(item, Integer) and item.value == 1)]
    if not nodes:
        return Integer(1)
    if len(nodes) == 1:
        return nodes[0]
    return Mul(*nodes)


def _add_of(items) -> Expr:
    nodes = []
    for item in items:
        if item is None:
            continue
        if isinstance(item, Add):
            nodes.extend(item.args)
        else:
            nodes.append(item)
    if not nodes:
        return Integer(0)
    if len(nodes) == 1:
        return nodes[0]
    return Add(*nodes)


def _split_fraction(node: Expr) -> tuple:
    if isinstance(node, Div):
        numerator, denominator = node.args
        numerator_items, numerator_denominators = _split_fraction(numerator)
        denominator_items, denominator_numerators = _split_fraction(denominator)
        return numerator_items + denominator_numerators, numerator_denominators + denominator_items
    if isinstance(node, Mul):
        numerator_items = []
        denominator_items = []
        for child in node.args:
            items, denominators = _split_fraction(child)
            numerator_items.extend(items)
            denominator_items.extend(denominators)
        return numerator_items, denominator_items
    return [node], []


def _extract_number(factors) -> tuple:
    coefficient = Fraction(1)
    rest = []
    for factor in factors:
        if isinstance(factor, Integer):
            coefficient *= factor.value
        elif isinstance(factor, Rational):
            coefficient *= factor.value
        else:
            rest.append(factor)
    return coefficient, rest


def _factor_map(node: Expr) -> tuple:
    coefficient = Fraction(1)
    items: dict = {}
    for factor in _factors(node):
        if isinstance(factor, Integer):
            coefficient *= factor.value
            continue
        if isinstance(factor, Rational):
            coefficient *= factor.value
            continue
        base, exponent = _base_exponent(factor)
        key = base._key()
        if key in items:
            items[key][1] += exponent
        else:
            items[key] = [base, exponent]
    return coefficient, items


def _lcm(left: Fraction, right: Fraction) -> Fraction:
    if left == 0 or right == 0:
        return Fraction(0)
    left = abs(left)
    right = abs(right)
    numerator = math.lcm(left.numerator, right.numerator)
    denominator = math.gcd(left.denominator, right.denominator)
    return Fraction(numerator, denominator)


def _product(coefficient: Fraction, items) -> Expr:
    factors = []
    if coefficient != 1:
        if coefficient.denominator == 1:
            factors.append(Integer(coefficient.numerator))
        else:
            factors.append(Rational(coefficient.numerator, coefficient.denominator))
    for base, exponent in items.values():
        factors.append(_power(base, exponent))
    return _mul_of(factors)


def _common_denominator(left: Expr, right: Expr) -> Expr:
    if left == right:
        return left
    left_coefficient, left_items = _factor_map(left)
    right_coefficient, right_items = _factor_map(right)
    coefficient = _lcm(left_coefficient, right_coefficient)
    items: dict = {}
    for key, pair in left_items.items():
        items[key] = [pair[0], pair[1]]
    for key, pair in right_items.items():
        if key in items:
            items[key][1] = max(items[key][1], pair[1])
        else:
            items[key] = [pair[0], pair[1]]
    return _product(coefficient, items)


def _quotient(whole: Expr, part: Expr) -> Expr:
    whole_coefficient, whole_items = _factor_map(whole)
    part_coefficient, part_items = _factor_map(part)
    items: dict = {}
    for key, pair in whole_items.items():
        exponent = pair[1] - part_items[key][1] if key in part_items else pair[1]
        if exponent > 0:
            items[key] = [pair[0], exponent]
    return _product(whole_coefficient / part_coefficient, items)


from expr_calculator.expr_tree.convert import from_sympy
from expr_calculator.expr_tree.nodes import Add, Div, Expr, Integer, Mul, Pow, Rational

"""成立条件清单：把判别式、分母、二次项系数等前提随结果一并输出。"""

from __future__ import annotations

import sympy

_RELATIONS = (sympy.Eq, sympy.Ne, sympy.StrictGreaterThan, sympy.StrictLessThan,
              sympy.GreaterThan, sympy.LessThan)


def _nonnegative_hint(expression):
    symbols = sorted(expression.free_symbols, key=lambda item: item.name)
    if not symbols:
        return None
    try:
        poly = sympy.Poly(sympy.expand(expression), *symbols)
    except Exception:
        return None
    constant = sympy.Integer(0)
    for monomial, coefficient in poly.terms():
        if any(power % 2 for power in monomial):
            return None
        if coefficient.is_positive is not True:
            return None
        if all(power == 0 for power in monomial):
            constant = coefficient
    if constant.is_positive is True:
        return 1
    return None


def sign_of(expression):
    """返回表达式的符号：1、-1、0，无法确定时返回 None。"""
    if expression is None:
        return None
    try:
        value = sympy.simplify(expression)
    except Exception:
        return None
    if value == 0:
        return 0
    if getattr(value, "is_positive", None) is True:
        return 1
    if getattr(value, "is_negative", None) is True:
        return -1
    hint = _nonnegative_hint(value)
    if hint is not None:
        return hint
    if isinstance(value, (int, float)) or getattr(value, "is_number", False):
        try:
            number = complex(value.evalf())
        except Exception:
            return None
        if abs(number.imag) > 1e-12:
            return None
        if number.real > 0:
            return 1
        if number.real < 0:
            return -1
        return 0
    return None


class Guard:
    """一条成立前提，可为不等式或“表达式不为零”。"""

    __slots__ = ("expression", "kind", "source")

    def __init__(self, expression, kind="nonzero", source=""):
        self.expression = sympy.sympify(expression)
        self.kind = kind
        self.source = source

    @property
    def key(self):
        try:
            return (self.kind, sympy.srepr(self.expression))
        except Exception:
            return (self.kind, str(self.expression))

    def relation(self):
        if isinstance(self.expression, _RELATIONS):
            return self.expression
        return sympy.Ne(self.expression, 0)

    def latex(self) -> str:
        try:
            return sympy.latex(self.relation())
        except Exception:
            return sympy.latex(self.expression)

    def text(self) -> str:
        return str(self.relation())

    def __repr__(self) -> str:
        return "Guard({})".format(self.text())


class GuardSet:
    """有序前提集合，按表达式的结构去重。"""

    def __init__(self, guards=()) -> None:
        self._items = {}
        for guard in guards:
            self.add(guard)

    def add(self, guard) -> None:
        if guard is None:
            return
        if not isinstance(guard, Guard):
            guard = Guard(guard)
        self._items.setdefault(guard.key, guard)

    def extend(self, guards) -> None:
        for guard in guards or ():
            self.add(guard)

    def merge(self, other):
        merged = GuardSet(self._items.values())
        if other is not None:
            merged.extend(other)
        return merged

    def expressions(self):
        return [guard.relation() for guard in self._items.values()]

    def latex(self, separator=r",\ ") -> str:
        return separator.join(guard.latex() for guard in self._items.values())

    def text(self, separator="，") -> str:
        return separator.join(guard.text() for guard in self._items.values())

    def __iter__(self):
        return iter(self._items.values())

    def __len__(self) -> int:
        return len(self._items)

    def __bool__(self) -> bool:
        return bool(self._items)

    def __repr__(self) -> str:
        return "GuardSet({})".format(self.text("; "))


def positive_guard(expression, source="") -> Guard:
    sign = sign_of(expression)
    if sign == 1:
        return None
    return Guard(sympy.StrictGreaterThan(expression, 0), "positive", source)


def nonzero_guard(expression, source="") -> Guard:
    sign = sign_of(expression)
    if sign in (1, -1):
        return None
    return Guard(sympy.Ne(expression, 0), "nonzero", source)


def quotient_guards(expression, source="") -> list:
    _numerator, denominator = sympy.fraction(sympy.together(sympy.sympify(expression)))
    if denominator == 1:
        return []
    guard = nonzero_guard(denominator, source)
    return [guard] if guard is not None else []


def guard_holds(guard, values):
    """把参数值代入前提，返回 True、False 或 None。"""
    relation = guard.relation() if isinstance(guard, Guard) else sympy.sympify(guard)
    try:
        substituted = relation.subs(values)
    except Exception:
        return None
    if substituted == True:
        return True
    if substituted == False:
        return False
    try:
        simplified = sympy.simplify(substituted)
    except Exception:
        return None
    if simplified == True:
        return True
    if simplified == False:
        return False
    return None

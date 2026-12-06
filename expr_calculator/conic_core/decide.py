"""在约束集下判定目标式：恒等、定值、条件、矛盾或不可判定。"""

from __future__ import annotations

import sympy

from expr_calculator.conic_core.guards import GuardSet

IDENTITY = "identity"
CONSTANT = "constant"
VALUE = "value"
CONDITION = "condition"
CONTRADICTION = "contradiction"
COUNTEREXAMPLE = "counterexample"
UNRESOLVED = "unresolved"

_TOLERANCE = 1e-8


def _numeric_value(expression, values):
    try:
        substituted = sympy.sympify(expression).subs(values)
    except Exception:
        return None
    try:
        number = complex(sympy.N(substituted))
    except Exception:
        return None
    if abs(number.imag) > 1e-7:
        return None
    return number.real


def _condition_factors(value) -> list:
    try:
        expression = sympy.together(sympy.sympify(value))
    except Exception:
        expression = sympy.sympify(value)
    numerator, denominator = sympy.fraction(expression)
    factors = []
    if denominator != 1 and denominator != 0:
        factors.extend(_nonzero_factors(denominator))
    factors.extend(_nonzero_factors(numerator))
    if not factors and numerator != 0:
        factors.append(sympy.simplify(numerator))
    return factors


def _nonzero_factors(expression) -> list:
    if expression == 0:
        return []
    try:
        _coefficient, pieces = sympy.factor_list(sympy.expand(expression))
    except Exception:
        return [sympy.simplify(expression)]
    return [sympy.simplify(factor) for factor, _power in pieces if not factor.is_number]


class Verdict:
    """一次判定的完整结论，含依据与前提。"""

    __slots__ = ("state", "value", "condition", "factors", "engine", "guards",
                 "residual", "counterexample", "detail")

    def __init__(self, state, value=None, condition=None, factors=(), engine="",
                 guards=None, residual=(), counterexample=None, detail="") -> None:
        self.state = state
        self.value = value
        self.condition = condition
        self.factors = list(factors)
        self.engine = engine
        self.guards = guards if guards is not None else GuardSet()
        self.residual = tuple(residual)
        self.counterexample = counterexample
        self.detail = detail

    @property
    def decided(self) -> bool:
        return self.state not in (UNRESOLVED, CONTRADICTION)

    @property
    def proven(self) -> bool:
        return self.engine in ("groebner", "resultant", "saturated") and self.detail == ""

    def describe(self) -> str:
        if self.state == IDENTITY:
            return "在约束下恒成立"
        if self.state == CONSTANT:
            return "为定值：{}".format(self.value)
        if self.state == VALUE:
            return "化简为：{}".format(self.value)
        if self.state == CONDITION:
            return "化为条件：{}".format(self.condition)
        if self.state == CONTRADICTION:
            return "约束下无可行解"
        if self.state == COUNTEREXAMPLE:
            return "反例：{} 时两侧不相等".format(self.counterexample)
        return "无法判定：{}".format(self.detail or "约束不足")

    def __repr__(self) -> str:
        return "Verdict({}, {})".format(self.state, self.describe())


def decide_value(expression, constraints) -> Verdict:
    normal = constraints.normal_form(expression)
    if normal.value is None:
        return Verdict(UNRESOLVED, engine="none", guards=normal.guards,
                       detail=normal.note or "目标式无法化到约束集的多项式环内")
    if normal.residual:
        return Verdict(UNRESOLVED, engine=normal.engine, guards=normal.guards,
                       residual=normal.residual,
                       detail="目标式仍含 {}，约束不足以定值".format(
                           "、".join(str(item) for item in normal.residual)))
    value = normal.value
    state = CONSTANT if not value.free_symbols else VALUE
    return Verdict(state, value=value, engine=normal.engine, guards=normal.guards,
                   detail=normal.note)


def decide_condition(expression, constraints) -> Verdict:
    expr = sympy.sympify(expression)
    if isinstance(expr, sympy.Eq):
        expr = expr.lhs - expr.rhs
    normal = constraints.normal_form(expr)
    if normal.value is not None and not normal.residual:
        value = sympy.simplify(normal.value)
        if value == 0:
            return Verdict(IDENTITY, engine=normal.engine, guards=normal.guards,
                           detail=normal.note)
        factors = _condition_factors(value)
        condition = factors[0] if len(factors) == 1 else sympy.Mul(*factors)
        return Verdict(CONDITION, condition=condition, factors=factors,
                       engine=normal.engine, guards=normal.guards, detail=normal.note)
    try:
        factors = constraints.eliminate(expr)
    except Exception as exc:
        return Verdict(UNRESOLVED, engine="none", guards=constraints.guards,
                       detail=str(exc))
    if factors == [sympy.Integer(1)]:
        return Verdict(CONTRADICTION, engine="resultant", guards=constraints.guards,
                       detail="条件式与约束矛盾")
    if not factors:
        return Verdict(IDENTITY, engine="resultant", guards=constraints.guards)
    condition = factors[0] if len(factors) == 1 else sympy.Mul(*factors)
    return Verdict(CONDITION, condition=condition, factors=factors,
                   engine="resultant", guards=constraints.guards,
                   residual=tuple(normal.residual))


def decide(target, constraints) -> Verdict:
    expr = sympy.sympify(target)
    if isinstance(expr, sympy.Eq):
        return decide_condition(expr, constraints)
    return decide_value(expr, constraints)


def check_instances(target, result, instances, tolerance=_TOLERANCE) -> dict:
    """用具体参数与交点数值回代，检查化简结果与原始式是否一致。"""
    samples = []
    for parameters, assignment in instances:
        left = _numeric_value(target, assignment)
        right = _numeric_value(result, parameters) if result is not None else left
        if left is None or right is None:
            continue
        scale = max(1.0, abs(left), abs(right))
        deviation = abs(left - right)
        samples.append({"parameters": parameters, "value": left, "expected": right})
        if deviation > tolerance * scale:
            return {"ok": False, "samples": samples, "counterexample": parameters,
                    "assignment": assignment, "value": left, "expected": right}
    if not samples:
        return {"ok": None, "samples": [], "reason": "没有取到可回代的样本"}
    return {"ok": True, "samples": samples}

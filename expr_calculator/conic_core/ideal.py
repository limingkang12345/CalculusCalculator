"""约束集与消元内核：饱和基、正规形，代数数降维与消元降级。"""

from __future__ import annotations

import sympy

from expr_calculator.conic_core.guards import (
    GuardSet,
    quotient_guards,
)

MAX_VARIABLES = 12
MAX_PARAMETERS = 5


class IdealError(Exception):
    """约束集无法建立，或目标式不在约束集的多项式环内。"""


class UnresolvedExpression(IdealError):
    """目标式在约束下仍含未消去的坐标符号。"""


def _as_symbol(item):
    if isinstance(item, sympy.Symbol):
        return item
    return sympy.Symbol(str(item))


def _is_algebraic(number) -> bool:
    return bool(getattr(number, "is_number", False)) and number.is_rational is False


def _algebraic_atoms(expression) -> set:
    found = set()
    try:
        nodes = list(sympy.preorder_traversal(sympy.sympify(expression)))
    except Exception:
        return found
    for node in nodes:
        if not _is_algebraic(node):
            continue
        if isinstance(node, (sympy.Add, sympy.Mul)):
            continue
        if any(_is_algebraic(child) for child in node.args):
            continue
        found.add(node)
    return found


class NormalForm:
    """正规形结果：值、所用引擎、残留坐标符号与前提。"""

    __slots__ = ("value", "engine", "residual", "guards", "note")

    def __init__(self, value=None, engine="", residual=(), guards=None, note="") -> None:
        self.value = value
        self.engine = engine
        self.residual = tuple(residual)
        self.guards = guards if guards is not None else GuardSet()
        self.note = note

    @property
    def solved(self) -> bool:
        return self.value is not None and not self.residual

    def __repr__(self) -> str:
        return "NormalForm(value={}, residual={})".format(self.value, self.residual)


class ConstraintSet:
    """一组多项式约束、待消去坐标与参数，提供正规形与消元。"""

    def __init__(self, equations=(), variables=(), parameters=(), saturations=(),
                 guards=None, label="") -> None:
        self.equations = [sympy.sympify(item) for item in equations if item is not None]
        self.variables = [_as_symbol(item) for item in variables]
        self.parameters = [_as_symbol(item) for item in parameters]
        self.saturations = [sympy.sympify(item) for item in saturations if item is not None]
        self.guards = GuardSet(guards if guards is not None else ())
        self.label = label
        self.note = ""
        self._polys = []
        self._saturated = []
        self._basis = None
        self._gens = []
        self._algebraic = {}
        self._ready = False

    def _domain(self):
        if not self.parameters:
            return sympy.QQ
        return sympy.QQ.frac_field(*self.parameters)

    def _forward(self, expression):
        if not self._algebraic:
            return sympy.sympify(expression)
        return sympy.sympify(expression).subs(self._algebraic)

    def _backward(self, expression):
        if not self._algebraic:
            return expression
        table = {symbol: number for number, symbol in self._algebraic.items()}
        return expression.subs(table)

    def _reduce_algebraic(self, expression):
        result = sympy.sympify(expression)
        for number, symbol in self._algebraic.items():
            try:
                modulus = sympy.Poly(sympy.expand(sympy.minimal_polynomial(number, symbol)),
                                     symbol)
            except Exception:
                continue
            try:
                numerator, denominator = sympy.fraction(sympy.together(result))
                numerator_remainder = sympy.rem(sympy.Poly(sympy.expand(numerator), symbol),
                                                modulus)
                denominator_remainder = sympy.rem(sympy.Poly(sympy.expand(denominator), symbol),
                                                  modulus)
            except Exception:
                continue
            if denominator_remainder.is_zero:
                continue
            result = numerator_remainder.as_expr() / denominator_remainder.as_expr()
        try:
            return sympy.simplify(result)
        except Exception:
            return result

    def _as_poly(self, expression):
        try:
            return sympy.Poly(sympy.expand(expression), *self._gens,
                              domain=self._domain())
        except sympy.PolynomialError as exc:
            raise IdealError("表达式无法化为坐标的多项式：{}".format(
                self._backward(expression))) from exc
        except (sympy.CoercionFailed, sympy.GeneratorsNeeded) as exc:
            raise IdealError("表达式的系数不在参数域内：{}".format(
                self._backward(expression))) from exc

    def _absorb(self, expression) -> bool:
        changed = False
        expr = sympy.sympify(expression)
        known = set(self.variables) | set(self.parameters) | set(self._algebraic.values())
        extra = [item for item in expr.free_symbols if item not in known]
        if extra:
            self.parameters.extend(sorted(extra, key=lambda item: item.name))
            changed = True
        for number in _algebraic_atoms(expr):
            if number in self._algebraic:
                continue
            self._algebraic[number] = sympy.Symbol("_alg{}".format(len(self._algebraic)))
            changed = True
        if changed:
            self._ready = False
        return changed

    def _saturate(self) -> None:
        polys = list(self._polys)
        if self.saturations:
            marker = sympy.Symbol("_saturation")
            for factor in self.saturations:
                table = [sympy.Poly(item.as_expr(), marker, *self._gens,
                                    domain=self._domain()) for item in polys]
                table.append(sympy.Poly(1 - marker * sympy.expand(factor),
                                        marker, *self._gens,
                                        domain=self._domain()))
                basis = sympy.groebner(table, marker, *self._gens, order="lex")
                survivors = [item for item in basis.exprs if not item.has(marker)]
                if not survivors:
                    raise IdealError("饱和后约束集为空，请检查饱和因子")
                polys = [sympy.Poly(item, *self._gens, domain=self._domain())
                         for item in survivors]
        self._saturated = polys

    def _rebuild(self) -> None:
        if not self.variables:
            raise IdealError("约束集缺少待消去的坐标符号")
        for equation in self.equations:
            self._absorb(equation)
        for factor in self.saturations:
            self._absorb(factor)
        symbols = set()
        for equation in self.equations:
            symbols |= sympy.sympify(equation).free_symbols
        extra = [item for item in symbols
                 if item not in self.variables and item not in self.parameters]
        if extra:
            self.parameters.extend(sorted(extra, key=lambda item: item.name))
        for symbol in self._algebraic.values():
            if symbol not in self.parameters:
                self.parameters.append(symbol)
        if len(self.parameters) > MAX_PARAMETERS:
            self.note = "参数较多（{} 个），判定可能较慢".format(len(self.parameters))
        self._gens = list(self.variables)
        if len(self._gens) > MAX_VARIABLES:
            raise IdealError("待消去的坐标过多（{}）".format(len(self._gens)))
        equations = [self._forward(equation) for equation in self.equations]
        self.saturations = [self._forward(factor) for factor in self.saturations]
        self._polys = []
        for equation in equations:
            expression = sympy.expand(equation)
            numerator, denominator = sympy.fraction(sympy.together(expression))
            if denominator != 1:
                self.guards.extend(quotient_guards(self._backward(expression), self.label))
            self._polys.append(self._as_poly(numerator))
        if not self._polys:
            raise IdealError("约束集为空")
        self._saturate()
        self._basis = sympy.groebner(self._saturated, *self._gens, order="lex")
        self._ready = True

    def prepare(self):
        if not self._ready:
            self._rebuild()
        return self

    def _reduce_expression(self, expression):
        try:
            poly = self._as_poly(expression)
        except IdealError:
            return None
        try:
            _coeffs, remainder = self._basis.reduce(poly)
        except Exception:
            return None
        try:
            return sympy.expand(remainder.as_expr())
        except Exception:
            return None

    def normal_form(self, expression) -> NormalForm:
        expr = sympy.sympify(expression)
        if isinstance(expr, sympy.Eq):
            expr = expr.lhs - expr.rhs
        self.prepare()
        if self._absorb(expr):
            self._rebuild()
        expr = self._forward(expr)
        numerator, denominator = sympy.fraction(sympy.together(expr))
        numerator_value = self._reduce_expression(numerator)
        if numerator_value is None:
            return NormalForm(None, "none", self.variables, self.guards,
                              "目标式无法化为坐标的多项式")
        value = numerator_value
        if denominator != 1:
            denominator_value = self._reduce_expression(denominator)
            if denominator_value is None:
                return NormalForm(None, "none", self.variables, self.guards,
                                  "分母无法化为坐标的多项式")
            if sympy.simplify(denominator_value) == 0:
                return NormalForm(None, "none", (), self.guards, "约束下分母恒为零")
            value = numerator_value / denominator_value
        try:
            value = sympy.simplify(value)
        except Exception:
            pass
        value = self._backward(self._reduce_algebraic(value))
        residual = [item for item in sorted(value.free_symbols, key=lambda s: s.name)
                    if item in self.variables]
        return NormalForm(value, "groebner", residual, self.guards, self.note)

    def eliminate(self, expression) -> list:
        """把 expression=0 与约束一并消去坐标，返回参数侧的因式列表。

        返回 `[1]` 表示约束下无解，返回 `[]` 表示条件恒成立。
        """
        expr = sympy.sympify(expression)
        if isinstance(expr, sympy.Eq):
            expr = expr.lhs - expr.rhs
        self.prepare()
        if self._absorb(expr):
            self._rebuild()
        expr = self._forward(expr)
        numerator, denominator = sympy.fraction(sympy.together(expr))
        if denominator != 1:
            self.guards.extend(quotient_guards(self._backward(expr), self.label))
            expr = numerator
        if sympy.simplify(expr) == 0:
            return []
        sources = [item.as_expr() for item in self._saturated]
        generators = list(self._gens) + list(self.parameters)
        size = sum(sympy.count_ops(item) for item in sources) + sympy.count_ops(expr)
        budget = 300 if self._algebraic else 600
        if self._algebraic and len(self.parameters) >= 3:
            raise IdealError(
                "该条件含根式且参数较多，消元规模超出预算："
                "请先把根式部分化为对称式，或先固定一个参数再判定")
        if size > budget or len(generators) > 7:
            raise IdealError(
                "条件式规模过大（{} 项、{} 个符号），请先对同一条直线做对称式化简再判定".format(
                    size, len(generators)))
        try:
            polys = [sympy.Poly(sympy.expand(item), *generators)
                     for item in sources + [sympy.expand(expr)]]
        except (sympy.PolynomialError, sympy.CoercionFailed, sympy.GeneratorsNeeded) as exc:
            raise IdealError("条件式无法化为坐标的多项式") from exc
        basis = sympy.groebner(polys, *generators, order="lex")
        factors = []
        for item in basis.exprs:
            if any(item.has(symbol) for symbol in self._gens):
                continue
            if item.is_number:
                if sympy.simplify(item) != 0:
                    return [sympy.Integer(1)]
                continue
            try:
                _coefficient, pieces = sympy.factor_list(item)
            except Exception:
                pieces = [(item, 1)]
            for factor, _power in pieces:
                if factor.is_number:
                    continue
                if any(factor.has(symbol) for symbol in self._gens):
                    continue
                try:
                    normalized = sympy.simplify(
                        self._backward(self._reduce_algebraic(factor)))
                except Exception:
                    normalized = self._backward(factor)
                if normalized not in factors:
                    factors.append(normalized)
        return factors



def reduce_by_relation(expression, relations, variables=None):
    """把表达式在给定关系（=0）下化简，根式按其内部多项式化简。"""
    expr = sympy.sympify(expression)
    equations = []
    for item in (relations if isinstance(relations, (list, tuple)) else [relations]):
        item = sympy.sympify(item)
        if isinstance(item, sympy.Eq):
            item = item.lhs - item.rhs
        equations.append(item)
    if not equations:
        raise IdealError("缺少化简所依据的关系式")
    symbols = set()
    for equation in equations:
        symbols |= equation.free_symbols
    if variables is None:
        variables = sorted(symbols, key=lambda item: item.name)
    constraints = ConstraintSet(equations, variables)
    normal = constraints.normal_form(expr)
    if normal.value is not None:
        return normal.value
    target = expr
    changed = False
    for atom in expr.atoms(sympy.Pow):
        if atom.exp != sympy.Rational(1, 2):
            continue
        inner = constraints.normal_form(sympy.expand(atom.base))
        if inner.value is not None:
            target = target.subs(atom, sympy.sqrt(inner.value))
            changed = True
    if not changed:
        raise IdealError(normal.note or "无法在给定关系下化简")
    try:
        return sympy.simplify(target)
    except Exception:
        return target


    def __repr__(self) -> str:
        return "ConstraintSet({}, {} 条约束)".format(self.label or "联立",
                                                     len(self.equations))

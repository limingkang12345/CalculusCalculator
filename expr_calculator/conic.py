"""圆锥曲线符号计算内核（不依赖 GUI）。

提供曲线、直线与弦的对象模型，以及联立消元、韦达替换、对称式化简、
定点判定、面积与极值等算法，供解几计算器的“圆锥曲线”模式调用。
"""

from __future__ import annotations

import random

import sympy

from expr_calculator.conic_core import derive, transform
from expr_calculator.conic_core.decide import check_instances
from expr_calculator.conic_core.decide import decide as decide_expression
from expr_calculator.conic_core.guards import (
    GuardSet,
    guard_holds,
    nonzero_guard,
    positive_guard,
)
from expr_calculator.conic_core.ideal import ConstraintSet, IdealError
from expr_calculator.conic_core.extremum import extremum as extremum_kernel
from expr_calculator.conic_core.extremum import range_of as range_of_kernel
from expr_calculator.expr_tree import parse_sympy


X = sympy.Symbol("x")
Y = sympy.Symbol("y")
X1 = sympy.Symbol("x1")
Y1 = sympy.Symbol("y1")
X2 = sympy.Symbol("x2")
Y2 = sympy.Symbol("y2")
U1 = sympy.Symbol("_u1")
U2 = sympy.Symbol("_u2")


class ConicError(Exception):
    """圆锥曲线计算中的通用错误。"""


class UnsupportedCase(ConicError):
    """当前算法暂不支持的退化或非标准情形。"""


class NonSymmetricExpression(ConicError):
    """目标式关于两个交点不是对称式，无法仅用韦达定理消元。"""


def _is_zero(expr) -> bool:
    try:
        return sympy.simplify(expr) == 0
    except Exception:
        return False


def _is_unit(expr) -> bool:
    try:
        return sympy.simplify(sympy.Abs(sympy.sympify(expr))) == 1
    except Exception:
        return False


def _number_value(expression, values):
    try:
        number = complex(sympy.N(sympy.sympify(expression).subs(values)))
    except Exception:
        return None
    if abs(number.imag) > 1e-9:
        return None
    return number.real


def _real_number(value) -> bool:
    try:
        return (value.is_number and value.is_real is not False
                and getattr(value, "is_finite", True) is not False)
    except Exception:
        return False


class Conic:
    """二次曲线 A x² + B xy + C y² + D x + E y + F = 0。"""

    def __init__(self, expression):
        if isinstance(expression, sympy.Eq):
            expression = expression.lhs - expression.rhs
        if not isinstance(expression, sympy.Expr):
            raise ConicError("曲线方程无法解析")
        expr = sympy.expand(expression)
        try:
            poly = sympy.Poly(expr, X, Y)
        except sympy.PolynomialError as exc:
            raise ConicError("曲线方程必须是 x、y 的多项式") from exc
        if poly.total_degree() > 2:
            raise ConicError("曲线方程的次数不能超过 2")
        if poly.total_degree() < 2:
            raise ConicError("曲线方程必须是二次曲线")
        self.expression = expr
        self.A = poly.coeff_monomial(X**2)
        self.B = poly.coeff_monomial(X * Y)
        self.C = poly.coeff_monomial(Y**2)
        self.D = poly.coeff_monomial(X)
        self.E = poly.coeff_monomial(Y)
        self.F = poly.coeff_monomial(1)
        self.center = None
        self.a = None
        self.b = None
        self.p = None
        self._classify()

    def _classify(self):
        a, b, c = self.A, self.B, self.C
        if not _is_zero(b):
            self.kind = "quadratic"
            return
        if _is_zero(a) and _is_zero(c):
            raise ConicError("方程不是二次曲线")
        if _is_zero(a) or _is_zero(c):
            self.kind = "parabola"
            self.p = self._parabola_parameter()
            return
        if _is_zero(a - c):
            self.kind = "circle"
        elif (a * c).could_extract_minus_sign():
            self.kind = "hyperbola"
        else:
            self.kind = "ellipse"
        self._axes()

    def _axes(self):
        a, c, d, e, f = self.A, self.C, self.D, self.E, self.F
        cx = sympy.simplify(-d / (2 * a))
        cy = sympy.simplify(-e / (2 * c))
        remainder = sympy.simplify(a * cx**2 + c * cy**2 - f)
        a2 = sympy.simplify(remainder / a)
        b2 = sympy.simplify(remainder / c)
        self.center = (cx, cy)
        values = []
        for value in (a2, b2):
            if value.is_positive is False:
                value = -value
            values.append(sympy.sqrt(sympy.simplify(value)))
        self.a, self.b = values[0], values[1]

    def _parabola_parameter(self):
        if _is_zero(self.C):
            if _is_zero(self.E) or _is_zero(self.A):
                return None
            return sympy.simplify(-self.E / (2 * self.A))
        if _is_zero(self.D) or _is_zero(self.C):
            return None
        return sympy.simplify(-self.D / (2 * self.C))

    @classmethod
    def from_text(cls, text: str):
        return cls(parse_sympy(text))

    @classmethod
    def ellipse(cls, a, b, center=(0, 0)):
        h, k = center
        return cls((X - h) ** 2 / sympy.sympify(a) ** 2
                   + (Y - k) ** 2 / sympy.sympify(b) ** 2 - 1)

    @classmethod
    def hyperbola(cls, a, b, center=(0, 0), transverse="x"):
        h, k = center
        if transverse == "x":
            expr = (X - h) ** 2 / sympy.sympify(a) ** 2 - (Y - k) ** 2 / sympy.sympify(b) ** 2 - 1
        else:
            expr = (Y - k) ** 2 / sympy.sympify(a) ** 2 - (X - h) ** 2 / sympy.sympify(b) ** 2 - 1
        return cls(expr)

    @classmethod
    def parabola(cls, p, opening="x"):
        if opening == "x":
            return cls(Y**2 - 2 * sympy.sympify(p) * X)
        if opening == "-x":
            return cls(Y**2 + 2 * sympy.sympify(p) * X)
        if opening == "y":
            return cls(X**2 - 2 * sympy.sympify(p) * Y)
        return cls(X**2 + 2 * sympy.sympify(p) * Y)

    def latex(self) -> str:
        return sympy.latex(self.expression)

    def polar(self, point):
        return Line.from_expression(derive.polar_expression(self, point))

    def tangent_at(self, point):
        if not derive.is_on_conic(self, point):
            raise ConicError("该点不在曲线上：极线是切点弦，不是切线")
        return Line.from_expression(derive.polar_expression(self, point))

    def chord_with_midpoint(self, point):
        return Line.from_expression(
            derive.chord_through_midpoint_expression(self, point))

    def tangent_points(self, point):
        line = self.polar(point)
        return Chord(self, line).roots()

    def focal_elements(self):
        return derive.focal_elements(self)

    def focal_radius(self, point):
        return derive.focal_radius(self, point)

    def parametrization(self):
        return derive.parametrization(self)

    def translated(self, origin):
        return Conic(transform.translate(self.expression, origin))

    def homogenized_at(self, origin, linear_form):
        shifted = transform.translate(self.expression, origin)
        return transform.homogenize(shifted, linear_form)

    def combination(self, other, lam):
        return Conic(derive.combination(self, other, lam))

    def lambda_through(self, other, point):
        return derive.lambda_through(self, other, point)

    def intersect(self, other):
        """两条二次曲线的公共点；要求二次部分成比例，使两式相减得到直线。"""
        pairs = ((self.A, other.A), (self.B, other.B), (self.C, other.C))
        if not (_is_zero(self.A * other.B - other.A * self.B)
                and _is_zero(self.B * other.C - other.B * self.C)
                and _is_zero(self.A * other.C - other.A * self.C)):
            raise UnsupportedCase("两条曲线不共二次部分，公共点需先用曲线系降次")
        ratio = None
        for first, second in pairs:
            if not _is_zero(second):
                ratio = sympy.simplify(first / second)
                break
        if ratio is None:
            raise UnsupportedCase("两条曲线都没有二次项")
        line_expression = sympy.expand(self.expression - ratio * other.expression)
        try:
            line = Line.from_expression(line_expression)
        except ConicError as exc:
            raise UnsupportedCase("两条曲线的差不是一次式，公共点不止两个") from exc
        return Chord(self, line).roots()

    def __repr__(self) -> str:
        return "Conic({})".format(self.expression)


class Line:
    """参数化直线：y=kx+m、x=my+t 或 x=c。"""

    def __init__(self, expression, variable, kind, slope=None,
                 intercept=None, inverse_slope=None, offset=None):
        self.expression = sympy.expand(expression)
        self.variable = variable
        self.kind = kind
        self.slope = slope
        self.intercept = intercept
        self.inverse_slope = inverse_slope
        self.offset = offset

    @classmethod
    def with_slope(cls, k, m):
        return cls(Y - k * X - m, X, "slope", slope=k, intercept=m)

    @classmethod
    def with_inverse(cls, m, t):
        return cls(X - m * Y - t, Y, "inverse", inverse_slope=m, offset=t)

    @classmethod
    def vertical(cls, c):
        return cls(X - c, Y, "vertical", offset=c)

    @classmethod
    def from_text(cls, text: str):
        return cls.from_expression(parse_sympy(text))

    @classmethod
    def from_expression(cls, expression):
        if isinstance(expression, sympy.Eq):
            expression = expression.lhs - expression.rhs
        if not isinstance(expression, sympy.Expr):
            raise ConicError("直线方程无法解析")
        expression = sympy.expand(expression)
        try:
            poly = sympy.Poly(expression, X, Y)
        except sympy.PolynomialError as exc:
            raise ConicError("直线方程必须是 x、y 的一次式") from exc
        if poly.total_degree() != 1:
            raise ConicError("直线方程必须是 x、y 的一次式")
        a = poly.coeff_monomial(X)
        b = poly.coeff_monomial(Y)
        c = poly.coeff_monomial(1)
        if _is_zero(b):
            if _is_zero(a):
                raise ConicError("直线方程无效")
            return cls(expression, Y, "vertical", offset=sympy.simplify(-c / a))
        if _is_zero(a):
            return cls(expression, X, "slope", slope=sympy.simplify(-a / b),
                       intercept=sympy.simplify(-c / b))
        slope = sympy.simplify(-a / b)
        inverse = sympy.simplify(-b / a)
        if _is_unit(b) and not _is_unit(a):
            return cls(expression, X, "slope", slope=slope,
                       intercept=sympy.simplify(-c / b))
        if _is_unit(a) and not _is_unit(b):
            return cls(expression, Y, "inverse", inverse_slope=inverse,
                       offset=sympy.simplify(-c / a))
        return cls(expression, X, "slope", slope=slope,
                   intercept=sympy.simplify(-c / b))

    def substitute(self, expression):
        if self.kind == "slope":
            return expression.subs(Y, self.slope * X + self.intercept)
        if self.kind == "inverse":
            return expression.subs(X, self.inverse_slope * Y + self.offset)
        return expression.subs(X, self.offset)

    def distance_squared_to(self, point):
        x0, y0 = point
        if self.kind == "slope":
            numerator = self.slope * x0 - y0 + self.intercept
            return sympy.simplify(numerator**2 / (self.slope**2 + 1))
        if self.kind == "inverse":
            numerator = x0 - self.inverse_slope * y0 - self.offset
            return sympy.simplify(numerator**2 / (self.inverse_slope**2 + 1))
        return sympy.simplify((x0 - self.offset) ** 2)

    def distance_to(self, point):
        return sympy.simplify(sympy.sqrt(self.distance_squared_to(point)))

    def latex(self) -> str:
        return sympy.latex(self.expression)

    def parameters(self):
        values = {
            "slope": [self.slope, self.intercept],
            "inverse": [self.inverse_slope, self.offset],
            "vertical": [self.offset],
        }.get(self.kind, [])
        return [value for value in values if isinstance(value, sympy.Symbol)]

    def __repr__(self) -> str:
        return "Line({})".format(self.expression)


class Chord:
    """直线与二次曲线的两个交点（设而不求，只保留韦达关系）。"""

    def __init__(self, conic: Conic, line: Line):
        self.conic = conic
        self.line = line
        substituted = sympy.expand(line.substitute(conic.expression))
        variable = line.variable
        try:
            poly = sympy.Poly(substituted, variable)
        except sympy.PolynomialError as exc:
            raise ConicError("联立后不是关于交点的多项式") from exc
        if poly.degree() != 2:
            raise UnsupportedCase("直线与曲线联立后不是二次方程，需单独讨论该分支")
        self.polynomial = poly
        self.variable = variable
        self.A, self.B, self.C = poly.all_coeffs()
        self.delta = sympy.factor(sympy.expand(self.B**2 - 4 * self.A * self.C))
        self.root_sum = sympy.simplify(-self.B / self.A)
        self.root_product = sympy.simplify(self.C / self.A)
        self.root_gap_squared = sympy.simplify(self.delta / self.A**2)
        self.root_gap = sympy.simplify(sympy.sqrt(self.root_gap_squared))
        self._root_map = self._build_root_map()
        self._constraint_set = None

    def _build_root_map(self):
        line = self.line
        if line.kind == "slope":
            k, m = line.slope, line.intercept
            return {X1: U1, X2: U2, Y1: k * U1 + m, Y2: k * U2 + m}
        if line.kind == "inverse":
            m, t = line.inverse_slope, line.offset
            return {Y1: U1, Y2: U2, X1: m * U1 + t, X2: m * U2 + t}
        c = line.offset
        return {X1: c, X2: c, Y1: U1, Y2: U2}

    def equation(self):
        return sympy.Eq(self.A * self.variable**2 + self.B * self.variable
                        + self.C, 0, evaluate=False)

    def roots(self):
        try:
            solutions = sympy.solve(sympy.Eq(self.polynomial.as_expr(), 0), self.variable)
        except Exception as exc:
            raise ConicError("交点求解失败") from exc
        points = []
        for root in solutions:
            if self.line.kind == "slope":
                points.append((sympy.simplify(root),
                               sympy.simplify(self.line.slope * root + self.line.intercept)))
            elif self.line.kind == "inverse":
                points.append((sympy.simplify(self.line.inverse_slope * root
                                              + self.line.offset),
                               sympy.simplify(root)))
            else:
                points.append((self.line.offset, sympy.simplify(root)))
        return points

    def equation_latex(self) -> str:
        name = "x" if self.variable is X else "y"
        parts = self._coefficient_latex(self.A, name + "^{2}", True)
        parts += self._coefficient_latex(self.B, name, False)
        parts += self._coefficient_latex(self.C, "", False)
        return (parts or "0") + "=0"

    @staticmethod
    def _coefficient_latex(coefficient, body, first):
        if _is_zero(coefficient):
            return ""
        negative = coefficient.could_extract_minus_sign()
        magnitude = -coefficient if negative else coefficient
        text = sympy.latex(magnitude)
        if magnitude.is_Add:
            text = r"\left({}\right)".format(text)
        piece = text + body
        if first:
            return ("-" if negative else "") + piece
        return (" - " if negative else " + ") + piece

    def vieta_latex(self) -> str:
        name = "x" if self.variable is X else "y"
        return r"{}_{{1}}+{}_{{2}}={},\quad {}_{{1}}{}_{{2}}={},\quad \Delta={}".format(
            name, name, sympy.latex(self.root_sum),
            name, name, sympy.latex(self.root_product),
            sympy.latex(self.delta))

    def constraint_set(self) -> ConstraintSet:
        if self._constraint_set is None:
            quadratic = self.A * U1**2 + self.B * U1 + self.C
            guards = GuardSet()
            guards.add(positive_guard(self.delta, "判别式"))
            guards.add(nonzero_guard(self.A, "二次项系数"))
            self._constraint_set = ConstraintSet(
                equations=[quadratic, quadratic.subs(U1, U2)],
                variables=[U1, U2],
                saturations=[U1 - U2],
                guards=guards,
                label="联立韦达")
        return self._constraint_set

    def guards(self) -> GuardSet:
        self.constraint_set().prepare()
        return self.constraint_set().guards

    def _map(self, expression):
        expr = sympy.sympify(expression)
        if isinstance(expr, sympy.Eq):
            return sympy.Eq(expr.lhs.subs(self._root_map),
                            expr.rhs.subs(self._root_map), evaluate=False)
        return expr.subs(self._root_map)

    @staticmethod
    def _unwrap(expression):
        if isinstance(expression, sympy.Eq):
            return expression.lhs - expression.rhs
        return expression

    def require_two_roots(self):
        delta = sympy.simplify(self.delta)
        if not delta.is_number:
            return
        if _is_zero(delta):
            raise ConicError("直线与曲线相切：判别式为 0，两交点重合，不能套用韦达定理")
        if delta.is_negative is True:
            raise ConicError("直线与曲线没有两个实交点：判别式小于 0，不能套用韦达定理")

    def normal_form(self, expression):
        self.require_two_roots()
        return self.constraint_set().normal_form(self._unwrap(self._map(expression)))

    def reduce(self, expression, difference=None):
        self.require_two_roots()
        prepared = self._unwrap(self._map(expression))
        normal = self.constraint_set().normal_form(prepared)
        if normal.solved:
            return sympy.simplify(normal.value)
        if difference is not None:
            shifted = self._difference_value(prepared, sympy.sympify(difference))
            if shifted is not None:
                return shifted
        raise NonSymmetricExpression(
            "该式关于两个交点不对称（如斜率比、x1-x2），单独取值无意义："
            "请再给一条条件式（例如 k1=λk2）与它一起判定")

    def _difference_value(self, prepared, difference):
        numerator, denominator = sympy.fraction(sympy.together(prepared))
        swap = {U1: U2, U2: U1}
        if sympy.simplify(denominator - denominator.subs(swap, simultaneous=True)) != 0:
            return None
        numerator_swap = numerator.subs(swap, simultaneous=True)
        symmetric = sympy.expand((numerator + numerator_swap) / 2)
        antisymmetric = sympy.expand((numerator - numerator_swap) / 2)
        coefficient = sympy.Integer(0)
        if antisymmetric != 0:
            quotient = sympy.cancel(antisymmetric / (U1 - U2))
            quotient_numerator, quotient_denominator = sympy.fraction(quotient)
            if quotient_denominator != 1:
                return None
            reduced = self.constraint_set().normal_form(quotient_numerator)
            if not reduced.solved:
                return None
            coefficient = reduced.value
        symmetric_value = self.constraint_set().normal_form(symmetric)
        denominator_value = self.constraint_set().normal_form(denominator)
        if not (symmetric_value.solved and denominator_value.solved):
            return None
        if sympy.simplify(denominator_value.value) == 0:
            return None
        value = (symmetric_value.value + coefficient * difference) / denominator_value.value
        return sympy.simplify(value.subs(difference ** 2, self.delta / self.A ** 2))

    def relation(self, expression):
        self.require_two_roots()
        prepared = self._unwrap(self._map(expression))
        normal = self.constraint_set().normal_form(prepared)
        if normal.solved:
            combined = sympy.together(normal.value)
            numerator, denominator = sympy.fraction(combined)
            if _is_zero(numerator):
                return sympy.Integer(0), sympy.Integer(1)
            return (sympy.factor(sympy.simplify(numerator)),
                    sympy.factor(sympy.simplify(denominator)))
        try:
            factors = self.constraint_set().eliminate(prepared)
        except IdealError as exc:
            raise ConicError(str(exc)) from exc
        if factors == [sympy.Integer(1)]:
            raise ConicError("该条件与联立结果矛盾：约束下没有可行的参数取值")
        if not factors:
            return sympy.Integer(0), sympy.Integer(1)
        return sympy.factor(sympy.Mul(*factors)), sympy.Integer(1)

    def decide(self, expression):
        return decide_expression(self._map(expression), self.constraint_set())

    def gap(self):
        return sympy.simplify(sympy.sqrt(self.delta) / sympy.Abs(self.A))

    def length(self):
        line = self.line
        if line.kind == "slope":
            factor = sympy.sqrt(line.slope**2 + 1)
        elif line.kind == "inverse":
            factor = sympy.sqrt(line.inverse_slope**2 + 1)
        else:
            factor = sympy.Integer(1)
        return sympy.simplify(factor * self.gap())

    def _numeric_roots(self, values):
        try:
            coefficients = [sympy.N(item.subs(values)) for item in (self.A, self.B, self.C)]
        except Exception:
            return None
        probe = sympy.Symbol("_probe")
        try:
            poly = sympy.Poly(coefficients[0] * probe**2 + coefficients[1] * probe
                              + coefficients[2], probe)
            roots = poly.nroots()
        except Exception:
            return None
        real = []
        for root in roots:
            number = complex(root)
            if abs(number.imag) > 1e-9:
                continue
            real.append(number.real)
        if len(real) != 2:
            return None
        real.sort()
        return real

    def _assignment(self, roots, values):
        first, second = roots
        line = self.line
        if line.kind == "slope":
            x1, x2 = first, second
            y1 = _number_value(line.slope * first + line.intercept, values)
            y2 = _number_value(line.slope * second + line.intercept, values)
        elif line.kind == "inverse":
            y1, y2 = first, second
            x1 = _number_value(line.inverse_slope * first + line.offset, values)
            x2 = _number_value(line.inverse_slope * second + line.offset, values)
        else:
            x1 = x2 = _number_value(line.offset, values)
            y1, y2 = first, second
        if None in (x1, x2, y1, y2):
            return None
        return {X1: x1, Y1: y1, X2: x2, Y2: y2}

    def numeric_instances(self, count=3, seed=0):
        rng = random.Random(seed)
        self.constraint_set().prepare()
        parameters = list(self.constraint_set().parameters)
        guards = list(self.constraint_set().guards)
        instances = []
        attempts = 0
        while len(instances) < count and attempts < 300:
            attempts += 1
            values = {}
            for parameter in parameters:
                numerator = rng.randint(-8, 8)
                denominator = rng.choice([1, 1, 2, 3])
                values[parameter] = sympy.Rational(numerator, denominator)
            if any(guard_holds(guard, values) is not True for guard in guards):
                continue
            roots = self._numeric_roots(values)
            if roots is None:
                continue
            assignment = self._assignment(roots, values)
            if assignment is None:
                continue
            instances.append((values, assignment))
        return instances

    def verify(self, expression, expected=None, count=3, seed=0):
        if expected is None:
            try:
                result = self.reduce(expression)
            except ConicError as exc:
                return {"ok": None, "reason": str(exc)}
        else:
            result = sympy.sympify(expected)
        return check_instances(expression, result,
                               self.numeric_instances(count, seed))

    def range_of(self, parameter, values=None):
        return range_of_kernel(parameter, list(self.guards()), values)

    def extremum(self, expression, parameter, mode="max", interval=None):
        return extremum_kernel(expression, parameter, list(self.guards()),
                               interval, mode)


    def area_squared(self, point):
        if self.delta.is_number and self.delta.is_negative:
            raise UnsupportedCase("直线与曲线没有两个实交点")
        x0, y0 = point
        line = self.line
        if line.kind == "slope":
            height_squared = (line.slope * x0 - y0 + line.intercept) ** 2
            return sympy.simplify(self.root_gap_squared * height_squared / 4)
        if line.kind == "inverse":
            height_squared = (x0 - line.inverse_slope * y0 - line.offset) ** 2
            return sympy.simplify(self.root_gap_squared * height_squared / 4)
        return sympy.simplify(self.root_gap_squared * (x0 - line.offset) ** 2 / 4)

    def area(self, point):
        x0, y0 = point
        line = self.line
        if line.kind == "slope":
            height = line.slope * x0 - y0 + line.intercept
        elif line.kind == "inverse":
            height = x0 - line.inverse_slope * y0 - line.offset
        else:
            height = x0 - line.offset
        return sympy.simplify(sympy.Abs(height) * sympy.sqrt(self.delta)
                              / (2 * sympy.Abs(self.A)))

    def __repr__(self) -> str:
        return "Chord(A={}, B={}, C={})".format(self.A, self.B, self.C)


def slope_between(xa, ya, xb, yb):
    return sympy.simplify((ya - yb) / (xa - xb))


def fixed_point(line_expression, parameter, require_real=True):
    """求含参直线族恒过的定点；无定点时返回 None。"""
    expression = sympy.expand(line_expression)
    try:
        poly = sympy.Poly(expression, parameter)
    except sympy.PolynomialError as exc:
        raise ConicError("直线族无法按参数整理") from exc
    coefficients = [item for item in poly.all_coeffs()
                    if not (item.is_number and _is_zero(item))]
    if not coefficients:
        raise UnsupportedCase("直线族与参数无关")
    try:
        solutions = sympy.solve(coefficients, [X, Y], dict=True)
    except Exception as exc:
        raise ConicError("定点方程求解失败：{}".format(exc)) from exc
    result = []
    for solution in solutions:
        if X not in solution or Y not in solution:
            continue
        if require_real and not (_real_number(solution[X]) and _real_number(solution[Y])):
            continue
        if not _is_zero(expression.subs(solution)):
            continue
        result.append((sympy.simplify(solution[X]), sympy.simplify(solution[Y])))
    return result[0] if result else None


def line_contains(line_expression, point) -> bool:
    return _is_zero(line_expression.subs({X: point[0], Y: point[1]}))


def factor_relation(expression):
    """按代数扩域分解参数关系（例如含 √3 的二次式）。"""
    try:
        return sympy.factor(sympy.expand(expression), extension=True)
    except Exception:
        return sympy.factor(sympy.expand(expression))


def fixed_points_from_relation(line, relation, parameter, solved_parameter=None,
                               exclude_points=()):
    """由参数关系（可为多个因式的乘积）求直线族各分支的定点。"""
    factors = []
    try:
        factors = sympy.factor_list(sympy.expand(relation), extension=True)[1]
    except Exception:
        factors = [(sympy.expand(relation), 1)]
    candidates = [solved_parameter] if solved_parameter is not None else []
    if not candidates:
        candidates = [item for item in line.parameters() if item != parameter]
    results = []
    for factor, _power in factors:
        if factor.is_number:
            continue
        for symbol in candidates:
            for root in solve_for(factor, symbol):
                line_expression = sympy.expand(line.expression.subs(symbol, root))
                if any(line_contains(line_expression, point) for point in exclude_points):
                    continue
                point = fixed_point(line_expression, parameter)
                if point is None:
                    continue
                if any(_is_zero(point[0] - other[0]) and _is_zero(point[1] - other[1])
                       for other in (item["point"] for item in results)):
                    continue
                results.append({
                    "point": point,
                    "line": line_expression,
                    "factor": factor,
                    "branch": {symbol: root},
                })
    return results


def solve_for(relation, symbol):
    try:
        roots = sympy.solve(sympy.Eq(relation, 0), symbol)
    except Exception as exc:
        raise ConicError("参数关系求解失败：{}".format(exc)) from exc
    return [sympy.simplify(root) for root in roots]


def _substitute(expression, values):
    return sympy.simplify(expression.subs(values))


def satisfies(constraint, values):
    if constraint is None:
        return True
    try:
        result = constraint.subs(values)
        simplified = sympy.simplify(result)
        if simplified is sympy.true:
            return True
        if simplified is sympy.false:
            return False
        return bool(simplified)
    except Exception:
        pass
    try:
        return bool(constraint.subs(values).evalf())
    except Exception:
        return None


def extremum(expression, parameter, constraint=None, mode="max", guards=(),
             interval=None):
    """在约束下求单参数表达式的极值（驻点、区间端点与前提过滤）。"""
    combined = list(guards)
    if constraint is not None:
        combined.append(constraint)
    return extremum_kernel(expression, parameter, combined, interval, mode)


def numeric_samples(expression, parameters, constraint=None, count=3,
                    bounds=(-4, 4), seed=0):
    """随机取满足约束的有理参数，返回表达式数值样本。"""
    rng = random.Random(seed)
    samples = []
    attempts = 0
    while len(samples) < count and attempts < 400:
        attempts += 1
        values = {}
        for parameter in parameters:
            numerator = rng.randint(bounds[0] * 4, bounds[1] * 4)
            denominator = rng.choice([1, 1, 2, 3, 4])
            values[parameter] = sympy.Rational(numerator, denominator)
        if satisfies(constraint, values) is not True:
            continue
        try:
            value = complex(expression.subs(values).evalf())
        except Exception:
            continue
        if abs(value.imag) > 1e-9:
            continue
        samples.append((values, value.real))
    return samples


def check_constant(expression, parameters, target=None, constraint=None,
                   count=3, tolerance=1e-8, seed=0):
    """数值验证表达式为常数（或等于给定常数）。"""
    samples = numeric_samples(expression, parameters, constraint, count=count, seed=seed)
    if not samples:
        return {"ok": None, "samples": [], "reason": "没有取到满足条件的样本"}
    values = [sample[1] for sample in samples]
    if target is not None:
        expected = complex(sympy.N(target))
        ok = all(abs(value - expected.real) <= tolerance for value in values)
    else:
        ok = max(values) - min(values) <= tolerance
    return {"ok": ok, "samples": samples, "values": values}

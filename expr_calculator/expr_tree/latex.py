"""表达式树的 LaTeX 打印器。"""

from __future__ import annotations

from fractions import Fraction
import re


_GREEK_LETTERS = {
    "alpha": r"\alpha",
    "beta": r"\beta",
    "gamma": r"\gamma",
    "delta": r"\delta",
    "epsilon": r"\epsilon",
    "varepsilon": r"\varepsilon",
    "zeta": r"\zeta",
    "eta": r"\eta",
    "theta": r"\theta",
    "vartheta": r"\vartheta",
    "iota": r"\iota",
    "kappa": r"\kappa",
    "lambda": r"\lambda",
    "mu": r"\mu",
    "nu": r"\nu",
    "xi": r"\xi",
    "omicron": "o",
    "rho": r"\rho",
    "sigma": r"\sigma",
    "tau": r"\tau",
    "upsilon": r"\upsilon",
    "phi": r"\phi",
    "varphi": r"\varphi",
    "chi": r"\chi",
    "psi": r"\psi",
    "omega": r"\omega",
    "Gamma": r"\Gamma",
    "Delta": r"\Delta",
    "Theta": r"\Theta",
    "Lambda": r"\Lambda",
    "Xi": r"\Xi",
    "Pi": r"\Pi",
    "Sigma": r"\Sigma",
    "Upsilon": r"\Upsilon",
    "Phi": r"\Phi",
    "Psi": r"\Psi",
    "Omega": r"\Omega",
}

_CONSTANT_LATEX = {
    "pi": r"\pi",
    "E": "e",
    "I": "i",
    "EulerGamma": r"\gamma",
    "GoldenRatio": r"\phi",
    "Catalan": "G",
    "Infinity": r"\infty",
    "NegativeInfinity": r"-\infty",
    "ComplexInfinity": r"\tilde{\infty}",
    "NaN": r"\text{NaN}",
    "True": r"\text{True}",
    "False": r"\text{False}",
}

_FUNCTION_LATEX = {
    "sin": r"\sin",
    "cos": r"\cos",
    "tan": r"\tan",
    "cot": r"\cot",
    "sec": r"\sec",
    "csc": r"\csc",
    "asin": r"\arcsin",
    "acos": r"\arccos",
    "atan": r"\arctan",
    "acot": r"\operatorname{arccot}",
    "sinh": r"\sinh",
    "cosh": r"\cosh",
    "tanh": r"\tanh",
    "sign": r"\operatorname{sign}",
}


def _escape_name(name: str) -> str:
    return name.replace("_", r"\_")


def _symbol_latex(name: str) -> str:
    if name in _GREEK_LETTERS:
        return _GREEK_LETTERS[name]
    match = re.fullmatch(r"([A-Za-z]+)(?:_?([A-Za-z0-9]+))?", name)
    if match is None:
        return r"\mathrm{" + _escape_name(name) + "}"
    base, subscript = match.group(1), match.group(2)
    base_text = _GREEK_LETTERS.get(base, base)
    if subscript is None:
        return base_text
    if subscript in _GREEK_LETTERS:
        subscript_text = _GREEK_LETTERS[subscript]
    elif subscript.isdigit() or len(subscript) == 1:
        subscript_text = subscript
    else:
        subscript_text = r"\mathrm{" + subscript + "}"
    return base_text + "_{" + subscript_text + "}"


DEFAULT_DEPTH_COLORS = ("#e53935", "#2e7d32", "#1565c0", "#6a1b9a")


class LatexPrinter:
    """把表达式树打印为 LaTeX，接口与 sympy.latex 类似。

    colorize=True 时按节点深度着色（红、绿、蓝、紫循环），并为每个节点
    生成 ``l{层}-n{序号}`` 形式的 cssId，供前端点击选中。
    """

    def __init__(self, colorize: bool = False, colors=None, id_prefix: str = "") -> None:
        self.colorize = colorize
        self.colors = tuple(colors) if colors else DEFAULT_DEPTH_COLORS
        self.id_prefix = id_prefix
        self.node_info: dict = {}
        self.node_map: dict = {}
        self._depth = 0
        self._counter = 0

    def doprint(self, expr) -> str:
        self.node_info = {}
        self.node_map = {}
        self._depth = 0
        self._counter = 0
        return self._print(as_expr(expr))

    def _print(self, node: Expr) -> str:
        depth = self._depth
        self._depth += 1
        try:
            negative, text = self._print_body(node)
        finally:
            self._depth -= 1
        if negative:
            text = "- " + text
        return self._decorate(node, text, depth)

    def _print_term(self, node: Expr):
        depth = self._depth
        self._depth += 1
        try:
            negative, text = self._print_body(node)
        finally:
            self._depth -= 1
        return negative, self._decorate(node, text, depth)

    def _print_body(self, node: Expr):
        if isinstance(node, Integer):
            if node.value < 0:
                return True, str(-node.value)
            return False, str(node.value)
        if isinstance(node, Rational):
            if node.value < 0:
                return True, self._frac(str(-node.p), str(node.q))
            return False, self._frac(str(node.p), str(node.q))
        if isinstance(node, Float):
            if node.value < 0:
                return True, repr(-node.value)
            return False, repr(node.value)
        if isinstance(node, Constant) and node.name == "NegativeInfinity":
            return True, r"\infty"
        if isinstance(node, Mul):
            return self._mul_parts(node)
        if isinstance(node, Div):
            return self._div_parts(node)
        return False, self._render(node)

    def _decorate(self, node: Expr, text: str, depth: int | None = None) -> str:
        if not self.colorize:
            return text
        if depth is None:
            depth = self._depth
        layer = depth % len(self.colors)
        index = self._counter
        self._counter += 1
        node_id = f"{self.id_prefix}l{layer}-n{index}"
        parent = node.parent
        expandable = False
        if isinstance(node, Add):
            expandable = isinstance(parent, Mul) or (
                isinstance(parent, Pow)
                and isinstance(parent.exponent, Integer)
                and parent.exponent.value > 1
            )
        self.node_info[node_id] = {
            "type": type(node).__name__,
            "depth": depth,
            "color": self.colors[layer],
            "text": str(node),
            "parent": type(parent).__name__ if parent is not None else "",
            "expandable": expandable,
        }
        self.node_map[node_id] = node
        return r"\cssId{" + node_id + "}{" + text + "}"

    def _render(self, node: Expr) -> str:
        if isinstance(node, Function):
            return self._print_function(node)
        method = getattr(self, "_print_" + type(node).__name__, None)
        if method is None:
            return _escape_name(str(node))
        return method(node)

    def _paren(self, text: str) -> str:
        return r"\left(" + text + r"\right)"

    def _frac(self, numerator: str, denominator: str) -> str:
        return r"\frac{" + numerator + "}{" + denominator + "}"

    def _delimit(self, node: Expr) -> str:
        return r"\left(" + self._print(node) + r"\right)"

    def _print_Symbol(self, node: Symbol) -> str:
        return _symbol_latex(node.name)

    def _print_Constant(self, node: Constant) -> str:
        return _CONSTANT_LATEX.get(node.name, r"\mathrm{" + _escape_name(node.name) + "}")

    def _print_Add(self, node: Add) -> str:
        parts = []
        for index, term in enumerate(node.args):
            negative, body = self._print_term(term)
            if index == 0:
                parts.append(("- " if negative else "") + body)
            else:
                parts.append((" - " if negative else " + ") + body)
        return "".join(parts)

    def _print_Eq(self, node: Eq) -> str:
        return self._print(node.left) + " = " + self._print(node.right)

    def _print_Relational(self, node: Relational) -> str:
        return (
            self._print(node.left)
            + " " + _RELATION_LATEX[node.relation] + " "
            + self._print(node.right)
        )

    def _print_LogicalOp(self, node: LogicalOp) -> str:
        if node.operator == "not":
            return r"\lnot " + self._print(node.args[0])
        joiner = " " + _LOGIC_LATEX[node.operator] + " "
        parts = []
        for child in node.args:
            text = self._print(child)
            if isinstance(child, LogicalOp) and child.operator != node.operator:
                text = self._paren(text)
            parts.append(text)
        return joiner.join(parts)

    def _print_Derivative(self, node: Derivative) -> str:
        body = self._delimit(node.args[0])
        groups = node.variables or (("x", 1),)
        if len(groups) == 1:
            name, count = groups[0]
            variable = _symbol_latex(name)
            if count == 1:
                return r"\frac{\mathrm{d}}{\mathrm{d}" + variable + "}" + body
            return (
                r"\frac{\mathrm{d}^{" + str(count) + r"}}{\mathrm{d}"
                + variable + "^{" + str(count) + "}}" + body
            )
        total = sum(count for _, count in groups)
        parts = []
        for name, count in groups:
            piece = _symbol_latex(name)
            if count > 1:
                piece += "^{" + str(count) + "}"
            parts.append(piece)
        return (
            r"\frac{\partial^{" + str(total) + r"}}{\partial "
            + r" \partial ".join(parts) + "}" + body
        )

    def _print_Integral(self, node: Integral) -> str:
        body = self._print(node.integrand)
        variable = _symbol_latex(node.variable)
        if node.lower is None:
            return r"\int " + body + r"\,\mathrm{d}" + variable
        return (
            r"\int_{" + self._print(node.lower) + "}^{" + self._print(node.upper) + "} "
            + body + r"\,\mathrm{d}" + variable
        )

    def _print_Piecewise(self, node: Piecewise) -> str:
        rows = []
        for expression, condition in node.pairs:
            if isinstance(condition, Constant) and condition.name == "True":
                tail = r"\text{otherwise}"
            else:
                tail = r"\text{if }" + self._print(condition)
            rows.append(self._print(expression) + r" & " + tail)
        return r"\begin{cases}" + r" \\ ".join(rows) + r"\end{cases}"

    def _print_Point(self, node: Point) -> str:
        return (
            r"\left(" + self._print(node.args[0])
            + r",\ " + self._print(node.args[1]) + r"\right)"
        )

    def _print_FiniteSet(self, node: FiniteSet) -> str:
        if not node.args:
            return r"\varnothing"
        return r"\left\{" + ", ".join(self._print(item) for item in node.args) + r"\right\}"

    def _print_Pow(self, node: Pow) -> str:
        base, exponent = node.args
        if isinstance(exponent, Integer):
            if exponent.value == 1:
                return self._base_text(base)
            if exponent.value == 0:
                return "1"
        if isinstance(exponent, Rational):
            if exponent.p == 1 and exponent.q == 2:
                return r"\sqrt{" + self._print(base) + "}"
            if exponent.p == 1 and exponent.q > 2:
                return r"\sqrt[" + str(exponent.q) + "]{" + self._print(base) + "}"
            if exponent.p == -1 and exponent.q == 2:
                return self._frac("1", r"\sqrt{" + self._print(base) + "}")
            if exponent.p == -1 and exponent.q > 2:
                return self._frac("1", r"\sqrt[" + str(exponent.q) + "]{" + self._print(base) + "}")
            if exponent.p < 0:
                power_text = self._frac(str(-exponent.p), str(exponent.q))
                inner = self._base_text(base) + "^{" + power_text + "}"
                return self._frac("1", inner)
        power = self._print(exponent)
        if (
            not self.colorize
            and isinstance(base, UnaryFunction)
            and base.function_name in _FUNCTION_LATEX
        ):
            command = _FUNCTION_LATEX[base.function_name]
            return command + "^{" + power + "}" + self._delimit(base.args[0])
        return self._base_text(base) + "^{" + power + "}"

    def _div_parts(self, node: Div):
        numerator, denominator = node.args
        if isinstance(numerator, Integer) and numerator.value == 0:
            return False, "0"
        if isinstance(denominator, Integer) and denominator.value == 1:
            return self._print_term(numerator)
        if self.colorize:
            negative, numerator_text = self._print_term(numerator)
            return negative, self._frac(numerator_text, self._print(denominator))
        negative, coefficient, factors = self._coefficient_parts(numerator)
        denominator_text = None
        if isinstance(denominator, (Integer, Rational)):
            value = Fraction(denominator.value)
            if value < 0:
                negative = not negative
                value = -value
            coefficient = coefficient / value
        else:
            denominator_text = self._print(denominator)
        numerator_text = self._number_factors(coefficient.numerator, factors)
        if coefficient.denominator != 1:
            if denominator_text is None:
                body = self._frac(numerator_text, str(coefficient.denominator))
            else:
                body = self._frac(numerator_text, str(coefficient.denominator) + " " + denominator_text)
        elif denominator_text is None:
            body = numerator_text
        else:
            body = self._frac(numerator_text, denominator_text)
        return negative, body

    def _print_function(self, node: Function) -> str:
        name = node.function_name
        args = node.args
        if name == "exp":
            exponent = self._print(args[0])
            return "e" if exponent == "1" else "e^{" + exponent + "}"
        if name == "ln":
            return r"\ln" + self._delimit(args[0])
        if name == "log":
            if len(args) == 1:
                return r"\ln" + self._delimit(args[0])
            return r"\log_{" + self._print(args[1]) + "}" + self._delimit(args[0])
        if name == "abs":
            return r"\left|" + self._print(args[0]) + r"\right|"
        if name == "factorial":
            body = self._print(args[0])
            if not isinstance(args[0], Atom):
                body = self._paren(body)
            return body + "!"
        command = _FUNCTION_LATEX.get(name)
        if command is None:
            command = r"\operatorname{" + _escape_name(name) + "}"
        if len(args) == 1:
            return command + self._delimit(args[0])
        inner = ", ".join(self._print(arg) for arg in args)
        return command + r"\left(" + inner + r"\right)"

    def _base_text(self, node: Expr) -> str:
        text = self._print(node)
        if isinstance(node, (Add, Mul, Div, Pow, Derivative, Integral, Piecewise, Relational, LogicalOp, FiniteSet)):
            return self._paren(text)
        if isinstance(node, (Integer, Rational, Float)) and node.value < 0:
            return self._paren(text)
        return text

    def _factor(self, node: Expr) -> str:
        text = self._print(node)
        if isinstance(node, (Add, Piecewise)):
            return self._paren(text)
        if isinstance(node, (Integer, Rational, Float)) and node.value < 0:
            return self._paren(text)
        if not self.colorize and text.startswith("- "):
            return self._paren(text)
        return text

    def _mul_parts(self, node: Mul):
        coefficient = Fraction(1)
        numeric_nodes = []
        factors = []
        for child in node.args:
            if isinstance(child, Integer):
                coefficient *= child.value
                numeric_nodes.append(child)
            elif isinstance(child, Rational):
                coefficient *= child.value
                numeric_nodes.append(child)
            else:
                factors.append(child)
        if coefficient == 0:
            return False, "0"
        negative = coefficient < 0
        coefficient = abs(coefficient)
        coefficient_node = numeric_nodes[0] if len(numeric_nodes) == 1 else None
        parts = [self._factor(child) for child in factors]
        if coefficient.numerator != 1 or not parts:
            token = str(coefficient.numerator)
            if coefficient_node is not None:
                token = self._decorate(coefficient_node, token)
            parts.insert(0, token)
        body = " ".join(parts)
        if coefficient.denominator != 1:
            token = str(coefficient.denominator)
            if coefficient_node is not None:
                token = self._decorate(coefficient_node, token)
            body = self._frac(body, token)
        return negative, body

    def _coefficient_parts(self, node: Expr):
        coefficient = Fraction(1)
        factors = []
        for child in _factors(node):
            if isinstance(child, Integer):
                coefficient *= child.value
            elif isinstance(child, Rational):
                coefficient *= child.value
            else:
                factors.append(child)
        negative = coefficient < 0
        return negative, abs(coefficient), factors

    def _number_factors(self, number: int, factors) -> str:
        if not factors:
            return str(number)
        if len(factors) == 1 and number == 1:
            return self._print(factors[0])
        parts = []
        if number != 1:
            parts.append(str(number))
        for child in factors:
            text = self._print(child)
            if isinstance(child, Add):
                text = self._paren(text)
            parts.append(text)
        return " ".join(parts)


def latex(expr) -> str:
    """把表达式树或 SymPy 表达式转换为 LaTeX 文本。"""
    return LatexPrinter().doprint(expr)


def color_latex(expr, colors=None):
    """按节点深度着色生成 LaTeX，返回 (LaTeX, 节点信息字典)。"""
    printer = LatexPrinter(colorize=True, colors=colors)
    text = printer.doprint(expr)
    return text, printer.node_info


from expr_calculator.expr_tree.convert import as_expr
from expr_calculator.expr_tree.nodes import (
    Add,
    Atom,
    Constant,
    Derivative,
    Div,
    Eq,
    Expr,
    FiniteSet,
    Float,
    Function,
    Integer,
    Integral,
    LogicalOp,
    Mul,
    Piecewise,
    Point,
    Pow,
    Rational,
    Relational,
    Symbol,
    UnaryFunction,
    _LOGIC_LATEX,
    _RELATION_LATEX,
)
from expr_calculator.expr_tree.normalize import _factors

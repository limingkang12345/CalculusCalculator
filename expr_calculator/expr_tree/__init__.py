"""表达式树基础模块。

将 SymPy 表达式转换为按书写顺序保存子节点的树结构：

    运算节点：Add、Mul、Pow、Div、Eq、Relational
    结构节点：Derivative、Integral、Piecewise、FiniteSet
    原子节点：Integer、Rational、Float、Symbol、Constant
    函数节点：Sin、Cos、Tan、Exp、Ln、Log ...

约定：
    * 多参数节点按传入顺序保存参数，可在任意位置插入、交换、替换、删除；
    * Pow 的指数不接受负整数，构造时自动改写为 Div 分式节点；
    * Div 提供通分（common_denominator）与约分（reduce）；
    * Derivative / Integral 的变量与阶数保存在节点元数据上，定积分的上下限是子节点；
    * Piecewise 的参数按（表达式, 条件）成对保存。

用法：
    from expr_tree import from_string, Div, Symbol, Integer

    tree = from_string("1/x + 1/(x+1)")
    print(list(tree.walk("pre")))
    print(tree.latex())
    print(Div(Integer(1), Symbol("x")).add(Div(Integer(1), Symbol("y"))).reduce())"""

from __future__ import annotations

from expr_calculator.expr_tree.nodes import (
    _CONSTANT_VALUES,
    _CONSTANT_NAMES,
    Expr,
    Atom,
    Symbol,
    Integer,
    Rational,
    Float,
    Constant,
    NaryOp,
    Add,
    Mul,
    Eq,
    Pow,
    Div,
    _RELATION_SYMPY,
    _RELATION_KEYS,
    _RELATION_LATEX,
    _LOGIC_SYMPY,
    _LOGIC_KEYS,
    _LOGIC_LATEX,
    _normalize_variables,
    Derivative,
    Integral,
    Piecewise,
    Relational,
    LogicalOp,
    FiniteSet,
    Point,
    Function,
    UnaryFunction,
    _FUNCTION_REGISTRY,
    _SYMPY_REGISTRY,
    _register,
    Sin,
    Cos,
    Tan,
    Cot,
    Sec,
    Csc,
    Asin,
    Acos,
    Atan,
    Acot,
    Sinh,
    Cosh,
    Tanh,
    Exp,
    Ln,
    Abs,
    Sign,
    Factorial,
    Log,
)

from expr_calculator.expr_tree.latex import (
    _GREEK_LETTERS,
    _CONSTANT_LATEX,
    _FUNCTION_LATEX,
    _escape_name,
    _symbol_latex,
    DEFAULT_DEPTH_COLORS,
    LatexPrinter,
    latex,
    color_latex,
)

from expr_calculator.expr_tree.normalize import (
    _wrap,
    _fraction_text,
    _factors,
    _base_exponent,
    _base_key,
    _power,
    _detached,
    _fold_numbers,
    _mul_of,
    _add_of,
    _split_fraction,
    _extract_number,
    _factor_map,
    _lcm,
    _product,
    _common_denominator,
    _quotient,
)

from expr_calculator.expr_tree.convert import (
    function,
    as_expr,
    _build_mul,
    _flatten_args,
    from_sympy,
    _from_sympy,
    _strip_outer_parens,
    _find_equation_equal,
    parse_sympy,
    from_string,
)

__all__ = [
    "Expr",
    "Atom",
    "NaryOp",
    "Add",
    "Mul",
    "Pow",
    "Div",
    "Derivative",
    "Integral",
    "Piecewise",
    "Relational",
    "LogicalOp",
    "FiniteSet",
    "Point",
    "Integer",
    "Rational",
    "Float",
    "Symbol",
    "Constant",
    "Function",
    "UnaryFunction",
    "Sin",
    "Cos",
    "Tan",
    "Cot",
    "Sec",
    "Csc",
    "Asin",
    "Acos",
    "Atan",
    "Acot",
    "Sinh",
    "Cosh",
    "Tanh",
    "Exp",
    "Ln",
    "Log",
    "Abs",
    "Sign",
    "Factorial",
    "as_expr",
    "function",
    "from_sympy",
    "from_string",
    "parse_sympy",
    "Eq",
    "LatexPrinter",
    "latex",
    "color_latex",
]

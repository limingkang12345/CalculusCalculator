"""导数、积分与函数性质。"""

from sympy import (
    Eq,
    Intersection,
    Interval,
    Lambda,
    Rel,
    diff,
    idiff,
    imageset,
    integrate,
    maximum,
    minimum,
    oo,
    periodicity,
    radsimp,
    simplify,
    solve,
    solveset,
    symbols,
)
from sympy.calculus.util import function_range

from core.sympify import sympify


def derivative(f, v, n, x, fs):
    # 该函数用于计算显函数的导函数并返回Latex表达式
    # f(str):原函数(显函数)表达式
    # v(str):自变量表达式
    # n(str):求导次数
    # x(str):自变量的值（None 或空字符串表示不代入具体值）
    # fs(dict):函数列表
    # return:返回导函数表达式

    # 空字符串或 None 都视为"不代入具体值"，避免把变量替换成空符号。
    if not x:
        return radsimp(diff(sympify(f, fs), sympify(v, fs), int(n)))
    else:
        return radsimp(diff(sympify(f, fs), sympify(v, fs), int(n)).subs(sympify(v, fs), sympify(x, fs)))

def yinhanshu_derivative(f, v1, v2, n, x, fs):
    # 该函数用于计算隐函数的导函数并返回Latex表达式
    # f(str):原函数(隐函数)表达式(值等于0)
    # v1(str):自变量表达式
    # v2(str):因变量表达式
    # n(str):求导次数
    # x(str):自变量的值（None 或空字符串表示不代入具体值）
    # fs(dict):函数列表
    # return:返回导函数表达式

    # 空字符串或 None 都视为"不代入具体值"，避免把变量替换成空符号。
    if not x:
        return radsimp(idiff(sympify(f, fs), sympify(v2, fs), sympify(v1, fs), int(n)))
    else:
        return radsimp(idiff(sympify(f, fs), sympify(v2, fs), sympify(v1, fs), int(n)).subs(sympify(v1, fs), sympify(x, fs)).subs(sympify(v2, fs), \
            solve(Eq(sympify(f, fs).subs(sympify(v1, fs), sympify(x, fs)), 0), sympify(v2, fs))[0]))


# ---- 积分 ----

def integral(f, v, fs, a = None, b = None):
    # 该函数用于计算被积函数的积分并返回表达式
    # f(str):被积函数表达式
    # v(str):积分变量表达式
    # fs(dict):函数列表
    # a(str):定积分下限（None 或空字符串表示不定积分）
    # b(str):定积分上限
    # return:返回导函数表达式

    # 空字符串或 None 都视为"未指定上下限"（不定积分），避免把空串 sympify 成空符号。
    if not a and not b:
        return radsimp(integrate(sympify(f, fs), sympify(v, fs)))
    if not a or not b:
        raise ValueError("定积分需要同时提供上下限")
    return radsimp(integrate(sympify(f, fs), (sympify(v, fs), sympify(a, fs), sympify(b, fs))))


# ---- 函数性质（值域 / 单调 / 奇偶 / 周期 / 最值） ----

def frange(f, s, d, is_increase, fs):
    # 求出给定函数的值域
    # f(str):函数表达式
    # s(str):自变量符号
    # d(str):定义域
    # fs(dict):函数列表
    # return:函数值域

    return function_range(sympify(f, fs), symbols(s), domain = sympify(d, fs))

def monotonic_interval(f, s, d, is_increase, fs):
    # 求出给定函数的单调区间
    # f(str):函数表达式
    # s(str):自变量符号
    # d(str):定义域
    # is_increase(bool):是否求单调递增区间，否则为单调递减区间
    # fs(dict):函数列表
    # return:函数单调递增区间或单调递减区间

    return solveset(Rel(diff(sympify(f, fs)), 0, ">"), symbols(s), domain = sympify(d, fs)) if is_increase \
        else solveset(Rel(diff(sympify(f, fs)), 0, "<"), symbols(s), domain = sympify(d, fs))

def odd_or_even(f, s, d, arg, fs):
    # 求出给定函数的奇偶性
    # f(str):函数表达式
    # s(str):自变量符号
    # d(str):定义域
    # arg(None):占位参数
    # fs(dict):函数列表
    # return:函数奇偶性

    if Intersection(Interval.open(-oo,0),sympify(d, fs)).symmetric_difference( \
        imageset(Lambda(sympify(s, fs),-sympify(s, fs)), Intersection(Interval.open(0,oo),sympify(d, fs)))).is_empty:  # 判断定义域是否关于0对称
        if sympify(f, fs).equals(0):  # 判断f(x) = 0
            return "既奇又偶函数"
        elif sympify(f, fs).equals(-(sympify(f, fs).subs(symbols(s), -symbols(s)))):  # 判断f(x) = -f(-x)
            return "奇函数"
        elif sympify(f, fs).equals(sympify(f, fs).subs(symbols(s), -symbols(s))):  # 判断f(x) = f(-x)
            return "偶函数"
        else:
            return "非奇非偶函数"
    else:
        return "非奇非偶函数"

def period(f, s, d, arg, fs):
    # 求出给定函数的周期
    # f(str):函数表达式
    # s(str):自变量符号
    # d(str):定义域
    # arg(None):占位参数
    # fs(dict):函数列表
    # return:函数周期

    p = periodicity(sympify(f, fs), symbols(s))

    try:
        domain = sympify(d, fs)
        if domain.inf == -oo or domain.sup == oo:
            return p if p is not None else "该函数无周期"
    except Exception:
        pass
    return "该函数无周期"

def mvalues(f, s, d, is_max, fs):
    # 求出给定函数的最值
    # f(str):函数表达式
    # s(str):自变量符号
    # d(str):定义域
    # is_max(bool):是否求最大值，否则为最小值
    # fs(dict):函数列表
    # return:函数最大值或最小值

    return maximum(sympify(f, fs), symbols(s), domain = sympify(d, fs)) if is_max \
        else minimum(sympify(f, fs), symbols(s), domain = sympify(d, fs))

def get_function_attr(f, s, d, attr, fs):
    # 调用上述函数
    # f(str):函数表达式
    # s(str):自变量符号
    # d(str):定义域
    # attr(int):表示要求的函数属性种类
    # fs(dict):函数列表
    # return:返回函数属性

    attrs = [[frange, None], [monotonic_interval, True], [monotonic_interval, False], [odd_or_even, None], \
        [period, None], [mvalues, True], [mvalues, False]]

    return simplify(attrs[attr - 1][0](f, s, d, attrs[attr - 1][1], fs)) if attr != 0 else (radsimp(sympify(f, fs)), sympify(d, fs))

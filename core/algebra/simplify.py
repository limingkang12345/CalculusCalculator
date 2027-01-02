"""表达式化简与变形。"""

from sympy import (
    Eq,
    Expr,
    ImageSet,
    Lambda,
    Union,
    apart,
    cancel,
    collect,
    expand,
    expand_log,
    expand_power_exp,
    expand_trig,
    factor,
    logcombine,
    powsimp,
    radsimp,
    simplify,
    solve,
    symbols,
    trigsimp,
)

from core.sympify import sympify


def simplifies(in_expr, method, zhuyuan, huanyuan, huanyuanshi, fs):
    # 该函数用于变形表达式
    # in_expr(str):表达式
    # method(int):方法编号
    # zhuyuan(str):主元符号
    # huanyuan(str):换元符号
    # huanyuanshi(str):换元式
    # fs(dict):函数列表
    # return:变形后表达式

    expr = sympify(in_expr, fs, locals = {str(i):symbols(str(i), positive = True) for i in sympify(in_expr, fs).free_symbols})
    
    if method == 0:
        return radsimp(simplify(expr))
    elif method == 1:
        return radsimp(expand(expr))
    elif method == 2:
        return radsimp(factor(expr))
    elif method == 3:
        return radsimp(collect(expr, zhuyuan))
    elif method == 4:
        return radsimp(cancel(expr))
    elif method == 5:
        return radsimp(apart(expr))
    elif method == 6:
        return radsimp(trigsimp(expr))
    elif method == 7:
        return radsimp(expand_trig(expr))
    elif method == 8:
        return radsimp(powsimp(expr))
    elif method == 9:
        return radsimp(expand_power_exp(expr))
    elif method == 10:
        expr = sympify(in_expr, fs, locals = {str(i):symbols(str(i), positive = True) for i in sympify(in_expr, fs).free_symbols}, is_simplify = False)
        return radsimp(expand_log(expr))
    elif method == 11:
        return radsimp(logcombine(expr))
    elif method == 12:
        if not zhuyuan or not huanyuan or not huanyuanshi:
            raise ValueError("换元需要填写主元、换元符号与换元式")
        expr = sympify(in_expr, fs)
        solutions = solve(
            Eq(symbols(huanyuan, positive=True), sympify(huanyuanshi, fs)),
            symbols(zhuyuan))
        if not solutions:
            raise ValueError("换元式无解，请检查主元与换元符号")
        return radsimp(expand(expr.subs(symbols(zhuyuan), solutions[0])))


# ---- 方程、不等式、方程组与解三角形 ----

#该函数由AI生成
def _as_float(value):
    if not getattr(value, 'is_number', None):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def _radsimp_safe(expr):
    # 安全应用radsimp，处理Eq、dict等不可直接应用radsimp的对象
    if isinstance(expr, Eq):
        return Eq(radsimp(expr.lhs), radsimp(expr.rhs))
    if isinstance(expr, dict):
        return {k: _radsimp_safe(v) for k, v in expr.items()}
    try:
        return radsimp(expr)
    except Exception:
        return expr

def _expand_imageset(result):
    # 轻量后处理：仅对三角方程等产生的 ImageSet / Union 通解，
    # 将其 Lambda 体展开（如 pi*(12*_n + 1)/6 -> 2*pi*_n + pi/6），
    # 不改变数学正确性，仅提升可读性。非此类结构原样返回。
    # 注意：不等式结果中的 ImageSet 其 Lambda 体可能是 Interval 等
    # 非 Expr 对象（如 sin(x)>1/2），对其不可调用 expand，需跳过。
    if isinstance(result, ImageSet):
        lam = result.lamda
        expr = lam.expr.expand() if isinstance(lam.expr, Expr) else lam.expr
        return ImageSet(Lambda(lam.variables, expr), result.base_set)
    if isinstance(result, Union):
        return Union(*[_expand_imageset(s) for s in result.args])
    return result

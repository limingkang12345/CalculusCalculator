"""代数计算：求导、积分、函数性质、表达式变形、方程与不等式求解。

由原 functions 包的 derivative / integral / functions / simplification / solvers
合并而来；对外函数名保持不变，调用方只需把导入路径改为 core.algebra。"""

from sympy import (
    acos, apart, asin, cancel, collect, cos, diff, dsolve, Eq, expand, expand_log,
    expand_power_exp, expand_trig, Expr, factor, Function, idiff, imageset, ImageSet,
    integrate, Intersection, Interval, Lambda, latex, logcombine, maximum, minimum, oo,
    periodicity, pi, powsimp, radsimp, Rel, simplify, sin, solve, solveset, sqrt,
    symbols, trigsimp, Union
)
from sympy.abc import x
from sympy.calculus.util import function_range

from core.sympify import sympify


# ---- 求导 ----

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


# ---- 表达式变形 ----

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

def solve_fangcheng(eq, zhuyuan, domain, fs):
    # eq(sympy.core.relational.Equality):方程等式
    # zhuyuan(str):主元符号
    # domain(str):主元取值范围
    # fs(dict):函数列表
    # return(sympy.sets.sets.FiniteSet):解集

    result = _radsimp_safe(simplify(solveset(eq, symbols(zhuyuan), sympify(domain, fs))))
    return _expand_imageset(result)

def solve_weifenfangcheng(eq, zhuyuan, fs):
    # eq(sympy.core.relational.Equality):微分方程等式
    # zhuyuan(str):主元符号,默认f(x)
    # fs(dict):函数列表
    # return:解

    f = symbols("f", cls = Function)
    return _radsimp_safe(simplify(dsolve(eq, f(x))))

def solve_fangchengzu(eqs, zhuyuan, fs):
    # eq(list of sympy.core.relational.Equality):方程组等式列表
    # zhuyuan(list of Symbol):主元符号列表
    # fs(dict):函数列表
    # return:解
    
    result = solve(eqs, zhuyuan)
    if isinstance(result, list):
        return [[Eq(j[0], _radsimp_safe(simplify(j[1]))) for j in zip(zhuyuan, i)] for i in result]
    else:
        return _radsimp_safe(simplify(result))

def solve_budengshi(rel, zhuyuan, domain, fs):
    # rel(sympy.core.relational.Relational):不等式
    # zhuyuan(str):主元符号
    # domain(str):主元取值范围
    # fs(dict):函数列表
    # return(sympy.sets.sets.FiniteSet):解集

    result = _radsimp_safe(simplify(solveset(rel, symbols(zhuyuan), sympify(domain, fs))))
    return _expand_imageset(result)

def solve_budengshizu(rels, zhuyuan, fs):
    # rels(list of sympy.core.relational.Relational):不等式列表
    # zhuyuan(Symbol):主元符号
    # fs(dict):函数列表
    # return:解集

    return _radsimp_safe(simplify(solve(rels, zhuyuan)).as_set())

def solve_sanjiaoxing(angles, sides, fs):
    # 实现解三角形相关功能
    # angles(dict):已知角
    # sides(dict):已知边
    # fs(dict):函数列表
    # return(list of list of dicts): 所有解的列表，每个解为[角度字典, 边长字典]

    def get_cos(side1, side2, side3):
        # 余弦定理之边求角
        return acos((side1**2 + side2**2 - side3**2)/(2*side1*side2))

    if len(angles) == 2:
        if list(sides.keys())[0].upper() in angles.keys():
            # 已知两角和其中一角对边
            R = list(sides.values())[0] / sin(angles[list(sides.keys())[0].upper()]) / 2
            second_side = 2 * R * sin(angles[[angle for angle in angles.keys() if list(sides.keys())[0].upper() != angle][0]])
            third_angle = pi - list(angles.values())[0] - list(angles.values())[1]
            third_side = 2 * R * sin(third_angle)
            result_angles = angles.copy()
            result_angles[[angle for angle in ["A", "B", "C"] if angle not in list(angles.keys())][0]] = third_angle
            result_sides = sides.copy()
            result_sides[[angle for angle in angles.keys() if list(sides.keys())[0].upper() != angle][0].lower()] = second_side
            result_sides[[side for side in ["a", "b", "c"] if side not in result_sides.keys()][0]] = third_side
        else:
            # 已知两角和第三边
            third_angle = pi - list(angles.values())[0] - list(angles.values())[1]
            third_side = list(sides.values())[0]
            R = third_side / sin(third_angle) / 2
            result_angles = angles.copy()
            result_angles[[angle for angle in ["A", "B", "C"] if angle not in list(angles.keys())][0]] = third_angle
            result_sides = sides.copy()
            result_sides[list(angles.keys())[0].lower()] = 2 * R * sin(list(angles.values())[0])
            result_sides[list(angles.keys())[1].lower()] = 2 * R * sin(list(angles.values())[1])
        # 单个解，包装为列表的列表，并对所有值化简
        return [[{k: _radsimp_safe(simplify(v)) for k, v in result_angles.items()},
                 {k: _radsimp_safe(simplify(v)) for k, v in result_sides.items()}]]

    elif len(angles) == 1:
        if list(angles.keys())[0].lower() in sides.keys():
            # 已知两边和其中一边对角 (SSA)
            angle_name = list(angles.keys())[0]
            opposite_side = sides[angle_name.lower()]
            other_side_name = [s for s in sides.keys() if s != angle_name.lower()][0]
            other_side = sides[other_side_name]
            angle_val = list(angles.values())[0]

            sin_other = other_side * sin(angle_val) / opposite_side
            sin_value = _as_float(sin_other)
            if sin_value is not None:
                if sin_value > 1 + 1e-12:
                    return []
                if sin_value > 1:
                    sin_other = 1
                if sin_value < -1e-12:
                    return []

            other_angle1 = asin(sin_other)
            other_angle2 = pi - other_angle1

            solutions = []
            for other_angle in (other_angle1, other_angle2):
                angle_value = _as_float(other_angle)
                if angle_value is not None and (angle_value <= 0 or angle_value >= pi):
                    continue
                third_angle = pi - angle_val - other_angle
                third_value = _as_float(third_angle)
                if third_value is not None and third_value <= 0:
                    continue
                third_side = opposite_side * sin(third_angle) / sin(angle_val)

                result_angles = angles.copy()
                other_angle_name = other_side_name.upper()
                result_angles[other_angle_name] = other_angle
                third_angle_name = [n for n in ['A','B','C'] if n not in result_angles][0]
                result_angles[third_angle_name] = third_angle

                result_sides = sides.copy()
                third_side_name = [s for s in ['a','b','c'] if s not in result_sides][0]
                result_sides[third_side_name] = third_side

                solutions.append([{k: _radsimp_safe(simplify(v)) for k, v in result_angles.items()},
                                  {k: _radsimp_safe(simplify(v)) for k, v in result_sides.items()}])

            if len(solutions) == 2:
                first = _as_float(solutions[0][0][other_angle_name])
                second = _as_float(solutions[1][0][other_angle_name])
                if first is not None and second is not None and abs(first - second) < 1e-12:
                    solutions = solutions[:1]
            return solutions
        else:
            # 已知两边和夹角 (SAS)
            third_side = sqrt(list(sides.values())[0]**2 + list(sides.values())[1]**2 - 2*list(sides.values())[0]*list(sides.values())[1]*cos(list(angles.values())[0]))
            result_sides = sides.copy()
            result_sides[list(angles.keys())[0].lower()] = third_side
            result_angles = angles.copy()
            result_angles[list(sides.keys())[0].upper()] = get_cos(list(sides.values())[1], third_side, list(sides.values())[0])
            result_angles[list(sides.keys())[1].upper()] = get_cos(list(sides.values())[0], third_side, list(sides.values())[1])
            return [[{k: _radsimp_safe(simplify(v)) for k, v in result_angles.items()},
                     {k: _radsimp_safe(simplify(v)) for k, v in result_sides.items()}]]

    elif len(angles) == 0:  
        # 已知三边 (SSS)
        result_sides = sides.copy()
        a, b, c = sides["a"], sides["b"], sides["c"]
        result_angles = {"A": get_cos(b, c, a), "B": get_cos(a, c, b), "C": get_cos(a, b, c)}
        return [[{k: _radsimp_safe(simplify(v)) for k, v in result_angles.items()},
                 {k: _radsimp_safe(simplify(v)) for k, v in result_sides.items()}]]

    else:
        # AAA
        return "无解"

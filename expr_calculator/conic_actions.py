"""卡片级圆锥曲线操作：由选中的对象直接产出结果卡片。"""

from __future__ import annotations

import sympy

from expr_calculator.conic import (
    Chord,
    Conic,
    ConicError,
    Line,
    X1,
    X2,
    Y1,
    Y2,
    fixed_points_from_relation,
)
from expr_calculator.system_solver import solve_eliminated, solve_roots, solve_vieta
from expr_calculator.conic_core import (
    derive,
    extremum as extremum_kernel,
    locus as locus_kernel,
    range_of as range_of_kernel,
    reduce_by_relation,
    transform,
)
from expr_calculator.expr_tree import parse_sympy

X = sympy.Symbol("x")
Y = sympy.Symbol("y")


class ActionError(Exception):
    """该操作无法在当前选择上执行。"""


class Result:
    __slots__ = ("expression", "title", "guards", "check")

    def __init__(self, expression, title, guards=(), check=None) -> None:
        self.expression = sympy.sympify(expression)
        self.title = title
        self.guards = list(guards)
        self.check = check

    def __repr__(self) -> str:
        return "Result({}, {})".format(self.title, self.expression)


class Field:
    __slots__ = ("key", "label", "kind", "choices", "default")

    def __init__(self, key, label, kind="combo", choices=(), default=None) -> None:
        self.key = key
        self.label = label
        self.kind = kind
        self.choices = list(choices)
        self.default = default if default is not None else (
            self.choices[0] if self.choices else "")


class ActionSpec:
    __slots__ = ("key", "label", "roles", "fields", "run", "optional", "any_roles",
                 "intent", "hint", "aliases")

    def __init__(self, key, label, roles, run, fields=None, optional=(),
                 any_roles=False) -> None:
        self.key = key
        self.label = label
        self.roles = tuple(roles)
        self.run = run
        self.fields = fields
        self.optional = tuple(optional)
        self.any_roles = any_roles
        self.intent = "求量"
        self.hint = ""
        self.aliases = ()

    def build_fields(self, items):
        return list(self.fields(items)) if self.fields is not None else []


def _conic(item):
    try:
        return Conic.from_text(str(item.tree))
    except Exception as exc:
        raise ActionError("所选卡片不是圆锥曲线方程") from exc


def _line(item):
    try:
        return Line.from_text(str(item.tree))
    except Exception as exc:
        raise ActionError("所选卡片不是直线方程") from exc


def _point(item):
    tree = item.tree
    if not (hasattr(tree, "x") and hasattr(tree, "y")):
        raise ActionError("所选卡片不是点")
    return (tree.x.to_sympy(), tree.y.to_sympy())


def _expression(item):
    expression = item.tree.to_sympy()
    if isinstance(expression, sympy.Eq):
        expression = expression.lhs - expression.rhs
    return expression


def _card_label(item) -> str:
    digits = item.item_id[1:] if str(item.item_id).startswith("c") else str(item.item_id)
    text = str(item.tree)
    return "#{} {}".format(digits, text[:18])


def _coordinate(item, symbol):
    expression = item.tree.to_sympy()
    if isinstance(expression, sympy.Eq):
        if expression.lhs == symbol:
            return expression.rhs
        if expression.rhs == symbol:
            return expression.lhs
    return expression


def _free_names(items):
    symbols = set()
    for item in items:
        try:
            symbols |= sympy.sympify(item.tree.to_sympy()).free_symbols
        except Exception:
            continue
    return sorted(symbol.name for symbol in symbols)


def _parameter_field(items):
    names = _free_names(items)
    if not names:
        return []
    return [Field("parameter", "参数", "combo", names, names[0])]


def _mode_field(items):
    return [Field("mode", "目标", "combo", ["最大值", "最小值"], "最大值")]


def _guard_text(guards) -> list:
    labels = []
    for guard in guards:
        source = getattr(guard, "source", "") or ""
        kind = getattr(guard, "kind", "")
        if source == "判别式":
            label = "Δ > 0"
        elif source == "二次项系数":
            label = "二次项系数 ≠ 0"
        elif source:
            label = "{} {} 0".format(source, ">" if kind == "positive" else "≠")
        else:
            label = guard.text()
        if label not in labels:
            labels.append(label)
    return labels


def _intersection_labels(chord) -> list:
    delta = sympy.simplify(chord.delta)
    if delta.is_number:
        if delta.is_negative is True:
            return ["Δ < 0（直线与曲线没有实交点）"]
        if delta == 0:
            return ["Δ = 0（直线与曲线相切）"]
    return _guard_text(chord.guards())


def _cleared(expression):
    numerator, denominator = sympy.fraction(sympy.together(expression))
    if denominator == 1:
        return sympy.expand(expression)
    return sympy.expand(numerator)


def _numeric_equivalent(symbolic, numeric, tolerance=1e-6) -> bool:
    try:
        expected = complex(sympy.N(symbolic))
    except Exception:
        return False
    if abs(expected.imag) > 1e-7:
        return False
    scale = max(1.0, abs(numeric), abs(expected.real))
    return abs(numeric - expected.real) <= tolerance * scale


def _check_length(chord, symbolic) -> bool:
    checked = 0
    for parameters, assignment in chord.numeric_instances(2, seed=7):
        try:
            numeric = abs(complex(assignment[X2] - assignment[X1],
                                  assignment[Y2] - assignment[Y1]))
        except Exception:
            continue
        if not _numeric_equivalent(symbolic.subs(parameters), numeric):
            return False
        checked += 1
    return checked > 0


def _ratio_fields(items):
    return [
        Field("mode", "方式", "combo",
              ["伸缩（A + λ·AP）", "定比（AP : PB = μ）"], "伸缩（A + λ·AP）"),
        Field("ratio", "系数", "text", (), "1"),
    ]


def _substitute_fields(items):
    return [Field("mode", "变量映射", "combo",
                  ["x→横坐标，y→纵坐标", "交换：x→纵坐标，y→横坐标"],
                  "x→横坐标，y→纵坐标")]


def _run_point_on_curve(items, options):
    expression = items[0].tree.to_sympy()
    point = _point(items[1])
    if str(options.get("mode") or "").startswith("交换"):
        horizontal, vertical = point[1], point[0]
    else:
        horizontal, vertical = point
    table = {X: horizontal, Y: vertical}
    if isinstance(expression, sympy.Eq):
        left = sympy.expand(expression.lhs.subs(table, simultaneous=True))
        right = sympy.expand(expression.rhs.subs(table, simultaneous=True))
        result = sympy.Eq(left, right, evaluate=False)
    else:
        result = sympy.Eq(sympy.expand(expression.subs(table, simultaneous=True)),
                          0, evaluate=False)
    return [Result(result, "曲线过该点的条件")]


def _run_ratio_point(items, options):
    start = _point(items[0])
    end = _point(items[1])
    text = str(options.get("ratio") or "1").strip()
    try:
        value = sympy.sympify(text)
    except Exception as exc:
        raise ActionError("系数无法解析：{}".format(text)) from exc
    if str(options.get("mode") or "").startswith("定比"):
        total = 1 + value
        if sympy.simplify(total) == 0:
            raise ActionError("定比分母为 0：μ = -1 时分点不存在")
        point = (sympy.simplify((start[0] + value * end[0]) / total),
                 sympy.simplify((start[1] + value * end[1]) / total))
    else:
        point = (sympy.simplify(start[0] + value * (end[0] - start[0])),
                 sympy.simplify(start[1] + value * (end[1] - start[1])))
    return [
        Result(sympy.Tuple(*point), "比例点"),
        Result(sympy.Eq(X, point[0], evaluate=False), "x 坐标"),
        Result(sympy.Eq(Y, point[1], evaluate=False), "y 坐标"),
    ]


def _combination_fields(items):
    return [
        Field("alpha", "系数 α（第一张点卡）", "text", (), "1"),
        Field("beta", "系数 β（第二张点卡）", "text", (), "1"),
    ]


def _run_point_combination(items, options):
    first = _point(items[0])
    second = _point(items[1])
    try:
        alpha = sympy.sympify(str(options.get("alpha") or "1"))
        beta = sympy.sympify(str(options.get("beta") or "1"))
    except Exception as exc:
        raise ActionError("系数无法解析") from exc
    point = (sympy.simplify(alpha * first[0] + beta * second[0]),
             sympy.simplify(alpha * first[1] + beta * second[1]))
    return [
        Result(sympy.Tuple(*point), "αA + βB"),
        Result(sympy.Eq(X, point[0], evaluate=False), "x 坐标"),
        Result(sympy.Eq(Y, point[1], evaluate=False), "y 坐标"),
    ]


def _run_segment_ratio(items, options):
    first = _point(items[0])
    second = _point(items[1])
    third = _point(items[2])

    def squared(p, q):
        return sympy.simplify((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2)

    up = squared(first, second)
    down = squared(first, third)
    if sympy.simplify(down) == 0:
        raise ActionError("分母线段长度为 0，两点重合")
    ratio = sympy.sqrt(up) / sympy.sqrt(down)
    return [
        Result(sympy.simplify(ratio), "|AB| / |AC|"),
        Result(sympy.simplify(up / down), "|AB|² / |AC|²"),
    ]


def _run_split_point(items, options):
    point = _point(items[0])
    return [
        Result(sympy.Eq(X, point[0], evaluate=False), "横坐标"),
        Result(sympy.Eq(Y, point[1], evaluate=False), "纵坐标"),
    ]


def _run_polar(items, options):
    conic = _conic(items[0])
    point = _point(items[1])
    expression = derive.polar_expression(conic, point)
    if sympy.simplify(expression) == 0:
        raise ActionError("该点是曲线的中心：极线退化成恒等式，没有对应的直线")
    line = Line.from_expression(expression)
    on_curve = derive.is_on_conic(conic, point)
    checked = True
    if on_curve:
        try:
            checked = sympy.simplify(line.expression.subs({X: point[0], Y: point[1]})) == 0
        except Exception:
            checked = None
    results = [Result(sympy.Eq(_cleared(line.expression), 0, evaluate=False),
                      "切线" if on_curve else "极线（切点弦）", check=checked)]
    if not on_curve:
        try:
            index = 0
            for px, py in conic.tangent_points(point):
                if px.is_real is False or py.is_real is False:
                    continue
                index += 1
                passed = None
                try:
                    passed = sympy.simplify(
                        conic.expression.subs({X: px, Y: py}, simultaneous=True)) == 0
                except Exception:
                    passed = None
                results.append(Result(sympy.Tuple(px, py), "切点 {}".format(index),
                                      check=passed))
        except Exception:
            pass
    return results


def _run_midpoint(items, options):
    conic = _conic(items[0])
    point = _point(items[1])
    line = conic.chord_with_midpoint(point)
    chord = Chord(conic, line)
    delta = sympy.simplify(chord.delta)
    if delta.is_number and (delta == 0 or delta.is_negative is True):
        raise ActionError("该点不是曲线的内点：以它为中点的弦不存在（Δ ≤ 0）")
    guards = _guard_text(chord.guards())
    passed = None
    try:
        passed = sympy.simplify(line.expression.subs({X: point[0], Y: point[1]})) == 0
    except Exception:
        passed = None
    length = chord.length()
    return [
        Result(sympy.Eq(_cleared(line.expression), 0, evaluate=False), "中点弦所在直线",
               guards, passed),
        Result(length, "弦长 |AB|", guards, _check_length(chord, length)),
        Result(sympy.Tuple(*point), "中点 M", guards),
    ]


def _run_focal(items, options):
    conic = _conic(items[0])
    data = conic.focal_elements()
    results = []
    for index, focus in enumerate(data["foci"], 1):
        results.append(Result(sympy.Tuple(*focus), "焦点 F{}".format(index)))
    for index, line in enumerate(data["directrices"], 1):
        results.append(Result(line, "准线 {}".format(index)))
    for index, line in enumerate(data["asymptotes"], 1):
        results.append(Result(line, "渐近线 {}".format(index)))
    results.append(Result(data["e"], "离心率 e"))
    results.append(Result(data["latus_rectum"], "通径"))
    return results


def _run_radius(items, options):
    conic = _conic(items[0])
    point = _point(items[1])
    values = conic.focal_radius(point)
    titles = ["焦半径 |PF₁|", "焦半径 |PF₂|"] if len(values) == 2 else ["焦半径 |PF|"]
    return [Result(value, titles[index]) for index, value in enumerate(values)]


def _require_intersection(chord):
    delta = sympy.simplify(chord.delta)
    if delta.is_number and delta.is_negative is True:
        raise ActionError("直线与曲线没有实交点（Δ < 0），无法求弦长")


def _run_chord(items, options):
    conic = _conic(items[0])
    line = _line(items[1])
    chord = Chord(conic, line)
    _require_intersection(chord)
    name = str(chord.variable)
    guards = _intersection_labels(chord)
    length = chord.length()
    return [
        Result(length, "弦长 |AB|", guards, _check_length(chord, length)),
        Result(chord.delta, "判别式 Δ", guards),
        Result(chord.root_sum, "{0}₁+{0}₂".format(name), guards),
        Result(chord.root_product, "{0}₁{0}₂".format(name), guards),
    ]


def _run_area(items, options):
    conic = _conic(items[0])
    line = _line(items[1])
    point = _point(items[2])
    chord = Chord(conic, line)
    _require_intersection(chord)
    guards = _intersection_labels(chord)
    length = chord.length()
    return [
        Result(chord.area(point), "S △PAB", guards),
        Result(length, "弦长 |AB|", guards, _check_length(chord, length)),
    ]


def _run_family(items, options):
    first = _conic(items[0])
    second = _conic(items[1])
    lam = sympy.Symbol("lambda")
    expression = derive.combination(first, second, lam)
    return [Result(sympy.Eq(expression, 0, evaluate=False), "曲线系 F₁+λF₂")]


def _run_intersect(items, options):
    first = _conic(items[0])
    second = _conic(items[1])
    points = first.intersect(second)
    return [Result(sympy.Tuple(*point), "交点 {}".format(index))
            for index, point in enumerate(points, 1)]


def _run_parametrization(items, options):
    conic = _conic(items[0])
    data = conic.parametrization()
    px, py = data["point"]
    name = str(data["parameter"])
    return [
        Result(sympy.Eq(X, px, evaluate=False), "x({})".format(name)),
        Result(sympy.Eq(Y, py, evaluate=False), "y({})".format(name)),
    ]


def _parse_constraints(text):
    guards = []
    for piece in str(text or "").replace("；", ";").replace("，", ";").replace(",", ";").split(";"):
        piece = piece.strip()
        if not piece:
            continue
        try:
            relation = parse_sympy(piece)
        except Exception as exc:
            raise ActionError("约束无法解析：{}".format(piece)) from exc
        if not isinstance(relation, sympy.logic.boolalg.BooleanAtom) and not isinstance(
                relation, sympy.core.relational.Relational):
            raise ActionError("约束需要是等式或不等式：{}".format(piece))
        guards.append(relation)
    return guards


def _run_extremum(items, options):
    expression = _expression(items[0])
    parameter = sympy.Symbol(options.get("parameter") or "x")
    mode = "min" if options.get("mode") == "最小值" else "max"
    raw = options.get("constraints")
    guards = list(raw) if isinstance(raw, (list, tuple)) else _parse_constraints(raw)
    feasible = sympy.S.Reals
    if guards:
        try:
            feasible = range_of_kernel(parameter, guards)
        except Exception:
            feasible = sympy.S.Reals
    interval = None
    low = getattr(feasible, "inf", None)
    high = getattr(feasible, "sup", None)
    if low is not None and high is not None:
        interval = (low, high)
    try:
        outcome = extremum_kernel(expression, parameter, guards, interval, mode)
    except Exception as exc:
        raise ActionError(str(exc)) from exc
    label = "最小值" if mode == "min" else "最大值"
    results = [
        Result(outcome["value"], label),
        Result(sympy.Eq(parameter, outcome["at"][parameter], evaluate=False), "取等条件"),
    ]
    if interval is not None:
        if low != -sympy.oo:
            relation = (sympy.Gt(parameter, low) if getattr(feasible, "left_open", False)
                        else sympy.Ge(parameter, low))
            results.append(Result(relation, "参数下界"))
        if high != sympy.oo:
            relation = (sympy.Lt(parameter, high) if getattr(feasible, "right_open", False)
                        else sympy.Le(parameter, high))
            results.append(Result(relation, "参数上界"))
    return results


def _run_homogenize(items, options):
    conic = _conic(items[0])
    origin = _point(items[1])
    if derive.is_on_conic(conic, origin):
        raise ActionError("定点在曲线上：齐次化后常数项为 0，斜率关系会退化，请换一个不在曲线上的定点")
    first = sympy.Symbol("m")
    second = sympy.Symbol("n")
    shifted = transform.translate(conic.expression, origin)
    homogenized = transform.homogenize(shifted, first * X + second * Y)
    relations = transform.slope_relations(homogenized)
    return [
        Result(sympy.Eq(shifted, 0, evaluate=False), "平移到定点的方程"),
        Result(sympy.Eq(homogenized, 0, evaluate=False), "齐次化结果"),
        Result(relations["sum"], "k₁+k₂"),
        Result(relations["product"], "k₁k₂"),
    ]


def _range_fields(items):
    conic = _conic(items[0])
    line = _line(items[1])
    chord = Chord(conic, line)
    symbols = chord.A.free_symbols | chord.B.free_symbols | chord.C.free_symbols
    names = sorted(symbol.name for symbol in symbols)
    if not names:
        return []
    fields = [Field("parameter", "参数", "combo", names, names[-1])]
    for name in names[:-1]:
        fields.append(Field("value:" + name, "{} =".format(name), "text", (), "1"))
    return fields


def _interval_parts(result):
    if isinstance(result, sympy.Interval):
        return [result], [], []
    if isinstance(result, sympy.Union):
        parts, excluded, gaps = [], [], []
        for item in result.args:
            item_parts, item_excluded, item_gaps = _interval_parts(item)
            parts.extend(item_parts)
            excluded.extend(item_excluded)
            gaps.extend(item_gaps)
        ordered = sorted((part for part in parts if isinstance(part, sympy.Interval)),
                         key=lambda part: part.inf)
        for before, after in zip(ordered, ordered[1:]):
            edge = before.sup
            if edge == after.inf and edge.is_number and edge not in (sympy.oo, -sympy.oo):
                edge = sympy.simplify(edge)
                if edge not in gaps:
                    gaps.append(edge)
        return parts, excluded, gaps
    if isinstance(result, sympy.Complement):
        parts, excluded, gaps = _interval_parts(result.args[0])
        removed = result.args[1]
        if isinstance(removed, sympy.FiniteSet):
            excluded.extend(sympy.simplify(value) for value in removed.args)
        return parts, excluded, gaps
    if isinstance(result, sympy.FiniteSet):
        return [], [sympy.simplify(value) for value in result.args], []
    return [], [], []


def _bound_results(parameter, interval, results):
    if interval.inf != -sympy.oo:
        relation = (sympy.Gt(parameter, interval.inf)
                    if getattr(interval, "left_open", False)
                    else sympy.Ge(parameter, interval.inf))
        results.append(Result(relation, "下界"))
    if interval.sup != sympy.oo:
        relation = (sympy.Lt(parameter, interval.sup)
                    if getattr(interval, "right_open", False)
                    else sympy.Le(parameter, interval.sup))
        results.append(Result(relation, "上界"))


def _run_range(items, options):
    conic = _conic(items[0])
    line = _line(items[1])
    chord = Chord(conic, line)
    parameter = sympy.Symbol(options.get("parameter") or "m")
    values = {}
    for key, text in options.items():
        if not key.startswith("value:"):
            continue
        symbol = sympy.Symbol(key.split(":", 1)[1])
        try:
            values[symbol] = sympy.sympify(text)
        except Exception as exc:
            raise ActionError("取值无法解析：{}".format(text)) from exc
    try:
        result = chord.range_of(parameter, values)
    except Exception as exc:
        raise ActionError("参数范围求解失败：{}".format(exc)) from exc
    parts, excluded, gaps = _interval_parts(result)
    results = []
    for interval in parts:
        if interval.inf == interval.sup:
            results.append(Result(sympy.Eq(parameter, interval.inf, evaluate=False), "取值"))
            continue
        _bound_results(parameter, interval, results)
    seen = set()
    for point in excluded + gaps:
        if point in seen:
            continue
        seen.add(point)
        try:
            contained = result.contains(point)
        except Exception:
            contained = sympy.false
        if contained is not sympy.false and contained is not False:
            continue
        results.append(Result(sympy.Ne(parameter, point), "排除值"))
    if not results:
        if result is sympy.S.EmptySet:
            raise ActionError("不存在让直线与曲线有两个交点的参数取值")
        raise ActionError("参数在全体实数上都成立，没有可写的范围")
    return results


def _extremum_fields(items):
    fields = _parameter_field(items)
    if not fields:
        return []
    return fields + _mode_field(items) + [Field("constraints", "约束", "constraints")]


def _run_locus(items, options):
    x_card = None
    y_card = None
    rest = []
    for item in items:
        expression = item.tree.to_sympy()
        if isinstance(expression, sympy.Eq) and expression.lhs in (X, Y):
            if expression.lhs == X and x_card is None:
                x_card = item
                continue
            if expression.lhs == Y and y_card is None:
                y_card = item
                continue
        rest.append(item)
    if x_card is None or y_card is None:
        plain = [item for item in rest if not isinstance(item.tree.to_sympy(), sympy.Eq)]
        if len(plain) >= 2:
            x_card, y_card = plain[0], plain[1]
            rest = [item for item in rest if item not in (x_card, y_card)]
        else:
            raise ActionError("需要两张坐标卡：x = …、y = …，或两条参数式")
    first = _coordinate(x_card, X)
    second = _coordinate(y_card, Y)
    constraints = []
    for item in rest:
        constraint = item.tree.to_sympy()
        if isinstance(constraint, sympy.Eq):
            constraint = constraint.lhs - constraint.rhs
        constraints.append(constraint)
    symbols = set(first.free_symbols) | set(second.free_symbols)
    for constraint in constraints:
        symbols |= constraint.free_symbols
    names = sorted(symbol.name for symbol in symbols
                   if symbol not in (X, Y) and symbol.is_Symbol)
    if not names:
        raise ActionError("两条参数式里没有可消的参数")
    choice = options.get("parameter") or ""
    if choice in names and choice != "全部":
        parameters = [sympy.Symbol(choice)]
    else:
        parameters = [sympy.Symbol(name) for name in names]
    data = locus_kernel(first, second, parameters, constraints=constraints)
    results = [Result(sympy.Eq(data["expression"], 0, evaluate=False), "轨迹方程")]
    for index, point in enumerate(data.get("excluded") or [], 1):
        results.append(Result(sympy.Tuple(*point), "去掉的点 {}".format(index)))
    return results


def _locus_fields(items):
    symbols = set()
    for item in items:
        symbols |= sympy.sympify(item.tree.to_sympy()).free_symbols
    names = sorted(symbol.name for symbol in symbols
                   if symbol not in (X, Y) and symbol.is_Symbol)
    if not names:
        return []
    choices = names + ["全部"]
    default = names[0] if len(names) == 1 else "全部"
    return [Field("parameter", "参数", "combo", choices, default)]


def _relation_fields(items):
    labels = [_card_label(item) for item in items]
    return [Field("target", "化简对象", "combo", labels, labels[0])]


def _run_relation_reduce(items, options):
    labels = [_card_label(item) for item in items]
    choice = options.get("target")
    index = labels.index(choice) if choice in labels else 0
    target_item = items[index]
    relation_items = [item for position, item in enumerate(items) if position != index]
    relations = []
    for item in relation_items:
        relation = item.tree.to_sympy()
        if isinstance(relation, sympy.Eq):
            relation = relation.lhs - relation.rhs
        relations.append(relation)
    value = reduce_by_relation(_expression(target_item), relations)
    return [Result(value, "按关系化简")]


def _run_point_pair(items, options):
    first = _point(items[0])
    second = _point(items[1])
    delta_x = sympy.simplify(second[0] - first[0])
    delta_y = sympy.simplify(second[1] - first[1])
    results = [Result(sympy.sqrt(delta_x ** 2 + delta_y ** 2), "|AB|")]
    if sympy.simplify(delta_x) != 0:
        results.append(Result(sympy.simplify(delta_y / delta_x), "斜率 k"))
    results.append(Result(sympy.Eq(sympy.expand(
        (first[1] - second[1]) * X + (second[0] - first[0]) * Y
        + (first[0] * second[1] - second[0] * first[1])), 0, evaluate=False),
        "过两点的直线"))
    return results


def _run_point_line(items, options):
    point = _point(items[0])
    line = _line(items[1])
    polynomial = sympy.Poly(line.expression, X, Y)
    coefficient_x = polynomial.coeff_monomial(X)
    coefficient_y = polynomial.coeff_monomial(Y)
    constant = polynomial.coeff_monomial(1)
    squared = coefficient_x ** 2 + coefficient_y ** 2
    if sympy.simplify(squared) == 0:
        raise ActionError("直线退化，无法求垂足")
    offset = coefficient_x * point[0] + coefficient_y * point[1] + constant
    foot = (sympy.simplify(point[0] - coefficient_x * offset / squared),
            sympy.simplify(point[1] - coefficient_y * offset / squared))
    results = [
        Result(line.distance_to(point), "点到直线的距离"),
        Result(sympy.Tuple(*foot), "垂足"),
        Result(sympy.Eq(sympy.expand(coefficient_y * X - coefficient_x * Y
                                    + coefficient_x * point[1]
                                    - coefficient_y * point[0]), 0, evaluate=False),
               "垂线方程"),
        Result(sympy.Eq(sympy.expand(coefficient_x * (X - point[0])
                                    + coefficient_y * (Y - point[1])), 0,
                        evaluate=False), "平行线方程"),
    ]
    try:
        solved_y = sympy.solve(line.expression, Y)
        if solved_y:
            results.append(Result(sympy.Tuple(
                point[0], sympy.simplify(solved_y[0].subs(X, point[0]))),
                "用直线替换 y 坐标"))
    except Exception:
        pass
    try:
        solved_x = sympy.solve(line.expression, X)
        if solved_x:
            results.append(Result(sympy.Tuple(
                sympy.simplify(solved_x[0].subs(Y, point[1])), point[1]),
                "用直线替换 x 坐标"))
    except Exception:
        pass
    return results


def _run_vieta(items, options):
    conic = _conic(items[0])
    line = _line(items[1])
    target = items[2]
    chord = Chord(conic, line)
    expression = target.tree.to_sympy()
    if not (expression.free_symbols & {X1, Y1, X2, Y2}):
        raise ActionError("目标卡片不含 x₁、y₁、x₂、y₂")
    guards = _intersection_labels(chord)
    try:
        if isinstance(expression, sympy.Eq):
            numerator, _denominator = chord.relation(expression.lhs - expression.rhs)
            if numerator.is_number:
                if sympy.simplify(numerator) == 0:
                    raise ActionError("该条件在联立结果下恒成立，推不出参数关系")
                raise ActionError("该条件与联立结果矛盾：左边在联立下恒为 {}".format(
                    sympy.nsimplify(sympy.simplify(numerator))))
            result = sympy.Eq(numerator, 0, evaluate=False)
        else:
            result = chord.reduce(expression)
    except ConicError as exc:
        raise ActionError(str(exc)) from exc
    return [Result(result, "韦达代入", guards)]


def _vieta_fields(items):
    return [Field("target_mode", "结果为", "combo",
                  ["新建卡片", "覆盖目标卡片"], "新建卡片")]


def _run_expression_pair(items, options):
    first = items[0].tree.to_sympy()
    second = items[1].tree.to_sympy()
    text = str(options.get("formula") or "A+B").strip()
    try:
        template = parse_sympy(text)
    except Exception as exc:
        raise ActionError("式子无法解析：{}".format(text)) from exc
    result = sympy.sympify(template).subs(
        {sympy.Symbol("A"): first, sympy.Symbol("B"): second}, simultaneous=True)
    return [Result(result, "组合结果")]


def _expression_pair_fields(items):
    return [Field("formula", "式子（A 为第一张，B 为第二张）", "text", (), "A+B")]


def _fixed_point_fields(items):
    try:
        line = _line(items[0])
        names = sorted(symbol.name for symbol in line.parameters())
    except Exception:
        names = []
    if not names:
        return []
    fields = [Field("parameter", "参数", "combo", names, names[0]),
              Field("solved", "求解参数", "combo", names + ["（不指定）"],
                    names[1] if len(names) > 1 else names[0])]
    return fields


def _run_fixed_point(items, options):
    line = _line(items[0])
    relation = items[1].tree.to_sympy()
    if isinstance(relation, sympy.Eq):
        relation = relation.lhs - relation.rhs
    name = str(options.get("parameter") or "").strip()
    if not name:
        raise ActionError("请选择直线中的参数")
    solved_name = str(options.get("solved") or "").strip()
    solved = None if not solved_name or solved_name.startswith("（") else sympy.Symbol(solved_name)
    results = []
    for entry in fixed_points_from_relation(line, relation, sympy.Symbol(name), solved):
        results.append(Result(sympy.Tuple(*entry["point"]), "定点"))
        if entry.get("line") is not None:
            results.append(Result(sympy.Eq(entry["line"], 0, evaluate=False), "分支直线"))
    if not results:
        raise ActionError("当前参数关系下没有找到定点")
    return results


def _default_solve_names(symbols):
    if len(symbols) <= 2:
        return list(symbols)
    preferred = [name for name in ("x", "y") if name in symbols]
    return preferred if len(preferred) == 2 else list(symbols)[:2]


def _line_intersection(equations, names):
    if sorted(names) != ["x", "y"]:
        return None
    linear = []
    for equation in equations:
        expression = (equation.lhs - equation.rhs if isinstance(equation, sympy.Eq)
                      else equation)
        try:
            polynomial = sympy.Poly(sympy.expand(expression), X, Y)
        except sympy.PolynomialError:
            return None
        if polynomial.total_degree() != 1:
            return None
        linear.append(expression)
    try:
        solutions = sympy.solve(linear, [X, Y], dict=True)
    except Exception:
        return None
    if len(solutions) != 1 or X not in solutions[0] or Y not in solutions[0]:
        return None
    return (sympy.simplify(solutions[0][X]), sympy.simplify(solutions[0][Y]))


def _system_fields(items):
    names = sorted({symbol.name
                    for item in items[:2]
                    for symbol in sympy.sympify(item.tree.to_sympy()).free_symbols})
    modes = ["直接求解", "应用韦达定理"]
    if not names:
        return [Field("mode", "方式", "combo", modes, modes[0])]
    choices = names + ["全部"]
    default = _default_solve_names(names)
    return [Field("mode", "方式", "combo", modes, modes[0]),
            Field("variables", "求解变量（可多选）", "multi", choices, default)]


def _run_system(items, options):
    equations = [item.tree.to_sympy() for item in items[:2]]
    mode = str(options.get("mode") or "直接求解")
    selected = options.get("variables")
    if isinstance(selected, str):
        selected = [selected]
    names = [str(name).strip() for name in (selected or []) if str(name).strip()]
    symbols = sorted({symbol.name
                      for equation in equations
                      for symbol in sympy.sympify(equation).free_symbols},
                     key=str)
    if not symbols:
        raise ActionError("方程里没有可求解的变量")
    if mode.startswith("应用韦达"):
        name = names[0] if len(names) == 1 else ""
        if not name or name == "全部" or name not in symbols:
            raise ActionError("应用韦达定理需要指定一个主变量")
        rows = solve_vieta(equations, name)
        return [Result(expression, title) for expression, title in rows]
    if not names or "全部" in names:
        names = _default_solve_names(symbols)
    else:
        names = [name for name in names if name in symbols]
    if not names:
        raise ActionError("请选择要求解的变量")
    results = []
    if len(names) == 2:
        point = _line_intersection(equations, sorted(names))
        if point is not None:
            results.append(Result(sympy.Tuple(*point), "交点"))
    try:
        rows = solve_roots(equations, names)
    except Exception as exc:
        rows = None
        if len(names) == 1 and len(equations) >= 2:
            rows = solve_eliminated(equations, names[0])
        if not rows:
            raise ActionError(str(exc)) from exc
    results.extend(Result(expression, title) for expression, title in rows)
    return results



ACTIONS = {
    "split_point": ActionSpec("split_point", "拆出坐标", ("point",), _run_split_point),
    "ratio_point": ActionSpec("ratio_point", "按比例取点", ("point", "point"),
                              _run_ratio_point, _ratio_fields),
    "segment_ratio": ActionSpec("segment_ratio", "线段比值", ("point", "point", "point"),
                                _run_segment_ratio),
    "point_combination": ActionSpec("point_combination", "点的线性组合",
                                    ("point", "point"), _run_point_combination,
                                    _combination_fields),
    "point_on_curve": ActionSpec("point_on_curve", "把点代入曲线方程", ("curve", "point"),
                                 _run_point_on_curve, _substitute_fields),
    "point_pair": ActionSpec("point_pair", "两点关系", ("point", "point"),
                             _run_point_pair),
    "point_line": ActionSpec("point_line", "点与直线", ("point", "line"),
                             _run_point_line),
    "expression_pair": ActionSpec("expression_pair", "组合表达式", ("expression", "expression"),
                                  _run_expression_pair, _expression_pair_fields),
    "vieta": ActionSpec("vieta", "韦达代入", ("curve", "line", "expression"),
                        _run_vieta, _vieta_fields),
    "fixed": ActionSpec("fixed", "含参定点", ("line", "expression"),
                        _run_fixed_point, _fixed_point_fields),
    "system": ActionSpec("system", "联立方程", ("expression", "expression"),
                         _run_system, _system_fields, any_roles=True),
    "polar": ActionSpec("polar", "极线 / 切线", ("curve", "point"), _run_polar),
    "midpoint_chord": ActionSpec("midpoint_chord", "中点弦", ("curve", "point"),
                                 _run_midpoint),
    "focal": ActionSpec("focal", "焦点与准线", ("curve",), _run_focal),
    "focal_radius": ActionSpec("focal_radius", "焦半径", ("curve", "point"),
                               _run_radius),
    "chord": ActionSpec("chord", "弦长与判别式", ("curve", "line"), _run_chord),
    "area": ActionSpec("area", "三角形面积", ("curve", "line", "point"), _run_area),
    "family": ActionSpec("family", "二次曲线系", ("curve", "curve"), _run_family),
    "intersect": ActionSpec("intersect", "两曲线交点", ("curve", "curve"),
                            _run_intersect),
    "parametrization": ActionSpec("parametrization", "参数方程", ("curve",),
                                  _run_parametrization),
    "extremum": ActionSpec("extremum", "求最值 / 值域", ("expression",), _run_extremum,
                           _extremum_fields),
    "locus": ActionSpec("locus", "轨迹方程", ("expression", "expression"), _run_locus,
                        _locus_fields, optional=("expression",), any_roles=True),
    "relation_reduce": ActionSpec("relation_reduce", "按关系化简", ("expression", "expression"),
                                  _run_relation_reduce, _relation_fields, any_roles=True),
    "homogenize": ActionSpec("homogenize", "平移齐次化", ("curve", "point"),
                             _run_homogenize),
    "range": ActionSpec("range", "参数范围", ("curve", "line"), _run_range,
                        _range_fields),
}


INTENT_ORDER = ("求量", "造关系", "造对象", "判定")

_META = {
    "polar": ("求量", "过该点作曲线的极线；点在曲线上时就是切线", ("切点弦", "polar")),
    "midpoint_chord": ("求量", "以该点为中点的弦所在直线，附弦长", ("点差法", "中点")),
    "focal": ("求量", "焦点、准线、渐近线、离心率与通径", ("通径", "准线", "离心率", "渐近线")),
    "focal_radius": ("求量", "点到两个焦点的距离", ("焦半径",)),
    "chord": ("求量", "直线截曲线的弦长、判别式与两根和积", ("弦长", "判别式", "韦达")),
    "area": ("求量", "以弦为底、该点为顶点的三角形面积", ("面积", "三角形")),
    "point_pair": ("求量", "两点距离、斜率与过两点的直线", ("距离", "斜率", "直线方程")),
    "point_line": ("求量", "点到直线的距离、垂足、垂线、平行线与坐标替换",
                   ("垂足", "投影", "平行线", "距离")),
    "segment_ratio": ("求量", "|AB|/|AC| 及其平方比，适合面积比与分比", ("比例", "分比")),
    "parametrization": ("造对象", "把曲线写成参数方程", ("参数方程",)),
    "intersect": ("造对象", "两条曲线的公共点", ("交点", "公共点")),
    "split_point": ("造对象", "把点拆成 x=… 与 y=… 两张卡", ("坐标",)),
    "ratio_point": ("造对象", "按 A + λ·AP 或定比 AP:PB 取点", ("定比分点", "伸缩", "向量")),
    "point_combination": ("造对象", "两点的线性组合 αA + βB", ("向量和", "中点", "线性组合")),
    "point_on_curve": ("造关系", "把点的坐标代进曲线方程，得到关系式", ("代入", "过点")),
    "vieta": ("造关系", "用韦达关系消去目标卡里的 x₁、y₁、x₂、y₂", ("韦达", "两根和", "x1+x2")),
    "expression_pair": ("造关系", "按含 A、B 的公式组合两张表达式卡", ("组合", "四则")),
    "relation_reduce": ("造关系", "在给定关系下化简表达式", ("化简", "取余", "关系")),
    "family": ("造关系", "两曲线的曲线系 F₁+λF₂", ("曲线系", "λ")),
    "homogenize": ("造关系", "平移齐次化，得到 k₁+k₂ 与 k₁k₂", ("齐次化", "化 1 法")),
    "system": ("造关系", "联立两条方程，直接求解或应用韦达定理", ("联立", "方程组", "韦达")),
    "extremum": ("判定", "含参表达式的最大值或最小值，可加约束", ("最值", "值域")),
    "range": ("判定", "直线与曲线有交点时参数的取值范围", ("范围", "参数范围")),
    "locus": ("判定", "由参数式消参得到轨迹方程", ("轨迹",)),
    "fixed": ("判定", "含参直线族恒过的定点", ("定点", "定点直线")),
}

for _key, (_intent, _hint, _aliases) in _META.items():
    if _key in ACTIONS:
        ACTIONS[_key].intent = _intent
        ACTIONS[_key].hint = _hint
        ACTIONS[_key].aliases = tuple(_aliases)

CONIC_KEYS = ("split_point", "ratio_point", "segment_ratio", "point_combination",
              "point_on_curve", "point_pair", "point_line", "expression_pair", "vieta",
              "fixed", "system", "polar", "midpoint_chord", "focal", "focal_radius", "chord", "area",
              "family", "intersect", "parametrization", "extremum", "locus",
              "homogenize", "range", "relation_reduce")
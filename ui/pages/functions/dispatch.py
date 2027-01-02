"""几何对象与计算操作的参数解析与调度。"""


def need(value, label):
    """取值缺失时抛出带名称的错误。"""

    if value is None:
        raise ValueError(tr("functions", "未找到") + label)
    return value


def plane_module():
    from core import geometry as planes
    return planes


def solid_module():
    from core import geometry as solids
    return solids


def resolve_args(params, values, lookup):
    """把行的取值按角色解析为实参。

    数量行只用于展开行数，不作为实参；含 {} 的参数行从当前位置一直取到末尾。
    """

    args = []
    index = 0
    for field in params:
        role = field[2]
        if role == QUANTITY:
            index += 1
            continue
        if "{}" in field[0]:
            for value in values[index:]:
                args.append(resolve_one(role, value, lookup))
            index = len(values)
            continue
        args.append(resolve_one(role, values[index], lookup))
        index += 1
    return args


def resolve_one(role, value, lookup):
    """解析单个取值：表达式原样返回，整数转 int，对象按名称查找。"""

    if role == VALUE:
        return value
    if role == INTEGER:
        return int(value)
    label = tr("functions", ROLE_CATEGORY[role]) + " '" + str(value) + "'"
    return need(lookup(role, value), label)


def build_geometry(dim, obj_type, method_title, values, fs, lookup):
    """按创建方式构造几何对象，返回 (类别, 对象)。"""

    params, category, func_name = geometry_method(dim, obj_type, method_title)

    if func_name == "perpendicular_bisector":
        seg = need(lookup(SEGMENT, values[0]), tr("functions", "线段") + " '" + values[0] + "'")
        return category, plane_module().perpendicular_bisector(seg.points[0], seg.points[1])

    if func_name == "perpendicular_line_from_point":
        pt = need(lookup(POINT, values[0]), tr("functions", "点") + " '" + values[0] + "'")
        line = need(lookup(LINE, values[1]), tr("functions", "直线") + " '" + values[1] + "'")
        solids = solid_module()
        return category, solids.create_line3d(pt, solids.perpendicular_foot_to_line_3d(pt, line))

    if func_name == "create_polygon":
        return category, plane_module().create_polygon(resolve_args(params, values, lookup))

    args = resolve_args(params, values, lookup)
    module = plane_module() if dim == "plane" else solid_module()
    func = getattr(module, func_name)
    if func_name in _NEEDS_FS:
        return category, func(*args, fs)
    return category, func(*args)


def geometry_method(dim, obj_type, method_title):
    """查表取出某创建方式的参数表、结果类别与构造函数名。"""

    methods = GEOMETRY[dim].get(obj_type)
    if not methods:
        raise ValueError(tr("functions", "未知几何对象类型：") + str(obj_type))
    for method in methods:
        if method[0] == method_title:
            return method[1], method[2], method[3]
    raise ValueError(tr("functions", "未知创建方式：") + str(method_title))


def describe(obj):
    """几何对象的可读描述：点给坐标、线段给端点，其余给方程。"""

    if hasattr(obj, "equation"):
        try:
            return str(obj.equation())
        except Exception:
            pass
    if hasattr(obj, "x") and hasattr(obj, "y"):
        if hasattr(obj, "z"):
            return "({}, {}, {})".format(obj.x, obj.y, obj.z)
        return "({}, {})".format(obj.x, obj.y)
    points = getattr(obj, "points", None)
    if points is not None and len(points) == 2:
        return describe(points[0]) + " " + describe(points[1])
    return str(obj)


# ==================== 几何计算 ====================

def line_points(line):
    """取直线的两个端点（求距离、夹角一类运算需要点而不是直线）。"""

    return line.points[0], line.points[1]


def plane_op(key, args, fs):
    """执行平面几何运算：args 已按行角色解析为几何对象或表达式字符串。"""

    from core import geometry as planes
    from sympy import radsimp, simplify

    if key == "circle_center":
        circle = args[0]
        return (radsimp(circle.center.x), radsimp(circle.center.y))
    if key == "circle_radius":
        return radsimp(args[0].radius)
    if key == "circle_area":
        return radsimp(args[0].area)
    if key == "circle_circumference":
        return radsimp(args[0].circumference)
    if key == "circle_intersection":
        points = args[0].intersection(args[1])
        return [(radsimp(pt.x), radsimp(pt.y)) for pt in points] or tr("functions", "两圆不相交")
    if key == "circle_tangent_lines":
        lines = args[1].tangent_lines(args[0])
        return [simplify(line.equation()) for line in lines] or tr("functions", "无切线")
    if key in _TRIANGLE_OPS:
        return getattr(planes, key)(*args[0].vertices)
    if key in ("collinear_check", "polygon_area_func", "polygon_perimeter_func"):
        return getattr(planes, key)(args)
    if key in _LINE_PAIR_OPS:
        return getattr(planes, key)(*line_points(args[0]), *line_points(args[1]))
    if key in _LINE_POINT_OPS:
        return getattr(planes, key)(args[0], *line_points(args[1]))
    if key in _FS_OPS:
        return getattr(planes, key)(*args, fs)
    return getattr(planes, key)(*args)


def solid_op(key, args, fs):
    """执行立体几何运算：args 已按行角色解析为几何对象或表达式字符串。"""

    from core import geometry as solids

    if key == "are_coplanar":
        return solids.are_coplanar(args)
    return getattr(solids, key)(*args)


def compute_geometry(dim, obj_type, op_title, args, fs):
    """按维度分派到平面 / 立体几何的运算。"""

    operations = OPS[dim].get(obj_type)
    if not operations:
        raise ValueError(tr("functions", "未知几何对象类型：") + str(obj_type))
    for operation in operations:
        if operation[0] == op_title:
            return (plane_op if dim == "plane" else solid_op)(operation[1], args, fs)
    raise ValueError(tr("functions", "未知计算方式：") + str(op_title))


def op_params(dim, obj_type, op_title):
    """取某运算的参数行定义。"""

    for operation in OPS[dim].get(obj_type, []):
        if operation[0] == op_title:
            return operation[2]
    raise ValueError(tr("functions", "未知计算方式：") + str(op_title))


def join_label(prefix, name):
    """拼接分量标签：无前缀时即分量名。"""

    if prefix and name:
        return "{}: {}".format(prefix, name)
    return prefix or name or ""


def result_candidates(value):
    """把计算结果拆成可单独保存的表达式分量列表 [(分量名, Expr)]。"""

    if value is None:
        return []
    from sympy import Basic, Expr, Eq as SymEq, FiniteSet, MatrixBase, Tuple as SymTuple
    from core.sympify import sympify

    found = []

    def add(label, item):
        if isinstance(item, Expr):
            found.append((label, item))

    def visit(item, label):
        if item is None or isinstance(item, bool):
            return
        if isinstance(item, Expr):
            add(label, item)
            return
        if isinstance(item, SymEq):
            visit(item.rhs, join_label(label, str(item.lhs)))
            return
        if isinstance(item, dict):
            for key, sub in item.items():
                visit(sub, join_label(label, str(key)))
            return
        if isinstance(item, FiniteSet):
            items = list(item)
            for sub in items:
                visit(sub, label if len(items) == 1 else "")
            return
        if isinstance(item, MatrixBase):
            for i, sub in enumerate(list(item)):
                visit(sub, join_label(label, str(i + 1)))
            return
        if hasattr(item, "x") and hasattr(item, "y"):
            axes = ["x", "y"] + (["z"] if hasattr(item, "z") else [])
            for axis in axes:
                visit(getattr(item, axis), join_label(label, axis))
            return
        if isinstance(item, (list, tuple, SymTuple)):
            items = list(item)
            if len(items) == 1 and isinstance(items[0], (list, tuple, SymTuple, dict)):
                visit(items[0], label)
                return
            if len(items) in (2, 3) and all(isinstance(sub, Expr) for sub in items):
                for axis, sub in zip(["x", "y", "z"], items):
                    visit(sub, join_label(label, axis))
                return
            for i, sub in enumerate(items):
                if isinstance(sub, SymEq):
                    visit(sub.rhs, join_label(label, str(sub.lhs)))
                else:
                    visit(sub, join_label(label, str(i + 1)))
            return
        if isinstance(item, Basic):
            return
        try:
            expr = sympify(str(item))
        except Exception:
            return
        add(label, expr)

    visit(value, "")
    return found


from ui.pages.functions.specs import (
    GEOMETRY,
    INTEGER,
    LINE,
    OPS,
    POINT,
    QUANTITY,
    ROLE_CATEGORY,
    SEGMENT,
    VALUE,
    _FS_OPS,
    _LINE_PAIR_OPS,
    _LINE_POINT_OPS,
    _NEEDS_FS,
    _TRIANGLE_OPS,
    tr,
)

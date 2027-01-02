"""功能集成页的类型配置与输入行规格。"""

from PySide6.QtCore import QCoreApplication


tr = QCoreApplication.translate


CALC_FUNCTION_NAMES = [
    "计算", "求导", "积分", "解方程", "解不等式", "解方程组", "解不等式组",
    "平面计算", "立体计算", "变形", "解三角形"
]

DEF_TYPE_NAMES = [
    "函数", "集合", "向量", "平面几何", "立体几何"
]

CALC_GEO_INDEX = {7: "plane", 8: "solid"}
CALC_TRANSFORM_INDEX = 9
CALC_TRIANGLE_INDEX = 10

# 解三角形的条件类型（下标与「解三角形」标签页一致）
TRIANGLE_PARTS = ["未选择", "角A", "角B", "角C", "边a", "边b", "边c"]
TRIANGLE_KEYS = ["", "A", "B", "C", "a", "b", "c"]

# 定义区 / 计算区 / 绘图区的初始宽度权重
AREA_WEIGHTS = (0.32, 0.31, 0.37)

# 绘图区模式（.ui 中只有前两项，函数模式运行时补齐；追加在末尾以兼容旧存档）
DRAW_MODE_NAMES = ["平面几何模式", "立体几何模式", "函数模式"]
DRAW_FUNC_INDEX = 2

# 计算区「最近结果」保留条数与类型置前的条数
RECENT_RESULT_LIMIT = 8
RECENT_TYPE_LIMIT = 3

# 与「计算」标签页一致：计算引擎与变形方法

CALC_ENGINE_NAMES = [
    "Python内置引擎", "Mpmath高精度引擎", "Sympy符号引擎", "Latex代码生成引擎"
]

TRANSFORM_NAMES = [
    "通用化简(simplify)", "展开(expand)", "因式分解(factor)", "主元(collect)",
    "通分(cancel)", "分离(apart)", "三角变换(trigsimp)", "三角展开(expand_trig)",
    "指数合并(powsimp)", "指数展开(expand_power_exp)", "对数展开(expand_log)",
    "对数合并(logcombine)", "换元",
]

# 需要额外参数的下标：主元(collect)、换元
TRANSFORM_PIVOT = 3
TRANSFORM_SUBST = 12

VALUE = "value"
SELECT = "select"
QUANTITY = "quantity"
POINT = "point"
LINE = "line"
SEGMENT = "segment"
TRIANGLE = "triangle"
CIRCLE = "circle"
PLANE = "plane"
INTEGER = "integer"

ROLE_CATEGORY = {
    POINT: "点",
    LINE: "直线",
    SEGMENT: "线段",
    TRIANGLE: "三角形",
    CIRCLE: "圆",
    PLANE: "平面",
}

CATEGORY_ROLE = {category: role for role, category in ROLE_CATEGORY.items()}

NAME_PREFIX = {
    "点": "p",
    "直线": "l",
    "线段": "s",
    "三角形": "t",
    "圆": "c",
    "多边形": "poly",
    "平面": "pl",
}


# ==================== 几何定义规格 ====================

PLANE_GEOMETRY = {
    "点": [
        ("按坐标创建", [("x坐标", "0", VALUE), ("y坐标", "0", VALUE)], "点", "create_point"),
    ],
    "直线": [
        ("两点创建", [("点1名称", "", POINT), ("点2名称", "", POINT)], "直线", "create_line"),
        ("线段的垂直平分线", [("线段名称", "", SEGMENT)], "直线", "perpendicular_bisector"),
        ("过点作平行线", [("直线名称", "", LINE), ("点名称", "", POINT)], "直线", "line_parallel_through_point"),
        ("过点作垂线", [("直线名称", "", LINE), ("点名称", "", POINT)], "直线", "line_perpendicular_through_point"),
        ("两直线的角平分线", [("直线1名称", "", LINE), ("直线2名称", "", LINE)], "直线", "angle_bisector_line"),
        ("角的平分线", [("点1名称", "", POINT), ("顶点名称", "", POINT), ("点3名称", "", POINT)], "直线", "angle_bisector"),
        ("三角形的高线", [("三角形名称", "", TRIANGLE), ("顶点索引", "0", INTEGER)], "直线", "triangle_altitude"),
    ],
    "线段": [
        ("两点创建", [("点1名称", "", POINT), ("点2名称", "", POINT)], "线段", "segment_from_points"),
        ("三角形的中线", [("三角形名称", "", TRIANGLE), ("顶点索引", "0", INTEGER)], "线段", "triangle_median"),
        ("三角形的中位线", [("三角形名称", "", TRIANGLE)], "线段", "triangle_midsegment"),
    ],
    "三角形": [
        ("三点创建", [("点1名称", "", POINT), ("点2名称", "", POINT), ("点3名称", "", POINT)], "三角形", "create_triangle"),
    ],
    "多边形": [
        ("顶点依次创建", [("顶点数", 3, QUANTITY), ("顶点{}名称", "", POINT)], "多边形", "create_polygon"),
    ],
    "圆": [
        ("圆心与半径", [("圆心名称", "", POINT), ("半径", "1", VALUE)], "圆", "create_circle"),
        ("三点定圆", [("点1名称", "", POINT), ("点2名称", "", POINT), ("点3名称", "", POINT)], "圆", "create_circle_three_points"),
        ("以两点为直径", [("点1名称", "", POINT), ("点2名称", "", POINT)], "圆", "circle_with_diameter"),
        ("圆心与圆上一点", [("圆心名称", "", POINT), ("圆上点名称", "", POINT)], "圆", "circle_by_center_and_point"),
        ("三角形的内切圆", [("三角形名称", "", TRIANGLE)], "圆", "triangle_incircle"),
        ("三角形的旁切圆", [("三角形名称", "", TRIANGLE), ("顶点索引", "0", INTEGER)], "圆", "triangle_excircle"),
    ],
}

SOLID_GEOMETRY = {
    "点": [
        ("按坐标创建", [("x坐标", "0", VALUE), ("y坐标", "0", VALUE), ("z坐标", "0", VALUE)], "点", "create_point3d"),
        ("点到平面的垂足", [("点名称", "", POINT), ("平面名称", "", PLANE)], "点", "perpendicular_foot_to_plane"),
        ("点到直线的垂足", [("点名称", "", POINT), ("直线名称", "", LINE)], "点", "perpendicular_foot_to_line_3d"),
    ],
    "直线": [
        ("两点创建", [("点1名称", "", POINT), ("点2名称", "", POINT)], "直线", "create_line3d"),
        ("过点作平行线", [("直线名称", "", LINE), ("点名称", "", POINT)], "直线", "line_parallel_through_point_3d"),
        ("过点作已知直线的垂线", [("点名称", "", POINT), ("直线名称", "", LINE)], "直线", "perpendicular_line_from_point"),
        ("过点作平面的垂线", [("平面名称", "", PLANE), ("点名称", "", POINT)], "直线", "line_perpendicular_to_plane_through_point"),
    ],
    "平面": [
        ("三点创建", [("点1名称", "", POINT), ("点2名称", "", POINT), ("点3名称", "", POINT)], "平面", "create_plane_three_points"),
        ("一点与法向量", [("点名称", "", POINT), ("法向量x", "1", VALUE), ("法向量y", "1", VALUE), ("法向量z", "1", VALUE)], "平面", "create_plane_point_normal"),
        ("过直线与点", [("直线名称", "", LINE), ("点名称", "", POINT)], "平面", "plane_through_line_and_point"),
        ("过两条直线", [("直线1名称", "", LINE), ("直线2名称", "", LINE)], "平面", "plane_through_two_lines"),
        ("过点作平行平面", [("平面名称", "", PLANE), ("点名称", "", POINT)], "平面", "plane_parallel_through_point"),
        ("过点作垂直于直线的平面", [("直线名称", "", LINE), ("点名称", "", POINT)], "平面", "plane_perpendicular_to_line_through_point"),
    ],
    "线段": [
        ("两点创建", [("点1名称", "", POINT), ("点2名称", "", POINT)], "线段", "segment3d_from_points"),
    ],
}

GEOMETRY = {"plane": PLANE_GEOMETRY, "solid": SOLID_GEOMETRY}

_NEEDS_FS = {"create_point", "create_circle", "create_point3d", "create_plane_point_normal"}


# ==================== 几何计算规格 ====================
# 与「平面计算」「立体计算」标签页一致：每个运算为 (运算名称, 计算键, 参数行)

PLANE_OPS = {
    "点": [
        ("两点距离", "point_distance", [("点1名称", "", POINT), ("点2名称", "", POINT)]),
        ("中点坐标", "midpoint", [("点1名称", "", POINT), ("点2名称", "", POINT)]),
        ("共线判断", "collinear_check", [("点数", 3, QUANTITY), ("点{}名称", "", POINT)]),
        ("平移点", "translate_point", [("点名称", "", POINT), ("x位移", "0", VALUE), ("y位移", "0", VALUE)]),
        ("绕定点旋转", "rotate_point", [("点名称", "", POINT), ("旋转角", "0", VALUE), ("旋转中心名称", "", POINT)]),
        ("点关于直线反射", "reflect_point", [("点名称", "", POINT), ("直线名称", "", LINE)]),
    ],
    "直线": [
        ("直线方程", "line_equation", [("点1名称", "", POINT), ("点2名称", "", POINT)]),
        ("直线斜率", "line_slope", [("点1名称", "", POINT), ("点2名称", "", POINT)]),
        ("两直线交点", "line_intersection", [("直线1名称", "", LINE), ("直线2名称", "", LINE)]),
        ("点到直线距离", "point_to_line_distance", [("点名称", "", POINT), ("直线名称", "", LINE)]),
        ("两直线夹角", "angle_between_lines", [("直线1名称", "", LINE), ("直线2名称", "", LINE)]),
        ("平行判断", "parallel_check", [("直线1名称", "", LINE), ("直线2名称", "", LINE)]),
        ("垂直判断", "perpendicular_check", [("直线1名称", "", LINE), ("直线2名称", "", LINE)]),
    ],
    "圆": [
        ("圆心坐标", "circle_center", [("圆名称", "", CIRCLE)]),
        ("半径", "circle_radius", [("圆名称", "", CIRCLE)]),
        ("面积", "circle_area", [("圆名称", "", CIRCLE)]),
        ("周长", "circle_circumference", [("圆名称", "", CIRCLE)]),
        ("两圆交点", "circle_intersection", [("圆1名称", "", CIRCLE), ("圆2名称", "", CIRCLE)]),
        ("切线方程", "circle_tangent_lines", [("点名称", "", POINT), ("圆名称", "", CIRCLE)]),
    ],
    "三角形": [
        ("面积", "triangle_area", [("三角形名称", "", TRIANGLE)]),
        ("周长", "triangle_perimeter", [("三角形名称", "", TRIANGLE)]),
        ("外心", "triangle_circumcenter", [("三角形名称", "", TRIANGLE)]),
        ("外接圆半径", "triangle_circumradius", [("三角形名称", "", TRIANGLE)]),
        ("内心", "triangle_incenter", [("三角形名称", "", TRIANGLE)]),
        ("内切圆半径", "triangle_inradius", [("三角形名称", "", TRIANGLE)]),
        ("重心", "triangle_centroid", [("三角形名称", "", TRIANGLE)]),
        ("垂心", "triangle_orthocenter", [("三角形名称", "", TRIANGLE)]),
        ("直角三角形判断", "triangle_is_right", [("三角形名称", "", TRIANGLE)]),
        ("等腰三角形判断", "triangle_is_isosceles", [("三角形名称", "", TRIANGLE)]),
        ("等边三角形判断", "triangle_is_equilateral", [("三角形名称", "", TRIANGLE)]),
    ],
    "多边形": [
        ("面积", "polygon_area_func", [("顶点数", 3, QUANTITY), ("顶点{}名称", "", POINT)]),
        ("周长", "polygon_perimeter_func", [("顶点数", 3, QUANTITY), ("顶点{}名称", "", POINT)]),
    ],
}

SOLID_OPS = {
    "点": [
        ("两点距离", "point3d_distance", [("点1名称", "", POINT), ("点2名称", "", POINT)]),
        ("中点坐标", "point3d_midpoint", [("点1名称", "", POINT), ("点2名称", "", POINT)]),
        ("点到平面距离", "point3d_to_plane_distance", [("点名称", "", POINT), ("平面名称", "", PLANE)]),
        ("点到直线距离", "point3d_to_line_distance", [("点名称", "", POINT), ("直线名称", "", LINE)]),
        ("点在平面上的投影", "point3d_projection_on_plane", [("点名称", "", POINT), ("平面名称", "", PLANE)]),
        ("点在直线上的投影", "point3d_projection_on_line", [("点名称", "", POINT), ("直线名称", "", LINE)]),
        ("共面判断", "are_coplanar", [("点数", 4, QUANTITY), ("点{}名称", "", POINT)]),
        ("四面体体积", "tetrahedron_volume",
         [("点1名称", "", POINT), ("点2名称", "", POINT), ("点3名称", "", POINT), ("点4名称", "", POINT)]),
    ],
    "直线": [
        ("方向向量", "line3d_direction", [("直线名称", "", LINE)]),
        ("两直线交点", "line3d_intersection", [("直线1名称", "", LINE), ("直线2名称", "", LINE)]),
        ("两直线夹角", "line3d_angle", [("直线1名称", "", LINE), ("直线2名称", "", LINE)]),
        ("平行判断", "line3d_parallel_check", [("直线1名称", "", LINE), ("直线2名称", "", LINE)]),
        ("垂直判断", "line3d_perpendicular_check", [("直线1名称", "", LINE), ("直线2名称", "", LINE)]),
        ("在平面上的投影", "line3d_projection_on_plane", [("直线名称", "", LINE), ("平面名称", "", PLANE)]),
        ("与平面的夹角", "line_plane_angle", [("直线名称", "", LINE), ("平面名称", "", PLANE)]),
    ],
    "平面": [
        ("三点求平面方程", "plane_equation_from_points",
         [("点1名称", "", POINT), ("点2名称", "", POINT), ("点3名称", "", POINT)]),
        ("法向量", "plane_normal_vector", [("平面名称", "", PLANE)]),
        ("两平面夹角", "plane_angle_between", [("平面1名称", "", PLANE), ("平面2名称", "", PLANE)]),
        ("两平面交线", "plane_intersection", [("平面1名称", "", PLANE), ("平面2名称", "", PLANE)]),
        ("平行判断", "plane_parallel_check", [("平面1名称", "", PLANE), ("平面2名称", "", PLANE)]),
        ("垂直判断", "plane_perpendicular_check", [("平面1名称", "", PLANE), ("平面2名称", "", PLANE)]),
        ("与直线的交点", "plane_line_intersection", [("平面名称", "", PLANE), ("直线名称", "", LINE)]),
    ],
}

OPS = {"plane": PLANE_OPS, "solid": SOLID_OPS}

# 参数中的直线需要展开为两端点的运算
_LINE_PAIR_OPS = {"line_intersection", "angle_between_lines", "parallel_check", "perpendicular_check"}
_LINE_POINT_OPS = {"point_to_line_distance", "reflect_point"}

# 以三角形三个顶点为实参的运算
_TRIANGLE_OPS = {
    "triangle_area", "triangle_perimeter", "triangle_circumcenter", "triangle_circumradius",
    "triangle_incenter", "triangle_inradius", "triangle_centroid", "triangle_orthocenter",
    "triangle_is_right", "triangle_is_isosceles", "triangle_is_equilateral",
}

# 需要额外传入函数列表（fs）的运算
_FS_OPS = {"translate_point", "rotate_point"}


class _Spec:
    """输入表的一种类型。

    rows(values): 依当前取值生成行定义 [(标题, 默认值, 角色)]
    selects: 作为缓存分组键的行号（下拉框所在行）
    dim: 平面 / 立体几何的维度，非几何类型为 None
    store: 对象取值存放的字典
    name_default(seed): 名称行的默认值，None 表示取行定义中的固定默认值
    group: 下拉框分组名，同组相邻显示，不同组之间插入分隔线
    """

    def __init__(self, title, rows, store = None, selects = (), dim = None,
                 name_default = None, group = ""):
        self.title = title
        self.rows = rows if callable(rows) else (lambda values: rows)
        self.store = store if store is not None else {}
        self.selects = tuple(selects)
        self.dim = dim
        self.name_default = name_default
        self.group = group


def group_rows(fixed, member, count_row = 0):
    """生成"固定行 + 成员行按数量重复"的行定义函数（方程组 / 不等式组）。"""

    def rows(values):
        default = field_text(fixed[count_row])
        count = int_value(values[count_row], default) if values else int_value(default)
        result = list(fixed)
        for i in range(max(1, count)):
            result += [(tr("functions", field[0]).format(i + 1), field[1], field[2]) for field in member]
        return result

    return rows


def geometry_rows(dim, values):
    """平面 / 立体几何的行：名称、对象类型、创建方式，其后为该创建方式的参数。

    名称行的默认值由 _Spec.name_default 依所选对象类型生成，故此处留空。
    """

    table = GEOMETRY[dim]
    types = list(table)
    obj_type = values[1] if values and values[1] in table else types[0]
    methods = table[obj_type]
    titles = [method[0] for method in methods]
    method_title = values[2] if values and values[2] in titles else titles[0]
    params = next(method[1] for method in methods if method[0] == method_title)

    rows = [
        ("名称", "", VALUE),
        ("几何对象类型", types, SELECT),
        ("创建方式", titles, SELECT),
    ]
    return rows + expand_rows(params, values, len(rows))


def expand_rows(params, values, offset):
    """展开某个创建方式 / 运算的参数行：含 {} 的变长行按数量行的取值重复。"""

    count = 3
    for i, field in enumerate(params):
        row = offset + i
        if field[2] == QUANTITY and values and len(values) > row:
            count = max(3, int_value(values[row], field[1]))

    rows = []
    for field in params:
        if "{}" in field[0]:
            rows += [(tr("functions", field[0]).format(i + 1), field[1], field[2]) for i in range(count)]
        else:
            rows.append(field)
    return rows


def geometry_op_rows(dim, values):
    """平面 / 立体几何计算的行：对象类型、计算方式，其后为该运算的参数。"""

    table = OPS[dim]
    types = list(table)
    obj_type = values[0] if values and values[0] in table else types[0]
    operations = table[obj_type]
    titles = [operation[0] for operation in operations]
    op_title = values[1] if values and values[1] in titles else titles[0]
    params = next(operation[2] for operation in operations if operation[0] == op_title)

    rows = [
        ("几何对象类型", types, SELECT),
        ("计算方式", titles, SELECT),
    ]
    return rows + expand_rows(params, values, len(rows))


def triangle_rows():
    """解三角形的输入行：三组「条件类型 + 条件值」。"""

    rows = []
    for i in (1, 2, 3):
        rows.append((tr("functions", "条件{}类型").format(i), TRIANGLE_PARTS, SELECT))
        rows.append((tr("functions", "条件{}值").format(i), "", VALUE))
    return rows


def calc_rows(values):
    """代数式计算的行：计算引擎、表达式，Mpmath 引擎另有精度。"""

    engine = values[0] if values and values[0] in CALC_ENGINE_NAMES else CALC_ENGINE_NAMES[0]
    rows = [
        ("计算引擎", CALC_ENGINE_NAMES, SELECT),
        ("表达式", "", VALUE),
    ]
    if engine == CALC_ENGINE_NAMES[1]:
        rows.append(("精度", "16", VALUE))
    return rows


def transform_rows(values):
    """代数式变形的行：变形方法、表达式，主元 / 换元按方法追加。"""

    method = values[0] if values and values[0] in TRANSFORM_NAMES else TRANSFORM_NAMES[0]
    rows = [
        ("变形方法", TRANSFORM_NAMES, SELECT),
        ("表达式", "", VALUE),
    ]
    if method == TRANSFORM_NAMES[TRANSFORM_PIVOT]:
        rows.append(("主元符号", "x", VALUE))
    elif method == TRANSFORM_NAMES[TRANSFORM_SUBST]:
        rows += [("主元符号", "x", VALUE), ("换元符号", "t", VALUE), ("换元表达式", "x+1", VALUE)]
    return rows


from ui.pages.functions.table import field_text, int_value

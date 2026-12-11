"""几何计算与绘图：平面几何、立体几何，以及 2D / 3D 的 matplotlib 绘图。

由原 functions 包的 planes / solids / paint2D / paint3D 合并而来；对外函数名不变，
调用方只需把导入路径改为 core.geometry。绘图模块的私有辅助函数按 2D / 3D 加了后缀，
避免同名覆盖。"""

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Arc as MplArc, Circle as MplCircle
from mpl_toolkits.mplot3d import art3d, Axes3D
from sympy import (
    Abs, acos, asin, atan, atan2, Circle, cos, Eq, expand, latex, Line, Line3D, Matrix,
    N, oo, pi, Plane, Point, Point3D, Polygon, radsimp, Ray, Ray3D, Segment, Segment3D,
    simplify, sin, sqrt, Symbol, symbols, tan, Triangle
)
from sympy.geometry.line import LinearEntity3D

from core.sympify import sympify


# ---- 平面几何 ----

# ============================================================
# 几何对象创建
# ============================================================

def create_point(x, y, fs):
    """创建点对象
    x(str): 点的x坐标
    y(str): 点的y坐标
    fs(dict): 函数列表
    return: sympy Point 对象
    """
    return Point(sympify(x, fs), sympify(y, fs))


def create_line(pt1, pt2):
    """通过两点创建直线
    pt1(Point): 点1
    pt2(Point): 点2
    return: sympy Line 对象
    """
    return Line(pt1, pt2)


def create_circle(center, radius, fs):
    """通过圆心和半径创建圆
    center(Point): 圆心
    radius(str): 半径
    fs(dict): 函数列表
    return: sympy Circle 对象
    """
    return Circle(center, sympify(radius, fs))


def create_circle_three_points(p1, p2, p3):
    """通过三点创建圆（外接圆）
    p1,p2,p3(Point): 三个点
    return: sympy Circle 对象
    """
    return Circle(p1, p2, p3)


def create_triangle(p1, p2, p3):
    """通过三点创建三角形
    p1,p2,p3(Point): 顶点
    return: sympy Triangle 对象
    """
    return Triangle(p1, p2, p3)


def create_polygon(points):
    """通过顶点列表创建多边形
    points(list of Point): 顶点列表
    return: sympy Polygon 对象
    """
    return Polygon(*points)


# ============================================================
# 点相关运算
# ============================================================

def point_distance(pt1, pt2):
    """计算两点之间的距离
    pt1,pt2(Point): 点
    return: 距离
    """
    return radsimp(pt1.distance(pt2))


def midpoint(pt1, pt2):
    """计算两点中点坐标
    pt1,pt2(Point): 点
    return: (x, y) 元组
    """
    mp = pt1.midpoint(pt2)
    return (radsimp(mp.x), radsimp(mp.y))


def collinear_check(points):
    """判断多点是否共线
    points(list of Point): 点列表
    return: bool
    """
    return Point.is_collinear(*points)


def translate_point(pt, dx, dy, fs):
    """平移点
    pt(Point): 原始点
    dx(str): x方向平移量
    dy(str): y方向平移量
    fs(dict): 函数列表
    return: (x', y') 元组
    """
    vx = sympify(dx, fs)
    vy = sympify(dy, fs)
    new_pt = pt.translate(vx, vy)
    return (radsimp(new_pt.x), radsimp(new_pt.y))


def rotate_point(pt, angle, center, fs):
    """绕定点旋转点
    pt(Point): 原始点
    angle(str): 旋转角度（弧度）
    center(Point): 旋转中心
    fs(dict): 函数列表
    return: (x', y') 元组
    """
    theta = sympify(angle, fs)
    c = center if center else Point(0, 0)
    new_pt = pt.rotate(theta, c)
    return (radsimp(new_pt.x), radsimp(new_pt.y))


def reflect_point(pt, line_pt1, line_pt2):
    """点关于直线的反射
    pt(Point): 原始点
    line_pt1,line_pt2(Point): 直线上的两点
    return: (x', y') 元组
    """
    line = Line(line_pt1, line_pt2)
    new_pt = pt.reflect(line)
    return (radsimp(new_pt.x), radsimp(new_pt.y))


# ============================================================
# 线相关运算
# ============================================================

def line_equation(pt1, pt2):
    """求经过两点的直线方程
    pt1,pt2(Point): 点
    return: 直线方程
    """
    l = Line(pt1, pt2)
    return simplify(l.equation())


def line_slope(pt1, pt2):
    """求直线斜率
    pt1,pt2(Point): 点
    return: 斜率（垂直线返回oo）
    """
    l = Line(pt1, pt2)
    return radsimp(l.slope)


def line_intersection(p1, p2, q1, q2):
    """求两直线的交点
    p1,p2(Point): 第一条直线上的两点
    q1,q2(Point): 第二条直线上的两点
    return: (x, y) 元组或"平行/重合"
    """
    l1 = Line(p1, p2)
    l2 = Line(q1, q2)
    inter = l1.intersection(l2)
    if not inter:
        return "两直线平行"
    if len(inter) > 1:
        return "两直线重合"
    pt = inter[0]
    return (radsimp(pt.x), radsimp(pt.y))


def point_to_line_distance(pt, line_pt1, line_pt2):
    """求点到直线的距离
    pt(Point): 点
    line_pt1,line_pt2(Point): 直线上两点
    return: 距离
    """
    l = Line(line_pt1, line_pt2)
    return radsimp(pt.distance(l))


def angle_between_lines(p1, p2, q1, q2):
    """求两直线的夹角（锐角，弧度）
    p1,p2(Point): 第一条直线上的两点
    q1,q2(Point): 第二条直线上的两点
    return: 夹角（弧度）
    """
    l1 = Line(p1, p2)
    l2 = Line(q1, q2)
    return radsimp(l1.angle_between(l2))


def parallel_check(p1, p2, q1, q2):
    """判断两直线是否平行
    p1,p2(Point): 第一条直线上的两点
    q1,q2(Point): 第二条直线上的两点
    return: bool
    """
    l1 = Line(p1, p2)
    l2 = Line(q1, q2)
    return l1.is_parallel(l2)


def perpendicular_check(p1, p2, q1, q2):
    """判断两直线是否垂直
    p1,p2(Point): 第一条直线上的两点
    q1,q2(Point): 第二条直线上的两点
    return: bool
    """
    l1 = Line(p1, p2)
    l2 = Line(q1, q2)
    return l1.is_perpendicular(l2)


# ============================================================
# 圆相关运算
# ============================================================

def circle_center(center, radius, fs):
    """求圆的圆心
    center(Point): 圆心
    radius(str): 半径
    fs(dict): 函数列表
    return: (x, y) 元组
    """
    c = Circle(center, sympify(radius, fs))
    return (radsimp(c.center.x), radsimp(c.center.y))


def circle_radius(center, radius, fs):
    """求圆的半径
    center(Point): 圆心
    radius(str): 半径
    fs(dict): 函数列表
    return: 半径
    """
    c = Circle(center, sympify(radius, fs))
    return radsimp(c.radius)


def circle_area_func(center, radius, fs):
    """求圆的面积
    center(Point): 圆心
    radius(str): 半径
    fs(dict): 函数列表
    return: 面积
    """
    c = Circle(center, sympify(radius, fs))
    return radsimp(c.area)


def circle_circumference(center, radius, fs):
    """求圆的周长
    center(Point): 圆心
    radius(str): 半径
    fs(dict): 函数列表
    return: 周长
    """
    c = Circle(center, sympify(radius, fs))
    return radsimp(c.circumference)


def circle_intersection(center1, radius1, center2, radius2, fs):
    """求两圆的交点
    center1,center2(Point): 圆心
    radius1,radius2(str): 半径
    fs(dict): 函数列表
    return: 交点列表
    """
    c1 = Circle(center1, sympify(radius1, fs))
    c2 = Circle(center2, sympify(radius2, fs))
    inter = c1.intersection(c2)
    result = []
    for pt in inter:
        result.append((radsimp(pt.x), radsimp(pt.y)))
    if not result:
        return "两圆不相交"
    return result


def circle_tangent_lines(center, radius, point, fs):
    """求圆外一点到圆的切线方程
    center(Point): 圆心
    radius(str): 半径
    point(Point): 圆外点
    fs(dict): 函数列表
    return: 切线方程列表
    """
    c = Circle(center, sympify(radius, fs))
    tangents = c.tangent_lines(point)
    result = []
    for line in tangents:
        eq = line.equation()
        result.append(simplify(eq))
    return result if result else "无切线"


# ============================================================
# 三角形相关运算
# ============================================================

def _triangle(p1, p2, p3):
    """构造三角形对象；三点共线时 SymPy 会把 Triangle 降级为 Segment2D。

    退化三角形没有外心/内心/垂心等属性，此处显式拒绝并给出明确原因，
    避免调用方访问属性时抛 AttributeError。
    """
    tri = Triangle(p1, p2, p3)
    if not isinstance(tri, Triangle):
        raise ValueError("三点共线，无法构成三角形")
    return tri


def triangle_area(p1, p2, p3):
    """求三角形面积
    p1,p2,p3(Point): 顶点
    return: 面积
    """
    return radsimp(_triangle(p1, p2, p3).area)


def triangle_perimeter(p1, p2, p3):
    """求三角形周长
    p1,p2,p3(Point): 顶点
    return: 周长
    """
    return radsimp(_triangle(p1, p2, p3).perimeter)


def triangle_circumcenter(p1, p2, p3):
    """求三角形外心（外接圆圆心）
    p1,p2,p3(Point): 顶点
    return: (x, y) 元组
    """
    tri = _triangle(p1, p2, p3)
    c = tri.circumcircle
    return (radsimp(c.center.x), radsimp(c.center.y))


def triangle_circumradius(p1, p2, p3):
    """求三角形外接圆半径
    p1,p2,p3(Point): 顶点
    return: 半径
    """
    tri = _triangle(p1, p2, p3)
    return radsimp(tri.circumcircle.radius)


def triangle_incenter(p1, p2, p3):
    """求三角形内心（内切圆圆心）
    p1,p2,p3(Point): 顶点
    return: (x, y) 元组
    """
    tri = _triangle(p1, p2, p3)
    i = tri.incenter
    return (radsimp(i.x), radsimp(i.y))


def triangle_inradius(p1, p2, p3):
    """求三角形内切圆半径
    p1,p2,p3(Point): 顶点
    return: 半径
    """
    return radsimp(_triangle(p1, p2, p3).inradius)


def triangle_centroid(p1, p2, p3):
    """求三角形重心
    p1,p2,p3(Point): 顶点
    return: (x, y) 元组
    """
    ct = _triangle(p1, p2, p3).centroid
    return (radsimp(ct.x), radsimp(ct.y))


def triangle_orthocenter(p1, p2, p3):
    """求三角形垂心
    p1,p2,p3(Point): 顶点
    return: (x, y) 元组
    """
    o = _triangle(p1, p2, p3).orthocenter
    return (radsimp(o.x), radsimp(o.y))


def triangle_is_right(p1, p2, p3):
    """判断三角形是否为直角三角形
    p1,p2,p3(Point): 顶点
    return: bool
    """
    return _triangle(p1, p2, p3).is_right()


def triangle_is_isosceles(p1, p2, p3):
    """判断三角形是否为等腰三角形
    p1,p2,p3(Point): 顶点
    return: bool
    """
    return _triangle(p1, p2, p3).is_isosceles()


def triangle_is_equilateral(p1, p2, p3):
    """判断三角形是否为等边三角形
    p1,p2,p3(Point): 顶点
    return: bool
    """
    return _triangle(p1, p2, p3).is_equilateral()


# ============================================================
# 多边形相关运算
# ============================================================

def polygon_area_func(points):
    """求多边形面积
    points(list of Point): 顶点列表
    return: 面积
    """
    return radsimp(Polygon(*points).area)


def polygon_perimeter_func(points):
    """求多边形周长
    points(list of Point): 顶点列表
    return: 周长
    """
    poly = Polygon(*points)
    sides = poly.sides
    perimeter = sum(s.length for s in sides)
    return radsimp(perimeter)


# ============================================================
# 综合几何分析
# ============================================================

def triangle_analysis(p1, p2, p3):
    """三角形综合分析，返回各类心坐标和基本属性
    p1,p2,p3(Point): 顶点
    return: dict，包含面积、周长、各种心
    """
    tri = Triangle(p1, p2, p3)
    cc = tri.circumcircle
    result = {
        "面积": radsimp(tri.area),
        "周长": radsimp(tri.perimeter),
        "外心": (radsimp(cc.center.x), radsimp(cc.center.y)),
        "外接圆半径": radsimp(cc.radius),
        "内心": (radsimp(tri.incenter.x), radsimp(tri.incenter.y)),
        "内切圆半径": radsimp(tri.inradius),
        "重心": (radsimp(tri.centroid.x), radsimp(tri.centroid.y)),
        "垂心": (radsimp(tri.orthocenter.x), radsimp(tri.orthocenter.y)),
        "直角三角形": tri.is_right(),
        "等腰三角形": tri.is_isosceles(),
        "等边三角形": tri.is_equilateral(),
    }
    return result


# ============================================================
# 几何构造（通过点线面的位置关系创建新对象）
# ============================================================

def circle_with_diameter(p1, p2):
    """以两点为直径端点构造圆
    p1,p2(Point): 直径的两个端点
    return: Circle 对象
    """
    center = p1.midpoint(p2)
    radius = p1.distance(p2) / 2
    return Circle(center, radius)


def circle_by_center_and_point(center, pt):
    """以圆心和圆上一点构造圆
    center(Point): 圆心
    pt(Point): 圆上一点
    return: Circle 对象
    """
    return Circle(center, center.distance(pt))


def perpendicular_bisector(p1, p2):
    """求线段的中垂线
    p1,p2(Point): 线段端点
    return: Line 对象
    """
    mid = p1.midpoint(p2)
    # 方向向量为 p1->p2 的法向量（旋转90°）
    dx = p2.x - p1.x
    dy = p2.y - p1.y
    # (dx, dy) 的法向量为 (-dy, dx)
    direction = Point(-dy, dx)
    other = Point(mid.x - dy, mid.y + dx)  # 中垂线上另一点
    return Line(mid, other)


def line_parallel_through_point(line, pt):
    """过一点作已知直线的平行线
    line(Line): 已知直线
    pt(Point): 目标点
    return: Line 对象
    """
    d = line.direction
    other = Point(pt.x + d.x, pt.y + d.y)
    return Line(pt, other)


def line_perpendicular_through_point(line, pt):
    """过一点作已知直线的垂线
    line(Line): 已知直线
    pt(Point): 目标点
    return: Line 对象
    """
    d = line.direction
    # 垂直方向向量为 (-dy, dx)
    other = Point(pt.x - d.y, pt.y + d.x)
    return Line(pt, other)


def angle_bisector_line(l1, l2):
    """求两相交直线的角平分线（锐角方向）
    l1,l2(Line): 两条相交直线
    return: Line 对象 或 描述信息
    """
    inter = l1.intersection(l2)
    if not inter:
        return "两直线平行，无角平分线"
    if len(inter) > 1:
        return "两直线重合"
    intersection_pt = inter[0]

    # 取两直线上的方向点（距离交点单位长度）
    d1 = l1.direction
    d2 = l2.direction
    mag1 = sqrt(d1.x**2 + d1.y**2)
    mag2 = sqrt(d2.x**2 + d2.y**2)

    # 单位方向向量
    u1 = Point(d1.x / mag1, d1.y / mag1)
    u2 = Point(d2.x / mag2, d2.y / mag2)

    # 角平分线方向 = u1 + u2（菱形对角线方向）
    bisector_dir = Point(u1.x + u2.x, u1.y + u2.y)
    bisector_mag = sqrt(bisector_dir.x**2 + bisector_dir.y**2)

    if bisector_mag < 1e-12:
        # 反向平分线
        bisector_dir = Point(u1.x - u2.x, u1.y - u2.y)
    else:
        bisector_dir = Point(bisector_dir.x / bisector_mag, bisector_dir.y / bisector_mag)

    other_pt = Point(intersection_pt.x + bisector_dir.x,
                     intersection_pt.y + bisector_dir.y)
    return Line(intersection_pt, other_pt)


def angle_bisector(p1, p2, p3):
    """求角 p1-p2-p3 的角平分线（p2 为顶点）
    p1,p2,p3(Point): 角的三点
    return: Line 对象
    """
    l1 = Line(p2, p1)
    l2 = Line(p2, p3)
    return angle_bisector_line(l1, l2)


def triangle_median(tri, vertex_label):
    """求三角形的中线（顶点到对边中点）
    tri(Triangle): 三角形
    vertex_label(int): 顶点索引（0,1,2）
    return: Segment 对象
    """
    verts = tri.vertices
    v = verts[vertex_label]
    # 对边两端点
    other = [verts[i] for i in range(3) if i != vertex_label]
    mid_opp = other[0].midpoint(other[1])
    return Segment(v, mid_opp)


def triangle_altitude(tri, vertex_label):
    """求三角形的高线（过顶点作对边的垂线）
    tri(Triangle): 三角形
    vertex_label(int): 顶点索引（0,1,2）
    return: Line 对象
    """
    verts = tri.vertices
    v = verts[vertex_label]
    # 对边
    other = [verts[i] for i in range(3) if i != vertex_label]
    opposite_side = Line(other[0], other[1])
    return line_perpendicular_through_point(opposite_side, v)


def triangle_midsegment(tri):
    """求三角形的中位线（连接两边中点的线段）
    tri(Triangle): 三角形
    return: Segment 对象
    """
    verts = tri.vertices
    mid01 = verts[0].midpoint(verts[1])
    mid02 = verts[0].midpoint(verts[2])
    return Segment(mid01, mid02)


def triangle_incircle(tri):
    """求三角形的内切圆
    tri(Triangle): 三角形
    return: Circle 对象
    """
    return Circle(tri.incenter, tri.inradius)


def triangle_excircle(tri, vertex_label):
    """求三角形的旁切圆（与某边及另外两边的延长线相切）
    tri(Triangle): 三角形
    vertex_label(int): 顶点索引（0,1,2），该顶点所对的边为切边
    return: Circle 对象
    """
    from sympy import Point as SymPoint
    verts = tri.vertices
    a, b, c = verts
    # 三边长度
    side_a = b.distance(c)  # a 对边
    side_b = a.distance(c)  # b 对边
    side_c = a.distance(b)  # c 对边

    # 旁心坐标计算公式（与 vertex_label 相对的边）
    if vertex_label == 0:
        # 与顶点A相对的边为a，旁切圆与边a及ba、ca延长线相切
        excenter = SymPoint(
            (-side_a * a.x + side_b * b.x + side_c * c.x) / (-side_a + side_b + side_c),
            (-side_a * a.y + side_b * b.y + side_c * c.y) / (-side_a + side_b + side_c),
        )
        # 半径 = 面积 / (半周长 - a)
        s = (side_a + side_b + side_c) / 2
        exradius = tri.area / (s - side_a)
    elif vertex_label == 1:
        # 与顶点B相对的边为b
        excenter = SymPoint(
            (side_a * a.x - side_b * b.x + side_c * c.x) / (side_a - side_b + side_c),
            (side_a * a.y - side_b * b.y + side_c * c.y) / (side_a - side_b + side_c),
        )
        s = (side_a + side_b + side_c) / 2
        exradius = tri.area / (s - side_b)
    else:
        # 与顶点C相对的边为c
        excenter = SymPoint(
            (side_a * a.x + side_b * b.x - side_c * c.x) / (side_a + side_b - side_c),
            (side_a * a.y + side_b * b.y - side_c * c.y) / (side_a + side_b - side_c),
        )
        s = (side_a + side_b + side_c) / 2
        exradius = tri.area / (s - side_c)

    return Circle(excenter, exradius)


def segment_from_points(p1, p2):
    """通过两点构造线段
    p1,p2(Point): 端点
    return: Segment 对象
    """
    return Segment(p1, p2)


# ============================================================
# 坐标转换与向量运算（平面几何辅助）
# ============================================================

def vector_from_points(pt1, pt2):
    """计算两点间的向量
    pt1(Point): 起点
    pt2(Point): 终点
    return: (dx, dy) 元组
    """
    return (radsimp(pt2.x - pt1.x), radsimp(pt2.y - pt1.y))


def vector_length(dx, dy, fs):
    """计算向量的模
    dx(str): x分量
    dy(str): y分量
    fs(dict): 函数列表
    return: 模长
    """
    vx = sympify(dx, fs)
    vy = sympify(dy, fs)
    return radsimp(sqrt(vx**2 + vy**2))


def vector_dot(v1_dx, v1_dy, v2_dx, v2_dy, fs):
    """计算两向量的点积
    v1_dx,v1_dy(str): 向量1的分量
    v2_dx,v2_dy(str): 向量2的分量
    fs(dict): 函数列表
    return: 点积
    """
    a1 = sympify(v1_dx, fs)
    a2 = sympify(v1_dy, fs)
    b1 = sympify(v2_dx, fs)
    b2 = sympify(v2_dy, fs)
    return radsimp(a1 * b1 + a2 * b2)


def vector_angle(v1_dx, v1_dy, v2_dx, v2_dy, fs):
    """计算两向量的夹角（弧度）
    v1_dx,v1_dy(str): 向量1的分量
    v2_dx,v2_dy(str): 向量2的分量
    fs(dict): 函数列表
    return: 夹角（弧度）
    """
    a1 = sympify(v1_dx, fs)
    a2 = sympify(v1_dy, fs)
    b1 = sympify(v2_dx, fs)
    b2 = sympify(v2_dy, fs)
    dot = a1 * b1 + a2 * b2
    mag1 = sqrt(a1**2 + a2**2)
    mag2 = sqrt(b1**2 + b2**2)
    if mag1.is_zero or mag2.is_zero:
        raise ValueError("零向量没有方向，无法求夹角")
    return radsimp(acos(dot / (mag1 * mag2)))


def area_by_coordinates(x1, y1, x2, y2, x3, y3, fs):
    """通过坐标字符串计算三角形面积（行列式法）
    x1,y1,x2,y2,x3,y3(str): 三个顶点的坐标
    fs(dict): 函数列表
    return: 面积
    """
    p1 = Point(sympify(x1, fs), sympify(y1, fs))
    p2 = Point(sympify(x2, fs), sympify(y2, fs))
    p3 = Point(sympify(x3, fs), sympify(y3, fs))
    return triangle_area(p1, p2, p3)


# ============================================================
# 辅助函数（内部使用）
# ============================================================

def _parse_point(pt_str, fs):
    """将 "x,y" 格式的字符串解析为 sympy Point 对象
    pt_str(str): 点坐标字符串
    fs(dict): 函数列表
    return: sympy Point
    """
    parts = pt_str.split(',')
    if len(parts) != 2:
        raise ValueError(f"点坐标格式错误，应为'x,y'，但收到'{pt_str}'")
    return Point(sympify(parts[0].strip(), fs), sympify(parts[1].strip(), fs))


# ============================================================
# 主调用接口（UI 使用，参数仍为字符串）
# ============================================================

# 平面几何功能列表，用于 UI 选择
planes_operation_list = [
    "两点距离",
    "中点坐标",
    "共线判断",
    "直线方程",
    "直线斜率",
    "直线交点",
    "点到直线距离",
    "两直线夹角",
    "平行判断",
    "垂直判断",
    "圆的面积",
    "圆的周长",
    "两圆交点",
    "圆切线方程",
    "三角形面积",
    "三角形周长",
    "三角形外心",
    "三角形内心",
    "三角形重心",
    "三角形垂心",
    "三角形分析",
    "多边形面积",
    "多边形周长",
    "平移变换",
    "旋转变换",
    "反射变换",
    "两点向量",
    "向量模",
    "向量点积",
    "向量夹角",
]


def get_planes_result(op_index, params, fs):
    """统一调度接口，根据操作类型调用对应函数
    op_index(int): 操作索引，对应 planes_operation_list
    params(list of str): 参数列表
    fs(dict): 函数列表
    return: 计算结果
    """
    try:
        # 内部将字符串参数转为 Point 对象，再调用核心函数
        pt = lambda i: _parse_point(params[i], fs)  # 快捷转换
        pts_list = lambda i: [_parse_point(p.strip(), fs) for p in params[i].split(';') if p.strip()]

        if op_index == 0:     # 两点距离
            return point_distance(pt(0), pt(1))
        elif op_index == 1:   # 中点坐标
            return midpoint(pt(0), pt(1))
        elif op_index == 2:   # 共线判断
            return collinear_check(pts_list(0))
        elif op_index == 3:   # 直线方程
            return line_equation(pt(0), pt(1))
        elif op_index == 4:   # 直线斜率
            return line_slope(pt(0), pt(1))
        elif op_index == 5:   # 直线交点
            return line_intersection(pt(0), pt(1), pt(2), pt(3))
        elif op_index == 6:   # 点到直线距离
            return point_to_line_distance(pt(0), pt(1), pt(2))
        elif op_index == 7:   # 两直线夹角
            return angle_between_lines(pt(0), pt(1), pt(2), pt(3))
        elif op_index == 8:   # 平行判断
            return parallel_check(pt(0), pt(1), pt(2), pt(3))
        elif op_index == 9:   # 垂直判断
            return perpendicular_check(pt(0), pt(1), pt(2), pt(3))
        elif op_index == 10:  # 圆的面积
            return circle_area_func(pt(0), params[1], fs)
        elif op_index == 11:  # 圆的周长
            return circle_circumference(pt(0), params[1], fs)
        elif op_index == 12:  # 两圆交点
            return circle_intersection(pt(0), params[1], pt(2), params[3], fs)
        elif op_index == 13:  # 圆切线方程
            return circle_tangent_lines(pt(0), params[1], pt(2), fs)
        elif op_index == 14:  # 三角形面积
            return triangle_area(pt(0), pt(1), pt(2))
        elif op_index == 15:  # 三角形周长
            return triangle_perimeter(pt(0), pt(1), pt(2))
        elif op_index == 16:  # 三角形外心
            return triangle_circumcenter(pt(0), pt(1), pt(2))
        elif op_index == 17:  # 三角形内心
            return triangle_incenter(pt(0), pt(1), pt(2))
        elif op_index == 18:  # 三角形重心
            return triangle_centroid(pt(0), pt(1), pt(2))
        elif op_index == 19:  # 三角形垂心
            return triangle_orthocenter(pt(0), pt(1), pt(2))
        elif op_index == 20:  # 三角形分析
            return triangle_analysis(pt(0), pt(1), pt(2))
        elif op_index == 21:  # 多边形面积
            return polygon_area_func(pts_list(0))
        elif op_index == 22:  # 多边形周长
            return polygon_perimeter_func(pts_list(0))
        elif op_index == 23:  # 平移变换
            return translate_point(pt(0), params[1], params[2], fs)
        elif op_index == 24:  # 旋转变换
            return rotate_point(pt(0), params[1], pt(2), fs)
        elif op_index == 25:  # 反射变换
            return reflect_point(pt(0), pt(1), pt(2))
        elif op_index == 26:  # 两点向量
            return vector_from_points(pt(0), pt(1))
        elif op_index == 27:  # 向量模
            return vector_length(params[0], params[1], fs)
        elif op_index == 28:  # 向量点积
            return vector_dot(params[0], params[1], params[2], params[3], fs)
        elif op_index == 29:  # 向量夹角
            return vector_angle(params[0], params[1], params[2], params[3], fs)
        else:
            return "未知操作"
    except Exception as e:
        return f"计算错误: {e}"


# ---- 立体几何 ----

# ============================================================
# 3D 几何对象创建
# ============================================================

def create_point3d(x, y, z, fs):
    """创建三维点对象
    x,y,z(str): 点的坐标
    fs(dict): 函数列表
    return: Point3D 对象
    """
    return Point3D(sympify(x, fs), sympify(y, fs), sympify(z, fs))


def create_line3d(pt1, pt2):
    """通过两点创建三维直线
    pt1,pt2(Point3D): 点
    return: Line3D 对象
    """
    return Line3D(pt1, pt2)


def create_plane_three_points(p1, p2, p3):
    """通过三点创建平面
    p1,p2,p3(Point3D): 点
    return: Plane 对象
    """
    return Plane(p1, p2, p3)


def create_plane_point_normal(pt, nx, ny, nz, fs):
    """通过一点和法向量创建平面
    pt(Point3D): 平面上一点
    nx,ny,nz(str): 法向量分量
    fs(dict): 函数列表
    return: Plane 对象
    """
    normal = (sympify(nx, fs), sympify(ny, fs), sympify(nz, fs))
    # Plane(A, normal=(a,b,c)) 通过点和法向量构造
    return Plane(pt, normal_vector=normal)


# ============================================================
# 三维点运算
# ============================================================

def point3d_distance(pt1, pt2):
    """计算两点间的三维距离
    pt1,pt2(Point3D): 点
    return: 距离
    """
    return radsimp(pt1.distance(pt2))


def point3d_midpoint(pt1, pt2):
    """计算三维中点坐标
    pt1,pt2(Point3D): 点
    return: (x, y, z) 元组
    """
    mp = pt1.midpoint(pt2)
    return (radsimp(mp.x), radsimp(mp.y), radsimp(mp.z))


def point3d_to_plane_distance(pt, plane):
    """计算点到平面的距离
    pt(Point3D): 点
    plane(Plane): 平面
    return: 距离
    """
    return radsimp(plane.distance(pt))


def point3d_to_line_distance(pt, line):
    """计算点到三维直线的距离
    pt(Point3D): 点
    line(Line3D): 直线
    return: 距离
    """
    return radsimp(pt.distance(line))


def point3d_projection_on_plane(pt, plane):
    """计算点在平面上的投影
    pt(Point3D): 点
    plane(Plane): 平面
    return: (x, y, z) 元组
    """
    proj = plane.projection(pt)
    return (radsimp(proj.x), radsimp(proj.y), radsimp(proj.z))


def point3d_projection_on_line(pt, line):
    """计算点在三维直线上的投影
    pt(Point3D): 点
    line(Line3D): 直线
    return: (x, y, z) 元组
    """
    proj = line.projection(pt)
    return (radsimp(proj.x), radsimp(proj.y), radsimp(proj.z))


def are_coplanar(points):
    """判断多点是否共面
    points(list of Point3D): 点列表（至少4个点有判断意义）
    return: bool
    """
    return Point3D.are_coplanar(*points)


# ============================================================
# 三维直线运算
# ============================================================

def line3d_direction(line):
    """获取三维直线的方向向量
    line(Line3D): 直线
    return: (dx, dy, dz) 元组
    """
    d = line.direction
    return (radsimp(d.x), radsimp(d.y), radsimp(d.z))


def line3d_intersection(l1, l2):
    """求两三维直线的交点
    l1,l2(Line3D): 直线
    return: (x, y, z) 元组 或 描述信息
    """
    inter = l1.intersection(l2)
    if not inter:
        return "两直线不相交"
    if len(inter) > 1:
        return "两直线重合"
    pt = inter[0]
    if isinstance(pt, Line3D):
        return "两直线重合"
    return (radsimp(pt.x), radsimp(pt.y), radsimp(pt.z))


def line3d_angle(l1, l2):
    """求两三维直线的夹角（锐角，弧度）
    l1,l2(Line3D): 直线
    return: 夹角（弧度）
    """
    return radsimp(l1.angle_between(l2))


def line3d_parallel_check(l1, l2):
    """判断两三维直线是否平行
    l1,l2(Line3D): 直线
    return: bool
    """
    return l1.is_parallel(l2)


def line3d_perpendicular_check(l1, l2):
    """判断两三维直线是否垂直
    l1,l2(Line3D): 直线
    return: bool
    """
    return l1.is_perpendicular(l2)


def line3d_projection_on_plane(line, plane):
    """求三维直线在平面上的投影
    line(Line3D): 直线
    plane(Plane): 平面
    return: (方向向量, 直线上一点) 或 "投影为一点(点坐标)" 或描述信息
    """
    proj = plane.projection_line(line)
    if proj is None:
        return "直线垂直于平面，无投影直线"
    # projection_line 可能返回 Point3D（直线垂直于平面时投影为一点）
    if isinstance(proj, Point3D):
        return f"投影为一点 ({radsimp(proj.x)}, {radsimp(proj.y)}, {radsimp(proj.z)})"
    d = proj.direction
    p = proj.projection(Point3D(0, 0, 0))  # 求直线上一点
    return (
        (radsimp(d.x), radsimp(d.y), radsimp(d.z)),
        (radsimp(p.x), radsimp(p.y), radsimp(p.z)),
    )


# ============================================================
# 平面运算
# ============================================================

def plane_equation_from_points(p1, p2, p3):
    """通过三点求平面方程
    p1,p2,p3(Point3D): 三点
    return: 平面方程
    """
    pl = Plane(p1, p2, p3)
    return simplify(pl.equation())


def plane_normal_vector(plane):
    """计算平面的法向量
    plane(Plane): 平面
    return: (nx, ny, nz) 元组
    """
    n = plane.normal_vector
    return (radsimp(n[0]), radsimp(n[1]), radsimp(n[2]))


def plane_angle_between(pl1, pl2):
    """求两平面的夹角（锐角，弧度）
    pl1,pl2(Plane): 平面
    return: 夹角（弧度）
    """
    return radsimp(pl1.angle_between(pl2))


def plane_parallel_check(pl1, pl2):
    """判断两平面是否平行
    pl1,pl2(Plane): 平面
    return: bool
    """
    return pl1.is_parallel(pl2)


def plane_perpendicular_check(pl1, pl2):
    """判断两平面是否垂直
    pl1,pl2(Plane): 平面
    return: bool
    """
    return pl1.is_perpendicular(pl2)


def plane_intersection(pl1, pl2):
    """求两平面的交线
    pl1,pl2(Plane): 平面
    return: (方向向量, 直线上一点) 或描述信息
    """
    inter = pl1.intersection(pl2)
    if not inter:
        return "两平面平行"
    line = inter[0]
    if not isinstance(line, Line3D):
        return "两平面重合"
    d = line.direction
    # 求直线上一点（原点在直线上的投影）
    origin = Point3D(0, 0, 0)
    pt_on_line = line.projection(origin)
    return (
        (radsimp(d.x), radsimp(d.y), radsimp(d.z)),
        (radsimp(pt_on_line.x), radsimp(pt_on_line.y), radsimp(pt_on_line.z)),
    )


def plane_line_intersection(plane, line):
    """求平面与直线的交点
    plane(Plane): 平面
    line(Line3D): 直线
    return: (x, y, z) 元组 或 描述信息
    """
    inter = plane.intersection(line)
    if not inter:
        return "直线与平面平行"
    if len(inter) > 1:
        return "直线在平面上"
    pt = inter[0]
    return (radsimp(pt.x), radsimp(pt.y), radsimp(pt.z))


def plane_projection_of_line(plane, line):
    """求直线在平面上的投影
    plane(Plane): 平面
    line(Line3D): 直线
    return: (方向向量, 直线上一点) 或描述信息
    """
    return line3d_projection_on_plane(line, plane)


def plane_contains_point(plane, pt):
    """判断平面是否包含某点
    plane(Plane): 平面
    pt(Point3D): 点
    return: bool
    """
    return plane.distance(pt).simplify() == 0


def plane_contains_line(plane, line):
    """判断平面是否包含某直线
    plane(Plane): 平面
    line(Line3D): 直线
    return: bool
    """
    inter = plane.intersection(line)
    return len(inter) > 1 or (len(inter) == 1 and isinstance(inter[0], Line3D))


# ============================================================
# 四面体运算
# ============================================================

def tetrahedron_volume(p1, p2, p3, p4):
    """计算四面体体积
    p1,p2,p3,p4(Point3D): 四个顶点
    return: 体积
    """
    a = Matrix(p2) - Matrix(p1)
    b = Matrix(p3) - Matrix(p1)
    c = Matrix(p4) - Matrix(p1)
    vol = abs(a.dot(b.cross(c))) / 6
    return radsimp(vol)


# ============================================================
# 三维向量运算
# ============================================================

def vector3d_from_points(pt1, pt2):
    """计算两点间的三维向量
    pt1(Point3D): 起点
    pt2(Point3D): 终点
    return: (dx, dy, dz) 元组
    """
    diff = Matrix(pt2) - Matrix(pt1)
    return (radsimp(diff[0]), radsimp(diff[1]), radsimp(diff[2]))


def vector3d_length(dx, dy, dz, fs):
    """计算三维向量的模
    dx,dy,dz(str): 向量分量
    fs(dict): 函数列表
    return: 模长
    """
    vx = sympify(dx, fs)
    vy = sympify(dy, fs)
    vz = sympify(dz, fs)
    return radsimp(sqrt(vx**2 + vy**2 + vz**2))


def vector3d_dot(v1_dx, v1_dy, v1_dz, v2_dx, v2_dy, v2_dz, fs):
    """计算两三维向量的点积
    v1_dx,v1_dy,v1_dz(str): 向量1的分量
    v2_dx,v2_dy,v2_dz(str): 向量2的分量
    fs(dict): 函数列表
    return: 点积
    """
    a = Matrix([sympify(v1_dx, fs), sympify(v1_dy, fs), sympify(v1_dz, fs)])
    b = Matrix([sympify(v2_dx, fs), sympify(v2_dy, fs), sympify(v2_dz, fs)])
    return radsimp(a.dot(b))


def vector3d_cross(v1_dx, v1_dy, v1_dz, v2_dx, v2_dy, v2_dz, fs):
    """计算两三维向量的叉积
    v1_dx,v1_dy,v1_dz(str): 向量1的分量
    v2_dx,v2_dy,v2_dz(str): 向量2的分量
    fs(dict): 函数列表
    return: (x, y, z) 元组
    """
    a = Matrix([sympify(v1_dx, fs), sympify(v1_dy, fs), sympify(v1_dz, fs)])
    b = Matrix([sympify(v2_dx, fs), sympify(v2_dy, fs), sympify(v2_dz, fs)])
    c = a.cross(b)
    return (radsimp(c[0]), radsimp(c[1]), radsimp(c[2]))


def vector3d_angle(v1_dx, v1_dy, v1_dz, v2_dx, v2_dy, v2_dz, fs):
    """计算两三维向量的夹角（弧度）
    v1_dx,v1_dy,v1_dz(str): 向量1的分量
    v2_dx,v2_dy,v2_dz(str): 向量2的分量
    fs(dict): 函数列表
    return: 夹角（弧度）
    """
    a = Matrix([sympify(v1_dx, fs), sympify(v1_dy, fs), sympify(v1_dz, fs)])
    b = Matrix([sympify(v2_dx, fs), sympify(v2_dy, fs), sympify(v2_dz, fs)])
    dot = a.dot(b)
    mag1 = sqrt(a.dot(a))
    mag2 = sqrt(b.dot(b))
    if mag1.is_zero or mag2.is_zero:
        raise ValueError("零向量没有方向，无法求夹角")
    return radsimp(acos(dot / (mag1 * mag2)))


# ============================================================
# 平面与直线综合关系
# ============================================================

def line_plane_angle(line, plane):
    """求直线与平面的夹角（弧度）
    line(Line3D): 直线
    plane(Plane): 平面
    return: 夹角（弧度）
    """
    # 直线方向向量与平面法向量的夹角，直线与平面的夹角 = pi/2 - 该夹角
    line_dir = line.direction
    line_vec = Matrix([line_dir.x, line_dir.y, line_dir.z])
    n = plane.normal_vector
    normal_vec = Matrix(n)
    dot = line_vec.dot(normal_vec)
    mag1 = sqrt(line_vec.dot(line_vec))
    mag2 = sqrt(normal_vec.dot(normal_vec))
    angle_with_normal = acos(abs(dot) / (mag1 * mag2))
    return radsimp(pi / 2 - angle_with_normal)


# ============================================================
# 几何构造（通过点线面的位置关系创建新对象）
# ============================================================

def plane_parallel_through_point(plane, pt):
    """过一点作已知平面的平行平面
    plane(Plane): 已知平面
    pt(Point3D): 目标点
    return: Plane 对象
    """
    # 平行平面法向量相同，过目标点
    n = plane.normal_vector
    return Plane(pt, normal_vector=n)


def plane_perpendicular_to_line_through_point(line, pt):
    """过一点作已知直线的垂直平面
    line(Line3D): 已知直线
    pt(Point3D): 目标点
    return: Plane 对象
    """
    # 直线的方向向量即为平面的法向量
    d = line.direction
    return Plane(pt, normal_vector=(d.x, d.y, d.z))


def line_parallel_through_point_3d(line, pt):
    """过一点作已知直线的平行线
    line(Line3D): 已知直线
    pt(Point3D): 目标点
    return: Line3D 对象
    """
    d = line.direction
    other = Point3D(pt.x + d.x, pt.y + d.y, pt.z + d.z)
    return Line3D(pt, other)


def line_perpendicular_to_plane_through_point(plane, pt):
    """过一点作已知平面的垂线
    plane(Plane): 已知平面
    pt(Point3D): 目标点
    return: Line3D 对象
    """
    n = plane.normal_vector
    other = Point3D(pt.x + n[0], pt.y + n[1], pt.z + n[2])
    return Line3D(pt, other)


def plane_through_line_and_point(line, pt):
    """过一直线和线外一点作平面
    line(Line3D): 已知直线
    pt(Point3D): 直线外一点
    return: Plane 对象
    """
    p_on_line = line.projection(Point3D(0, 0, 0))
    # 取直线上另一点
    d = line.direction
    p_on_line2 = Point3D(p_on_line.x + d.x, p_on_line.y + d.y, p_on_line.z + d.z)
    return Plane(p_on_line, p_on_line2, pt)


def plane_through_two_lines(l1, l2):
    """过两条直线作平面（两直线须相交或平行）
    l1,l2(Line3D): 两条直线
    return: Plane 对象 或 描述信息
    """
    inter = l1.intersection(l2)
    p1_on_l1 = l1.projection(Point3D(0, 0, 0))
    d1 = l1.direction
    p2_on_l1 = Point3D(p1_on_l1.x + d1.x, p1_on_l1.y + d1.y, p1_on_l1.z + d1.z)

    if inter:
        # 相交：交点和两条直线上的各一个非交点
        pt = inter[0]
        if not isinstance(pt, Point3D):
            return "两直线重合"
        # 取 l2 上不同于交点的点
        d2 = l2.direction
        pt_on_l2 = Point3D(pt.x + d2.x, pt.y + d2.y, pt.z + d2.z)
        return Plane(pt, p2_on_l1, pt_on_l2)
    else:
        # 平行或异面
        if l1.is_parallel(l2):
            # 平行：一条直线上取两点，另一条直线上取一点
            d2 = l2.direction
            p_on_l2 = l2.projection(Point3D(0, 0, 0))
            return Plane(p1_on_l1, p2_on_l1, p_on_l2)
        else:
            return "两直线异面，无法确定唯一平面"


def perpendicular_foot_to_plane(pt, plane):
    """求点到平面的垂足
    pt(Point3D): 点
    plane(Plane): 平面
    return: Point3D 对象
    """
    return plane.projection(pt)


def perpendicular_foot_to_line_3d(pt, line):
    """求点到直线的垂足
    pt(Point3D): 点
    line(Line3D): 直线
    return: Point3D 对象
    """
    return line.projection(pt)


def segment3d_from_points(p1, p2):
    """通过两点构造三维线段
    p1,p2(Point3D): 端点
    return: Segment3D 对象
    """
    return Segment3D(p1, p2)


# ============================================================
# 斜二测画法（将三维坐标投影到二维绘图平面）
# 规则：x轴（水平）、z轴（竖直）长度不变
#       y轴（深度）与x轴成45°角，长度减半
# ============================================================

def oblique_project(pt):
    """斜二测画法：三维点 → 二维投影坐标
    pt(Point3D): 三维点
    return: (X, Y) 绘图平面上的二维坐标
            X 为水平方向，Y 为竖直方向
    变换公式:
        X = x + (y/2)·cos(45°)
        Y = z + (y/2)·sin(45°)
    """
    x, y, z = pt.x, pt.y, pt.z
    half_y = y / 2
    cos45 = sqrt(2) / 2
    X = x + half_y * cos45
    Y = z + half_y * cos45
    return (radsimp(X), radsimp(Y))


def oblique_project_points(points):
    """斜二测画法：批量转换多个三维点
    points(list of Point3D): 三维点列表
    return: list of (X, Y) 二维坐标
    """
    return [oblique_project(pt) for pt in points]


def oblique_restore_point(X, Y, z, fs):
    """斜二测画法逆变换：已知投影坐标和z坐标，求原始(x, y)
    X,Y(str): 投影平面上的二维坐标
    z(str): 原始z坐标
    fs(dict): 函数列表
    return: (x, y) 原始水平坐标
    逆变换公式:
        y = (Y - z) / sin(45°) * 2 = (Y - z) * 2√2
        x = X - (y/2) · cos(45°)
    其中 z 必须已知才能唯一确定 y
    """
    X_val = sympify(X, fs)
    Y_val = sympify(Y, fs)
    z_val = sympify(z, fs)
    cos45 = sqrt(2) / 2
    # y = (Y - z) / sin(45°) * 2
    y_val = (Y_val - z_val) / cos45 * 2
    # x = X - (y/2) · cos(45°)
    x_val = X_val - (y_val / 2) * cos45
    return (radsimp(x_val), radsimp(y_val))


def oblique_area_ratio():
    """斜二测画法的面积缩放比（水平面 xOy 上的图形）
    规则: 水平面（xOy平面）上的图形投影后，
          面积变为原来的 √2/4
    return: (缩放因子, 说明)
    """
    factor = sqrt(2) / 4
    return (factor, "水平面(xOy)上的图形投影后面积为原来的 √2/4")


def oblique_restore_area(projected_area, fs):
    """已知斜二测投影面积，反求原始水平面面积
    projected_area(str): 投影面积
    fs(dict): 函数列表
    return: 原始面积
    公式: S_original = S_projected / (√2/4) = S_projected · 2√2
    """
    S_proj = sympify(projected_area, fs)
    S_orig = S_proj / (sqrt(2) / 4)
    return radsimp(S_orig)


def oblique_project_area(original_area, fs):
    """已知原始水平面面积，求斜二测投影面积
    original_area(str): 原始面积
    fs(dict): 函数列表
    return: 投影面积
    公式: S_projected = S_original · (√2/4)
    """
    S_orig = sympify(original_area, fs)
    S_proj = S_orig * sqrt(2) / 4
    return radsimp(S_proj)


def oblique_isometric_factor():
    """斜二测画法中等腰直角三角形的长度恢复因子
    用于已知投影长反求原长（y方向）
    公式: L_original = L_projected * 2√2
    return: 恢复因子
    """
    return radsimp(2 * sqrt(2))


def oblique_project_length_y(original_length, fs):
    """计算斜二测画法下y方向投影长度
    original_length(str): y方向原始长度
    fs(dict): 函数列表
    return: 投影长度
    公式: L_projected = L_original / 2 · √2/2 · 2 ... 
    简化: y方向长度在投影中变为 L_original / 2
          再投影到水平和竖直方向各贡献 L_original · √2/4
    """
    L = sympify(original_length, fs)
    # y方向长度投影到水平/竖直各为 L * √2/4
    proj_h = L * sqrt(2) / 4
    return radsimp(proj_h)


# ============================================================
# 辅助函数（内部使用）
# ============================================================

def _parse_point3d(pt_str, fs):
    """将 "x,y,z" 格式的字符串解析为 Point3D 对象
    pt_str(str): 点坐标字符串
    fs(dict): 函数列表
    return: Point3D
    """
    parts = pt_str.split(',')
    if len(parts) != 3:
        raise ValueError(f"点坐标格式错误，应为'x,y,z'，但收到'{pt_str}'")
    return Point3D(
        sympify(parts[0].strip(), fs),
        sympify(parts[1].strip(), fs),
        sympify(parts[2].strip(), fs),
    )


def _build_line_from_strs(p1_str, p2_str, fs):
    """从两个点字符串构建 Line3D"""
    return Line3D(_parse_point3d(p1_str, fs), _parse_point3d(p2_str, fs))


def _build_plane_from_strs(p1_str, p2_str, p3_str, fs):
    """从三个点字符串构建 Plane"""
    return Plane(
        _parse_point3d(p1_str, fs),
        _parse_point3d(p2_str, fs),
        _parse_point3d(p3_str, fs),
    )


# ============================================================
# 主调用接口（UI 使用，参数仍为字符串）
# ============================================================

# 立体几何功能列表，用于 UI 选择
solids_operation_list = [
    "两点距离",
    "中点坐标",
    "点到平面距离",
    "点到直线距离",
    "点在平面投影",
    "点在直线投影",
    "共面判断",
    "直线方向向量",
    "两直线交点",
    "两直线夹角",
    "平行判断(线)",
    "垂直判断(线)",
    "三点求平面方程",
    "平面的法向量",
    "两平面夹角",
    "平行判断(面)",
    "垂直判断(面)",
    "两平面交线",
    "平面与直线交点",
    "直线在平面投影",
    "平面包含点",
    "平面包含直线",
    "四面体体积",
    "两点三维向量",
    "向量模(3D)",
    "向量点积(3D)",
    "向量叉积(3D)",
    "向量夹角(3D)",
    "直线与平面夹角",
    "斜二测投影(单点)",
    "斜二测投影(多点)",
    "斜二测逆变换",
    "面积缩放比",
    "投影面积求原面积",
    "原面积求投影面积",
    "y方向长度恢复因子",
    "y方向投影长度",
]


def get_solids_result(op_index, params, fs):
    """统一调度接口，根据操作类型调用对应函数
    op_index(int): 操作索引，对应 solids_operation_list
    params(list of str): 参数列表
    fs(dict): 函数列表
    return: 计算结果
    """
    try:
        # 快捷转换
        pt = lambda i: _parse_point3d(params[i], fs)
        pts_list = lambda i: [_parse_point3d(p.strip(), fs) for p in params[i].split(';') if p.strip()]
        line = lambda i, j: _build_line_from_strs(params[i], params[j], fs)
        plane3 = lambda i, j, k: _build_plane_from_strs(params[i], params[j], params[k], fs)

        if op_index == 0:   # 两点距离
            return point3d_distance(pt(0), pt(1))
        elif op_index == 1:   # 中点坐标
            return point3d_midpoint(pt(0), pt(1))
        elif op_index == 2:   # 点到平面距离
            return point3d_to_plane_distance(pt(0), plane3(1, 2, 3))
        elif op_index == 3:   # 点到直线距离
            return point3d_to_line_distance(pt(0), line(1, 2))
        elif op_index == 4:   # 点在平面投影
            return point3d_projection_on_plane(pt(0), plane3(1, 2, 3))
        elif op_index == 5:   # 点在直线投影
            return point3d_projection_on_line(pt(0), line(1, 2))
        elif op_index == 6:   # 共面判断
            return are_coplanar(pts_list(0))
        elif op_index == 7:   # 直线方向向量
            return line3d_direction(line(0, 1))
        elif op_index == 8:   # 两直线交点
            return line3d_intersection(line(0, 1), line(2, 3))
        elif op_index == 9:   # 两直线夹角
            return line3d_angle(line(0, 1), line(2, 3))
        elif op_index == 10:  # 平行判断(线)
            return line3d_parallel_check(line(0, 1), line(2, 3))
        elif op_index == 11:  # 垂直判断(线)
            return line3d_perpendicular_check(line(0, 1), line(2, 3))
        elif op_index == 12:  # 三点求平面方程
            return plane_equation_from_points(pt(0), pt(1), pt(2))
        elif op_index == 13:  # 平面的法向量
            return plane_normal_vector(plane3(0, 1, 2))
        elif op_index == 14:  # 两平面夹角
            return plane_angle_between(plane3(0, 1, 2), plane3(3, 4, 5))
        elif op_index == 15:  # 平行判断(面)
            return plane_parallel_check(plane3(0, 1, 2), plane3(3, 4, 5))
        elif op_index == 16:  # 垂直判断(面)
            return plane_perpendicular_check(plane3(0, 1, 2), plane3(3, 4, 5))
        elif op_index == 17:  # 两平面交线
            return plane_intersection(plane3(0, 1, 2), plane3(3, 4, 5))
        elif op_index == 18:  # 平面与直线交点
            return plane_line_intersection(plane3(0, 1, 2), line(3, 4))
        elif op_index == 19:  # 直线在平面投影
            return plane_projection_of_line(plane3(0, 1, 2), line(3, 4))
        elif op_index == 20:  # 平面包含点
            return plane_contains_point(plane3(0, 1, 2), pt(3))
        elif op_index == 21:  # 平面包含直线
            return plane_contains_line(plane3(0, 1, 2), line(3, 4))
        elif op_index == 22:  # 四面体体积
            return tetrahedron_volume(pt(0), pt(1), pt(2), pt(3))
        elif op_index == 23:  # 两点三维向量
            return vector3d_from_points(pt(0), pt(1))
        elif op_index == 24:  # 向量模(3D)
            return vector3d_length(params[0], params[1], params[2], fs)
        elif op_index == 25:  # 向量点积(3D)
            return vector3d_dot(params[0], params[1], params[2],
                                params[3], params[4], params[5], fs)
        elif op_index == 26:  # 向量叉积(3D)
            return vector3d_cross(params[0], params[1], params[2],
                                  params[3], params[4], params[5], fs)
        elif op_index == 27:  # 向量夹角(3D)
            return vector3d_angle(params[0], params[1], params[2],
                                  params[3], params[4], params[5], fs)
        elif op_index == 28:  # 直线与平面夹角
            return line_plane_angle(line(0, 1), plane3(2, 3, 4))
        elif op_index == 29:  # 斜二测投影(单点)
            return oblique_project(pt(0))
        elif op_index == 30:  # 斜二测投影(多点)
            return oblique_project_points(pts_list(0))
        elif op_index == 31:  # 斜二测逆变换
            return oblique_restore_point(params[0], params[1], params[2], fs)
        elif op_index == 32:  # 面积缩放比
            return oblique_area_ratio()
        elif op_index == 33:  # 投影面积求原面积
            return oblique_restore_area(params[0], fs)
        elif op_index == 34:  # 原面积求投影面积
            return oblique_project_area(params[0], fs)
        elif op_index == 35:  # y方向长度恢复因子
            return oblique_isometric_factor()
        elif op_index == 36:  # y方向投影长度
            return oblique_project_length_y(params[0], fs)
        else:
            return "未知操作"
    except Exception as e:
        return f"计算错误: {e}"


# ---- 平面绘图（matplotlib） ----

# ============================================================
# 默认样式
# ============================================================

_STYLE_2D = {
    Point:     {'marker': 'o', 'color': '#1f77b4', 'markersize': 6, 'linestyle': 'none'},
    Line:      {'color': '#d62728', 'linewidth': 1.5},
    Segment:   {'color': '#2ca02c', 'linewidth': 2.0},
    Ray:       {'color': '#9467bd', 'linewidth': 1.5},
    Circle:    {'edgecolor': '#ff7f0e', 'facecolor': 'none', 'linewidth': 1.5},
    Triangle:  {'color': '#1f77b4', 'linewidth': 1.5, 'marker': 'o', 'markersize': 4},
    Polygon:   {'color': '#1f77b4', 'linewidth': 1.5, 'marker': 'o', 'markersize': 4},
}


def _merge_style_2d(obj, user_style=None):
    """合并默认样式与用户自定义样式（通过 isinstance 查找，兼容子类）"""
    base = {}
    for cls, sty in _STYLE_2D.items():
        if isinstance(obj, cls):
            base.update(sty)
    if user_style:
        base.update(user_style)
    return base


def _to_float_2d(val):
    """安全转换为 float"""
    try:
        return float(N(val))
    except Exception:
        return float(val)


def _line_x_at_y(line, y_val):
    """求直线上给定 y 对应的 x（用于垂直/水平线）"""
    eq = line.equation()
    # eq 是 Ax + By + C = 0 的形式
    from sympy import solve, Eq
    x_sym = Symbol('x')
    sol = solve(eq.subs(Symbol('y'), y_val), x_sym)
    return float(N(sol[0])) if sol else None


def _line_y_at_x(line, x_val):
    """求直线上给定 x 对应的 y"""
    eq = line.equation()
    from sympy import solve
    y_sym = Symbol('y')
    sol = solve(eq.subs(Symbol('x'), x_val), y_sym)
    return float(N(sol[0])) if sol else None


def _get_line_extents(line, xlim, ylim):
    """获取无限直线在视口范围内的两个端点"""
    x1, x2 = xlim
    y1, y2 = ylim
    eq = line.equation()
    # 从方程中提取实际的 Symbol 对象（避免 Symbol('x') 与 abc.x 不匹配）
    free_syms = list(eq.free_symbols)
    x_sym = next((s for s in free_syms if s.name == 'x'), Symbol('x'))
    y_sym = next((s for s in free_syms if s.name == 'y'), Symbol('y'))

    try:
        A = float(eq.coeff(x_sym, 1))
        B = float(eq.coeff(y_sym, 1))
        C = float(eq.subs({x_sym: 0, y_sym: 0}))
    except (TypeError, ValueError):
        return []
    
    # 垂直直线 B=0
    if abs(B) < 1e-12:
        x_val = -C / A if abs(A) > 1e-12 else 0
        return [(x_val, y1), (x_val, y2)]
    
    # 水平直线 A=0
    if abs(A) < 1e-12:
        y_val = -C / B if abs(B) > 1e-12 else 0
        return [(x1, y_val), (x2, y_val)]
    
    # 一般直线：计算与视口四边的交点
    pts = []
    # 与左边界 x=x1 的交点
    y_at_x1 = -(A * x1 + C) / B
    if y1 <= y_at_x1 <= y2:
        pts.append((x1, float(N(y_at_x1))))
    # 与右边界 x=x2 的交点
    y_at_x2 = -(A * x2 + C) / B
    if y1 <= y_at_x2 <= y2:
        pts.append((x2, float(N(y_at_x2))))
    # 与上边界 y=y2 的交点
    x_at_y2 = -(B * y2 + C) / A
    if x1 <= x_at_y2 <= x2:
        pts.append((float(N(x_at_y2)), y2))
    # 与下边界 y=y1 的交点
    x_at_y1 = -(B * y1 + C) / A
    if x1 <= x_at_y1 <= x2:
        pts.append((float(N(x_at_y1)), y1))
    
    if len(pts) >= 2:
        return pts[:2]
    return pts


# ============================================================
# 各类对象的绘图函数
# ============================================================

def _plot_point(ax, pt, style, label_text=None):
    """绘制点"""
    x, y = _to_float_2d(pt.x), _to_float_2d(pt.y)
    style = {k: v for k, v in style.items() if k in ('marker', 'color', 'markersize', 'markeredgecolor',
                                                      'markerfacecolor', 'linestyle', 'alpha', 'zorder')}
    ax.plot(x, y, **style)
    if label_text:
        ax.annotate(label_text, (x, y), xytext=(5, 5),
                    textcoords='offset points', fontsize=10)


def _plot_line(ax, line, style, xlim=None, ylim=None, label_text=None):
    """绘制无限直线"""
    if xlim is None:
        xlim = ax.get_xlim()
    if ylim is None:
        ylim = ax.get_ylim()
    pts = _get_line_extents(line, xlim, ylim)
    if len(pts) >= 2:
        xs, ys = zip(*pts[:2])
        style_plot = {k: v for k, v in style.items()
                      if k in ('color', 'linewidth', 'linestyle', 'alpha', 'zorder', 'marker')}
        ax.plot(xs, ys, **style_plot, label=label_text)


def _plot_segment(ax, seg, style, label_text=None):
    """绘制线段"""
    p1, p2 = seg.points
    xs = [_to_float_2d(p1.x), _to_float_2d(p2.x)]
    ys = [_to_float_2d(p1.y), _to_float_2d(p2.y)]
    style_plot = {k: v for k, v in style.items()
                  if k in ('color', 'linewidth', 'linestyle', 'alpha', 'zorder', 'marker')}
    ax.plot(xs, ys, **style_plot, label=label_text)


def _plot_ray(ax, ray, style, xlim=None, ylim=None, label_text=None):
    """绘制射线"""
    if xlim is None:
        xlim = ax.get_xlim()
    if ylim is None:
        ylim = ax.get_ylim()
    src = ray.source
    d = ray.direction
    sx, sy = _to_float_2d(src.x), _to_float_2d(src.y)

    # 用线段方式画射线（起点到远处点）
    temp_line = Line(src, Point(sx + 1000 * _to_float_2d(d.x), sy + 1000 * _to_float_2d(d.y)))
    pts = _get_line_extents(temp_line, xlim, ylim)
    all_pts = [(sx, sy)]
    for px, py in pts:
        dx, dy = px - sx, py - sy
        if dx * _to_float_2d(d.x) + dy * _to_float_2d(d.y) > 0:
            all_pts.append((px, py))
    if len(all_pts) >= 2:
        xs, ys = zip(*all_pts)
        style_plot = {k: v for k, v in style.items()
                      if k in ('color', 'linewidth', 'linestyle', 'alpha', 'zorder', 'marker')}
        ax.plot(xs, ys, **style_plot, label=label_text)


def _plot_circle(ax, circle, style, label_text=None):
    """绘制圆"""
    cx, cy = _to_float_2d(circle.center.x), _to_float_2d(circle.center.y)
    r = _to_float_2d(circle.radius)
    patch_style = {k: v for k, v in style.items()
                   if k in ('edgecolor', 'facecolor', 'linewidth', 'linestyle', 'alpha', 'zorder')}
    patch = MplCircle((cx, cy), r, **patch_style)
    ax.add_patch(patch)
    if label_text:
        ax.annotate(label_text, (cx + r * 0.7, cy + r * 0.7),
                    fontsize=10)


def _plot_triangle(ax, tri, style, label_text=None):
    """绘制三角形（边+顶点标记+填充）"""
    verts = tri.vertices
    xs = [_to_float_2d(v.x) for v in verts] + [_to_float_2d(verts[0].x)]
    ys = [_to_float_2d(v.y) for v in verts] + [_to_float_2d(verts[0].y)]
    
    fill = style.pop('fill', None)
    style_plot = {k: v for k, v in style.items()
                  if k in ('color', 'linewidth', 'linestyle', 'alpha', 'zorder', 'marker', 'markersize')}
    ax.plot(xs, ys, **style_plot, label=label_text)
    
    if fill:
        from matplotlib.patches import Polygon as MplPolygon
        verts_2d = [(_to_float_2d(v.x), _to_float_2d(v.y)) for v in verts]
        poly = MplPolygon(verts_2d, closed=True, **({} if fill is True else fill))
        ax.add_patch(poly)


def _plot_polygon(ax, poly, style, label_text=None):
    """绘制多边形"""
    verts = poly.vertices
    xs = [_to_float_2d(v.x) for v in verts] + [_to_float_2d(verts[0].x)]
    ys = [_to_float_2d(v.y) for v in verts] + [_to_float_2d(verts[0].y)]
    
    fill = style.pop('fill', None)
    style_plot = {k: v for k, v in style.items()
                  if k in ('color', 'linewidth', 'linestyle', 'alpha', 'zorder', 'marker', 'markersize')}
    ax.plot(xs, ys, **style_plot, label=label_text)
    
    if fill:
        from matplotlib.patches import Polygon as MplPolygon
        verts_2d = [(_to_float_2d(v.x), _to_float_2d(v.y)) for v in verts]
        mpl_poly = MplPolygon(verts_2d, closed=True, **({} if fill is True else fill))
        ax.add_patch(mpl_poly)


# ============================================================
# 主入口
# ============================================================

def draw2d(objects, figsize=(8.0, 6.0), dpi=100,
           show_axis=True, show_grid=True, auto_scale=True,
           xlim=None, ylim=None, margin=0.15, theme='light'):
    """将 sympy 平面几何对象列表绘制为 matplotlib Figure

    Parameters
    ----------
    objects : list of (obj, style_dict_or_None)
        平面几何对象列表。每项为 (sympy几何对象, 样式字典或None)。
        样式字典覆盖默认样式，常用键：
          color, linewidth, linestyle, marker, markersize,
          edgecolor, facecolor, fill, alpha, label
    figsize : tuple, default (8.0, 6.0)
        Figure 尺寸（英寸）
    dpi : int, default 100
        分辨率
    show_axis : bool, default True
        是否显示坐标轴
    show_grid : bool, default True
        是否显示网格
    auto_scale : bool, default True
        是否根据对象自动计算坐标范围
    xlim, ylim : tuple or None
        手动指定坐标范围，若为 None 则自动计算
    margin : float, default 0.15
        自动缩放时的边距比例

    Returns
    -------
    matplotlib.figure.Figure
    """
    # 配置中文字体（避免 label 中汉字显示为方框）
    import matplotlib as _mpl
    _fonts = ['Microsoft YaHei', 'SimHei', 'SimSun', 'KaiTi', 'DejaVu Sans']

    fig = Figure(figsize=figsize, dpi=dpi)
    ax = fig.add_subplot(111)

    # 按主题设置 Figure / 坐标轴配色（含 2D 边框、刻度颜色）
    from core.render import applyPlotTheme
    _bg, fg, grid_c, axis_c = applyPlotTheme(fig, ax, theme)

    # 自动计算坐标范围
    if auto_scale and xlim is None and ylim is None:
        bbox = _compute_bbox(objects)
        if bbox:
            xmin, xmax, ymin, ymax = bbox
            dx = max((xmax - xmin) * margin, 1.0)
            dy = max((ymax - ymin) * margin, 1.0)
            xlim = (xmin - dx, xmax + dx)
            ylim = (ymin - dy, ymax + dy)

    # 绘制每个对象（rc_context 让标注/文字颜色跟随主题前景色）
    rc = {'font.family': 'sans-serif', 'font.sans-serif': _fonts,
          'axes.unicode_minus': False,
          'text.color': fg, 'axes.labelcolor': fg}
    with _mpl.rc_context(rc):
        for obj, user_style in objects:
            if isinstance(obj, (Point3D, Plane)) or isinstance(obj, LinearEntity3D):
                continue
            style = _merge_style_2d(obj, user_style)
            label_text = style.pop('label', None)

            if isinstance(obj, Point):
                _plot_point(ax, obj, style, label_text)

            elif isinstance(obj, Line):
                _plot_line(ax, obj, style, xlim, ylim, label_text)

            elif isinstance(obj, Segment):
                _plot_segment(ax, obj, style, label_text)

            elif isinstance(obj, Ray):
                _plot_ray(ax, obj, style, xlim, ylim, label_text)

            elif isinstance(obj, Circle):
                _plot_circle(ax, obj, style, label_text)

            elif isinstance(obj, Triangle):
                _plot_triangle(ax, obj, style, label_text)

            elif isinstance(obj, Polygon):
                _plot_polygon(ax, obj, style, label_text)

    # 坐标轴与网格
    if xlim:
        ax.set_xlim(*xlim)
    if ylim:
        ax.set_ylim(*ylim)
    ax.axhline(y=0, color=axis_c, linewidth=0.5)
    ax.axvline(x=0, color=axis_c, linewidth=0.5)
    if show_grid:
        ax.grid(True, linestyle='--', alpha=0.6, color=grid_c)
    if not show_axis:
        ax.set_axis_off()
    ax.set_aspect('equal')

    fig.tight_layout()
    return fig


# ============================================================
# 自动边界计算
# ============================================================

def _compute_bbox(objects):
    """计算所有对象的包围盒 (xmin, xmax, ymin, ymax)"""
    all_x, all_y = [], []

    for obj, _ in objects:
        pts = _collect_points_2d(obj)
        for p in pts:
            try:
                all_x.append(_to_float_2d(p.x))
                all_y.append(_to_float_2d(p.y))
            except (TypeError, ValueError):
                # 含符号参数的点无法参与数值包围盒计算，跳过
                continue

    if not all_x:
        return None

    xmin, xmax = min(all_x), max(all_x)
    ymin, ymax = min(all_y), max(all_y)

    # 退化情况：所有点重合
    if abs(xmax - xmin) < 1e-12:
        xmin -= 1
        xmax += 1
    if abs(ymax - ymin) < 1e-12:
        ymin -= 1
        ymax += 1

    return xmin, xmax, ymin, ymax


def _collect_points_2d(obj):
    """从几何对象中提取所有特征点"""
    if isinstance(obj, (Point3D, Plane)) or isinstance(obj, LinearEntity3D):
        return []
    if isinstance(obj, Point):
        return [obj]
    elif isinstance(obj, (Line, Segment)):
        return list(obj.points)
    elif isinstance(obj, Ray):
        return [obj.source]
    elif isinstance(obj, Circle):
        return [obj.center]
    elif isinstance(obj, (Triangle, Polygon)):
        return list(obj.vertices)
    return []


# ============================================================
# 自定义函数绘图
# ============================================================

_FUNCTION_COLORS = ('#1f77b4', '#d62728', '#2ca02c', '#9467bd',
                    '#ff7f0e', '#8c564b', '#17becf', '#e377c2')


def draw_functions(entries, figsize=(6.0, 5.1), dpi=100,
                   xlim=(-10.0, 10.0), ylim=None, samples=400, theme='light'):
    """将自定义函数绘制为 matplotlib Figure

    Parameters
    ----------
    entries : list of (name, sympy_expr, var_str)
        待绘制的函数，每项为 (名称, 已解析的 sympy 表达式, 自变量名)。
        表达式由调用方解析（可引用其他自定义函数），这里只负责采样与绘制。
    figsize : tuple, default (6.0, 5.1)
    dpi : int, default 100
    xlim, ylim : tuple or None
        坐标范围；None 表示由数据自动确定
    samples : int, default 400
        每条曲线的采样点数
    theme : str, default 'light'
        配色主题（'light' / 'dark'）

    Returns
    -------
    matplotlib.figure.Figure
    """
    import matplotlib as _mpl
    _fonts = ['Microsoft YaHei', 'SimHei', 'SimSun', 'KaiTi', 'DejaVu Sans']

    from sympy import lambdify
    fig = Figure(figsize=figsize, dpi=dpi)
    ax = fig.add_subplot(111)

    from core.render import applyPlotTheme
    _bg, fg, grid_c, axis_c = applyPlotTheme(fig, ax, theme)

    xs = np.linspace(xlim[0], xlim[1], samples)
    drawn = []
    rc = {'font.family': 'sans-serif', 'font.sans-serif': _fonts,
          'axes.unicode_minus': False,
          'text.color': fg, 'axes.labelcolor': fg}
    with _mpl.rc_context(rc):
        for i, (name, expr, var_text) in enumerate(entries):
            try:
                var = Symbol(var_text)
                func = lambdify(var, expr, modules='numpy')
                ys = np.asarray(func(xs), dtype=float)
            except Exception:
                continue    # 无法数值化的函数（如关系式、分段式）跳过
            if ys.shape != xs.shape:
                continue
            # 令 NaN / Inf 处断开，避免跨越渐近线或奇点连线
            ys = np.where(np.isfinite(ys), ys, np.nan)
            ax.plot(xs, ys, linewidth=1.6, color=_FUNCTION_COLORS[i % len(_FUNCTION_COLORS)],
                    label=name)
            drawn.append(name)

        if not drawn:
            raise ValueError('没有可绘制的函数')

        ax.set_xlabel(entries[0][2] if entries else 'x')
        ax.legend(loc='best', fontsize=8)
        if xlim is not None:
            ax.set_xlim(*xlim)
        if ylim is not None:
            ax.set_ylim(*ylim)

    return fig


# ---- 立体绘图（matplotlib 3D） ----

# ============================================================
# 默认样式
# ============================================================

_STYLE_3D = {
    Point3D:   {'marker': 'o', 'color': '#1f77b4', 'markersize': 6, 'linestyle': 'none'},
    Line3D:    {'color': '#d62728', 'linewidth': 1.5},
    Segment3D: {'color': '#2ca02c', 'linewidth': 2.0},
    Ray3D:     {'color': '#9467bd', 'linewidth': 1.5},
    Plane:     {'color': '#ff7f0e', 'alpha': 0.3, 'linewidth': 0.5},
}


def _merge_style_3d(obj, user_style=None):
    """合并默认样式与用户自定义样式（通过 isinstance 查找，兼容子类）"""
    base = {}
    for cls, sty in _STYLE_3D.items():
        if isinstance(obj, cls):
            base.update(sty)
    if user_style:
        base.update(user_style)
    return base


def _to_float_3d(val):
    """安全转换为 float"""
    try:
        return float(N(val))
    except Exception:
        return float(val)


# ============================================================
# 各类对象的绘图函数
# ============================================================

def _plot_point3d(ax, pt, style, label_text=None):
    """绘制三维点"""
    x, y, z = _to_float_3d(pt.x), _to_float_3d(pt.y), _to_float_3d(pt.z)
    # scatter 与 plot 的参数名不同，需做映射
    scatter_kw = {}
    for k, v in style.items():
        if k == 'markersize':
            scatter_kw['s'] = v ** 2  # scatter 的 s 是面积（点半径平方）
        elif k == 'color':
            scatter_kw['c'] = v
        elif k == 'markeredgecolor':
            scatter_kw['edgecolors'] = v
        elif k in ('marker', 'alpha', 'zorder'):
            scatter_kw[k] = v
    ax.scatter([x], [y], [z], **scatter_kw)
    if label_text:
        ax.text(x, y, z, label_text, fontsize=10)


def _get_line3d_extents(line, xlim, ylim, zlim):
    """获取三维直线在视口范围内的两个端点"""
    p0 = line.projection(Point3D(0, 0, 0))
    d = line.direction
    try:
        dx, dy, dz = _to_float_3d(d.x), _to_float_3d(d.y), _to_float_3d(d.z)
        p0x, p0y, p0z = _to_float_3d(p0.x), _to_float_3d(p0.y), _to_float_3d(p0.z)
    except (TypeError, ValueError):
        return []

    # 用参数 t 表示直线上点：P = p0 + t * d
    # 在六个边界面上求 t
    x1, x2 = xlim
    y1, y2 = ylim
    z1, z2 = zlim

    t_candidates = []
    eps = 1e-12

    if abs(dx) > eps:
        t_candidates.append((x1 - p0x) / dx)
        t_candidates.append((x2 - p0x) / dx)
    if abs(dy) > eps:
        t_candidates.append((y1 - p0y) / dy)
        t_candidates.append((y2 - p0y) / dy)
    if abs(dz) > eps:
        t_candidates.append((z1 - p0z) / dz)
        t_candidates.append((z2 - p0z) / dz)

    valid_pts = []
    for t in t_candidates:
        px = p0x + t * dx
        py = p0y + t * dy
        pz = p0z + t * dz
        if (x1 - eps <= px <= x2 + eps and
            y1 - eps <= py <= y2 + eps and
            z1 - eps <= pz <= z2 + eps):
            valid_pts.append((float(px), float(py), float(pz)))

    if len(valid_pts) >= 2:
        return valid_pts[:2]
    return valid_pts


def _plot_line3d(ax, line, style, xlim=None, ylim=None, zlim=None, label_text=None):
    """绘制三维直线"""
    if xlim is None:
        xlim = ax.get_xlim()
    if ylim is None:
        ylim = ax.get_ylim()
    if zlim is None:
        zlim = ax.get_zlim()
    pts = _get_line3d_extents(line, xlim, ylim, zlim)
    if len(pts) >= 2:
        xs, ys, zs = zip(*pts[:2])
        style_plot = {k: v for k, v in style.items()
                      if k in ('color', 'linewidth', 'linestyle', 'alpha', 'zorder')}
        ax.plot(xs, ys, zs, **style_plot, label=label_text)


def _plot_segment3d(ax, seg, style, label_text=None):
    """绘制三维线段"""
    p1, p2 = seg.points
    xs = [_to_float_3d(p1.x), _to_float_3d(p2.x)]
    ys = [_to_float_3d(p1.y), _to_float_3d(p2.y)]
    zs = [_to_float_3d(p1.z), _to_float_3d(p2.z)]
    style_plot = {k: v for k, v in style.items()
                  if k in ('color', 'linewidth', 'linestyle', 'alpha', 'zorder')}
    ax.plot(xs, ys, zs, **style_plot, label=label_text)


def _plot_ray3d(ax, ray, style, xlim=None, ylim=None, zlim=None, label_text=None):
    """绘制三维射线"""
    if xlim is None:
        xlim = ax.get_xlim()
    if ylim is None:
        ylim = ax.get_ylim()
    if zlim is None:
        zlim = ax.get_zlim()
    src = ray.source
    d = ray.direction
    sx, sy, sz = _to_float_3d(src.x), _to_float_3d(src.y), _to_float_3d(src.z)
    dsx, dsy, dsz = _to_float_3d(d.x), _to_float_3d(d.y), _to_float_3d(d.z)

    # 沿方向延伸到视口外
    rx = sx + 1e6 * dsx
    ry = sy + 1e6 * dsy
    rz = sz + 1e6 * dsz

    temp_line = Line3D(src, Point3D(rx, ry, rz))
    pts = _get_line3d_extents(temp_line, xlim, ylim, zlim)
    all_pts = [(sx, sy, sz)]
    for px, py, pz in pts:
        dx, dy, dz = px - sx, py - sy, pz - sz
        if dx * dsx + dy * dsy + dz * dsz > 0:
            all_pts.append((px, py, pz))
    if len(all_pts) >= 2:
        xs, ys, zs = zip(*all_pts)
        style_plot = {k: v for k, v in style.items()
                      if k in ('color', 'linewidth', 'linestyle', 'alpha', 'zorder')}
        ax.plot(xs, ys, zs, **style_plot, label=label_text)


def _plot_plane(ax, plane, style, xlim=None, ylim=None, zlim=None, label_text=None):
    """绘制平面（在视口范围内的矩形网格面）"""
    if xlim is None:
        xlim = ax.get_xlim()
    if ylim is None:
        ylim = ax.get_ylim()
    if zlim is None:
        zlim = ax.get_zlim()
    x1, x2 = xlim
    y1, y2 = ylim
    z1, z2 = zlim

    # 获取平面方程 Ax + By + Cz + D = 0
    n = plane.normal_vector
    A, B, C = _to_float_3d(n[0]), _to_float_3d(n[1]), _to_float_3d(n[2])
    # 求 D：代入平面上一点
    some_pt = plane.projection(Point3D(0, 0, 0))
    px0, py0, pz0 = _to_float_3d(some_pt.x), _to_float_3d(some_pt.y), _to_float_3d(some_pt.z)
    D = -(A * px0 + B * py0 + C * pz0)

    if label_text:
        ax.text(px0, py0, pz0, label_text, fontsize=10,
                color=style.get('color', '#ff7f0e'))

    eps = 1e-12

    # 生成采样点网格，裁剪到视口范围内
    step = 0.5 * max(x2 - x1, y2 - y1, z2 - z1) / 8
    xs = np.arange(x1, x2 + step, step)
    ys = np.arange(y1, y2 + step, step)
    xs_2d, ys_2d = np.meshgrid(xs, ys)

    if abs(C) > eps:
        # 平面非竖直，用 z = -(Ax + By + D) / C
        zs_2d = -(A * xs_2d + B * ys_2d + D) / C
        mask = (zs_2d >= z1) & (zs_2d <= z2)
        if not np.any(mask):
            return
        xs_plot = np.where(mask, xs_2d, np.nan)
        ys_plot = np.where(mask, ys_2d, np.nan)
        zs_plot = np.where(mask, zs_2d, np.nan)
        color = style.get('color', '#ff7f0e')
        alpha = style.get('alpha', 0.3)
        edge_color = style.get('edgecolor', None)
        ax.plot_surface(xs_plot, ys_plot, zs_plot,
                        color=color, alpha=alpha,
                        edgecolor=edge_color, linewidth=0.2,
                        shade=True, antialiased=True)
    elif abs(B) > eps:
        # 用 y 表示
        xs_2d, zs_2d = np.meshgrid(xs, np.arange(z1, z2 + step, step))
        ys_2d = -(A * xs_2d + C * zs_2d + D) / B
        mask = (ys_2d >= y1) & (ys_2d <= y2)
        if not np.any(mask):
            return
        xs_plot = np.where(mask, xs_2d, np.nan)
        ys_plot = np.where(mask, ys_2d, np.nan)
        zs_plot = np.where(mask, zs_2d, np.nan)
        color = style.get('color', '#ff7f0e')
        alpha = style.get('alpha', 0.3)
        ax.plot_surface(xs_plot, ys_plot, zs_plot,
                        color=color, alpha=alpha, linewidth=0.2,
                        shade=True, antialiased=True)
    elif abs(A) > eps:
        # 用 x 表示
        ys_2d, zs_2d = np.meshgrid(ys, np.arange(z1, z2 + step, step))
        xs_2d = -(B * ys_2d + C * zs_2d + D) / A
        mask = (xs_2d >= x1) & (xs_2d <= x2)
        if not np.any(mask):
            return
        xs_plot = np.where(mask, xs_2d, np.nan)
        ys_plot = np.where(mask, ys_2d, np.nan)
        zs_plot = np.where(mask, zs_2d, np.nan)
        color = style.get('color', '#ff7f0e')
        alpha = style.get('alpha', 0.3)
        ax.plot_surface(xs_plot, ys_plot, zs_plot,
                        color=color, alpha=alpha, linewidth=0.2,
                        shade=True, antialiased=True)


# ============================================================
# 主入口
# ============================================================

def draw3d(objects, figsize=(8.0, 6.0), dpi=100,
           show_axis=True, show_grid=True, auto_scale=True,
           xlim=None, ylim=None, zlim=None, margin=0.15,
           elev=25, azim=-60, theme='light'):
    """将 sympy 三维几何对象列表绘制为 3D matplotlib Figure

    Parameters
    ----------
    objects : list of (obj, style_dict_or_None)
        三维几何对象列表。每项为 (sympy几何对象, 样式字典或None)。
        支持类型：Point3D, Line3D, Segment3D, Ray3D, Plane
    figsize : tuple, default (8.0, 6.0)
        Figure 尺寸（英寸）
    dpi : int, default 100
        分辨率
    show_axis : bool, default True
        是否显示坐标轴
    show_grid : bool, default True
        是否显示网格
    auto_scale : bool, default True
        是否根据对象自动计算坐标范围
    xlim, ylim, zlim : tuple or None
        手动指定坐标范围
    margin : float, default 0.15
        自动缩放时的边距比例
    elev : float, default 25
        3D 视图仰角
    azim : float, default -60
        3D 视图方位角

    Returns
    -------
    matplotlib.figure.Figure
    """
    fig = Figure(figsize=figsize, dpi=dpi)
    ax = fig.add_subplot(111, projection='3d')

    # 按主题设置 Figure / 3D 坐标轴配色（面板、刻度）
    from core.render import applyPlotTheme
    _bg, fg, grid_c, axis_c = applyPlotTheme(fig, ax, theme)
    try:
        for aname in ('xaxis', 'yaxis', 'zaxis'):
            getattr(ax, aname)._axinfo['grid']['color'] = grid_c
    except Exception:
        pass

    # 自动计算坐标范围
    if auto_scale and xlim is None and ylim is None:
        bbox = _compute_bbox3d(objects)
        if bbox:
            xmin, xmax, ymin, ymax, zmin, zmax = bbox
            dx = max((xmax - xmin) * margin, 1.0)
            dy = max((ymax - ymin) * margin, 1.0)
            dz = max((zmax - zmin) * margin, 1.0)
            xlim = (xmin - dx, xmax + dx)
            ylim = (ymin - dy, ymax + dy)
            zlim = (zmin - dz, zmax + dz)

    # 绘制每个对象（rc_context 让标注/文字颜色跟随主题前景色）
    import matplotlib as _mpl
    with _mpl.rc_context({'text.color': fg, 'axes.labelcolor': fg}):
        for obj, user_style in objects:
            style = _merge_style_3d(obj, user_style)
            label_text = style.pop('label', None)

            if isinstance(obj, Point3D):
                _plot_point3d(ax, obj, style, label_text)

            elif isinstance(obj, Line3D):
                _plot_line3d(ax, obj, style, xlim, ylim, zlim, label_text)

            elif isinstance(obj, Segment3D):
                _plot_segment3d(ax, obj, style, label_text)

            elif isinstance(obj, Ray3D):
                _plot_ray3d(ax, obj, style, xlim, ylim, zlim, label_text)

            elif isinstance(obj, Plane):
                _plot_plane(ax, obj, style, xlim, ylim, zlim, label_text)

    # 坐标轴与网格
    if xlim:
        ax.set_xlim(*xlim)
    if ylim:
        ax.set_ylim(*ylim)
    if zlim:
        ax.set_zlim(*zlim)

    ax.set_xlabel('X', color=fg)
    ax.set_ylabel('Y', color=fg)
    ax.set_zlabel('Z', color=fg)

    if show_grid:
        ax.grid(True, linestyle='--', alpha=0.6, color=grid_c)
    if not show_axis:
        ax.set_axis_off()

    ax.view_init(elev=elev, azim=azim)
    fig.tight_layout()
    return fig


# ============================================================
# 自动边界计算
# ============================================================

def _compute_bbox3d(objects):
    """计算所有三维对象的包围盒 (xmin, xmax, ymin, ymax, zmin, zmax)"""
    all_x, all_y, all_z = [], [], []

    for obj, _ in objects:
        pts = _collect_points_3d(obj)
        for p in pts:
            try:
                all_x.append(_to_float_3d(p.x))
                all_y.append(_to_float_3d(p.y))
                all_z.append(_to_float_3d(p.z))
            except (TypeError, ValueError):
                continue

    if not all_x:
        return None

    xmin, xmax = min(all_x), max(all_x)
    ymin, ymax = min(all_y), max(all_y)
    zmin, zmax = min(all_z), max(all_z)

    if abs(xmax - xmin) < 1e-12:
        xmin -= 1
        xmax += 1
    if abs(ymax - ymin) < 1e-12:
        ymin -= 1
        ymax += 1
    if abs(zmax - zmin) < 1e-12:
        zmin -= 1
        zmax += 1

    return xmin, xmax, ymin, ymax, zmin, zmax


def _collect_points_3d(obj):
    """从三维几何对象中提取所有特征点"""
    if isinstance(obj, Point3D):
        return [obj]
    elif isinstance(obj, (Line3D, Segment3D)):
        return list(obj.points)
    elif isinstance(obj, Ray3D):
        return [obj.source]
    elif isinstance(obj, Plane):
        # 平面上取原点投影作为代表点
        return [obj.projection(Point3D(0, 0, 0))]
    return []

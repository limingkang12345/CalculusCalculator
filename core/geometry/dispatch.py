"""平面与立体几何操作的统一调度。"""

from core.geometry.parse import (
    _build_line_from_strs,
    _build_plane_from_strs,
    _parse_point,
    _parse_point3d,
)
from core.geometry.plane import (
    angle_between_lines,
    circle_area_func,
    circle_circumference,
    circle_intersection,
    circle_tangent_lines,
    collinear_check,
    line_equation,
    line_intersection,
    line_slope,
    midpoint,
    parallel_check,
    perpendicular_check,
    point_distance,
    point_to_line_distance,
    polygon_area_func,
    polygon_perimeter_func,
    reflect_point,
    rotate_point,
    translate_point,
    triangle_analysis,
    triangle_area,
    triangle_centroid,
    triangle_circumcenter,
    triangle_incenter,
    triangle_orthocenter,
    triangle_perimeter,
    vector_angle,
    vector_dot,
    vector_from_points,
    vector_length,
)
from core.geometry.solid import (
    are_coplanar,
    line3d_angle,
    line3d_direction,
    line3d_intersection,
    line3d_parallel_check,
    line3d_perpendicular_check,
    line_plane_angle,
    oblique_area_ratio,
    oblique_isometric_factor,
    oblique_project,
    oblique_project_area,
    oblique_project_length_y,
    oblique_project_points,
    oblique_restore_area,
    oblique_restore_point,
    plane_angle_between,
    plane_contains_line,
    plane_contains_point,
    plane_equation_from_points,
    plane_intersection,
    plane_line_intersection,
    plane_normal_vector,
    plane_parallel_check,
    plane_perpendicular_check,
    plane_projection_of_line,
    point3d_distance,
    point3d_midpoint,
    point3d_projection_on_line,
    point3d_projection_on_plane,
    point3d_to_line_distance,
    point3d_to_plane_distance,
    tetrahedron_volume,
    vector3d_angle,
    vector3d_cross,
    vector3d_dot,
    vector3d_from_points,
    vector3d_length,
)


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

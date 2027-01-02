"""几何对象的字符串解析与构造。"""

from sympy import Line3D, Plane, Point, Point3D

from core.sympify import sympify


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

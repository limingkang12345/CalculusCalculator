"""旧版本存档的格式兼容修正。"""

from core.sympify import sympify


def _fix_old_format(obj, cat, val_str, fs):
    """向后兼容：旧格式用 equation() 存了线和圆的方程字符串，需从方程重建对象"""
    from sympy import Line, Circle
    if cat == "直线" and not isinstance(obj, Line):
        try:
            obj = Line(sympify(val_str, fs))
        except Exception: pass
    elif cat == "圆" and not isinstance(obj, Circle):
        try:
            obj = Circle(sympify(val_str, fs))
        except Exception: pass
    return obj


def _fix_old_format_3d(obj, cat, val_str, fs):
    """向后兼容：3D 旧格式用 equation() 存了平面方程"""
    from sympy.geometry import Line3D, Plane
    if cat == "直线" and not isinstance(obj, Line3D):
        try:
            obj = Line3D(sympify(val_str, fs))
        except Exception: pass
    elif cat == "平面" and not isinstance(obj, Plane):
        try:
            obj = Plane(sympify(val_str, fs))
        except Exception: pass
    return obj

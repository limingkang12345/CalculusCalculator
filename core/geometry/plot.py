"""平面与立体几何的 matplotlib 绘图。"""

from matplotlib.figure import Figure
from matplotlib.patches import Circle as MplCircle
import numpy as np
from sympy import (
    Circle,
    Line,
    Line3D,
    N,
    Plane,
    Point,
    Point3D,
    Polygon,
    Ray,
    Ray3D,
    Segment,
    Segment3D,
    Symbol,
    Triangle,
)
from sympy.geometry.line import LinearEntity3D


_STYLE_2D = {
    Point:     {'marker': 'o', 'color': '#1f77b4', 'markersize': 6, 'linestyle': 'none'},
    Line:      {'color': '#d62728', 'linewidth': 1.5},
    Segment:   {'color': '#2ca02c', 'linewidth': 2.0},
    Ray:       {'color': '#9467bd', 'linewidth': 1.5},
    Circle:    {'edgecolor': '#ff7f0e', 'facecolor': 'none', 'linewidth': 1.5},
    Triangle:  {'color': '#1f77b4', 'linewidth': 1.5, 'marker': 'o', 'markersize': 4},
    Polygon:   {'color': '#1f77b4', 'linewidth': 1.5, 'marker': 'o', 'markersize': 4},
}



def applyPlotTheme(fig, ax, theme='light'):
    """将 matplotlib Figure/Axes 适配为浅色 / 深色主题配色。

    参数:
        fig: matplotlib.figure.Figure
        ax: matplotlib Axes（2D 或 3D）
        theme: 'light' 或 'dark'
    返回:
        (bg, fg, grid_color, axis_color)，供调用方继续设置网格、坐标轴线等。
    """
    dark = theme == 'dark'
    if dark:
        bg, fg, grid_c, axis_c = '#202124', '#e8eaed', '#5f6368', '#9aa0a6'
    else:
        bg, fg, grid_c, axis_c = 'white', 'black', '#cccccc', 'black'

    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    ax.tick_params(colors=fg)
    from mpl_toolkits.mplot3d import Axes3D
    if isinstance(ax, Axes3D):
        # 3D 轴没有 spines，改为设置三个坐标轴面板的颜色
        for aname in ('xaxis', 'yaxis', 'zaxis'):
            axi = getattr(ax, aname, None)
            if axi is not None:
                try:
                    axi.pane.set_facecolor(bg)
                    axi.pane.set_edgecolor(axis_c)
                except Exception:
                    pass
    else:
        for spine in ax.spines.values():
            spine.set_color(axis_c)
    return bg, fg, grid_c, axis_c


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

"""代数计算：求导、积分、函数性质、表达式变形、方程与不等式求解。"""

from core.algebra.calculus import (
    derivative,
    yinhanshu_derivative,
    integral,
    frange,
    monotonic_interval,
    odd_or_even,
    period,
    mvalues,
    get_function_attr,
)

from core.algebra.simplify import simplifies, _as_float, _radsimp_safe, _expand_imageset

from core.algebra.solvers import (
    solve_fangcheng,
    solve_weifenfangcheng,
    solve_fangchengzu,
    solve_budengshi,
    solve_budengshizu,
    solve_sanjiaoxing,
)

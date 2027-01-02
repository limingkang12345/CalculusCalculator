"""功能集成页：定义区、计算区与绘图区。

定义区与计算区共用同一套输入表引擎：每种类型由 _Spec 描述，_Spec.rows 依当前
取值给出行定义 (标题, 默认值, 角色)，_InputTable 据此生成控件、缓存取值并处理联动。
平面 / 立体几何只是"带两个下拉框、参数行随创建方式变化"的一种规格。

绘图区与「平面绘图」「立体几何绘图」标签页一致，直接取用 parent.pjs / parent.ljs
中已定义的几何对象绘制为 matplotlib 图表。

行角色决定控件类型与保存时取值的解析方式：
    VALUE     数值 / 表达式，原样传给构造函数（由其内部 sympify）
    SELECT    下拉框，选项固定，取值为选项原文（与语言无关）
    QUANTITY  数字框，其后的变长行按该数量展开
    POINT / LINE / SEGMENT / TRIANGLE / PLANE
              已定义的几何对象，控件为「已定义对象名称」下拉框，
              保存时按名称查对象
    INTEGER   整数

几何创建方式的规格表（PLANE_GEOMETRY / SOLID_GEOMETRY）每项为
(创建方式名称, 参数行, 结果类别, 构造函数名)，参数顺序与
core/geometry.py 中平面 / 立体构造函数的形参顺序一致。"""

from ui.pages.functions.specs import (
    tr,
    CALC_FUNCTION_NAMES,
    DEF_TYPE_NAMES,
    CALC_GEO_INDEX,
    CALC_TRANSFORM_INDEX,
    CALC_TRIANGLE_INDEX,
    TRIANGLE_PARTS,
    TRIANGLE_KEYS,
    AREA_WEIGHTS,
    DRAW_MODE_NAMES,
    DRAW_FUNC_INDEX,
    RECENT_RESULT_LIMIT,
    RECENT_TYPE_LIMIT,
    CALC_ENGINE_NAMES,
    TRANSFORM_NAMES,
    TRANSFORM_PIVOT,
    TRANSFORM_SUBST,
    VALUE,
    SELECT,
    QUANTITY,
    POINT,
    LINE,
    SEGMENT,
    TRIANGLE,
    CIRCLE,
    PLANE,
    INTEGER,
    ROLE_CATEGORY,
    CATEGORY_ROLE,
    NAME_PREFIX,
    PLANE_GEOMETRY,
    SOLID_GEOMETRY,
    GEOMETRY,
    _NEEDS_FS,
    PLANE_OPS,
    SOLID_OPS,
    OPS,
    _LINE_PAIR_OPS,
    _LINE_POINT_OPS,
    _TRIANGLE_OPS,
    _FS_OPS,
    _Spec,
    group_rows,
    geometry_rows,
    expand_rows,
    geometry_op_rows,
    triangle_rows,
    calc_rows,
    transform_rows,
)

from ui.pages.functions.table import (
    _CellClickFilter,
    _CellWheelFilter,
    _CellReturnFilter,
    _SplitterHandleFilter,
    field_text,
    attr_default,
    int_value,
    clip_text,
    source_text,
    get_cell_text,
    set_widget_text,
    connect_cell_clicked,
    connect_cell_wheel,
    connect_cell_changed,
    clear_table,
    _TypeCombo,
    _InputTable,
)

from ui.pages.functions.specs import (
    tr,
    CALC_FUNCTION_NAMES,
    DEF_TYPE_NAMES,
    CALC_GEO_INDEX,
    CALC_TRANSFORM_INDEX,
    CALC_TRIANGLE_INDEX,
    TRIANGLE_PARTS,
    TRIANGLE_KEYS,
    AREA_WEIGHTS,
    DRAW_MODE_NAMES,
    DRAW_FUNC_INDEX,
    RECENT_RESULT_LIMIT,
    RECENT_TYPE_LIMIT,
    CALC_ENGINE_NAMES,
    TRANSFORM_NAMES,
    TRANSFORM_PIVOT,
    TRANSFORM_SUBST,
    VALUE,
    SELECT,
    QUANTITY,
    POINT,
    LINE,
    SEGMENT,
    TRIANGLE,
    CIRCLE,
    PLANE,
    INTEGER,
    ROLE_CATEGORY,
    CATEGORY_ROLE,
    NAME_PREFIX,
    PLANE_GEOMETRY,
    SOLID_GEOMETRY,
    GEOMETRY,
    _NEEDS_FS,
    PLANE_OPS,
    SOLID_OPS,
    OPS,
    _LINE_PAIR_OPS,
    _LINE_POINT_OPS,
    _TRIANGLE_OPS,
    _FS_OPS,
    _Spec,
    group_rows,
    geometry_rows,
    expand_rows,
    geometry_op_rows,
    triangle_rows,
    calc_rows,
    transform_rows,
)

from ui.pages.functions.table import (
    _CellClickFilter,
    _CellWheelFilter,
    _CellReturnFilter,
    _SplitterHandleFilter,
    field_text,
    attr_default,
    int_value,
    clip_text,
    source_text,
    get_cell_text,
    set_widget_text,
    connect_cell_clicked,
    connect_cell_wheel,
    connect_cell_changed,
    clear_table,
    _TypeCombo,
    _InputTable,
)

from ui.pages.functions.dispatch import (
    need,
    plane_module,
    solid_module,
    resolve_args,
    resolve_one,
    build_geometry,
    geometry_method,
    describe,
    line_points,
    plane_op,
    solid_op,
    compute_geometry,
    op_params,
    join_label,
    result_candidates,
)

from ui.pages.functions.page import Functions

"""表达式画布：SymPy → 自定义表达式树 → 分层着色 LaTeX → MathJax。"""

from __future__ import annotations

import sys

from expr_calculator.canvas.web import (
    BASE_DIR,
    MATHJAX_FILE,
    _page_texts,
    _page_language,
    _MATHJAX_LOADER,
    page_html,
)

from expr_calculator.canvas.tokens import (
    CTX,
    _INTERSECTION_SYMBOLS,
    _ROLE_LABELS,
    _CONIC_LABELS,
    _ROLE_TEXT_LIMIT,
    _card_role,
    _conic_label,
    _tree_symbols,
    _expression_symbols,
    _shared_symbols,
    _has_free_parameters,
    _gate_role,
    _INTENT_RANK,
    _sort_actions,
    _is_coordinate_card,
    _has_intersection_symbols,
    _t,
    _html_text,
    _css_text,
)

from expr_calculator.canvas.theme import (
    _THEME_CSS,
    _GROUP_COLORS,
    _QSS,
    _PALETTES,
    _normalize_theme,
    _qss,
    _DARK_NODE_COLORS,
    _display_color,
)

from expr_calculator.canvas.web import (
    BASE_DIR,
    MATHJAX_FILE,
    _page_texts,
    _page_language,
    _MATHJAX_LOADER,
    page_html,
)

from expr_calculator.canvas.bridges import CanvasItem, SelectionBridge, DialogBridge

from expr_calculator.canvas.bridges import CanvasItem, SelectionBridge, DialogBridge

from expr_calculator.canvas.dialogs.expression import (
    ExpressionDialog,
    TransformDialog,
    _normalize_equation_text,
    _open_formula_editor,
    _open_cache_dialog,
    _insert_into_cache,
    _wire_line_edits,
)

from expr_calculator.canvas.dialogs.solve import (
    _parse_point_text,
    _format_number,
    _format_range,
    _finite_solution_roots,
    SolveDialog,
    _numeric_value,
    _coordinate_value,
    _directrix_value,
    _normalize_line,
    _solution_is_real,
    _term_degree,
    _order_terms,
)

from expr_calculator.canvas.dialogs.solve import (
    _parse_point_text,
    _format_number,
    _format_range,
    _finite_solution_roots,
    SolveDialog,
    _numeric_value,
    _coordinate_value,
    _directrix_value,
    _normalize_line,
    _solution_is_real,
    _term_degree,
    _order_terms,
)

from expr_calculator.canvas.dialogs.equation import (
    COMMON_EQUATIONS,
    GENERAL_CONDITIONS,
    TYPE_CONDITIONS,
    STANDARD_PARABOLA_VARIANTS,
    _condition_equations,
    PARABOLA_OPENINGS,
    _check_curve_equation,
    _tidy_expression,
    CommonEquationDialog,
)

from expr_calculator.canvas.dialogs.equation import (
    COMMON_EQUATIONS,
    GENERAL_CONDITIONS,
    TYPE_CONDITIONS,
    STANDARD_PARABOLA_VARIANTS,
    _condition_equations,
    PARABOLA_OPENINGS,
    _check_curve_equation,
    _tidy_expression,
    CommonEquationDialog,
)

from expr_calculator.canvas.dialogs.objects import (
    AddObjectDialog,
    GEOMETRY_TYPES,
    _line_expression,
    _line_coefficients,
    _curve_expression,
    _intersections,
    _point_line_distance,
    _triangle_area,
)

from expr_calculator.canvas.dialogs.geometry import GeometryDialog

from expr_calculator.canvas.window import _state_layout_mode, MainWindow, main

from expr_calculator.canvas.web import PAGE, DIALOG_PAGE

if __name__ == "__main__":
    sys.exit(main())

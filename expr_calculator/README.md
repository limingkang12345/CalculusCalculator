# 表达式画布（Expression Canvas）

解几计算器：一个**不预设解题流程**的解析几何画布。

你把曲线、直线、点摆上去，自己决定走哪条路线——联立、韦达、齐次化、曲线系、消参——
工具只负责把每一步算准，并把结果变成可以继续操作的卡片。适合验证思路、对照不同解法，
而不是"点一下出答案"。

---

## 目录

- [定位与边界](#定位与边界)
- [快速开始](#快速开始)
- [操作模型](#操作模型)
  - [四类操作](#四类操作)
  - [三个入口](#三个入口)
  - [统一对话框](#统一对话框)
  - [结果反馈](#结果反馈)
- [一条完整题例](#一条完整题例)
- [卡片、分组与收纳](#卡片分组与收纳)
- [常用对象与条件创建](#常用对象与条件创建)
- [架构与调用链](#架构与调用链)
- [圆锥曲线内核 `conic_core`](#圆锥曲线计算内核-conic_core)
- [表达式树 `expr_tree`](#表达式树模块-expr_tree)
- [交互速查表](#交互速查表)
- [扩展：新增一个操作](#扩展新增一个操作)
- [性能约定](#性能约定)
- [翻译维护](#翻译维护)
- [设计约定与限制](#设计约定与限制)
- [常见问题](#常见问题)
- [后续方向](#后续方向)

---

## 定位与边界

**做**：符号计算、几何量、条件化关系、定值与范围判定、轨迹、参数方程、齐次化。
**不做**：题型模板、解题向导、步骤推荐（"下一步该用哪个公式"由你决定）。
**为什么**：一道题常有多种解法，工具替你决定就等于替你思考；这里只保证每条支路都能算到底。

---

## 快速开始

1. 菜单「功能 → 解几计算器」打开画布；
2. 右下角「＋」添加对象：常用几何对象（圆 / 直线 / 椭圆 / 双曲线 / 抛物线 / 点）、
   直接输入（表达式 / 方程 / 函数）、几何表达式（距离 / 交点 / 中点 / 面积）；
3. 点一张卡片 → 右键，或看右栏「选择」区，按分组挑操作；
4. 对话框里勾选想要的结果 → 「生成卡片」。

装不下时按 `Ctrl+K` 打开「全部操作」，按学名搜（通径、韦达、齐次化、弦长、轨迹）。

---

## 操作模型

### 四类操作

全部计算共 25 项，按**意图**分成四类。每项都声明"需要选什么"，缺的时候菜单里灰显并注明原因。

**求量**——算出一个数值或表达式：

| 操作 | 需要选择 | 产出 |
|---|---|---|
| 极线 / 切线 / 切点弦 | 曲线 + 点 | 极线方程；点在曲线上时为切线，外点另给两个切点 |
| 中点弦 | 曲线 + 点 | 以该点为中点的弦、弦长、中点 |
| 焦点与准线 | 曲线 | 焦点、准线、渐近线、离心率、通径 |
| 焦半径 | 曲线 + 点 | 到两焦点的距离 |
| 弦长与判别式 | 曲线 + 直线 | 弦长、Δ、两根和、两根积 |
| 三角形面积 | 曲线 + 直线 + 点 | 以弦为底的三角形面积 |
| 两点关系 | 点 + 点 | 距离、斜率、过两点的直线 |
| 点与直线 | 点 + 直线 | 距离、垂足、垂线、平行线、坐标替换 |
| 线段比值 | 点 × 3 | `|AB|/|AC|` 与平方比 |

**造关系**——把几何条件变成式子：

| 操作 | 需要选择 | 产出 |
|---|---|---|
| 把点代入曲线方程 | 曲线 + 点 | 关系式，如 `x0²/4−y0²/3=1` |
| 韦达代入 | 曲线 + 直线 + 目标卡 | 消去 x₁、y₁、x₂、y₂ 后的式子或参数关系 |
| 联立方程 | 任意两张方程卡 | 赋值卡，或两根和 / 积 / 判别式 |
| 组合表达式 | 表达式 + 表达式 | 按含 A、B 的公式算出的结果 |
| 按关系化简 | 表达式 + 关系式 | 在关系下化简（根式按内部多项式化简）|
| 二次曲线系 | 曲线 + 曲线 | `F₁+λF₂` |
| 平移齐次化 | 曲线 + 定点 | 平移后方程、齐次化结果、`k₁+k₂`、`k₁k₂` |

**造对象**——生成新的点或方程：

| 操作 | 需要选择 | 产出 |
|---|---|---|
| 参数方程 | 曲线 | `x(t)`、`y(t)` |
| 两曲线交点 | 曲线 + 曲线 | 公共点坐标卡 |
| 拆出坐标 | 点 | `x = …`、`y = …` 两张卡 |
| 按比例取点 | 点 + 点 | `A + λ·AP` 或定比 `AP:PB=μ` 的点卡 |
| 点的线性组合 | 点 + 点 | `αA + βB` 的点卡 |

**判定**——判断、求范围、求轨迹：

| 操作 | 需要选择 | 产出 |
|---|---|---|
| 求最值 / 值域 | 含参表达式（+ 约束）| 最值与取等条件、参数区间 |
| 参数范围 | 曲线 + 直线 | 有交点时参数的上下界 |
| 轨迹方程 | 两张参数式（+ 条件卡）| 消参后的轨迹方程 |
| 含参定点 | 含参直线 + 关系式 | 各分支的定点与分支直线 |

### 三个入口

| 入口 | 位置 | 特点 |
|---|---|---|
| 右键菜单 | 卡片上 | 上下文相关，按四类分组，每组 ≤6 项、整单 ≤12 项，其余进「更多」 |
| 右栏「选择」区 | 工具箱上半段 | 同一份清单，可滚动，每项带一句说明 |
| 全部操作 | `Ctrl+K` / 右栏按钮 | 全量列表，可搜名称与学名，标注「缺 曲线卡」 |

三者由同一份 `ActionSpec` 注册表生成，不存在"这个入口有、那个没有"。

**缺对象时自动补全**：只选一张曲线卡就点「韦达代入」，会从画布上补齐直线与目标卡，
对话框顶部显示实际用到的卡片；画布上压根没有这类卡时提示「还需要：直线卡」。

### 统一对话框

只有一个计算对话框：打开即算出结果清单 → 逐项勾选 → 生成卡片。

- 韦达代入可选「覆盖目标卡片」，就地改写而不是新增；
- 出错不弹模态框，框内一行红字 + 一句建议（如"改用 x=my+t 设法"）；
- 点与直线、两点关系一次列全 6 项 / 3 项，不必分多次操作。

### 结果反馈

| 反馈 | 位置 | 含义 |
|---|---|---|
| 成立前提 | 卡片底部 | 如 `Δ > 0`；符号可判定为正时自动省略 |
| 校验角标 | 卡片右上 | `✓` 表示做过数值核对（切线过切点、切点落曲线、弦长与两点距离一致），未核对不标 |
| 来源链 | 卡片左下 | `#3 来源：#1 椭圆、#2 直线`，悬停看全 |
| 下一步 | 状态栏 | `已添加 4 张卡片 · 下一步：#4 可求最值` |

---

## 一条完整题例

抛物线 `y²=4x`，`T(3,0)`，`A(1,t)`，直线 `l` 交抛物线于 `P、Q` 且 `AP⊥AQ`，
`H` 是 `A` 到 `PQ` 的垂足。求 `t=1, PQ⊥x 轴` 时的 `|TH|`，以及 `t=0` 时 `H` 的轨迹。

1. 加曲线 `y^2=4*x`、直线 `x=m`、点 `A(1,1)`；
2. 输入目标式 `(x1-1)*(x2-1)+(y1-1)*(y2-1)`，与曲线、直线一起选中 → **韦达代入** → `m²−6m+2`；
3. 点 `A` + 直线 → **点与直线** → 勾「垂足」→ `H(m,1)`；
4. 点 `T(3,0)` + `H` → **两点关系** → `|TH| = √((m−3)²+1)`；
5. 输入 `m^2-6*m+2=0` → **按关系化简** → `2√2`。

第二问：换成直线 `x=m*y+c`，韦达代入得 `c²−6c+1−4m²`；垂足得
`((c+m²)/(m²+1), m(1−c)/(m²+1))`；拆出坐标后与条件卡一起走 **轨迹方程** →
`x²−6x+y²+1=0`，即 `(x−3)²+y²=8`。

全程没有一步"点一下出答案"，但每一步都能被单独检验——这正是这个工具的用法。

---

## 卡片、分组与收纳

- **编号与来源**：左下 `#3 来源：#1 椭圆`；同一次操作产生的卡片属于一组，顶部同色细条，点击任一张高亮同组。
- **折叠**：单卡可折叠（折叠后仍渲染公式，不响应节点交互）。
- **组内收纳**：右键「折叠同组中间步骤」只折本组产物，被别的卡当作来源的输入卡与最新结果不折；右栏「整理画布」一次处理所有组。
- **存储区**：画布左侧一行一条、只渲染，点击加入计算区；可过滤；写入存档。
- **大公式**：节点数超过阈值的卡片只渲染、不装节点级命中区，并在卡片上提示；这类式子可用「变 → 因式分解」压缩（实测 819 字符可压到 327）。

---

## 常用对象与条件创建

| 类型 | 形式 | 参数 |
|---|---|---|
| 点 | P(x₀, y₀) | name（卡片标题）、x₀、y₀（可写符号）|
| 圆 | (x−a)²+(y−b)²=r² | a、b、r |
| 直线 | Ax+By+C=0 / y=kx+m | A、B、C / k、m |
| 椭圆 | x²/a²+y²/b²=1 | **a、b 为半轴长** |
| 双曲线 | x²/a²−y²/b²=1 / y²/a²−x²/b²=1 | **a、b 为半轴长** |
| 抛物线 | y²=2px 等四种标准式 + y=a(x−h)²+k | p / a、h、k |

「通过条件创建」按半轴联立求解：过 `(−2,0)` 与 `(−4,3)` 的双曲线给出 `x²/4−y²/3=1`，
解出几组就生成几张卡。通用条件为「通过点」「参数关系」，各类型另有专属条件
（斜率 / 截距 / 圆心所在直线 / 半径 / 离心率 / 轴长 / 焦距 / 准线 / 焦点坐标）。

**约束列表**（求最值 / 值域时）：按「类型 + 添加」逐条加入——变量范围（不等式）、
直线与曲线有交点（选画布已有两卡，自动取判别式前提）、参数为正；下方实时预览参数可取范围。

---

## 架构与调用链

```
expr_calculator/
├── expr_viewer.py        # 主窗口、页面、桥接、卡片与历史（Qt 侧）
├── canvas_tools.py       # ActionDialog / ConstraintEditor / ActionCatalogDialog
├── conic_actions.py      # 操作注册表：ActionSpec + Result + 纯计算 run()
├── conic.py              # 曲线 / 直线 / 弦的对象封装
├── system_solver.py      # 联立方程的纯计算（直接求解 / 韦达）
├── conic_core/           # 消元与判定内核（纯函数、零 Qt）
├── expr_tree/            # 表达式树、LaTeX 生成（零 Qt）
└── i18n/update_translations.py  # 翻译词条生成
```

一次操作的完整路径：

```
选中卡片 → _card_actions / _selection_actions 生成菜单项（含意图、说明、可用性）
        → _run_action(key, ids) → _select_for_spec 按 roles 排序、缺则从画布补全
        → ActionDialog 调 spec.run(items, options) 得到 Result 列表
        → 勾选后 from_sympy → _add_tool_results 落卡（带 guards / check / 来源 / 方法）
        → _next_step_hint 在状态栏给出下一步
```

`run()` 只认 SymPy，不碰任何界面对象，因此每个操作都能在测试里直接调用。

---

## 工作原理

```
输入字符串
   │ parse_sympy(evaluate=False)
   ▼
SymPy 表达式（保留输入顺序与括号）
   │ from_sympy(ordered=False)
   ▼
自定义表达式树 Expr
   │ LatexPrinter(colorize=True, id_prefix="c1__")
   ▼
带 \cssId 的 LaTeX + node_info/node_map
   │ MathJax tex-svg.js
   ▼
SVG（点击/悬停命中矩形由 JS 后处理添加）
```

- 输入包含顶层等号（如 `x=y`、`(x^2=4)`）时，`parse_sympy` 先拆成左右两式，返回 `sympy.Eq(..., evaluate=False)`，再转换为自定义 `Eq` 节点。
- 每个节点被包上 `\cssId{c1__l{层}-n{序号}}{...}`，层色通过 CSS 选择器 `g[id*="__l0-"]` 等控制。
- MathJax 排版完成后，JS 为每个节点插入透明命中矩形，并生成交互用的操作命中层。
- 画布与对话框通过 `QWebChannel` 和 Python 通信（选中、交换、展开、拖拽、变形、确认等）。

---

## 圆锥曲线计算内核 `conic_core`

`conic.py` 只做「曲线 / 直线 / 弦」的对象封装，所有消元与判定在 `conic_core/` 完成，
纯函数、不依赖 Qt：

| 模块 | 职责 |
|---|---|
| `guards.py` | 成立前提（判别式、分母、二次项系数），`Guard` / `GuardSet` / `sign_of` |
| `ideal.py` | `ConstraintSet`：约束集 → 饱和基 → 正规形；`eliminate` 求参数侧条件 |
| `decide.py` | `decide` 把目标式判为恒等 / 定值 / 条件 / 矛盾 / 不可判定，`check_instances` 数值回代 |
| `derive.py` | 极线 / 切线 / 中点弦 / 焦点与准线 / 焦半径 / 曲线系等派生量 |
| `extremum.py` | 极值、参数范围与存在性；`resolve_abs` 在可行区间上定号后去掉绝对值 |
| `locus.py` | 轨迹消参：多参数 + 约束方程 + 分母饱和 + 根式/三角辅助元 |
| `transform.py` | 平移齐次化与斜率关系 |
| `trig.py` | 万能代换与有理化 |
| `system_solver.py` | 联立方程的纯计算：直接求解与应用韦达定理，与 Qt 解耦 |

### 约束集与饱和

`Chord.constraint_set()` 把「两条二次方程 + 两个交点互异」整理成约束集，其中：

- 待消去坐标是 `_u1`、`_u2`（交点在主变量上的根），参数是 `k`、`m` 等符号；
- **饱和因子** `_u1 - _u2` 用 Rabinowitsch 技巧（引入 `1 - t·f` 后消 `t`）加进理想，
  这样韦达关系才成立。缺少这一步时 `_u1 + _u2` 无法约简——它只在对角分支上成立；
- 饱和基在系数域 `QQ.frac_field(k, m)` 上做 Groebner，单例 0.1 s 量级。

`reduce_by_relation()` 把表达式在给定关系下取正规形；遇到根式时按「内部多项式先化简、再开方」
处理，因此 `√((m−3)²+1)` 在 `m²−6m+2=0` 下直接得到 `2√2`，不必先解根再换元。

`normal_form()` 在饱和基上取余，得到只含参数的表达式；`eliminate()` 改用
「坐标为变量、参数后置」的字典序 Groebner 消除，返回参数侧因式列表，用于非对称条件
（如 `k1 = λk2`、`x1 = 2x2`）。饱和同样作用在消除上，可自动剔除 `λ-1`、`m²-3`
这类来自「两交点重合」分支的伪因子。

### 代数数

表达式里的 `√3` 这类代数数会被临时替换为辅助坐标，并补上最小多项式（`√3 → _alg0² = 3`），
使 Poly 的系数域保持为参数有理函数域；结果回代时再还原。定点题里的 `P(√3, 1)` 因此可以参与
正则化与消元。

### 差型量

`Chord.reduce(expr, difference=d)` 对 `x1 - x2` 这类非对称但可定值的量做拆解：
对称部分走正规形，反对称部分除以 `_u1 - _u2` 后走正规形，再乘上符号 `d`，最后用
`d² = Δ/A²` 收拢。`Chord.length()` 给出弦长，`Chord.gap()` 给出坐标差。

### 判定四态

`decide()` 返回 `Verdict`：`identity` 恒成立、`constant` 定值、`value` 化简值、
`condition` 化为参数条件、`contradiction` 无可行解、`unresolved` 不可判定（附缺哪条约束）。
`Chord.verify(expr, expected=…)` 用有理参数抽样回代，不一致时返回具体反例。

### 派生几何量 `derive`

| 能力 | 入口 | 依据 |
|---|---|---|
| 极线 / 切线 / 切点弦 | `Conic.polar` / `tangent_at` / `tangent_points` | 二次曲线双线性型 `A x x₀ + B(x y₀ + x₀ y)/2 + … + F`，一套公式通吃三类曲线 |
| 中点弦（点差法） | `Conic.chord_with_midpoint` | 两交点方程相减得 `(2Ax₀+By₀+D)(x−x₀) + (Bx₀+2Cy₀+E)(y−y₀)=0` |
| 焦点 / 准线 / 离心率 / 渐近线 / 通径 | `Conic.focal_elements` | 中心由 `∂F/∂x = ∂F/∂y = 0` 求得，抛物线用顶点式配平方 |
| 焦半径 | `Conic.focal_radius` | 第二定义 `e·d(P, 准线)`；椭圆与抛物线给线性形式，双曲线按分支取绝对值 |
| 曲线系 | `Conic.combination` / `lambda_through` | `F₁ + λF₂`，λ 由曲线系过定点直接解出 |
| 两曲线求交 | `Conic.intersect` | 二次部分成比例时 `F₁ − λF₂` 退化为直线，再与该曲线联立 |
| 弦长 / 坐标差 / 面积 / 交点 | `Chord.length` / `gap` / `area` / `roots` | 弦长 `√(1+k²)·|Δ|^½/|A|`（反设时用 `√(1+m²)`） |

**符号约定**：`Conic.a` 恒为 x 方向半轴、`Conic.b` 恒为 y 方向半轴；椭圆的长短轴、
双曲线的实虚轴由 `focal_elements()` 依据 `A` 的符号与 `a`、`b` 的大小统一判定，
调用方不必重复分类。曲线含 `xy` 项时焦点类计算明确报「需先旋转」，不返回近似结果。

### 极值、范围与存在性

| 能力 | 入口 | 说明 |
|---|---|---|
| 极值 | `extremum(expr, param, guards, interval, mode)` / `Chord.extremum` | 驻点 + 区间端点 + 前提过滤，返回取等条件与候选表 |
| 参数范围 | `range_of(param, guards, values)` / `Chord.range_of` | 前提逐条转成一元不等式后求交；`≠` 前提按补集处理 |
| 存在性 | `existence(条件, param, guards)` | 先解参数，再回代前提，给出可行实例或判定不存在 |

极值按数值比较排序，因此结果始终是满足前提的那个分支；前缀条件（如 `Δ>0`）不成立的
候选会被直接剔除，不会出现「算出最大值却对应无交点」的情况。表达式含绝对值时，
`resolve_abs` 先在可行区间上采样判号，定号才去绝对值——否则符号计算穿不过 `|·|`，
会在区间端点给出错误的最值。

联立方程拆成独立的 `system_solver.py`：`solve_roots` 给出赋值卡，`solve_vieta` 用
消元后的二次多项式给出两根和、两根积与判别式。两者只吃 SymPy 方程，不依赖任何界面，
因此同一套逻辑既服务统一对话框，也可被测试直接调用。

### 轨迹、有理化与齐次化

| 能力 | 入口 | 说明 |
|---|---|---|
| 轨迹方程 | `locus` | 支持单参数与**多参数 + 约束方程**；含 `sin/cos/tan` 时补 `s²+c²=1`，含 `√(多项式)` 时引入辅助符号并补平方关系；**清分母后必须按分母饱和**（否则 `m²+1` 的零点 `±i` 会变成假分支），同时列出需挖掉的极限点 |
| 万能代换 | `tangent_half_substitution` / `rationalize` | `sinθ=2t/(1+t²)`、`cosθ=(1−t²)/(1+t²)`，把三角问题化为有理式 |
| 参数方程 | `Conic.parametrization` | 椭圆/圆用 `cos`、`sin`，抛物线用 `(p t², 2pt)`，双曲线用 `sec`、`tan` |
| 平移齐次化 | `Conic.homogenized_at(A, m x + n y)` + `slope_relations` | 平移到定点后用一次式把低次项补成二次齐次式，直接读出 `k₁+k₂`、`k₁k₂` |

齐次化的前提是直线不经过平移后的原点（即常数项不消失）；一旦该设法失效，
`slope_relations` 会报「斜率关系退化」，不会给出错误的斜率积。

---

## 表达式树模块 `expr_tree`

单文件模块，无第三方依赖（除 SymPy），可直接在其他项目中使用。

### 节点体系

```
Expr
├─ Atom
│  ├─ Symbol       # 符号
│  ├─ Integer      # 整数
│  ├─ Rational     # 有理数（分母为 1 时自动变为 Integer）
│  ├─ Float        # 浮点数
│  └─ Constant     # pi / E / I / oo / zoo / NaN / True / False
├─ NaryOp
│  ├─ Add          # 多参数加法
│  ├─ Mul          # 多参数乘法
│  ├─ Pow          # 双参数幂
│  ├─ Div          # 双参数分式
│  ├─ Eq           # 双参数方程：left = right
│  ├─ Derivative   # 导数：表达式 + 变量/阶数
│  ├─ Integral     # 积分：被积函数（+ 上下限）
│  ├─ Piecewise    # 分段函数：（表达式, 条件）成对
│  ├─ Relational   # 关系式：< <= > >= !=
│  ├─ LogicalOp    # 逻辑连接：and / or / not
│  └─ FiniteSet    # 有限集：{a, b, c}
└─ Function
   ├─ Sin Cos Tan Cot Sec Csc
   ├─ Asin Acos Atan Acot
   ├─ Sinh Cosh Tanh
   ├─ Exp Ln Log Abs Sign Factorial
   └─ 动态生成的未知函数（如 f、besselj）
```

### 关键约定

- **顺序即语义**：多参数节点严格按传入顺序保存参数。
- **父指针**：子节点保存 `parent`；把已有节点放入新父节点时会自动复制，保证一棵树内引用唯一。
- **Pow 负整数指数**：`Pow(x, -2)` 自动转换为 `Div(1, Pow(x, 2))`。
- **Div 分母为零**：构造时对数值零分母抛 `ZeroDivisionError`。
- **Div 是显式分式节点**：`2*x/3` 转换后是 `Div(Mul(2, x), 3)`，而不是带分数系数的 `Mul`。
- **Eq 是显式方程节点**：`x=y` 转换为 `Eq(Symbol("x"), Symbol("y"))`；`left` / `right` 对应左右两式，`to_sympy()` 返回 `sympy.Eq(..., evaluate=False)`，LaTeX 渲染为 `左式 = 右式`。
- **Derivative / Integral 带元数据**：变量名与阶数保存在节点上（`variables` / `variable`），不占子节点；定积分的上下限是子节点，可直接选中改动。
- **Piecewise 成对保存**：`args` 为 `(表达式, 条件)` 序列，必须是偶数个；SymPy 的 `True` 条件渲染为 `otherwise`，不单独生成节点 id。
- **Relational 覆盖 5 种关系**：`<` `<=` `>` `>=` `!=`；等式仍由 `Eq` 表示，两者不会混用。
- **LogicalOp 承载布尔连接**：`and` / `or` 多元，`not` 一元；`simplify` 合并分段条件时会自动得到这类节点。
- **FiniteSet 允许空集**：`FiniteSet()` 对应 SymPy 的 `EmptySet`，LaTeX 渲染为 `\varnothing`。

### 构造与修改

```python
from expr_tree import Add, Mul, Div, Pow, Eq, Symbol, Integer

x, y = Symbol("x"), Symbol("y")

add = Add(x, y, Integer(1))
add.swap(0, 2)          # 参数顺序交换
add.insert(1, Symbol("z"))
add.replace(0, Integer(2))
add.remove(2)

node = Mul(x, Add(y, Integer(1)))
node.args[1].swap(0, 1) # 直接操作子节点

equation = Eq(Add(x, Integer(1)), y)
print(equation.left, equation.right, equation.to_sympy())
```

常用属性：`args`、`children`、`parent`、`root`、`index_in_parent`、`free_symbols`、`depth()`、`size()`。

### 遍历与改写

```python
tree.walk("pre")        # 先序/后序遍历
tree.nodes()            # 所有节点
tree.leaves()           # 叶子节点
tree.find(lambda n: n.is_number)
tree.find_all(lambda n: type(n).__name__ == "Div")
tree.subs(x, Integer(2))
tree.transform(lambda n: n)   # 自底向上重建
```

### SymPy 互转

```python
import sympy
from expr_tree import from_sympy, from_string, parse_sympy

expression = parse_sympy("2*(x+1)")     # evaluate=False，保留括号
tree = from_sympy(expression, ordered=False)

equation = parse_sympy("x^2=4")         # 返回 sympy.Eq，保留左右两边
eq_tree = from_sympy(equation, ordered=False)

tree2 = from_string("(x+1)/(x-1)")      # 解析 + 转换
back = tree2.to_sympy()                 # 回到 SymPy
sympy.sympify(tree2)                    # 也支持 _sympy_
```

- `from_sympy(expr, ordered=True)` 默认按 SymPy 显示顺序排列；
- `ordered=False` 保留传入表达式的参数顺序（配合 `evaluate=False` 使用）。

### LaTeX 生成

```python
from expr_tree import LatexPrinter, color_latex

print(tree2.latex())                     # 普通 LaTeX
latex_code, info = color_latex(tree2)    # 分层着色 + 节点信息

printer = LatexPrinter(colorize=True, id_prefix="c1__")
code = printer.doprint(tree2)
print(printer.node_info)                 # id -> {type, depth, color, text, parent, expandable}
print(printer.node_map)                  # id -> 节点对象
```

支持分式、根式、三角函数幂、绝对值、阶乘、对数、`e^x`、希腊字母、下标、负数项等。

结构节点的渲染方式：

| 节点 | LaTeX | 说明 |
|---|---|---|
| `Derivative` | `\frac{\mathrm{d}}{\mathrm{d}x}\left(...\right)` | 二阶为 `\mathrm{d}^{2}/\mathrm{d}x^{2}`，多变量转偏导 `\partial` |
| `Integral` | `\int_{0}^{1} ...\,\mathrm{d}x` | 不定积分省略上下限，多重积分按嵌套渲染 |
| `Piecewise` | `\begin{cases} ... & \text{if }... \\ ... & \text{otherwise}\end{cases}` | 每行与条件分别着色 |
| `Relational` | `\lt` `\le` `\gt` `\ge` `\ne` | 左右两侧均可点选 |
| `LogicalOp` | `\land` `\lor` `\lnot` | 运算符优先级不同的子句自动加括号 |
| `FiniteSet` | `\left\{ ... \right\}` | 空集为 `\varnothing` |

> `\cssId` 包住 `cases` 环境、把 `cases` 作幂底数（`\left(...\right)^{2}`）在本地 MathJax 3.2 上均已验证可用。

### 结构操作

```python
from expr_tree import Div, Integer, Symbol

f = Div(Integer(1), Symbol("x")).add(Div(Integer(1), Symbol("y")))
print(f)              # (y + x)/(x*y)
print(f.reduce())     # 约分

from expr_tree import from_string

from_string("2*(x+1)").expand()   # 2*x + 2
from_string("(x+1)^2").expand()  # x**2 + 2*x + 1
tree.simplify()                   # 交给 SymPy simplify
```

> `Div.reduce()` 只做**结构约分**（相同因式、数值公因数），不做多项式因式分解；需要多项式化简时用 `simplify()`。

---

## 交互速查表

| 我想 | 怎么做 |
|---|---|
| 加对象 | 右下「＋」→ 常用几何对象 / 直接输入 / 几何表达式 |
| 按条件反推参数 | 添加窗口左侧「通过条件创建」→ 选形式 → 逐条加条件 |
| 选节点 | 点公式中的节点；选中后可拖手柄、点「变」 |
| 交换相邻项 / 展开括号 | 点 `+` `−` / 点括号，或悬停徽标「⇄」「⤢」 |
| 变形节点 | 选中 → 右下「变」（改写表达式 / 节点运算两组）|
| 求解方程 | 选中 `Eq` 节点 →「变」→ 选变量与范围 |
| 移动卡片 | 拖卡片左上角红圈 |
| 多选 | `Shift+单击`，或悬停后点卡片左侧圆点 |
| 找可用操作 | 右键卡片，或看右栏「选择」区 |
| 找不着的功能 | `Ctrl+K` →「全部操作」，可搜学名 |
| 把点拆成坐标 | 点卡右键 → 拆出坐标 |
| 求垂足 | 点 + 直线 → 点与直线 → 勾「垂足」 |
| 让两张卡重叠 | 拖到另一张上，等价于同时选中，直接开统一对话框 |
| 只折中间步骤 | 卡片右键「折叠同组中间步骤」，或右栏「整理画布」 |
| 存入存储区 | 卡片右下「存储」，或拖到左侧 |
| 撤销 / 重做 | `Ctrl+Z` / `Ctrl+Y`，或右栏按钮 |
| 调字号 | 右栏「画布」区滑块 |
| 看来源 | 卡片左下角，悬停看全 |

---

## 扩展：新增一个操作

四步，不改对话框、不改菜单代码。

**1. 写 `run()`**（`conic_actions.py`，只产出 `Result`，不碰界面）：

```python
def _run_midpoint(items, options):
    first = _point(items[0])
    second = _point(items[1])
    point = ((first[0] + second[0]) / 2, (first[1] + second[1]) / 2)
    return [Result(sympy.Tuple(*point), "中点")]


def _midpoint_fields(items):
    return []
```

**2. 注册**：

```python
"midpoint": ActionSpec("midpoint", "两点中点", ("point", "point"),
                       _run_midpoint, _midpoint_fields),
```

**3. 补元数据**（意图、说明、别名）：

```python
"midpoint": ("造对象", "两点的中点坐标", ("中点",)),
```

**4. 加路由与入口**：把 key 加进 `CONIC_KEYS`；在 `_selection_actions` 里按需要的角色
给出入口（`entry("midpoint", _t("两点中点…"))`）。菜单分组、说明、搜索、空选补全都会自动生效。

若需要参数输入，用 `Field(kind="combo"/"text"/"constraints"/"card")`；若要复用已有卡片，
`kind="card"` 会从画布目录里按角色列出候选。

---

## 性能约定

三条经验写在这里，改代码时别绕开：

1. **不要为每张卡重新解析表达式**。`_card_role` 会盲试直线 / 二次曲线解析，
   对 800 字符的有理式单次可达 9 秒。现在有长度闸门（>240 字符直接判为表达式）+
   按 `(卡片, 文本)` 缓存 + 版本号缓存整轮上下文，改这些函数时保持缓存有效。
2. **大公式不装节点级命中区**。每卡片节点数超过 `MAX_HIT_NODES`（140）时只渲染不装命中区，
   否则每个节点一次 `getBBox`，字号一变就卡住。
3. **Groebner 有预算**。`conic_core` 对 `count_ops > 600`（含根式 300）直接拒绝，
   条件含根式且参数 ≥3 个时提示先化对称式；不要为了"能算"把闸门拿掉。

---

## 翻译维护

画布文案全部走 `_t()`，但 `_t` 是包装函数（`QCoreApplication.translate(CTX, text)`），
`lupdate` **静态提取不到**，且 PySide6 的 lupdate 不支持 `-tr-function`。
直接跑 `lupdate` 会把已有词条判为废弃，`lrelease` 之后英文界面反而退化。

正确做法：

```bash
python i18n/update_translations.py      # 同步词条（缺翻译会报错并列出）
pyside6-lrelease i18n/en_US.ts i18n/zh_CN.ts
```

脚本会扫描三类字面量（`_t("…")`、`QT_TRANSLATE_NOOP(...)`、`Field("key", "标签")`），
并额外收集**通过变量传入** `_t()` 的串（操作名、说明、意图、条件描述）——
漏了这一步，「求量 / 极线·切线 / 中点弦」这类会整套漏翻。
新增文案若没进 `EN` 表，脚本直接失败，避免欠账静默累积。

---

## 设计约定与限制

1. **括号保留依赖 `evaluate=False`**：`2*(x+1)` 会保留；但 SymPy 解析器对一元负号仍会分配，例如 `-(x+1)` 会变为 `-1 - x`。
2. **非重叠约束只在卡片拖拽松手时强制**：展开、变形或调大字号使卡片尺寸变化时，不会自动重新排布其它卡片。
3. **撤销历史为全画布快照**：数据量随卡片数量增长；选中状态、字号不在历史内。
4. **节点 id 带前缀**（如 `c1__l0-n3`），多张卡片同屏时 `\cssId` 不冲突。
5. **MathJax 位于项目上一级目录的 `assets/`**（`../assets/mathjax/`），不依赖网络；必须保留 `color.js` 与 `html.js`。
6. 画布固定为 2200×1400 的可滚动区域，卡片位置限制在画布内。
7. **方程求解只展开有限解集**：`solveset` 返回 `ImageSet`、`ConditionSet` 区间等无限集合时提示，不创建卡片。
8. **联立的韦达分支**要求能从方程或消元结果中提取关于主变量的二次多项式；更高次或无法消元时提示，不生成卡片。
9. **节点 id 与树节点不是严格 1:1**：隐式系数（如 `-x` 的 `-1`）与 `Piecewise` 的 `True` 条件为纯排版产物，不生成独立 id。
10. **类型覆盖面**：支持 Symbol / Integer / Rational / Float / Constant / Add / Mul / Pow / Eq / Derivative / Integral / Piecewise / Relational / And / Or / Not / FiniteSet / 各类函数节点；`ImageSet`、`ConditionSet`、`Union`、`Matrix`、`RootOf`、`Sum`、`Limit` 未支持。
11. **排版串行**：MathJax 排版通过页面内队列串行执行，批量添加不会错乱，但按顺序完成。
12. **版本号只写在发布时**：本模块文档不标注版本号，避免与发布节奏冲突。

---

## 常见问题

**公式不显示 / 只有白屏**

检查 `../assets/mathjax/es5/tex-svg.js` 是否存在；若 `\cssId` 相关页面卡住，检查
`../assets/mathjax/es5/input/tex/extensions/color.js` 与 `html.js`。

**节点没有颜色**

确认 mathjax 扩展文件存在，且页面 CSS 中的 `g[id*="__l0-"]` 等规则未被覆盖。

**QWebEngineView 启动异常 / 黑屏**

部分环境需要关闭 GPU：`set QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu`。
程序已在创建 `QApplication` 前设置 `Qt.AA_ShareOpenGLContexts`。

**中文在离屏截图中显示为方块**

离屏平台缺少中文字体导致；正常桌面运行不受影响。

**右键菜单项是灰的**

灰显表示缺前提，提示里写着缺什么（如「还缺直线卡」）。补齐卡片后自动可用；
画布上压根没有这类卡时，状态栏会提示「还需要：…」。

**为什么推荐里没有我想要的操作**

状态栏的「下一步」只给该卡最常用的一步（表达式→求最值/因式分解，曲线→焦点与准线，
直线→含参定点，点→拆出坐标）。完整清单在右键与右栏。

**英文界面下某些文字还是中文**

先跑 `i18n/update_translations.py`；若报缺词条，把新串补进 `EN` 表再编译。

---

## 后续方向

- 结果卡的「下一步」扩展到跨卡推荐（如弦长 → 面积、弦长 → 参数范围）；
- 点卡两两的「长度比 / 分比」直接给有向比，省掉手动接「按关系化简」；
- 三角形面积支持任意三点（目前需走"弦 + 点"）；
- 中间步骤一键折成一张「推导链」卡（现在只能逐组折叠）；
- 布局：尺寸变化后自动避让；
- 把 `_t` 换成 lupdate 可提取的常量表，让翻译可以半自动化。

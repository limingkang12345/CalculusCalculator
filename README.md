# CalculusCalculator 微积分计算器

**CalculusCalculator** 是一个基于 SymPy 和 PySide6 的图形化微积分计算工具，支持求导、积分、函数性质分析、表达式变形、方程（组）与不等式（组）求解、微分方程求解、符号计算、向量运算、解三角形、函数绘图、**平面/立体几何定义、计算与绘图**、**解几计算器（表达式画布）**、**积木化可视化编程**等功能，并提供了**表达式缓存**、**可视化公式输入**、**启动画面**、**初始化引导教学**、存档/读档（`.cca`）及 Web 版本。

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-6.11.1-green)](https://pypi.org/project/PySide6/)
[![SymPy](https://img.shields.io/badge/SymPy-1.14.0-orange)](https://www.sympy.org/)

---

## 基本信息

- **项目地址**：[GitHub - limingkang12345/CalculusCalculator](https://github.com/limingkang12345/CalculusCalculator)
- **项目文档**: [CalculusCalculator帮助文档](https://limingkang12345.github.io/CalculusCalculator/)
- **网页版**：[https://limingkang.pythonanywhere.com](https://limingkang.pythonanywhere.com)
- **最新版本**：v2.3.0
- **开发语言**：Python 3.10+
- **核心库**：SymPy（符号计算）、PySide6（GUI 框架）、Matplotlib（几何绘图）、Blockly（可视化编程）
- **功能概览**：
  - **微积分**：显 / 隐函数求导、不定 / 定积分、函数性质（值域、单调、奇偶、周期、最值）、13 种表达式变形
  - **方程与不等式**：方程、方程组、不等式、不等式组、常微分方程
  - **解几计算器**：表达式画布 + 圆锥曲线计算内核；25 项计算按「求量 / 造关系 / 造对象 / 判定」四类组织，右键、面板与 `Ctrl+K` 三处入口同步
  - **几何**：平面 19 种构造 + 32 种计算，立体 12 种构造 + 22 种计算，2D / 3D 绘图与斜二测画法
  - **其他计算**：向量运算、解三角形、函数绘图，以及 Python / Mpmath / SymPy / LaTeX 四种引擎
  - **交互**：首页功能导览、功能集成页三区布局、帮助页自动目录、积木化编程、MathLive 可视化输入、表达式缓存、回车快捷键
  - **工程化**：`.cca` 存档 / 读档与存档设置、启动画面、初始化引导、中英文界面与明暗主题、Web 版

---

## v2.3.0 更新内容

1. **首页布局重做**：从单行标题横幅改为「品牌区 + 六张功能卡片 + 上手提示 + 版本与作者」四段式，打开就能看清七个标签页各自能做什么。界面仍是单个 `QLabel` 加载的静态富文本（表格排版，无 JavaScript、不依赖 `QWebEngineView`），标题随窗口宽度等比缩放，浅色为天蓝→白、深色为紫罗兰→深紫黑的对角渐变；版本号直接取自 `core/settings.py` 的 `APP_VERSION`，发版时自动跟随。
2. **帮助页新增快速导航侧边栏**：目录由帮助文档的 `h2` / `h3` 标题自动解析生成，点击跳转、正文滚动时反向高亮当前章节；配色随明暗主题、条目随界面语言自动切换。**此后在 `help.html` / `help_en.html` 里新增章节，目录会自动出现，不需要再手工维护任何清单。**
3. **解几计算器操作入口重做**：25 项计算按「求量 / 造关系 / 造对象 / 判定」四类组织，右键菜单、右栏面板与「全部操作（Ctrl+K）」搜索同步分组，每项附一句话说明并标注缺哪类卡片；六个专用对话框（两点、点与直线、组合表达式、韦达代入、含参定点、联立方程）合并为一个统一对话框，结果可预览、逐项勾选、内联报错，缺对象时自动从画布补全；结果卡给出「下一步」提示，超大公式卡片自动关闭节点级交互。
4. **修复解几计算器主题不跟随**：切换语言会让画布页面重新加载，紧随其后的主题脚本打在尚未加载完成的页面上被丢弃，导致切到深色后画布仍是浅色。现在页面加载完成后会补一次主题应用，并让 `html` 根元素也跟随主题，顺带消除深色下的白边与白闪。
5. **修复读档丢失输入（本次复杂场景复查发现）**：读档时「计算类型」下拉框在文本框之后恢复，会触发输入表重建并填入默认值，**任何不在默认计算类型上的输入都会整批丢失**；改为先恢复下拉框、再回填单元格；表格单元格内的下拉框（「变形」方法、解三角形的已知条件等）原先完全没有存档，现在按「表名#行号」一并保存与恢复。同时补上多标签、过滤、损坏存档的批量往返测试。
6. **修复英文界面遗留中文**：添加对象对话框的首段提示、条件创建无解的换行提示此前未被翻译文件收录；翻译维护脚本改为语法树采集，隐式拼接与跨行书写的字符串不再漏条。
7. **帮助页切语言即时生效**：此前只有切换主题才会重载帮助文档，现在切换语言会同步更新正文与目录。
8. **帮助文档与文档站**：内置帮助补充首页说明、帮助目录用法，版本历史合并为 v2.3.0 一条；文档站同步本节内容。
9. **解几计算器接入全局存档**：设置页补齐「解几计算器工程」选项（此前该项只在 `.ui` 中存在，映射缺失导致其后所有选项错位，「所有设置选项」永远读不到）；画布卡片、分组与来源、存储区、解题记录、分隔条尺寸与字号随 `.cca` 一并保存与恢复。存档设置本身持久化到 `settings.json`，下次启动沿用；标签页结构单独记录，取消勾选「所有文本框文本」后读档不再清空全部标签页。
10. **存档入口改为数据目录优先**：`保存为` / `打开` 菜单项不变，弹窗改为二选一——直接存进软件数据目录（只填存档名，落在 `settings.json` 同级的 `archives/`）或选择自定义位置；写盘后提示「保存成功」与完整路径。`打开` 列出数据目录中的存档（存档名 / 保存时间 / 版本号 / 状态），支持「从文件选择…」，载入前询问是否保存当前环境；损坏存档在列表标记且拒绝打开，旧版本 `.cca` / `.json` 仍可直接读取。
11. **项目结构调整**：新增 `assets/` 统一存放帮助文档、MathJax、MathLive 与公式输入页；`math_input` 的代码并入 `core/math_input.py`；原 `functions` 包按「代数 / 几何」合并为 `core/algebra.py`、`core/geometry.py`，存档并入 `core/saves.py`，目录数量由 6 个减到 3 个。

更早版本（v2.2.0 表达式画布、v2.1.0 功能集成页合并等）见 [版本历史](https://limingkang12345.github.io/CalculusCalculator/about/)。

---

## 亮点分析

1. **一处做完数学**：微积分、方程与不等式、向量、解三角形、函数绘图、平面 / 立体几何的"定义 → 计算 → 绘图"全部收进**功能集成页**，不必在多个标签页之间来回跳转。

2. **解几计算器（v2.2.0 新增）**：表达式画布把公式拆成可点选的节点，任意子结构都能交换、展开、变形、换元或求解；常用方程可按几何条件反推参数，几何表达式直接给出距离、交点、中点与面积。适合课堂演示"同解变形"与"一题多解"。

3. **看得见的过程**：结果以可交互的 LaTeX 公式呈现，而非纯文本；**积木编辑器**把计算流程拆成积木，零代码搭流程并实时渲染每一步的结果。

4. **符号计算扎实**：由 SymPy 驱动，支持自定义函数 `f(3)` / `f(g(2))`、分母有理化，并提供 Python / Mpmath / SymPy / LaTeX 四种计算引擎。

5. **几何一条龙**：平面 19 种 + 立体 12 种构造，平面 32 种 + 立体 22 种计算，含斜二测画法与 2D / 3D 渲染。

6. **输入友好**：`$` 前缀直接写 LaTeX、MathLive 可视化输入、表达式缓存、回车即算。

7. **存档即现场**：输入、函数、几何对象、积木状态统一存入 `.cca`，双击即可还原，且可按类别精细控制存档范围。

8. **跨平台与双语**：cx_Freeze 打包 Windows / Linux，内置中英文界面与明暗主题，另有 Web 版可直接体验。

9. **上手不迷路**：首页把七个标签页的能力做成卡片导览，帮助文档左栏按章节标题自动生成目录——点目录跳章节，正文滚动时目录同步高亮。

---

## 部署使用

### 环境准备

- Python 3.10 或更高版本
- 推荐使用虚拟环境

### 安装依赖

```bash
pip install -r requirements.txt
```

`requirements.txt` 内容：

- PySide6>=6.8.0.2
- sympy>=1.10.0
- matplotlib>=3.10.0
- PyQtDarkTheme-fork>=2.3.2
- latex2sympy2_extended>=1.0.0
- lazy_loader>=0.4

### 运行桌面版

```bash
python run.py
```

### 使用网页版

直接访问 https://limingkang.pythonanywhere.com 即可在线使用，无需安装。

### 打包教程

项目使用 cx_Freeze 将 Python 脚本打包为独立的 Windows 可执行文件。

安装打包依赖：

```bash
pip install cx_Freeze
```

在根目录执行打包命令：

```bash
python setup.py build
```

打包完成后，可执行文件位于 build/exe.win-amd64-3.x/ 目录下（具体名称取决于系统和 Python 版本）。

---

## 缺点简述

- 性能限制：对于极其复杂的符号表达式，SymPy 计算可能会较慢或内存占用较高。
- 表达式解析宽容度：依赖 SymPy 的 sympify，用户输入需基本符合 Python/SymPy 语法，对不规范的表达式可能报错。
- 打包体积：cx_Freeze 打包后的程序体积较大（约 100+ MB），因为包含了整个 Python 环境和依赖库。
- Web 版功能：在线版本受限于 PythonAnywhere 的资源，可能无法处理过大的计算任务。

---

## 附：文件结构说明

```
CalculusCalculator/
├── run.py               # 程序入口（含启动画面与引导逻辑）
├── setup.py             # cx_Freeze 打包脚本
├── requirements.txt     # Python 依赖列表
├── update.md            # 版本更新日志
├── mkdocs.yml           # 文档站（MkDocs）配置
├── README.md            # 项目说明
├── CalculusCalculator.iss  # Inno Setup 安装脚本
├── core/                # 核心模块
│   ├── __init__.py
│   ├── settings.py      # 语言/主题/初始化设置、数据目录与资源目录解析
│   ├── sympify.py       # 表达式安全转换、函数调用预处理、LaTeX 解析
│   ├── render.py        # 公式渲染（SVG / QGraphicsView）
│   ├── webengine.py     # QWebEngine 惰性预初始化
│   ├── math_input.py    # 可视化公式输入对话框（MathLive）
│   ├── algebra.py       # 代数：求导、积分、函数性质、表达式变形、方程与不等式
│   ├── geometry.py      # 几何：平面/立体构造与计算、2D/3D 绘图
│   └── saves.py         # .cca 存档/读档、存档列表与元数据
├── blockly/             # 积木化可视化编程（Google Blockly）
├── expr_calculator/     # 解几计算器（表达式画布）
│   ├── expr_tree.py     # 表达式树、LaTeX 打印器与 SymPy 互转
│   └── expr_viewer.py   # 表达式画布窗口、页面与各操作对话框
├── assets/              # 静态资源（帮助文档、公式库、编辑器）
│   ├── help.html        # 内置帮助文档（中文）
│   ├── help_en.html     # 内置帮助文档（英文）
│   ├── math_input.html  # 公式输入页面（中文）
│   ├── math_input_en.html # 公式输入页面（英文）
│   ├── mathjax/         # MathJax 公式渲染库
│   └── mathlive/        # MathLive 编辑器（含字体与音效）
├── ui/                  # 界面层（PySide6）
│   ├── __init__.py      # 选项卡登记表（懒加载）
│   ├── main.py          # 主窗口逻辑
│   ├── functions.py     # 功能集成页（定义区 / 计算区 / 绘图区）
│   ├── shouye.py        # 首页（品牌区 + 功能卡片导览）
│   ├── shezhi.py        # 设置页
│   ├── huancun.py       # 缓存区
│   ├── help.py          # 帮助页（正文 + 按标题自动生成的目录侧栏）
│   ├── blockly.py       # 积木编辑器（QWebChannel 桥接）
│   ├── expr.py          # 解几计算器标签页（包装表达式画布）
│   ├── guide.py         # 初始化引导教学
│   └── ui_*.py          # 各功能页布局（自动生成）
├── i18n/                # 翻译源文件与编译结果
│   ├── zh_CN.ts / .qm   # 中文翻译
│   └── en_US.ts / .qm   # 英文翻译
├── docs/                # 文档源码（MkDocs 构建，双语 zh/en）
│   ├── index.md         # 首页
│   ├── about.md         # 关于 / 版本历史
│   ├── zh/              # 中文文档（guide / dev / api）
│   └── en/              # 英文文档（guide / dev / api）
├── web/                 # 网页版代码
└── favicon.ico          # 应用图标
```

## 许可证

本项目采用 GPLv3 许可证。

## 作者

LiMingkang

- GitHub: [limingkang12345](https://github.com/limingkang12345)
- 官方文档: [CalculusCalculator帮助文档](https://limingkang12345.github.io/CalculusCalculator/)
- 网页版: [https://limingkang.pythonanywhere.com](https://limingkang.pythonanywhere.com)
- PYPI: [https://pypi.org/project/CalculusCalculator/](https://pypi.org/project/CalculusCalculator/)

欢迎 Star、Issue 和 Pull Request！

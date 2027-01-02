import sys
import os
from cx_Freeze import setup, Executable
from infra.settings import APP_VERSION

# cx_Freeze 把 packages 中的模块放到 <exe>/lib/<包名>/，并自动复制包目录下的
# 全部非 .py 文件（cx_Freeze.freezer.Freezer._copy_package_data）。
#
# 下面只列“包目录之外”的资源。目标路径必须与代码中的查找路径一致——
# 冻结后各模块位于 <exe>/lib/，于是 `os.path.join(dirname(__file__), '..', X)`
# 解析到 <exe>/lib/X。

# i18n/*.qm：由 infra/paths.py 定位，两级回退
#   冻结后 lib/i18n → <exe>/i18n，故放在可执行文件同级
I18N_FILES = [("i18n", "i18n")]

# assets/：帮助文档、MathJax、MathLive 与公式输入页。
# infra/paths.py 的 assets_dir() 在冻结后依次查找 <exe>/assets 与 lib/assets，
# 这里整体复制到 lib/assets，页面里的相对路径（../assets/...）随之成立
ASSETS_FILES = [("assets", "lib/assets")]

# 积木编辑器：ui/blockly.py 按 lib/blockly/index.html 查找，
# 页面以 ../assets/mathjax/es5/tex-svg.js 引用公式渲染库
BLOCKLY_FILES = [("blockly", "lib/blockly")]

# 应用图标：build 时嵌入 exe；运行时主窗口按 exe 同级目录查找
ICON_FILES = [("favicon.ico", "favicon.ico")]

files = I18N_FILES + ASSETS_FILES + BLOCKLY_FILES + ICON_FILES

# TARGET
target = Executable(
    script="run.py",
    base="gui",
    icon="favicon.ico",
    target_name="CalculusCalculator.exe"
)


def collect_modules(package_dir):
    """收集 package_dir 目录下所有 .py 文件对应的模块名（点分形式）。

    用于显式告知 cx_Freeze 需要打包的模块。ui 按标签页登记表以字符串动态导入
    页面类（如 `ui.tabs_list[index]`），cx_Freeze 的静态扫描无法发现这些模块，
    必须显式列出。
    """
    base = os.path.dirname(os.path.abspath(__file__))
    abs_dir = os.path.join(base, package_dir)
    modules = []
    if not os.path.isdir(abs_dir):
        return modules
    for root, _, filenames in os.walk(abs_dir):
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            # 跳过 __init__.py（由 packages 处理）以避免重复
            if fn == "__init__.py":
                continue
            rel = os.path.relpath(os.path.join(root, fn), base)
            mod = rel[:-3].replace(os.sep, ".")
            modules.append(mod)
    return modules


IS_WIN = sys.platform.startswith("win")
BACKEND = "win" if IS_WIN else "linux"
OTHER_BACKEND = "infra.webview." + ("linux" if IS_WIN else "win")

ui_modules = collect_modules("ui")
core_modules = collect_modules("core")
app_modules = collect_modules("app")
infra_modules = [m for m in collect_modules("infra") if m != OTHER_BACKEND]
expr_modules = collect_modules("expr_calculator")

# 需要打包的全部模块（显式枚举，确保冻结后均可导入）
includes = (ui_modules + core_modules + app_modules + infra_modules
            + expr_modules + ["infra.webview." + BACKEND])

excludes = (
    [
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebChannel",
        "PySide6.QtWebView",
    ]
    if IS_WIN
    else ["qtwebview2", "wryview"]
) + [OTHER_BACKEND]

# SETUP CX FREEZE
setup(
    name="CalculusCalculator",
    version=APP_VERSION,
    description="微积分计算器v" + APP_VERSION,
    author="LiMingkang",
    options={
        "build_exe": {
            "include_files": files,
            "includes": includes,
            "excludes": excludes,
            # 常规包；静态资源统一由 include_files 的 assets/ 提供
            "packages": [
                "app",
                "core", "core.algebra", "core.geometry",
                "infra", "infra.webview",
                "ui", "ui.dialogs", "ui.generated", "ui.pages",
                "ui.pages.functions", "ui.project", "ui.shell", "ui.widgets",
                "expr_calculator", "expr_calculator.expr_tree",
                "expr_calculator.canvas", "expr_calculator.canvas.dialogs",
            ],
        }
    },
    executables=[target],
)
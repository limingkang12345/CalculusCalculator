#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""将当前目录的 CalculusCalculator 项目副本适配为 PyPI 发布布局。

⚠️  务必在【项目副本】中运行，不要在开发仓库执行——脚本会就地改写所有 .py
    文件的导入语句，并覆盖上级目录的 setup.py / MANIFEST.in。

推荐流程（构建 wheel / sdist 并上传）：
    1. 把整个项目复制到临时目录，并将副本目录命名为 CalculusCalculator
       （目录名即 PyPI 包名）：
           build_pypi/
           ├── CalculusCalculator/    <- 项目副本，cd 进去运行本脚本
           └── （setup.py / MANIFEST.in 由本脚本自动生成到 build_pypi/ 下）
    2. cd build_pypi/CalculusCalculator && python replace.py
    3. cd .. && python -m build       （需要 pip install build）
    4. twine upload dist/*

脚本做的事：
    1. 递归改写所有 .py 的包导入：app / ui / core / infra / expr_calculator
       统一加前缀 CalculusCalculator.（幂等，已改过的行自动跳过）
    2. run.py 追加入口别名 run = main（对应 console_scripts
       CalculusCalculator = CalculusCalculator.run:run）
    4. 生成包级 __init__.py（__version__ 读自 infra/settings.py 的 APP_VERSION）
    5. 复制 README.md / LICENSE 到上级目录（setup.py 的 long_description 用）
    6. 在上级目录生成 setup.py（setuptools 配置）与 MANIFEST.in（数据文件清单，
       自动排除 blockly 的 .ts 源码与各类缓存）

安全机制：检测到开发仓库特征（同时存在 venv/、build/、.git/）时拒绝执行，
除非显式传入 --force。
"""

import io
import os
import re
import sys

# ---------------------------------------------------------------- #
# 配置
# ---------------------------------------------------------------- #

# 打包时跳过的目录（不遍历、不改写）
SKIP_DIRS = {
    "venv", "build", "site", "test", "docs", "dist",
    "__pycache__", ".git", ".idea", ".vscode", ".workbuddy",
    "node_modules", ".egg-info",
}

# 开发仓库特征目录：同时存在即判定为开发仓库
DEV_MARKERS = ("venv", "build", ".git")

# 入口点与包名
PKG = "CalculusCalculator"
ENTRY_POINT = "CalculusCalculator = CalculusCalculator.run:run"

# 逐行替换规则：(原前缀, 替换后)。仅作用于以 from / import 开头的行。
IMPORT_RULES = [
    ("from app.", "from %s.app." % PKG),
    ("from app import", "from %s.app import" % PKG),
    ("from infra.", "from %s.infra." % PKG),
    ("from infra import", "from %s.infra import" % PKG),
    ("from ui.", "from %s.ui." % PKG),
    ("from ui import", "from %s.ui import" % PKG),
    ("from core.", "from %s.core." % PKG),
    ("from core import", "from %s.core import" % PKG),
    ("from expr_calculator import", "from %s.expr_calculator import" % PKG),
    ("from expr_calculator.", "from %s.expr_calculator." % PKG),
]

# 整行正则规则（处理裸 import）
LINE_RES = [
    (re.compile(r"^(\s*)import\s+ui\s*$"),
     lambda m: m.group(1) + "import %s.ui as ui" % PKG),
    (re.compile(r"^(\s*)import\s+ui\.(.+)"),
     lambda m: m.group(1) + "import %s.ui.%s" % (PKG, m.group(2))),
    (re.compile(r"^(\s*)import\s+app\.(.+)"),
     lambda m: m.group(1) + "import %s.app.%s" % (PKG, m.group(2))),
    (re.compile(r"^(\s*)import\s+infra\.(.+)"),
     lambda m: m.group(1) + "import %s.infra.%s" % (PKG, m.group(2))),
    (re.compile(r"^(\s*)import\s+core\.(.+)"),
     lambda m: m.group(1) + "import %s.core.%s" % (PKG, m.group(2))),
]

SETUP_TEMPLATE = '''import os
from setuptools import setup, find_packages

HERE = os.path.dirname(os.path.abspath(__file__))


def _long_description():
    path = os.path.join(HERE, "README.md")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    return ""


APP_VERSION = "{version}"

setup(
    name="CalculusCalculator",
    version=APP_VERSION,
    description=(
        "CalculusCalculator微积分计算器 — A GUI-based symbolic math tool for "
        "derivatives, integrals, equation solving, and geometry."
    ),
    long_description=_long_description(),
    long_description_content_type="text/markdown",
    author="LiMingkang",
    author_email="limingkang12345@163.com",
    license="GPL-3.0-or-later",
    url="https://github.com/limingkang12345/CalculusCalculator",
    project_urls={{
        "Homepage": "https://github.com/limingkang12345/CalculusCalculator",
        "Bug Reports": "https://github.com/limingkang12345/CalculusCalculator/issues",
    }},
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: GNU General Public License v3 (GPLv3)",
        "Operating System :: OS Independent",
        "Intended Audience :: Education",
        "Topic :: Scientific/Engineering :: Mathematics",
    ],
    python_requires=">=3.10",
    packages=find_packages(HERE),
    include_package_data=True,
    zip_safe=False,
    package_data={{
        "CalculusCalculator": ["favicon.ico"],
        "CalculusCalculator.ui.generated": ["*.ui"],
        "CalculusCalculator.expr_calculator.canvas": ["page/*.html"],
        "CalculusCalculator.i18n": ["*.qm"],
        "CalculusCalculator.blockly": [
            "*.js", "*.mjs", "*.html", "media/*", "msg/*",
            "theme-dark/*", "theme-dark/dist/*",
        ],
    }},
    install_requires={install_requires},
    entry_points={{"console_scripts": ["{entry_point}"]}},
)
'''

MANIFEST_TEMPLATE = '''include {pkg}/favicon.ico
recursive-include {pkg}/ui *.ui
recursive-include {pkg}/i18n *.qm
recursive-include {pkg}/assets *
recursive-include {pkg}/blockly *
recursive-include {pkg}/expr_calculator/canvas/page *.html
recursive-exclude {pkg}/blockly *.ts
global-exclude *.py[cod]
global-exclude __pycache__
'''


# ---------------------------------------------------------------- #
# 工具函数
# ---------------------------------------------------------------- #

def is_dev_repo(cwd):
    """判断当前目录是否为开发仓库（同时存在 venv/ build/ .git/）。"""
    return all(os.path.isdir(os.path.join(cwd, m)) for m in DEV_MARKERS)


def iter_py_files(cwd):
    """递归收集需要改写的 .py 文件（跳过排除目录与本脚本自身）。"""
    for root, dirs, files in os.walk(cwd):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS
                   and not d.endswith(".egg-info")]
        for fn in files:
            if fn.endswith(".py") and fn != "replace.py":
                yield os.path.join(root, fn)


def transform_source(text):
    """把一份源码中的项目内相对导入加上 CalculusCalculator. 前缀（幂等）。"""
    out = []
    changed = False
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        # 已含包前缀的行不再处理（幂等）
        if "CalculusCalculator." in line or PKG + "." in line:
            out.append(line)
            continue
        new = None
        if stripped.startswith("import "):
            for rx, fn in LINE_RES:
                m = rx.match(line.rstrip("\r\n"))
                if m:
                    tail = line.rstrip("\r\n")[len(m.group(0)):]
                    new = fn(m) + tail + line[len(line.rstrip("\r\n")):]
                    break
        if new is None and stripped.startswith("from "):
            for old, repl in IMPORT_RULES:
                if old in line:
                    new = line.replace(old, repl)
                    break
        if new is not None and new != line:
            out.append(new)
            changed = True
        else:
            out.append(line)
    return "".join(out), changed


def read_version():
    """从 infra/settings.py 读取 APP_VERSION，读取失败直接退出。"""
    path = os.path.join("infra", "settings.py")
    try:
        with io.open(path, encoding="utf-8") as f:
            m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', f.read())
            if m:
                return m.group(1)
    except OSError:
        pass
    sys.exit("无法从 infra/settings.py 读取 APP_VERSION")


def read_requirements(cwd):
    """读取 requirements.txt 生成 install_requires 列表。"""
    path = os.path.join(cwd, "requirements.txt")
    if not os.path.isfile(path):
        sys.exit("未找到 requirements.txt，无法生成依赖列表")
    items = []
    with io.open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.split("#", 1)[0].strip()
            if not line or line.startswith("-"):
                continue
            items.append(line)
    if not items:
        sys.exit("requirements.txt 为空，无法生成依赖列表")
    return items


def write_if_changed(path, text):
    """内容有变化才写回，返回是否写入。"""
    try:
        with io.open(path, encoding="utf-8") as f:
            if f.read() == text:
                return False
    except OSError:
        pass
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


# ---------------------------------------------------------------- #
# 主流程
# ---------------------------------------------------------------- #

def main():
    cwd = os.path.abspath(os.getcwd())
    force = "--force" in sys.argv

    print("=" * 64)
    print("CalculusCalculator PyPI 发布适配脚本")
    print("工作目录：%s" % cwd)
    print("=" * 64)

    if is_dev_repo(cwd) and not force:
        print("\n[中止] 当前目录具有开发仓库特征（同时存在 %s）。" % "/ ".join(DEV_MARKERS))
        print("在开发仓库运行会就地改写全部导入，导致本地无法直接运行！")
        print("请把项目复制到临时目录并在副本中运行；如确实要继续，加 --force。")
        sys.exit(1)

    # 1. 递归改写所有 .py 的导入
    n_files = n_changed = 0
    for path in iter_py_files(cwd):
        n_files += 1
        with io.open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        new_text, changed = transform_source(text)
        if changed:
            with io.open(path, "w", encoding="utf-8", newline="") as f:
                f.write(new_text)
            n_changed += 1
            print("  [imports] %s" % os.path.relpath(path, cwd))
    print("\n[1/5] 导入前缀改写：扫描 %d 个 .py，改写 %d 个" % (n_files, n_changed))

    # 2. run.py 追加入口别名（console_scripts 指向 CalculusCalculator.run:run）
    run_py = os.path.join(cwd, "run.py")
    if os.path.isfile(run_py):
        with io.open(run_py, encoding="utf-8") as f:
            text = f.read()
        if "run = main" not in text:
            marker = 'if __name__ == "__main__":'
            idx = text.find(marker)
            alias = "# PyPI 入口别名：setup.py 的 console_scripts 指向本函数\nrun = main\n\n\n"
            text = text[:idx] + alias + text[idx:] if idx >= 0 else \
                text.rstrip("\n") + "\n\n\n" + alias
            with io.open(run_py, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            print("[2/5] run.py：已追加入口别名 run = main")
        else:
            print("[2/5] run.py：入口别名已存在，跳过")
    else:
        print("[2/5] [警告] 未找到 run.py")

    # 3. assets 资源目录（帮助文档 / MathJax / MathLive / 公式输入页）
    assets = os.path.join(cwd, "assets")
    if os.path.isdir(assets):
        print("[3/5] assets/ 资源目录就绪")
    else:
        print("[3/5] [警告] 未找到 assets/，打包后将缺少帮助文档与公式渲染资源")

    # 4. 包级 __init__.py（含 __version__）
    version = read_version()
    pkg_init = os.path.join(cwd, "__init__.py")
    init_text = '"""CalculusCalculator — 基于 PySide6 的符号微积分计算桌面应用。"""\n\n__version__ = "%s"\n' % version
    if write_if_changed(pkg_init, init_text):
        print("[4/5] 已生成包级 __init__.py（__version__ = %s）" % version)
    else:
        print("[4/5] 包级 __init__.py 无变化")

    # 5. 上级目录生成 setup.py / MANIFEST.in，复制 README.md / LICENSE
    parent = os.path.dirname(cwd)
    if os.path.basename(cwd) != PKG:
        print("[5/5] [提示] 当前目录名不是 %s，跳过上级 setup.py 生成。" % PKG)
        print("       请把本目录（连同改写结果）放入名为 %s 的目录后再打包，" % PKG)
        print("       或重新运行本脚本于 %s/<副本>/ 下。" % PKG)
    else:
        setup_text = SETUP_TEMPLATE.format(
            version=version,
            install_requires=repr(read_requirements(cwd)),
            entry_point=ENTRY_POINT,
        )
        write_if_changed(os.path.join(parent, "setup.py"), setup_text)
        write_if_changed(os.path.join(parent, "MANIFEST.in"),
                         MANIFEST_TEMPLATE.format(pkg=PKG))
        print("[5/5] 已生成上级目录的 setup.py 与 MANIFEST.in")
        for fn in ("README.md", "LICENSE"):
            src = os.path.join(cwd, fn)
            dst = os.path.join(parent, fn)
            if os.path.isfile(src) and not os.path.isfile(dst):
                with io.open(src, encoding="utf-8") as f:
                    data = f.read()
                with io.open(dst, "w", encoding="utf-8", newline="\n") as f:
                    f.write(data)
                print("       已复制 %s 到上级目录" % fn)

    print("\n完成。后续步骤：")
    print("  cd %s" % parent if os.path.basename(cwd) == PKG else "  （请先完成步骤 5 的提示）")
    print("  python -m build        # 构建 wheel / sdist")
    print("  twine upload dist/*    # 上传到 PyPI")


if __name__ == "__main__":
    main()

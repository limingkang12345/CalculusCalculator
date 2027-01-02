import argparse
import sys
import zipfile
from email.parser import Parser
from pathlib import PurePosixPath

PKG = "CalculusCalculator"
REQUIRED = (
    f"{PKG}/__init__.py",
    f"{PKG}/run.py",
    f"{PKG}/favicon.ico",
    f"{PKG}/assets/help.html",
    f"{PKG}/assets/help_en.html",
    f"{PKG}/assets/math_input.html",
    f"{PKG}/assets/math_input_en.html",
    f"{PKG}/assets/mathjax/es5/tex-svg.js",
    f"{PKG}/blockly/index.html",
    f"{PKG}/i18n/zh_CN.qm",
    f"{PKG}/i18n/en_US.qm",
    f"{PKG}/expr_calculator/canvas/page/canvas.html",
    f"{PKG}/expr_calculator/canvas/page/dialog.html",
)
REQUIRED_DEPS = ("qtwebview2", "lazy_loader")


def check(wheel_path, version):
    errors = []
    with zipfile.ZipFile(wheel_path) as zf:
        names = set(zf.namelist())
        infos = {i.filename: i for i in zf.infolist()}

        for item in REQUIRED:
            if item not in names:
                errors.append(f"缺少文件: {item}")

        for name in sorted(names):
            path = PurePosixPath(name)
            parts = path.parts
            if name.endswith((".pyc", ".pyo")):
                errors.append(f"不应包含: {name}")
            if name.endswith(".ts") and name.startswith((f"{PKG}/i18n/", f"{PKG}/blockly/")):
                errors.append(f"不应包含: {name}")
            if any(p in ("__pycache__", "venv", "build", "release", ".workbuddy", "staging") for p in parts):
                errors.append(f"不应包含目录: {name}")
            if not name.endswith("/") and parts and parts[0] not in (PKG, "calculuscalculator-%s.dist-info" % version) and not parts[0].endswith(".dist-info"):
                errors.append(f"顶层条目越界: {name}")

        py_dirs = set()
        for name in names:
            if name.startswith(PKG + "/") and name.endswith(".py"):
                parent = str(PurePosixPath(name).parent)
                py_dirs.add(parent)
        for d in sorted(py_dirs):
            init = f"{d}/__init__.py"
            if init not in names:
                errors.append(f"包目录缺少 __init__.py: {d}")

        dist_infos = [p for p in names if p.endswith(".dist-info/METADATA")]
        if len(dist_infos) != 1:
            errors.append(f"dist-info/METADATA 数量异常: {dist_infos}")
        else:
            meta = Parser().parsestr(zf.read(dist_infos[0]).decode("utf-8"))
            if meta.get("Name") != "CalculusCalculator":
                errors.append(f"METADATA Name 异常: {meta.get('Name')}")
            if meta.get("Version") != version:
                errors.append(f"METADATA Version={meta.get('Version')} 与期望 {version} 不一致")
            reqs = meta.get_all("Requires-Dist") or []
            for dep in REQUIRED_DEPS:
                hit = [r for r in reqs if r.lower().startswith(dep.lower())]
                if not hit:
                    errors.append(f"Requires-Dist 缺少 {dep}")
                elif dep == "qtwebview2" and "win32" not in hit[0].lower():
                    errors.append(f"qtwebview2 缺少 win32 平台标记: {hit[0]}")

        ep_infos = [p for p in names if p.endswith(".dist-info/entry_points.txt")]
        if not ep_infos:
            errors.append("缺少 entry_points.txt")
        elif "CalculusCalculator = CalculusCalculator.run:run" not in zf.read(ep_infos[0]).decode("utf-8"):
            errors.append("entry_points.txt 缺少 CalculusCalculator 控制台入口")

        map_files = [n for n in names if n.startswith(PKG + "/blockly/") and n.endswith(".map")]
        map_size = sum(infos[n].file_size for n in map_files)
        total = len([n for n in names if not n.endswith("/")])
        print(f"文件数: {total}，blockly source map: {len(map_files)} 个 / {map_size / 1024 / 1024:.1f} MB")
        print(f"zip 体积: {sum(i.compress_size for i in infos.values()) / 1024 / 1024:.1f} MB")

    if errors:
        print("wheel 校验失败:")
        for e in errors:
            print("  -", e)
        return 1
    print(f"wheel 校验通过: {wheel_path} (version={version})")
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("wheel")
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    return check(args.wheel, args.version)


if __name__ == "__main__":
    sys.exit(main())

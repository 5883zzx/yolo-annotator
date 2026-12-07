# -*- coding: utf-8 -*-
"""生成安装包的 licenses/ 与 SOURCE.txt，并按最终树做许可自检（#30）。

用法（在仓库根目录）：
    python installer/build_licenses.py --tree dist/yolo-annotator --out build/licenses-check --tag v1.1.0

    --tree 是最终打包树（PyInstaller onedir 或 staging），生成器只读取它，不修改它；
    --out  是输出目录，脚本会在其下创建 licenses/ 和 SOURCE.txt。

自检失败时退出码非零，错误信息写明哪一条不满足。生成逻辑只看最终树里的
*.dist-info/METADATA、PySide6 模块/插件、FFmpeg DLL 与版本来源，不信任模板。
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from email.parser import Parser
from pathlib import Path

REPO_URL = "https://github.com/5883zzx/yolo-annotator"

# 输出文件名 -> 仓库内固定文本/上游原文的相对路径（相对 installer/licenses/）。
# 本项目 MIT 全文不走 assets 副本，直接取仓库根 LICENSE（见 generate）。
FIXED_TEXTS = {
    "AGPL-3.0.txt": "texts/AGPL-3.0.txt",
    "LGPL-3.0.txt": "texts/LGPL-3.0.txt",
    "GPL-3.0.txt": "texts/GPL-3.0.txt",
    "Apache-2.0.txt": "texts/Apache-2.0.txt",
    "PSF-PYTHON-3.12.txt": "texts/PSF-PYTHON-3.12.txt",
    "ultralytics-LICENSE.txt": "upstream/ultralytics-LICENSE.txt",
    "opencv-python-LICENSE.txt": "upstream/opencv-python-LICENSE.txt",
    "opencv-python-LICENSE-3RD-PARTY.txt": "upstream/opencv-python-LICENSE-3RD-PARTY.txt",
}
REPO_LICENSE_TEXT_NAME = "MIT-yolo-annotator.txt"
REQUIRED_LICENSE_FILES = (*FIXED_TEXTS, REPO_LICENSE_TEXT_NAME)

# 全文完整性：每个文件必须能读到对应的许可标志，避免空文件/截断文件蒙混过关。
FIXED_TEXT_MARKERS = {
    "AGPL-3.0.txt": "GNU AFFERO GENERAL PUBLIC LICENSE",
    "LGPL-3.0.txt": "GNU LESSER GENERAL PUBLIC LICENSE",
    "GPL-3.0.txt": "GNU GENERAL PUBLIC LICENSE",
    "Apache-2.0.txt": "Apache License",
    "PSF-PYTHON-3.12.txt": "Python Software Foundation License",
    REPO_LICENSE_TEXT_NAME: "MIT License",
    "ultralytics-LICENSE.txt": "GNU AFFERO GENERAL PUBLIC LICENSE",
    "opencv-python-LICENSE.txt": "MIT License",
    "opencv-python-LICENSE-3RD-PARTY.txt": "OpenCV",
}

REQUIRED_NOTICE_SEGMENTS = (
    "ultralytics",
    "Qt / PySide6",
    "OpenCV",
    "Python 运行时",
    "PyInstaller",
    "Microsoft Visual C++ Runtime",
)

# Qt 采用白名单：只允许 Core/Gui/Widgets、随包运行库与白名单插件。
# 未列出的模块或插件一律视为越界（Charts/WebEngine/Qml 等由此自动命中）。
QT_ROOT_DIR_NAME = "PySide6"
SHIBOKEN_ROOT_DIR_NAME = "shiboken6"
ALLOWED_SHIBOKEN_FILES = frozenset(
    {
        "shiboken.pyd",
        "shiboken6.abi3.dll",
        "msvcp140.dll",
        "vcruntime140.dll",
        "vcruntime140_1.dll",
    }
)
ALLOWED_QT_FILES = frozenset(
    {
        "pyside6.abi3.dll",
        "qt6core.dll",
        "qt6gui.dll",
        "qt6widgets.dll",
        "qtcore.pyd",
        "qtgui.pyd",
        "qtwidgets.pyd",
        "opengl32sw.dll",
        "msvcp140.dll",
        "msvcp140_1.dll",
        "msvcp140_2.dll",
        "vcruntime140.dll",
        "vcruntime140_1.dll",
    }
)
ALLOWED_QT_PLUGIN_PATHS = frozenset(
    {
        "plugins/platforms/qwindows.dll",
        "plugins/platforms/qoffscreen.dll",
        "plugins/styles/qmodernwindowsstyle.dll",
        "plugins/imageformats/qgif.dll",
        "plugins/imageformats/qicns.dll",
        "plugins/imageformats/qico.dll",
        "plugins/imageformats/qjpeg.dll",
        "plugins/imageformats/qtga.dll",
        "plugins/imageformats/qtiff.dll",
        "plugins/imageformats/qwbmp.dll",
        "plugins/imageformats/qwebp.dll",
    }
)

# 任何位置出现这些文件名，都说明 Qt 模块或插件越界。
QT_FILE_NAME_PATTERN = re.compile(r"^(qt6.*\.(?:dll|pyd)|qt[a-z0-9]*\.pyd|pyside6.*\.dll)$")

# FFmpeg 家族：v1 裁剪后一个都不允许出现。
FFMPEG_DLL_PREFIXES = (
    "avcodec-",
    "avdevice-",
    "avfilter-",
    "avformat-",
    "avutil-",
    "postproc-",
    "swresample-",
    "swscale-",
)



class LicenseError(RuntimeError):
    """生成或自检失败。"""


@dataclass(frozen=True)
class Distribution:
    name: str
    version: str
    license: str
    source: str


def _read_metadata(path: Path) -> dict[str, str]:
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        message = Parser().parse(handle)
    result: dict[str, str] = {}
    for key in (
        "Name",
        "Version",
        "License",
        "License-Expression",
        "Home-page",
        "Project-URL",
    ):
        value = message.get(key)
        if value:
            result[key] = str(value).strip()
    return result


def _license_expression(meta: dict[str, str]) -> str:
    expression = meta.get("License-Expression", "").strip()
    if expression:
        return expression
    declared = meta.get("License", "").strip()
    if declared and declared.upper() not in {"UNKNOWN", "NONE"}:
        return declared
    return "See License-File"


def _source_url(name: str) -> str:
    return f"https://pypi.org/project/{name}/"


def scan_distributions(tree: Path) -> list[Distribution]:
    """扫最终树里的每个 *.dist-info/METADATA，返回排序后的组件清单。"""
    if not tree.is_dir():
        raise LicenseError(f"最终树不存在：{tree}")
    found: list[Distribution] = []
    seen: set[str] = set()
    for dist_info in sorted(tree.rglob("*.dist-info")):
        metadata = dist_info / "METADATA"
        if not metadata.is_file():
            continue
        meta = _read_metadata(metadata)
        name = meta.get("Name", "").strip()
        version = meta.get("Version", "").strip()
        if not name or not version:
            raise LicenseError(f"{metadata} 缺少 Name 或 Version")
        key = name.lower()
        if key in seen:
            raise LicenseError(f"重复的组件：{name}（{dist_info}）")
        seen.add(key)
        found.append(
            Distribution(
                name=name,
                version=version,
                license=_license_expression(meta),
                source=_source_url(name),
            )
        )
    if not found:
        raise LicenseError(f"在 {tree} 里没有找到任何 *.dist-info/METADATA")
    return found


def render_component_rows(distributions: list[Distribution]) -> str:
    return "\n".join(
        f"  {dist.name} {dist.version} - {dist.license} - {dist.source}"
        for dist in distributions
    )


def _parse_requirement_version(path: Path, package: str) -> str:
    if not path.is_file():
        raise LicenseError(f"缺少版本来源：{path}")
    pattern = re.compile(rf"^{re.escape(package)}\s*==\s*([^\s#]+)", re.IGNORECASE)
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = pattern.match(line.strip())
        if match:
            return match.group(1)
    raise LicenseError(f"{path} 里没有找到 {package}==<版本>")


def _python_version(tree: Path) -> str:
    dlls = sorted((tree / "_internal").glob("python3*.dll"))
    for dll in dlls:
        match = re.search(r"python(\d)(\d+)", dll.name.lower())
        if match:
            return f"{match.group(1)}.{match.group(2)}"
    raise LicenseError("最终树里没有 python3xx.dll，无法确认 Python 版本")


def _declared_versions(tree: Path, repo_root: Path, distributions: list[Distribution]) -> dict[str, str]:
    by_name = {dist.name.lower(): dist.version for dist in distributions}
    ultralytics = by_name.get("ultralytics")
    if not ultralytics:
        ultralytics = _parse_requirement_version(repo_root / "requirements.lock", "ultralytics")
    return {
        "ULTRALYTICS_VERSION": ultralytics,
        "PYSIDE6_VERSION": _parse_requirement_version(repo_root / "requirements.lock", "PySide6"),
        "OPENCV_VERSION": _parse_requirement_version(repo_root / "requirements.lock", "opencv-python"),
        "PYINSTALLER_VERSION": _parse_requirement_version(repo_root / "requirements-build.txt", "pyinstaller"),
        "PYTHON_VERSION": _python_version(tree),
    }


def _read_version(repo_root: Path) -> str:
    source = repo_root / "src" / "yolo_annotator" / "__init__.py"
    if not source.is_file():
        raise LicenseError(f"缺少版本来源：{source}")
    match = re.search(r'^__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', source.read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        raise LicenseError(f"无法从 {source} 解析 __version__")
    return match.group(1)


def _git_commit(repo_root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip() or "unknown"
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


WEIGHTS_BASE_URL = "https://github.com/ultralytics/assets/releases/download/v8.4.0"


def render_source_txt(
    *,
    version: str,
    tag: str,
    commit: str,
    build_date: str,
    repo_url: str,
    ultralytics_version: str,
) -> str:
    return (
        "源码获取方式（AGPL §6(d)），不是三年书面要约\n"
        "============================================\n\n"
        "本文件说明本安装包对应源码的获取方式。它不是三年有效的书面要约。\n\n"
        f"版本：{version}\n"
        f"源码 tag：{tag}\n"
        f"仓库：{repo_url}\n"
        f"对应源码树：{repo_url}/tree/{tag}\n"
        f"构建日期：{build_date}\n"
        f"源码 commit：{commit}\n\n"
        "源码范围包括生成、安装和运行本程序所需的 src/、app.py、yolo-annotator.spec、\n"
        "requirements.lock、requirements.txt、build.ps1、download_weights.ps1、installer/\n"
        "（含 Inno Setup 脚本与许可证模板）。ultralytics 使用未修改的上游版本，具体版本见\n"
        "licenses/THIRD-PARTY-NOTICES.txt。\n\n"
        f"权重来源：Ultralytics 官方 Release {WEIGHTS_BASE_URL}/ 下的\n"
        "yolo11n.pt / yolo11s.pt / yolo11m.pt；由 download_weights.ps1 下载并校验，\n"
        f"随包按 AGPL-3.0 分发。随附代码为 ultralytics {ultralytics_version}；\n"
        "权重由 ultralytics 8.2.100 产出（权重 checkpoint 内的 version 字段），\n"
        "权重的下载日期不晚于上面的构建日期。\n\n"
        "如果上面的链接失效，请在仓库 Issues 索取：\n"
        f"{repo_url}/issues\n"
    )


def _scan_qt(tree: Path) -> list[str]:
    """返回越界的 Qt/PySide6 文件（相对树）；空表示只含白名单。

    Qt 目录用白名单而不是黑名单：未列出的模块（Qt6Charts、Qt6WebEngine 等）
    与插件都会被拦下，不会因为新增了一个没写进黑名单的模块而漏放。
    """
    qt_roots = sorted(path for path in tree.rglob(QT_ROOT_DIR_NAME) if path.is_dir())
    if not qt_roots:
        raise LicenseError("最终树缺少 Qt/PySide6 目录，无法核对 Qt 白名单")
    shiboken_roots = sorted(path for path in tree.rglob(SHIBOKEN_ROOT_DIR_NAME) if path.is_dir())
    violations: list[str] = []
    for root, allowed in [
        *((root, ALLOWED_QT_FILES | ALLOWED_QT_PLUGIN_PATHS) for root in qt_roots),
        *((root, ALLOWED_SHIBOKEN_FILES) for root in shiboken_roots),
    ]:
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            inside = path.relative_to(root).as_posix().lower()
            if inside in allowed:
                continue
            violations.append(path.relative_to(tree).as_posix())
    # 树里任何位置的 Qt DLL/PYD 也必须落在 PySide6 白名单内。
    known_roots = qt_roots + shiboken_roots
    for path in tree.rglob("*"):
        if not path.is_file():
            continue
        name = path.name.lower()
        if not QT_FILE_NAME_PATTERN.match(name):
            continue
        if any(root == path.parent or root in path.parents for root in known_roots):
            continue
        violations.append(path.relative_to(tree).as_posix())
    return sorted(violations)


def _scan_ffmpeg(tree: Path) -> list[str]:
    hits: list[str] = []
    for path in tree.rglob("*"):
        if not path.is_file():
            continue
        name = path.name.lower()
        if name.endswith(".dll") and (
            "ffmpeg" in name or name.startswith(FFMPEG_DLL_PREFIXES)
        ):
            hits.append(path.relative_to(tree).as_posix())
    return sorted(hits)


def self_check(
    *,
    tree: Path,
    out_dir: Path,
    notices_text: str,
    source_text: str,
    distributions: list[Distribution],
    version: str,
    tag: str,
) -> None:
    """对已生成的 licenses/ 与 SOURCE.txt 做硬断言；失败抛 LicenseError。"""
    licenses_dir = out_dir / "licenses"
    for name in REQUIRED_LICENSE_FILES:
        path = licenses_dir / name
        if not path.is_file() or path.stat().st_size == 0:
            raise LicenseError(f"缺少许可证全文：licenses/{name}")
        text = path.read_text(encoding="utf-8", errors="ignore")
        if FIXED_TEXT_MARKERS[name] not in text:
            raise LicenseError(f"许可证全文不完整或不是预期文本：licenses/{name}")
    expected_files = set(REQUIRED_LICENSE_FILES) | {"THIRD-PARTY-NOTICES.txt"}
    extra_files = sorted(
        entry.name
        for entry in licenses_dir.iterdir()
        if entry.name not in expected_files
    )
    if extra_files:
        raise LicenseError(
            "licenses/ 里有未声明的多余文件（平铺且按 SPDX 去重）："
            + ", ".join(extra_files)
        )

    if not notices_text.startswith(f"版本：{version}"):
        # 模板第一行是标题，第二行才是版本。
        if f"版本：{version}" not in notices_text.splitlines()[:5]:
            raise LicenseError(f"THIRD-PARTY-NOTICES 的版本不是 {version}")
    for segment in REQUIRED_NOTICE_SEGMENTS:
        if segment not in notices_text:
            raise LicenseError(f"THIRD-PARTY-NOTICES 缺固定段：{segment}")

    # 组件行：每个 dist-info 有且仅有一行，且与最终树一致。
    section = notices_text.split("二、随包 Python 发行版", 1)
    if len(section) != 2:
        raise LicenseError("THIRD-PARTY-NOTICES 缺组件表段")
    rows_text = section[1].split("三、", 1)[0]
    rows: dict[str, str] = {}
    for line in rows_text.splitlines():
        if not line.startswith("  "):
            continue
        parts = [part.strip() for part in line.strip().split(" - ", 2)]
        if len(parts) < 3:
            raise LicenseError(f"组件行格式不对：{line!r}")
        name_version = parts[0].rsplit(" ", 1)
        if len(name_version) != 2:
            raise LicenseError(f"组件行缺版本：{line!r}")
        name = name_version[0]
        key = name.lower()
        if key in rows:
            raise LicenseError(f"组件行重复：{name}")
        rows[key] = line
    expected = {dist.name.lower() for dist in distributions}
    if set(rows) != expected:
        missing = sorted(expected - set(rows))
        extra = sorted(set(rows) - expected)
        raise LicenseError(f"组件表与最终树不一致；缺少={missing}，多出={extra}")
    by_name = {dist.name.lower(): dist for dist in distributions}
    for key, line in rows.items():
        dist = by_name[key]
        expected_line = f"  {dist.name} {dist.version} - {dist.license} - {dist.source}"
        if line != expected_line:
            raise LicenseError(
                f"组件行内容与最终树不一致：{line!r} 应为 {expected_line!r}"
            )

    if f"源码 tag：{tag}" not in source_text:
        raise LicenseError(f"SOURCE.txt 的源码 tag 不是 {tag}")
    if f"/tree/{tag}" not in source_text:
        raise LicenseError(f"SOURCE.txt 的源码链接没有指向固定 tag {tag}")
    if "不是三年" not in source_text:
        raise LicenseError("SOURCE.txt 必须明确“不是三年书面要约”")
    if "SOURCE-OFFER" in source_text:
        raise LicenseError("SOURCE.txt 不得自称 SOURCE-OFFER（避免与 AGPL §6(b) 混淆）")
    if "权重来源" not in source_text:
        raise LicenseError("SOURCE.txt 缺权重来源")
    if "/issues" not in source_text:
        raise LicenseError("SOURCE.txt 缺链接失效时的兜底索取说明")

    ffmpeg = _scan_ffmpeg(tree)
    if ffmpeg:
        raise LicenseError("最终树出现 FFmpeg/avcodec DLL，必须补 FFmpeg 声明与 LGPL-2.1 全文：" + ", ".join(ffmpeg[:10]))

    violations = _scan_qt(tree)
    if violations:
        raise LicenseError("Qt 模块越界（只允许 Core/Gui/Widgets 与白名单插件）：" + ", ".join(violations[:10]))
    if "不含 FFmpeg" not in notices_text:
        raise LicenseError("最终树没有 FFmpeg，但声明里没有明确说明")


def generate(
    *,
    tree: Path,
    out_dir: Path,
    assets_dir: Path,
    repo_root: Path,
    version: str,
    tag: str,
    commit: str,
    build_date: str,
    repo_url: str,
) -> None:
    distributions = scan_distributions(tree)
    template_path = assets_dir / "templates" / "THIRD-PARTY-NOTICES.template.txt"
    if not template_path.is_file():
        raise LicenseError(f"缺声明模板：{template_path}")
    template = template_path.read_text(encoding="utf-8")
    versions = _declared_versions(tree, repo_root, distributions)
    notices_text = template
    for key, value in versions.items():
        notices_text = notices_text.replace("{{" + key + "}}", value)
    notices_text = notices_text.replace("{{VERSION}}", version)
    notices_text = notices_text.replace("{{COMPONENT_ROWS}}", render_component_rows(distributions))
    notices_text = notices_text.replace("{{REPO_URL}}", repo_url)
    if "{{" in notices_text:
        raise LicenseError("模板里还有未替换的占位符")

    source_text = render_source_txt(
        version=version,
        tag=tag,
        commit=commit,
        build_date=build_date,
        repo_url=repo_url,
        ultralytics_version=versions["ULTRALYTICS_VERSION"],
    )

    licenses_dir = out_dir / "licenses"
    licenses_dir.mkdir(parents=True, exist_ok=True)
    for output_name, relative in FIXED_TEXTS.items():
        source = assets_dir / relative
        if not source.is_file():
            raise LicenseError(f"缺许可证素材：{source}")
        shutil.copyfile(source, licenses_dir / output_name)
    # 本项目 MIT 全文以仓库根 LICENSE 为唯一来源，避免 assets 副本与根文件漂移。
    repo_license = repo_root / "LICENSE"
    if not repo_license.is_file():
        raise LicenseError(f"缺仓库根 LICENSE：{repo_license}")
    shutil.copyfile(repo_license, licenses_dir / REPO_LICENSE_TEXT_NAME)

    (licenses_dir / "THIRD-PARTY-NOTICES.txt").write_text(notices_text, encoding="utf-8-sig")
    (out_dir / "SOURCE.txt").write_text(source_text, encoding="utf-8-sig")

    self_check(
        tree=tree,
        out_dir=out_dir,
        notices_text=notices_text,
        source_text=source_text,
        distributions=distributions,
        version=version,
        tag=tag,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="生成 licenses/ 与 SOURCE.txt，并做许可自检。")
    parser.add_argument("--tree", required=True, type=Path, help="最终打包树（含 _internal 的 onedir 或 staging）")
    parser.add_argument("--out", required=True, type=Path, help="输出目录（生成 licenses/ 与 SOURCE.txt）")
    parser.add_argument("--assets-dir", type=Path, default=repo_root / "installer" / "licenses", help="许可证模板与全文目录")
    parser.add_argument("--repo-root", type=Path, default=repo_root, help="仓库根（读 requirements.lock 与版本）")
    parser.add_argument("--version", default=None, help="版本；缺省从 src/yolo_annotator/__init__.py 读取")
    parser.add_argument("--tag", required=True, help="源码 tag，必须等于 v<version>；不传即失败")
    parser.add_argument("--commit", default=None, help="源码 commit；缺省 git rev-parse HEAD")
    parser.add_argument("--build-date", default=None, help="构建日期；缺省今天（YYYY-MM-DD）")
    parser.add_argument("--repo-url", default=REPO_URL, help="源码仓库地址")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        source_version = _read_version(args.repo_root)
        version = args.version or source_version
        if version != source_version:
            raise LicenseError(
                f"声明的版本 {version} 不等于 __version__ {source_version}"
            )
        tag = args.tag
        if tag != f"v{version}":
            raise LicenseError(f"源码 tag 必须是 v{version}，实际是 {tag}")
        commit = args.commit if args.commit is not None else _git_commit(args.repo_root)
        build_date = args.build_date or date.today().isoformat()
        generate(
            tree=args.tree.resolve(),
            out_dir=args.out.resolve(),
            assets_dir=args.assets_dir.resolve(),
            repo_root=args.repo_root.resolve(),
            version=version,
            tag=tag,
            commit=commit,
            build_date=build_date,
            repo_url=args.repo_url,
        )
    except LicenseError as exc:
        print(f"licenses 生成/自检失败：{exc}", file=sys.stderr)
        return 1
    print(f"licenses 已生成：{args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

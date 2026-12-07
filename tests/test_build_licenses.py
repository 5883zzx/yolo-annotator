# -*- coding: utf-8 -*-
"""#30 licenses 生成器的最小契约测试。

测试重点是“生成结果的外部可观察行为”：组件表与最终树一致、Qt 白名单、
FFmpeg 阻断、tag 与版本一致；不测模板里的具体排版。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "build_licenses", ROOT / "installer" / "build_licenses.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    import sys

    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


bl = _load_module()


def _write_dist_info(tree: Path, name: str, version: str, *, license_expression: str | None = None, license_text: str | None = None):
    folder = tree / "_internal" / f"{name}-{version}.dist-info"
    folder.mkdir(parents=True, exist_ok=True)
    lines = [f"Name: {name}", f"Version: {version}"]
    if license_expression:
        lines.append(f"License-Expression: {license_expression}")
    if license_text:
        lines.append(f"License: {license_text}")
    (folder / "METADATA").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _make_out(tmp_path: Path) -> Path:
    out = tmp_path / "out"
    licenses = out / "licenses"
    licenses.mkdir(parents=True)
    for name, marker in bl.FIXED_TEXT_MARKERS.items():
        (licenses / name).write_text(marker, encoding="utf-8")
    return out


def _write_pyside6(tree: Path) -> None:
    root = tree / "_internal" / "PySide6"
    for relative in (
        "pyside6.abi3.dll",
        "Qt6Core.dll",
        "Qt6Gui.dll",
        "Qt6Widgets.dll",
        "QtCore.pyd",
        "QtGui.pyd",
        "QtWidgets.pyd",
        "opengl32sw.dll",
        "MSVCP140.dll",
        "VCRUNTIME140.dll",
        "plugins/platforms/qwindows.dll",
        "plugins/platforms/qoffscreen.dll",
        "plugins/styles/qmodernwindowsstyle.dll",
        "plugins/imageformats/qjpeg.dll",
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")


def _complete_tree(tmp_path: Path) -> Path:
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD-3-Clause")
    (tree / "_internal").mkdir(exist_ok=True)
    (tree / "_internal" / "python312.dll").write_text("x", encoding="utf-8")
    _write_pyside6(tree)
    return tree


def _generate(tree: Path, out: Path) -> None:
    bl.generate(
        tree=tree,
        out_dir=out,
        assets_dir=ROOT / "installer" / "licenses",
        repo_root=ROOT,
        version="1.1.0",
        tag="v1.1.0",
        commit="deadbeef",
        build_date="2026-12-07",
        repo_url="https://github.com/5883zzx/yolo-annotator",
    )


def _base_notices(dist_rows: str, *, version: str = "1.1.0") -> str:
    return (
        "YOLO 批量预标注工具 - 第三方软件与许可声明\n"
        f"版本：{version}\n\n"
        "一、核心组件\n"
        "  ultralytics 8.4.228 - AGPL-3.0\n"
        "  Qt / PySide6 6.12.1 - LGPL-3.0\n"
        "  OpenCV 5.1.0.95 - Apache-2.0\n"
        "  Python 运行时 3.12 - PSF License\n"
        "  PyInstaller 6.22.3 - GPL-2.0-or-later\n"
        "  Microsoft Visual C++ Runtime - MSVC\n\n"
        "二、随包 Python 发行版（按最终打包树自动生成）\n"
        f"{dist_rows}\n"
        "三、许可证全文与上游原文\n"
        "  本目录不含 FFmpeg 全文。\n"
    )


def _source(tag: str = "v1.1.0") -> str:
    return (
        "源码获取方式（AGPL §6(d)）\n"
        "==========================\n\n"
        "本文件说明本安装包对应源码的获取方式。它不是三年有效的书面要约。\n"
        f"源码 tag：{tag}\n"
        f"对应源码树：https://github.com/5883zzx/yolo-annotator/tree/{tag}\n"
        "权重来源：Ultralytics 官方 yolo11n.pt / yolo11s.pt / yolo11m.pt。\n"
        "链接失效时在 https://github.com/5883zzx/yolo-annotator/issues 索取。\n"
    )


def test_scan_distributions_reads_license_expression(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD-3-Clause AND MIT")
    rows = bl.scan_distributions(tree)
    assert rows == [
        bl.Distribution(
            name="numpy",
            version="2.5.5",
            license="BSD-3-Clause AND MIT",
            source="https://pypi.org/project/numpy/",
        )
    ]


def test_duplicate_distribution_fails(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD")
    _write_dist_info(tree, "numpy", "2.5.6", license_expression="BSD")
    with pytest.raises(bl.LicenseError, match="重复的组件"):
        bl.scan_distributions(tree)


def test_missing_component_row_fails(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD")
    _write_pyside6(tree)
    out = _make_out(tmp_path)
    distributions = bl.scan_distributions(tree)
    with pytest.raises(bl.LicenseError, match="组件表与最终树不一致"):
        bl.self_check(
            tree=tree,
            out_dir=out,
            notices_text=_base_notices(""),
            source_text=_source(),
            distributions=distributions,
            version="1.1.0",
            tag="v1.1.0",
        )


def test_duplicate_component_rows_fail(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD")
    _write_pyside6(tree)
    out = _make_out(tmp_path)
    distributions = bl.scan_distributions(tree)
    row = "  numpy 2.5.5 - BSD - https://pypi.org/project/numpy/"
    with pytest.raises(bl.LicenseError, match="组件行重复"):
        bl.self_check(
            tree=tree,
            out_dir=out,
            notices_text=_base_notices(row + "\n" + row),
            source_text=_source(),
            distributions=distributions,
            version="1.1.0",
            tag="v1.1.0",
        )


def test_component_row_content_mismatch_fails(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD")
    _write_pyside6(tree)
    out = _make_out(tmp_path)
    distributions = bl.scan_distributions(tree)
    row = "  numpy 9.9.9 - WRONG - https://example.invalid/numpy/"
    with pytest.raises(bl.LicenseError, match="组件行内容与最终树不一致"):
        bl.self_check(
            tree=tree,
            out_dir=out,
            notices_text=_base_notices(row),
            source_text=_source(),
            distributions=distributions,
            version="1.1.0",
            tag="v1.1.0",
        )


def test_qt_outside_whitelist_fails(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD")
    (tree / "_internal" / "PySide6").mkdir(parents=True)
    (tree / "_internal" / "PySide6" / "Qt6Qml.dll").write_text("x", encoding="utf-8")
    out = _make_out(tmp_path)
    distributions = bl.scan_distributions(tree)
    row = "  numpy 2.5.5 - BSD - https://pypi.org/project/numpy/"
    with pytest.raises(bl.LicenseError, match="Qt 模块越界"):
        bl.self_check(
            tree=tree,
            out_dir=out,
            notices_text=_base_notices(row),
            source_text=_source(),
            distributions=distributions,
            version="1.1.0",
            tag="v1.1.0",
        )


def test_ffmpeg_dll_fails(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD")
    _write_pyside6(tree)
    (tree / "_internal" / "cv2").mkdir(parents=True)
    (tree / "_internal" / "cv2" / "opencv_videoio_ffmpeg510_64.dll").write_text("x", encoding="utf-8")
    out = _make_out(tmp_path)
    distributions = bl.scan_distributions(tree)
    row = "  numpy 2.5.5 - BSD - https://pypi.org/project/numpy/"
    with pytest.raises(bl.LicenseError, match="FFmpeg/avcodec"):
        bl.self_check(
            tree=tree,
            out_dir=out,
            notices_text=_base_notices(row),
            source_text=_source(),
            distributions=distributions,
            version="1.1.0",
            tag="v1.1.0",
        )


def test_source_tag_mismatch_fails(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD")
    _write_pyside6(tree)
    out = _make_out(tmp_path)
    distributions = bl.scan_distributions(tree)
    row = "  numpy 2.5.5 - BSD - https://pypi.org/project/numpy/"
    with pytest.raises(bl.LicenseError, match="SOURCE.txt 的源码 tag"):
        bl.self_check(
            tree=tree,
            out_dir=out,
            notices_text=_base_notices(row),
            source_text=_source(tag="v1.0.0"),
            distributions=distributions,
            version="1.1.0",
            tag="v1.1.0",
        )


def test_generate_end_to_end(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    out = tmp_path / "out"
    _generate(tree, out)
    notices = (out / "licenses" / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8-sig")
    source = (out / "SOURCE.txt").read_text(encoding="utf-8-sig")
    assert "版本：1.1.0" in notices
    assert "numpy 2.5.5 - BSD-3-Clause" in notices
    assert "源码 tag：v1.1.0" in source
    assert "不是三年" in source
    assert (out / "licenses" / "AGPL-3.0.txt").stat().st_size > 0
    assert (out / "licenses" / "MIT-yolo-annotator.txt").read_bytes() == (ROOT / "LICENSE").read_bytes()


def test_unknown_qt_module_fails(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    (tree / "_internal" / "PySide6" / "Qt6Test.dll").write_text("x", encoding="utf-8")
    with pytest.raises(bl.LicenseError, match="Qt 模块越界"):
        _generate(tree, tmp_path / "out")


def test_qt_plugin_outside_whitelist_fails(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    plugin = tree / "_internal" / "PySide6" / "plugins" / "platforms" / "qdirect2d.dll"
    plugin.write_text("x", encoding="utf-8")
    with pytest.raises(bl.LicenseError, match="Qt 模块越界"):
        _generate(tree, tmp_path / "out")


def test_missing_qt_tree_fails(tmp_path: Path):
    tree = tmp_path / "tree"
    _write_dist_info(tree, "numpy", "2.5.5", license_expression="BSD")
    (tree / "_internal").mkdir(exist_ok=True)
    (tree / "_internal" / "python312.dll").write_text("x", encoding="utf-8")
    with pytest.raises(bl.LicenseError, match="缺少 Qt/PySide6"):
        _generate(tree, tmp_path / "out")


def test_ffmpeg_family_dll_fails(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    (tree / "_internal" / "PySide6" / "avformat-63.dll").write_text("x", encoding="utf-8")
    with pytest.raises(bl.LicenseError, match="FFmpeg/avcodec"):
        _generate(tree, tmp_path / "out")


def test_truncated_full_text_fails(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    out = _make_out(tmp_path)
    (out / "licenses" / "AGPL-3.0.txt").write_text("truncated", encoding="utf-8")
    row = "  numpy 2.5.5 - BSD-3-Clause - https://pypi.org/project/numpy/"
    with pytest.raises(bl.LicenseError, match="许可证全文不完整"):
        bl.self_check(
            tree=tree,
            out_dir=out,
            notices_text=_base_notices(row),
            source_text=_source(),
            distributions=bl.scan_distributions(tree),
            version="1.1.0",
            tag="v1.1.0",
        )


def test_extra_license_file_fails(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    out = tmp_path / "out"
    (out / "licenses").mkdir(parents=True)
    (out / "licenses" / "LGPL-2.1.txt").write_text("x", encoding="utf-8")
    with pytest.raises(bl.LicenseError, match="多余文件"):
        _generate(tree, out)


def test_cli_requires_explicit_tag(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    with pytest.raises(SystemExit) as exc_info:
        bl.main(["--tree", str(tree), "--out", str(tmp_path / "out")])
    assert exc_info.value.code == 2


def test_cli_rejects_tag_mismatch(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    code = bl.main(["--tree", str(tree), "--out", str(tmp_path / "out"), "--tag", "v1.0.0"])
    assert code == 1


def test_cli_rejects_version_not_matching_source(tmp_path: Path):
    tree = _complete_tree(tmp_path)
    code = bl.main(
        [
            "--tree",
            str(tree),
            "--out",
            str(tmp_path / "out"),
            "--version",
            "1.0.0",
            "--tag",
            "v1.0.0",
        ]
    )
    assert code == 1

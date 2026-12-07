# -*- coding: utf-8 -*-
"""S3 staging 组装的外部行为契约测试（#31）。

测试只断言产物与退出码：staging 目录内容、licenses/SOURCE.txt、失败不留半成品、
-KeepStage 保留临时目录。小样本必须传 -SkipSizeCheck / -SkipExeVersionCheck。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from yolo_annotator import __version__ as APP_VERSION

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "installer" / "build-stage.ps1"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT),
            *args,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )


def _make_inputs(tmp_path: Path) -> dict[str, Path]:
    dist = tmp_path / "dist" / "yolo-annotator"
    internal = dist / "_internal"
    (internal / "PySide6").mkdir(parents=True)
    (internal / "PySide6" / "Qt6Core.dll").write_text("x", encoding="utf-8")
    (internal / "python312.dll").write_text("x", encoding="utf-8")
    dist_info = internal / "numpy-2.5.5.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text(
        "Name: numpy\nVersion: 2.5.5\nLicense-Expression: BSD-3-Clause\n",
        encoding="utf-8",
    )
    (dist / "yolo-annotator.exe").write_text("fake exe", encoding="utf-8")

    weights = tmp_path / "weights"
    weights.mkdir()
    for name in ("yolo11n.pt", "yolo11s.pt", "yolo11m.pt"):
        (weights / name).write_text("fake weight", encoding="utf-8")

    sample = tmp_path / "sample-data"
    sample.mkdir()
    for name in ("01-街景.jpg", "02-街景.jpg", "03-空白.png", "README.txt"):
        (sample / name).write_text("x", encoding="utf-8")

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "使用说明.md").write_text("说明", encoding="utf-8")

    license_file = tmp_path / "LICENSE"
    shutil.copyfile(ROOT / "LICENSE", license_file)

    return {
        "dist": dist,
        "weights": weights,
        "sample": sample,
        "docs": docs / "使用说明.md",
        "license": license_file,
        "out": tmp_path / "build" / "installer-stage",
    }


def _common(inputs: dict[str, Path], out: Path | None = None) -> list[str]:
    return [
        "-DistDir",
        str(inputs["dist"]),
        "-OutDir",
        str(out or inputs["out"]),
        "-WeightsDir",
        str(inputs["weights"]),
        "-SampleDataDir",
        str(inputs["sample"]),
        "-DocsFile",
        str(inputs["docs"]),
        "-LicenseFile",
        str(inputs["license"]),
        "-AppVersion",
        APP_VERSION,
        "-Tag",
        f"v{APP_VERSION}",
        "-BuildDate",
        "2026-12-07",
    ]


def test_stage_assembles_full_tree(tmp_path: Path):
    inputs = _make_inputs(tmp_path)
    result = _run(*_common(inputs))
    assert result.returncode == 0, result.stdout + result.stderr

    out = inputs["out"]
    for name in (
        "yolo-annotator.exe",
        "_internal",
        "yolo11n.pt",
        "yolo11s.pt",
        "yolo11m.pt",
        "sample-data",
        "使用说明.md",
        "LICENSE",
        "SOURCE.txt",
        "licenses/THIRD-PARTY-NOTICES.txt",
        "licenses/AGPL-3.0.txt",
        "licenses/MIT-yolo-annotator.txt",
        "licenses/opencv-python-LICENSE-3RD-PARTY.txt",
    ):
        assert (out / name).exists(), name
    assert not (out / "源码").exists()
    assert f"源码 tag：v{APP_VERSION}" in (out / "SOURCE.txt").read_text(encoding="utf-8-sig")
    assert "numpy 2.5.5" in (out / "licenses" / "THIRD-PARTY-NOTICES.txt").read_text(
        encoding="utf-8-sig"
    )
    # 成功后只留正式 staging 目录，没有组装用的临时目录
    assert [entry.name for entry in out.parent.iterdir()] == ["installer-stage"]


def test_missing_weight_points_to_download_script(tmp_path: Path):
    inputs = _make_inputs(tmp_path)
    (inputs["weights"] / "yolo11m.pt").unlink()
    result = _run(*_common(inputs))
    assert result.returncode != 0
    assert "download_weights.ps1" in (result.stdout + result.stderr)


def test_tag_is_required(tmp_path: Path):
    inputs = _make_inputs(tmp_path)
    args = _common(inputs)
    args.remove("-Tag")
    args.remove(f"v{APP_VERSION}")
    result = _run(*args)
    assert result.returncode != 0
    assert not inputs["out"].exists()


def _duplicate_dist_info(inputs: dict[str, Path]) -> None:
    internal = inputs["dist"] / "_internal"
    path = internal / "numpy-2.5.6.dist-info"
    path.mkdir()
    (path / "METADATA").write_text(
        "Name: numpy\nVersion: 2.5.6\nLicense-Expression: BSD\n",
        encoding="utf-8",
    )


def test_failure_leaves_no_half_built_stage(tmp_path: Path):
    inputs = _make_inputs(tmp_path)
    _duplicate_dist_info(inputs)
    result = _run(*_common(inputs))
    assert result.returncode != 0
    assert not inputs["out"].exists()
    assert list(inputs["out"].parent.iterdir()) == []


def test_keep_stage_keeps_failed_temp_tree(tmp_path: Path):
    inputs = _make_inputs(tmp_path)
    _duplicate_dist_info(inputs)
    result = _run(*_common(inputs), "-KeepStage")
    assert result.returncode != 0
    assert not inputs["out"].exists()
    kept = [entry for entry in inputs["out"].parent.iterdir()]
    assert len(kept) == 1
    assert (kept[0] / "yolo-annotator.exe").exists()
    shutil.rmtree(kept[0])

# -*- coding: utf-8 -*-
"""物理布局契约（#31 取舍后）：S3 只有一套实现。

main 的 PowerShell 流水线（installer/build-stage.ps1 + installer/assert-stage.ps1）
是唯一实现；集成分支 spec/28-installer-setup 的 installer/tools/stage.py 与
installer/tools/generate_licenses.py 已移除，避免两套 S3 并存。
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "installer"


def test_single_staging_implementation():
    assert (INSTALLER / "build-stage.ps1").is_file()
    assert (INSTALLER / "assert-stage.ps1").is_file()
    assert (INSTALLER / "build_licenses.py").is_file()
    assert not (INSTALLER / "tools").exists()


def test_no_staging_script_is_unreferenced_by_build():
    build = (ROOT / "build.ps1").read_text(encoding="utf-8-sig")
    assert "installer\\build-stage.ps1" in build
    assert "installer\\assert-stage.ps1" in build
    assert "installer/tools/stage.py" not in build
    assert "stage.py" not in build
    assert "generate_licenses" not in build

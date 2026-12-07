"""diagnostics：#38/#39 诊断文案、日志与导出 zip 的公开行为。"""

from __future__ import annotations

import json
import sys
import zipfile

from yolo_annotator import diagnostics


def _isolate(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localappdata"))


def test_frozen_failure_tells_the_user_to_reinstall_not_pip(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\app\yolo-annotator.exe", raising=False)

    message = diagnostics.describe_runtime_failure("导入 torch", ImportError("DLL load failed"))

    assert "重新运行安装包" in message
    assert "导出诊断信息" in message
    assert "pip install" not in message
    assert "ImportError" in message


def test_source_run_still_points_at_requirements(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)

    message = diagnostics.describe_runtime_failure("导入 torch", ImportError("No module named torch"))

    assert "pip install -r requirements.txt" in message
    assert "原因" in message


def test_startup_log_is_appended_with_a_traceback(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    try:
        raise ImportError("boom")
    except ImportError as exc:
        first = diagnostics.write_startup_log("导入 torch", exc)
    try:
        raise RuntimeError("nms")
    except RuntimeError as exc:
        second = diagnostics.write_startup_log("示例推理", exc)

    assert first == second
    text = first.read_text(encoding="utf-8")
    assert text.count("---") == 2
    assert "ImportError: boom" in text
    assert "RuntimeError: nms" in text
    assert "Traceback" in text


def test_selfcheck_result_file_is_easy_for_the_installer_to_read(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)

    path = diagnostics.write_selfcheck_result(
        False, "导入 torch", "第一行\n第二行", None
    )

    text = path.read_text(encoding="utf-8-sig")
    assert "ok=0" in text
    assert "stage=导入 torch" in text
    assert "第一行 第二行" in text


def test_export_bundles_logs_and_system_info_but_not_user_data(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    diagnostics.write_selfcheck_result(True, "完成", "ok", None)
    diagnostics.write_startup_log("导入 torch", ImportError("boom"))

    install = tmp_path / "app"
    install.mkdir()
    (install / "SOURCE.txt").write_text("source", encoding="utf-8")
    (install / "user-image.jpg").write_bytes(b"should-not-be-in-the-zip")
    monkeypatch.setattr("yolo_annotator.detector.app_dir", lambda: install)

    target = diagnostics.export_diagnostics(tmp_path / "diag.zip")

    with zipfile.ZipFile(target) as bundle:
        names = set(bundle.namelist())
        info = json.loads(bundle.read("system-info.json"))
    assert {"selfcheck-result.txt", "startup-error.log", "system-info.json", "SOURCE.txt"} <= names
    assert not any(name.endswith(".jpg") for name in names)
    assert info["version"]

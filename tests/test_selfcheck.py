"""selfcheck：安装/启动自检的公开行为（阶段、文案、落盘）。"""

from __future__ import annotations

import json
import sys

from yolo_annotator import diagnostics, selfcheck


class FakeProbe:
    """按阶段注入成功或异常的探针，替代真实 torch/ultralytics。"""

    def __init__(self, fail_at=None, detail="ok"):
        self.fail_at = fail_at
        self.detail = detail
        self.images: list[str] = []

    def _maybe(self, stage):
        if self.fail_at == stage:
            raise ImportError("DLL load failed while importing _C")

    def import_torch(self):
        self._maybe("导入 torch")
        return "torch 2.9.0+cpu"

    def import_backend(self):
        self._maybe("导入推理依赖")
        return "ultralytics 8.4.228 / torchvision 0.29.2"

    def weights(self):
        self._maybe("查找权重")
        return "yolo11s.pt"

    def load(self, weights):
        self._maybe("加载模型")
        return object()

    def detect(self, detector, image):
        self._maybe("示例推理")
        self.images.append(str(image))
        return 7


def _isolate(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localappdata"))


def test_frozen_torch_failure_is_friendly_and_leaves_evidence(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    result = selfcheck.run_self_check(images_dir=None, probe=FakeProbe(fail_at="导入 torch"))

    assert result.ok is False
    assert result.stage == "导入 torch"
    assert "重新运行安装包" in result.message
    assert "pip install" not in result.message
    folders = tmp_path / "localappdata"
    payload = json.loads((folders / "yolo-annotator" / "selfcheck.json").read_text(encoding="utf-8"))
    assert payload["ok"] is False
    assert payload["stage"] == "导入 torch"
    assert (folders / "yolo-annotator" / "startup-error.log").is_file()
    assert (folders / "yolo-annotator" / "selfcheck-result.txt").is_file()


def test_success_runs_every_stage_and_writes_ok(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.delattr(sys, "frozen", raising=False)
    images = tmp_path / "sample-data"
    images.mkdir()
    (images / "01.jpg").write_bytes(b"fake")

    result = selfcheck.run_self_check(images_dir=images, probe=FakeProbe())

    assert result.ok is True
    assert [step.name for step in result.steps] == [
        "导入 torch",
        "导入推理依赖",
        "查找权重",
        "加载模型",
        "示例推理",
    ]
    assert "7" in result.steps[-1].detail
    payload = json.loads(
        (tmp_path / "localappdata" / "yolo-annotator" / "selfcheck.json").read_text(encoding="utf-8")
    )
    assert payload["ok"] is True


def test_missing_sample_image_fails_instead_of_claiming_success(monkeypatch, tmp_path):
    """没有示例图就没有跑过推理，不能报「自检通过」。"""
    _isolate(monkeypatch, tmp_path)
    monkeypatch.delattr(sys, "frozen", raising=False)

    result = selfcheck.run_self_check(images_dir=tmp_path / "empty", probe=FakeProbe())

    assert result.ok is False
    assert result.stage == "示例推理"
    assert "示例图" in result.message


def test_bare_weight_name_that_cannot_be_resolved_fails_the_weights_step(monkeypatch):
    """resolve_weights 把裸名字原样返回时，不能把它当成「权重在位」。"""
    import pytest

    monkeypatch.setattr(
        "yolo_annotator.detector.resolve_weights", lambda name: name
    )
    monkeypatch.setattr("yolo_annotator.detector.weights_problem", lambda _path: None)

    with pytest.raises(FileNotFoundError, match="权重文件不存在"):
        selfcheck.RealProbe("no-such-model.pt").weights()


def test_source_weights_failure_points_at_the_download_script(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.delattr(sys, "frozen", raising=False)
    probe = FakeProbe()
    probe.weights = lambda: (_ for _ in ()).throw(FileNotFoundError("权重文件不存在：D:\\a\\yolo11s.pt"))

    result = selfcheck.run_self_check(images_dir=None, probe=probe)

    assert result.ok is False
    assert "权重文件不存在" in result.message
    assert "download_weights.ps1" in result.message


def test_quick_problem_reports_the_failing_stage(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    message = selfcheck.quick_problem(probe=FakeProbe(fail_at="导入推理依赖"))

    assert message is not None
    assert "导入推理依赖" in message
    assert "pip install" not in message


def test_quick_problem_is_silent_when_everything_works(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)

    assert selfcheck.quick_problem(probe=FakeProbe()) is None

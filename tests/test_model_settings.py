"""#16 界面：换模型、设备选择，以及草稿里这次用了什么模型。"""

from __future__ import annotations

from pathlib import Path

from yolo_annotator.draft import DraftStore
from yolo_annotator.models import Box
from yolo_annotator.paths import resolve
from yolo_annotator.pipeline import BatchSummary


def _seed(folder: Path, model: str = "yolo11m.pt", conf: float = 0.42, imgsz: int = 960) -> None:
    paths = resolve(folder)
    store = DraftStore.load(paths.draft_file)
    box = Box(cls_id=0, name="weed", conf=0.8, xyxy=(1, 2, 8, 9))
    store.set_prediction("a.png", [box], 16, 12, "yolo11s.pt", 0.25, 640)
    store.set_prediction("a.png", [box], 16, 12, model, conf, imgsz)
    store.save()


def _folder(tmp_path, write_png) -> Path:
    folder = tmp_path / "杂草 图片"
    folder.mkdir()
    write_png(folder / "a.png")
    return folder


def test_default_model_is_yolo11s_and_can_be_browsed(make_window):
    window = make_window()

    assert window.model_combo.currentText() == "yolo11s.pt"
    assert window.model_combo.isEditable()
    assert window.browse_button.text() == "浏览…"


def test_device_offers_auto_and_forced_cpu(make_window):
    window = make_window()

    choices = [window.device_combo.itemText(i) for i in range(window.device_combo.count())]
    assert choices[:2] == ["auto", "cpu"]
    tip = window.device_combo.toolTip()
    assert "auto" in tip
    assert "GiB" in tip
    assert "0" in tip


def test_the_tooltip_shows_which_model_and_confidence_made_the_boxes(make_window, tmp_path, write_png):
    folder = _folder(tmp_path, write_png)
    _seed(folder)
    window = make_window()

    window._open_folder(folder)

    tooltip = window._tooltip(window._items[0])
    assert "yolo11m.pt" in tooltip
    assert "0.42" in tooltip
    assert "960" in tooltip
    # 重启后仍能看出这张图被新模型覆盖过，而不是只在本批次的提示里闪一下
    assert "已被 yolo11m.pt 覆盖" in tooltip
    assert "yolo11s.pt" in tooltip
    assert "yolo11m.pt" in window.list_widget.item(0).toolTip()


def test_completion_message_shows_the_model_the_device_and_what_it_overwrote(make_window, tmp_path, write_png):
    folder = _folder(tmp_path, write_png)
    _seed(folder)
    window = make_window()
    window._open_folder(folder)

    window._on_batch_completed(
        BatchSummary(
            total=1,
            done=1,
            model_name="yolo11m.pt",
            device_note="已强制使用 CPU",
            overwrites={"yolo11s.pt": 1},
        )
    )

    text = window.progress_label.text()
    assert "yolo11m.pt" in text
    assert "已强制使用 CPU" in text
    assert "yolo11s.pt" in text
    assert "覆盖" in text



def test_model_identity_keeps_same_named_custom_weights_apart(tmp_path):
    """runs/a/best.pt 与 runs/b/best.pt 是两份权重，不能因为同名就算同一个模型。"""
    from yolo_annotator.detector import model_identity

    first = tmp_path / "runs" / "a" / "best.pt"
    second = tmp_path / "runs" / "b" / "best.pt"
    for weight in (first, second):
        weight.parent.mkdir(parents=True, exist_ok=True)
        weight.write_bytes(b"x")

    assert model_identity(first) != model_identity(second)
    assert model_identity("yolo11s.pt") == "yolo11s.pt"
    assert model_identity(first) == str(first.resolve())


class _FakeSignal:
    def connect(self, _slot) -> None:
        pass


class _FakeWorker:
    made: list["_FakeWorker"] = []

    def __init__(
        self, items, detector_factory, store, *, force, conf, imgsz, model_name, parent=None
    ):
        self.factory = detector_factory
        self.model_name = model_name
        self.conf = conf
        self.imgsz = imgsz
        self.force = force
        for name in ("loading", "progressed", "completed", "crashed", "finished"):
            setattr(self, name, _FakeSignal())
        _FakeWorker.made.append(self)

    def start(self) -> None:
        pass

    def isRunning(self) -> bool:
        return False

    def deleteLater(self) -> None:
        pass


def test_start_batch_wires_the_chosen_model_and_settings(
    make_window, tmp_path, write_png, monkeypatch
):
    from yolo_annotator.ui import main_window as mw

    folder = _folder(tmp_path, write_png)
    window = make_window()
    window._open_folder(folder)
    weight = tmp_path / "runs" / "weeds" / "best.pt"
    weight.parent.mkdir(parents=True)
    weight.write_bytes(b"x")

    created = {}

    class FakeDetector:
        def __init__(self, weights, *, conf, imgsz, device):
            created.update(weights=weights, conf=conf, imgsz=imgsz, device=device)

    monkeypatch.setattr(mw, "BatchWorker", _FakeWorker)
    monkeypatch.setattr(mw, "Detector", FakeDetector)
    _FakeWorker.made.clear()

    window.model_combo.setCurrentText(str(weight))
    window.conf_spin.setValue(0.55)
    window.imgsz_combo.setCurrentText("960")
    window.device_combo.setCurrentText("cpu")
    window.force_check.setChecked(True)

    window._start_batch()

    worker = _FakeWorker.made[-1]
    assert worker.model_name == str(weight.resolve())
    assert (worker.conf, worker.imgsz, worker.force) == (0.55, 960, True)
    worker.factory()
    assert created == {
        "weights": str(weight),
        "conf": 0.55,
        "imgsz": 960,
        "device": "cpu",
    }

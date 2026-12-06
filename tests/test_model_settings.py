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

"""#10 关掉程序重开同一文件夹：不跑模型就能接着审，状态与磁盘一致。

界面层的契约：打开目录只读草稿与 labels/，绝不碰模型；草稿坏了也要能把
目录打开、把情况说出来，而不是崩掉或静默丢进度。
"""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from yolo_annotator.draft import DraftStore
from yolo_annotator.models import Box, ImageStatus
from yolo_annotator.paths import resolve
from yolo_annotator.pipeline import BatchSummary
from yolo_annotator.status import stats_text
from yolo_annotator.ui import main_window as mw

NAMES = ("01 a.png", "02 b.png", "03 c.png")


def write_png(path, width: int = 16, height: int = 12) -> None:
    ok, buffer = cv2.imencode(".png", np.zeros((height, width, 3), np.uint8))
    assert ok
    buffer.tofile(str(path))


def sample_box() -> Box:
    return Box(cls_id=0, name="weed", conf=0.9, xyxy=(1, 2, 8, 9))


@pytest.fixture
def folder(tmp_path):
    folder = tmp_path / "杂草 图片"
    folder.mkdir()
    for name in NAMES:
        write_png(folder / name)
    return folder


@pytest.fixture
def window(qapp):
    widget = mw.MainWindow()
    yield widget
    widget.close()
    widget.deleteLater()
    qapp.processEvents()


def seed_draft(folder) -> None:
    """模拟上一次使用留下的现场：一张已保存、一张删过框、一张没碰过。"""
    paths = resolve(folder)
    store = DraftStore.load(paths.draft_file)
    store.set_prediction(NAMES[0], [sample_box()], 16, 12, "m", 0.25, 640)
    store.mark_saved(NAMES[0])
    store.set_prediction(NAMES[1], [sample_box()], 16, 12, "m", 0.25, 640)
    store.set_boxes(NAMES[1], [], 16, 12)
    store.mark_edited(NAMES[1])
    store.save()

    paths.labels_dir.mkdir(parents=True, exist_ok=True)
    paths.label_file(folder / NAMES[0]).write_text("0 0.500000 0.500000 0.400000 0.500000\n", encoding="utf-8")


def test_statuses_survive_a_restart_without_running_the_model(window, folder):
    seed_draft(folder)

    window._open_folder(folder)

    statuses = {item.rel: item.status for item in window._items}
    assert statuses == {
        NAMES[0]: ImageStatus.SAVED,
        NAMES[1]: ImageStatus.EDITED,
        NAMES[2]: ImageStatus.PENDING,
    }
    assert stats_text(window._items) == "共 3 张 · 已保存 1 · 未保存 1 · 待预标注 1"


def test_the_hand_edited_boxes_are_readable_again_after_restart(window, folder):
    seed_draft(folder)

    window._open_folder(folder)
    window._goto(1)

    assert window._boxes == []


def test_corrupt_draft_still_lets_the_folder_open(window, folder):
    paths = resolve(folder)
    paths.draft_file.write_text("[1, 2, 3]", encoding="utf-8")

    window._open_folder(folder)

    assert len(window._items) == 3
    assert all(item.status is ImageStatus.PENDING for item in window._items)
    assert list(paths.draft_file.parent.glob("drafts.json.bak-*"))


def test_corrupt_draft_is_reported_in_the_status_bar(window, folder):
    paths = resolve(folder)
    paths.draft_file.write_text("{ broken", encoding="utf-8")

    window._open_folder(folder)

    message = window.statusBar().currentMessage()
    assert "草稿" in message
    assert ".bak-" in message


def test_healthily_reopened_folder_says_nothing_about_recovery(window, folder):
    seed_draft(folder)

    window._open_folder(folder)

    assert "草稿" not in window.statusBar().currentMessage()


def test_skipped_count_shows_up_in_the_completion_message(window, folder):
    seed_draft(folder)
    window._open_folder(folder)

    window._on_batch_completed(BatchSummary(total=3, done=2, skipped=1))

    text = window.progress_label.text()
    assert "跳过 1 张" in text

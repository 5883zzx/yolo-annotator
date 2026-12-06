"""#13 的界面契约：回落必须被看见，切过去之后审核仍然能完成。

界面测试只用离屏后端 + 真实临时目录，断言用户看得到、存得下、状态不倒退，
不测私有调用顺序。
"""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from yolo_annotator import paths as paths_mod
from yolo_annotator.models import Box, ImageStatus
from yolo_annotator.paths import resolve
from yolo_annotator.ui import main_window as mw

FOLDER_NAME = "杂草 图片"
NAMES = ("01 甲.png", "02 乙.png")


def write_png(path, width: int = 16, height: int = 12) -> None:
    ok, buffer = cv2.imencode(".png", np.zeros((height, width, 3), np.uint8))
    assert ok
    buffer.tofile(str(path))


@pytest.fixture
def folder(tmp_path):
    folder = tmp_path / FOLDER_NAME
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


def make_readonly(monkeypatch, tmp_path):
    monkeypatch.setattr(paths_mod, "_is_writable", lambda _p: False)
    monkeypatch.setattr(paths_mod, "local_app_data_dir", lambda: tmp_path / "local")


def sample_box() -> Box:
    return Box(cls_id=2, name="weed", conf=0.9, xyxy=(1, 2, 8, 9))


def test_readonly_open_says_where_output_goes(window, folder, tmp_path, monkeypatch):
    make_readonly(monkeypatch, tmp_path)

    window._open_folder(folder)

    root = resolve(folder).root
    assert "回落到" in window.statusBar().currentMessage()
    assert str(root) in window.statusBar().currentMessage()
    # 不止一闪而过的提示：状态栏常驻位置也要指出来
    assert str(root) in window._path_label.text()
    assert str(root) in window._path_label.toolTip()


def test_readonly_open_keeps_previous_review_status(window, folder, tmp_path, monkeypatch):
    paths = resolve(folder)
    store = __import__("yolo_annotator.draft", fromlist=["DraftStore"]).DraftStore.load(paths.draft_file)
    store.set_prediction(NAMES[0], [sample_box()], 16, 12, "m", 0.25, 640)
    store.mark_saved(NAMES[0])
    store.save()
    paths.labels_dir.mkdir(parents=True, exist_ok=True)
    paths.label_file(folder / NAMES[0]).write_text("2 0.5 0.5 0.4 0.4\n", encoding="utf-8")

    make_readonly(monkeypatch, tmp_path)
    window._open_folder(folder)

    assert window._items[0].status is ImageStatus.SAVED


def test_save_in_readonly_folder_writes_txt_and_draft_to_fallback(window, folder, tmp_path, monkeypatch):
    make_readonly(monkeypatch, tmp_path)

    window._open_folder(folder)
    window._goto(0)
    window._boxes = [sample_box()]
    window._size = (16, 12)

    assert window._save_current(advance=False) is True

    fallback = resolve(folder)
    assert window._items[0].status is ImageStatus.SAVED
    assert fallback.label_file(folder / NAMES[0]).is_file()
    assert fallback.draft_file.is_file()


def test_save_switches_to_fallback_when_folder_becomes_unwritable(window, folder, tmp_path, monkeypatch):
    window._open_folder(folder)
    window._goto(0)
    window._boxes = [sample_box()]
    window._size = (16, 12)
    assert window._paths.fell_back is False

    monkeypatch.setattr(paths_mod, "local_app_data_dir", lambda: tmp_path / "local")
    real_save = mw.save_review
    attempts = {"n": 0}

    def flaky(*args, **kwargs):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise OSError("拒绝访问：图片目录变成只读")
        return real_save(*args, **kwargs)

    monkeypatch.setattr(mw, "save_review", flaky)

    assert window._save_current(advance=False) is True

    assert attempts["n"] == 2
    assert window._paths.fell_back is True
    assert window._items[0].status is ImageStatus.SAVED
    assert window._paths.label_file(folder / NAMES[0]).is_file()
    assert window._paths.draft_file.is_file()
    assert "回退" in window._path_label.text()
    assert str(window._paths.root) in window.statusBar().currentMessage()

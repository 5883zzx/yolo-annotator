"""#13 的界面契约：回落必须被看见，切过去之后审核仍然能完成。

界面测试只用离屏后端 + 真实临时目录，断言用户看得到、存得下、状态不倒退，
不测私有调用顺序（个别断言需要触发删框/中断信号，直接调用对应入口）。
"""

from __future__ import annotations

import pytest

from yolo_annotator import paths as paths_mod
from yolo_annotator.draft import DraftStore
from yolo_annotator.models import Box, ImageStatus
from yolo_annotator.paths import resolve
from yolo_annotator.ui import main_window as mw

FOLDER_NAME = "杂草 图片"
NAMES = ("01 甲.png", "02 乙.png")


@pytest.fixture
def folder(tmp_path, write_png):
    folder = tmp_path / FOLDER_NAME
    folder.mkdir()
    for name in NAMES:
        write_png(folder / name)
    return folder


def sample_box() -> Box:
    return Box(cls_id=2, name="weed", conf=0.9, xyxy=(1, 2, 8, 9))


def test_readonly_open_says_where_output_goes(make_window, folder, readonly_output):
    window = make_window()
    readonly_output()

    window._open_folder(folder)

    root = resolve(folder).root
    assert "回落到" in window.statusBar().currentMessage()
    assert str(root) in window.statusBar().currentMessage()
    # 不止一闪而过的提示：状态栏常驻位置也要指出来
    assert str(root) in window._path_label.text()
    assert str(root) in window._path_label.toolTip()


def test_readonly_open_keeps_previous_review_status(make_window, folder, readonly_output):
    paths = resolve(folder)
    store = DraftStore.load(paths.draft_file)
    store.set_prediction(NAMES[0], [sample_box()], 16, 12, "m", 0.25, 640)
    store.mark_saved(NAMES[0])
    store.save()
    paths.labels_dir.mkdir(parents=True, exist_ok=True)
    paths.label_file(folder / NAMES[0]).write_text("2 0.5 0.5 0.4 0.4\n", encoding="utf-8")

    readonly_output()
    window = make_window()
    window._open_folder(folder)

    assert window._items[0].status is ImageStatus.SAVED


def test_save_in_readonly_folder_writes_txt_and_draft_to_fallback(
    make_window, folder, readonly_output
):
    readonly_output()
    window = make_window()
    window._open_folder(folder)
    window._goto(0)
    window._boxes = [sample_box()]
    window._size = (16, 12)

    assert window._save_current(advance=False) is True

    fallback = resolve(folder)
    assert window._items[0].status is ImageStatus.SAVED
    assert fallback.label_file(folder / NAMES[0]).is_file()
    assert fallback.draft_file.is_file()


def test_save_switches_to_fallback_when_folder_becomes_unwritable(
    make_window, folder, tmp_path, monkeypatch
):
    window = make_window()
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
    assert "回落" in window._path_label.text()
    assert str(window._paths.root) in window.statusBar().currentMessage()


def test_delete_then_save_in_readonly_folder_keeps_state(
    make_window, folder, readonly_output, monkeypatch
):
    readonly_output()
    window = make_window()
    window._open_folder(folder)
    window._goto(0)
    window._boxes = [sample_box()]
    window.view.set_boxes(window._boxes)
    monkeypatch.setattr(mw.QMessageBox, "question", lambda *a, **k: mw.QMessageBox.Yes)

    window._delete_all()

    draft = DraftStore.load(window._paths.draft_file)
    assert draft.get(NAMES[0]).edited is True
    assert window._save_current(advance=False) is True

    label = window._paths.label_file(folder / NAMES[0])
    assert label.is_file()
    assert label.read_text(encoding="utf-8") == ""
    assert window._items[0].status is ImageStatus.SAVED


def test_adoption_failure_is_visible_in_the_status_bar(
    make_window, folder, readonly_output, monkeypatch
):
    paths = resolve(folder)
    store = DraftStore.load(paths.draft_file)
    store.set_prediction(NAMES[0], [sample_box()], 16, 12, "m", 0.25, 640)
    store.save()

    def blocked(*_args, **_kwargs):
        raise OSError("文件被别的程序占用")

    monkeypatch.setattr(paths_mod, "atomic_write_text", blocked)
    readonly_output()
    window = make_window()

    window._open_folder(folder)

    assert "没能搬进" in window.statusBar().currentMessage()


def test_batch_crash_after_directory_turns_readonly_keeps_unflushed_progress(
    make_window, folder, readonly_output, monkeypatch
):
    window = make_window()
    window._open_folder(folder)
    assert window._paths.fell_back is False
    # 模拟预标注跑完一张、还没到刷盘点：只在内存里
    window._store.set_prediction(NAMES[0], [sample_box()], 16, 12, "m", 0.25, 640)

    readonly_output()
    monkeypatch.setattr(mw.QMessageBox, "critical", lambda *a, **k: None)

    window._on_batch_crashed("OSError: 拒绝访问")

    assert window._paths.fell_back is True
    assert DraftStore.load(window._paths.draft_file).get(NAMES[0]) is not None
    assert window._items[0].status is ImageStatus.PREDICTED
    assert "回落" in window._path_label.text()


def test_delete_that_triggers_fallback_says_where_output_went(
    make_window, folder, tmp_path, monkeypatch
):
    window = make_window()
    window._open_folder(folder)
    window._goto(0)
    window._boxes = [sample_box()]
    window.view.set_boxes(window._boxes)
    monkeypatch.setattr(mw.QMessageBox, "question", lambda *a, **k: mw.QMessageBox.Yes)
    monkeypatch.setattr(paths_mod, "local_app_data_dir", lambda: tmp_path / "local")

    real_save = DraftStore.save
    attempts = {"n": 0}

    def flaky_save(store):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise OSError("拒绝访问：图片目录变成只读")
        return real_save(store)

    monkeypatch.setattr(DraftStore, "save", flaky_save)

    window._delete_all()

    assert attempts["n"] == 2
    assert window._paths.fell_back is True
    # 删除反馈不能被回落提示覆盖，也不能反过来把落点吞掉
    message = window.statusBar().currentMessage()
    assert "已清空本图全部框" in message
    assert str(window._paths.root) in message
    # 删框已经写进回落草稿，状态是"未保存"，不是"已保存"
    assert window._items[0].status is ImageStatus.EDITED
    # 本测试故意留着未保存修改；关窗时的"还有未保存的修改"对话框会阻塞离屏测试。
    window._dirty = False

def test_closing_with_an_unwritable_folder_saves_draft_to_fallback(
    make_window, folder, tmp_path, monkeypatch
):
    window = make_window()
    window._open_folder(folder)
    assert window._paths.fell_back is False
    window._dirty = False

    monkeypatch.setattr(paths_mod, "local_app_data_dir", lambda: tmp_path / "local")
    real_save = DraftStore.save
    attempts = {"n": 0}

    def flaky_save(store):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise OSError("拒绝访问：图片目录变成只读")
        return real_save(store)

    monkeypatch.setattr(DraftStore, "save", flaky_save)

    window.close()

    assert attempts["n"] == 2
    assert window._paths.fell_back is True
    assert window._paths.draft_file.is_file()

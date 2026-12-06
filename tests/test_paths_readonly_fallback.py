"""#13 中文/空格路径与只读目录回落的验收接缝。

固定在两个公共边界上：
- 路径解析（paths.resolve / paths.fallback_for）：决定标注写在哪、原有产出还读不读得到；
- 审核保存（review.save_review）：正常与回落两种模式都必须写出同一种 labels/<同名>.txt。

界面层在这里只验证「用户看得到落点」这一条行为，不碰私有方法。
"""

from __future__ import annotations

import cv2
import numpy as np

from yolo_annotator import paths as paths_mod
from yolo_annotator.draft import DraftStore
from yolo_annotator.labels import read_labels
from yolo_annotator.models import Box
from yolo_annotator.paths import list_images, resolve
from yolo_annotator.pipeline import run_batch
from yolo_annotator.review import save_review

FOLDER_NAME = "杂草 图片"
IMAGE_NAMES = ("001 甲.png", "002 乙.png")


def write_png(path, width: int = 16, height: int = 12) -> None:
    ok, buffer = cv2.imencode(".png", np.zeros((height, width, 3), np.uint8))
    assert ok
    buffer.tofile(str(path))


def make_folder(tmp_path):
    folder = tmp_path / FOLDER_NAME
    folder.mkdir()
    for name in IMAGE_NAMES:
        write_png(folder / name)
    return folder


def fake_detect(_path):
    return [Box(cls_id=2, name="weed", conf=0.9, xyxy=(1, 2, 8, 9))], 16, 12


def make_readonly(folder, monkeypatch, tmp_path):
    monkeypatch.setattr(paths_mod, "_is_writable", lambda _p: False)
    monkeypatch.setattr(paths_mod, "local_app_data_dir", lambda: tmp_path / "local")


def test_chinese_and_space_folder_writes_and_reads_back_normally(tmp_path):
    folder = make_folder(tmp_path)
    paths = resolve(folder)
    assert paths.fell_back is False

    store = DraftStore.load(paths.draft_file)
    items = [(p, paths.rel_of(p)) for p in list_images(folder)]
    run_batch(items, fake_detect, store, model_name="m", conf=0.25, imgsz=640)

    first_path, first_rel = items[0]
    entry = store.get(first_rel)
    label = save_review(paths, store, first_path, first_rel, entry.boxes, entry.width, entry.height)

    assert label == folder / "labels" / "001 甲.txt"
    assert read_labels(label) == [(2, 0.28125, 0.458333, 0.4375, 0.583333)]
    assert DraftStore.load(paths.draft_file).get(first_rel).saved is True


def test_readonly_folder_writes_txt_and_draft_to_fallback_root(tmp_path, monkeypatch):
    folder = make_folder(tmp_path)
    make_readonly(folder, monkeypatch, tmp_path)

    paths = resolve(folder)
    assert paths.fell_back is True
    assert paths.root == tmp_path / "local" / paths_mod._dir_key(folder)
    source = (paths.root / "source.txt").read_text(encoding="utf-8")
    assert source == str(folder.resolve())

    store = DraftStore.load(paths.draft_file)
    items = [(p, paths.rel_of(p)) for p in list_images(folder)]
    run_batch(items, fake_detect, store, model_name="m", conf=0.25, imgsz=640)

    first_path, first_rel = items[0]
    entry = store.get(first_rel)
    label = save_review(paths, store, first_path, first_rel, entry.boxes, entry.width, entry.height)

    assert label == paths.root / "labels" / "001 甲.txt"
    assert read_labels(label) == [(2, 0.28125, 0.458333, 0.4375, 0.583333)]
    assert paths.draft_file.exists()
    assert not (folder / "labels").exists()
    assert not (folder / ".annotator" / "drafts.json").exists()
    # 再次打开同一目录仍是同一个回落位置
    assert resolve(folder).root == paths.root


def test_readonly_reopen_keeps_draft_and_labels_produced_when_it_was_writable(tmp_path, monkeypatch):
    folder = make_folder(tmp_path)
    image = folder / IMAGE_NAMES[0]
    rel = IMAGE_NAMES[0]

    # 上一次目录可写时的现场：一张已保存、一张删过框
    writable = resolve(folder)
    store = DraftStore.load(writable.draft_file)
    store.set_prediction(rel, [Box(cls_id=2, name="weed", conf=0.9, xyxy=(1, 2, 8, 9))], 16, 12, "m", 0.25, 640)
    store.mark_saved(rel)
    edited = IMAGE_NAMES[1]
    store.set_prediction(edited, [], 16, 12, "m", 0.25, 640)
    store.set_boxes(edited, [], 16, 12)
    store.mark_edited(edited)
    store.save()
    writable.labels_dir.mkdir(parents=True, exist_ok=True)
    writable.label_file(image).write_text("2 0.5 0.5 0.4 0.4\n", encoding="utf-8")

    # 这次目录只读：原有草稿与 txt 仍要读得到，不能假装全新开始
    make_readonly(folder, monkeypatch, tmp_path)
    fallback = resolve(folder)
    assert fallback.fell_back is True
    assert fallback.has_label(image) is True
    assert fallback.existing_label_file(image) == writable.label_file(image)
    reloaded = DraftStore.load(fallback.draft_file)
    assert reloaded.get(rel).saved is True
    assert reloaded.get(edited).edited is True


def test_switch_to_fallback_after_open_lands_in_same_place(tmp_path, monkeypatch):
    folder = make_folder(tmp_path)
    writable = resolve(folder)
    make_readonly(folder, monkeypatch, tmp_path)

    switched = paths_mod.fallback_for(writable)
    assert switched.fell_back is True
    assert switched.root == resolve(folder).root
    assert (switched.root / "source.txt").read_text(encoding="utf-8") == str(folder.resolve())

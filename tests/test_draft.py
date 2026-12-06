from __future__ import annotations

import json

from yolo_annotator.draft import DraftStore
from yolo_annotator.models import Box


def box(cls_id=0):
    return Box(cls_id=cls_id, name="weed", conf=0.5, xyxy=(1, 2, 30, 40))


def test_missing_file_loads_empty(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")
    assert store.images == {}


def test_roundtrip_with_chinese_keys(tmp_path):
    path = tmp_path / "草稿" / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("杂草 01/图片一.jpg", [box()], 640, 480, "yolo11s.pt", 0.25, 640)
    store.save()

    reloaded = DraftStore.load(path)
    entry = reloaded.get("杂草 01/图片一.jpg")
    assert entry is not None
    assert entry.width == 640 and entry.height == 480
    assert entry.boxes[0].cls_id == 0
    assert entry.boxes[0].xyxy == (1.0, 2.0, 30.0, 40.0)
    assert reloaded.is_edited("杂草 01/图片一.jpg") is False


def test_corrupt_draft_is_backed_up_not_fatal(tmp_path):
    path = tmp_path / "drafts.json"
    path.write_text("{ this is not json", encoding="utf-8")
    store = DraftStore.load(path)
    assert store.images == {}
    assert list(tmp_path.glob("drafts.json.bak-*"))


def test_edited_flag_survives_reload(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("a.jpg", [box()], 100, 100, "m", 0.25, 640)
    store.mark_edited("a.jpg")
    store.save()
    assert DraftStore.load(path).is_edited("a.jpg") is True


def test_mark_saved_clears_pending_edit_state(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("a.jpg", [box()], 100, 100, "m", 0.25, 640)
    store.mark_edited("a.jpg")
    store.mark_saved("a.jpg")
    store.save()
    entry = DraftStore.load(path).get("a.jpg")
    assert entry is not None and entry.saved is True



def test_entry_keeps_model_meta_for_later_rerun(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("a.jpg", [box()], 100, 100, "yolo11s.pt", 0.25, 640)
    store.save()

    entry = DraftStore.load(path).get("a.jpg")
    assert entry is not None
    assert (entry.model, entry.conf, entry.imgsz) == ("yolo11s.pt", 0.25, 640)
    assert (entry.edited, entry.saved) == (False, False)


def test_pixel_boxes_keep_one_decimal_and_version_after_reload(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    fractional = Box(cls_id=5, name="bus", conf=0.934, xyxy=(14.3, 227.0, 800.5, 739.2))
    store.set_prediction("a.jpg", [fractional], 810, 1080, "yolo11s.pt", 0.25, 640)
    store.save()

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["version"] == 1
    entry = DraftStore.load(path).get("a.jpg")
    assert entry is not None
    assert entry.boxes[0].xyxy == (14.3, 227.0, 800.5, 739.2)


def test_save_is_atomic_and_leaves_no_tmp(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("a.jpg", [box()], 10, 10, "m", 0.25, 640)
    store.save()
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 1
    assert list(tmp_path.glob("*.tmp")) == []

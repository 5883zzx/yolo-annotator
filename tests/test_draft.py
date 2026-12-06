from __future__ import annotations

import json
import re

from yolo_annotator.draft import DraftStore, RecoveryReason, _backup_path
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


# ---------------------------------------------------------------- 草稿自救
# "草稿被改坏"不止是 JSON 语法错：手改、半截写入、格式迁移都可能留下
# 「能解析但形状不对」的内容，同样不能让人丢掉整批进度或让界面崩掉。


def test_valid_json_with_a_wrong_shape_is_treated_as_corrupt(tmp_path):
    payloads = ('[1, 2, 3]', '"just a string"', "42", '{"images": [1, 2]}')
    for index, payload in enumerate(payloads):
        path = tmp_path / f"drafts-{index}.json"
        path.write_text(payload, encoding="utf-8")

        store = DraftStore.load(path)

        assert store.images == {}, payload
        assert store.recovery is not None, payload
        assert store.recovery.reason is RecoveryReason.BROKEN_FILE, payload
        assert store.recovery.backup is not None, payload
        assert store.recovery.backup.read_text(encoding="utf-8") == payload


def test_a_draft_without_any_images_is_empty_not_corrupt(tmp_path):
    """没有 images 字段 = 一条记录都没有，没有东西可救，不必备份也不用吓人。"""
    path = tmp_path / "drafts.json"
    path.write_text('{"version": 1}', encoding="utf-8")

    store = DraftStore.load(path)

    assert store.images == {}
    assert store.recovery is None
    assert list(tmp_path.glob("*.bak-*")) == []


def test_unreadable_file_is_reported_as_such_and_left_in_place(tmp_path):
    """被占用/没权限时别把可能还好的文件搬走 —— 那不叫损坏。"""
    path = tmp_path / "drafts.json"
    path.mkdir()  # 读它必然 OSError（IsADirectoryError）

    store = DraftStore.load(path)

    assert store.images == {}
    assert store.recovery.reason is RecoveryReason.UNREADABLE
    assert "打不开" in store.recovery.describe()
    assert path.is_dir(), "原文件必须原地不动"
    assert list(tmp_path.glob("*.bak-*")) == []


def test_unreadable_entries_are_dropped_counted_and_backed_up(tmp_path):
    path = tmp_path / "drafts.json"
    payload = json.dumps(
        {
            "version": 1,
            "images": {
                "good.jpg": {"w": 10, "h": 10, "boxes": []},
                "string.jpg": "oops",
                "list.jpg": [1, 2, 3],
                "bad_number.jpg": {"w": "不是数字"},
                "huge.jpg": {"w": 1e400},
            },
        }
    )
    path.write_text(payload, encoding="utf-8")

    store = DraftStore.load(path)

    assert list(store.images) == ["good.jpg"]
    assert store.recovery is not None
    assert store.recovery.reason is RecoveryReason.BAD_ENTRIES
    assert store.recovery.dropped_entries == 4
    # 丢掉的那几条必须留在备份里，否则下次 save 就把它们永久覆盖了
    assert store.recovery.backup is not None
    assert "string.jpg" in store.recovery.backup.read_text(encoding="utf-8")
    assert "4 条" in store.recovery.describe()


def test_a_box_with_too_few_coordinates_is_dropped_instead_of_crashing_later(tmp_path):
    """坐标不足四个数要在这里就丢掉；留到画框时才崩，人已经在审核了。"""
    path = tmp_path / "drafts.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "images": {
                    "short.jpg": {"boxes": [{"cls": 0, "xyxy": [1, 2]}]},
                    "ok.jpg": {"boxes": [{"cls": 0, "xyxy": [1, 2, 3, 4]}]},
                },
            }
        ),
        encoding="utf-8",
    )

    store = DraftStore.load(path)

    assert list(store.images) == ["ok.jpg"]
    assert store.recovery.dropped_entries == 1


def test_a_healthy_draft_reports_no_recovery(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("a.jpg", [box()], 10, 10, "m", 0.25, 640)
    store.save()

    reloaded = DraftStore.load(path)
    assert reloaded.recovery is None
    assert list(reloaded.images) == ["a.jpg"]


def test_backup_name_carries_a_readable_timestamp(tmp_path):
    path = tmp_path / "drafts.json"
    path.write_text("{ broken", encoding="utf-8")

    store = DraftStore.load(path)

    backup = store.recovery.backup
    assert re.fullmatch(r"drafts\.json\.bak-\d{8}-\d{6}", backup.name), backup.name


def test_backup_names_never_collide(tmp_path):
    """同一秒里连坏两次，第二份备份必须另起名字，不能覆盖第一份。"""
    path = tmp_path / "drafts.json"
    stamp = "20260101-000000"
    earlier = _backup_path(path, stamp)
    earlier.write_text("上一份备份，别动它", encoding="utf-8")

    later = _backup_path(path, stamp)

    assert later != earlier
    assert later.name == f"drafts.json.bak-{stamp}-2"


def test_backup_failure_is_reported_and_the_original_is_left_alone(tmp_path, monkeypatch):
    from yolo_annotator import draft as draft_module

    def blocked(*_args, **_kwargs):
        raise OSError("文件被别的程序占用")

    path = tmp_path / "drafts.json"
    path.write_text("{ broken", encoding="utf-8")
    monkeypatch.setattr(draft_module.shutil, "copyfile", blocked)

    store = DraftStore.load(path)

    text = store.recovery.describe()
    assert text, "自救必须说出来，静默清空和崩溃一样糟"
    assert "没能备份" in text
    assert "保持不动" in text
    assert path.read_text(encoding="utf-8") == "{ broken", "没备份成就别动原文件"


def test_dropped_entries_are_backed_up_even_when_only_some_records_are_bad(tmp_path):
    """坏记录也要留证据：丢掉的那几条只在备份里，下一次 save 会覆盖原文件。"""
    path = tmp_path / "drafts.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "images": {
                    "ok.jpg": {"w": 10, "h": 10, "boxes": []},
                    "bad.jpg": "oops",
                },
            }
        ),
        encoding="utf-8",
    )

    store = DraftStore.load(path)

    assert store.recovery.reason is RecoveryReason.BAD_ENTRIES
    assert store.recovery.backup is not None
    assert "bad.jpg" in store.recovery.backup.read_text(encoding="utf-8")


def test_bad_entries_backup_failure_says_the_original_stays_put(tmp_path, monkeypatch):
    from yolo_annotator import draft as draft_module

    def blocked(*_args, **_kwargs):
        raise OSError("文件被别的程序占用")

    path = tmp_path / "drafts.json"
    payload = json.dumps({"version": 1, "images": {"ok.jpg": {}, "bad.jpg": "oops"}})
    path.write_text(payload, encoding="utf-8")
    monkeypatch.setattr(draft_module.shutil, "copyfile", blocked)

    store = DraftStore.load(path)

    assert list(store.images) == ["ok.jpg"]
    text = store.recovery.describe()
    assert "1 条" in text
    assert "没能备份" in text
    assert "保持不动" in text
    assert path.read_text(encoding="utf-8") == payload


def test_recovery_description_names_the_backup_for_the_user(tmp_path):
    path = tmp_path / "drafts.json"
    path.write_text("{ broken", encoding="utf-8")

    store = DraftStore.load(path)
    text = store.recovery.describe()

    assert store.recovery.backup.name in text
    assert "草稿" in text
    assert "空草稿" in text


def test_partially_written_draft_from_a_killed_process_is_unreadable_but_harmless(tmp_path):
    """强杀进程只可能留下半截文件（写入走 tmp + os.replace），读到它就是坏草稿。"""
    path = tmp_path / "drafts.json"
    path.write_text('{"version": 1, "images": {"a.jpg": {"w": 10', encoding="utf-8")

    store = DraftStore.load(path)
    assert store.images == {}
    assert store.recovery.reason is RecoveryReason.BROKEN_FILE
    assert store.recovery.backup is not None


def test_leftover_tmp_from_a_killed_run_does_not_break_loading_or_saving(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("a.jpg", [box()], 10, 10, "m", 0.25, 640)
    store.save()
    leftover = path.with_name(path.name + ".tmp")
    leftover.write_text('{"images": {"half', encoding="utf-8")  # 被杀时留下的半截

    reloaded = DraftStore.load(path)
    assert list(reloaded.images) == ["a.jpg"]

    reloaded.set_prediction("b.jpg", [], 10, 10, "m", 0.25, 640)
    reloaded.save()

    assert list(DraftStore.load(path).images) == ["a.jpg", "b.jpg"]
    assert list(tmp_path.glob("*.tmp")) == []

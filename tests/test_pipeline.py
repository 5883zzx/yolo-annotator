from __future__ import annotations

from pathlib import Path

from yolo_annotator.draft import DraftStore
from yolo_annotator.models import Box
from yolo_annotator.pipeline import run_batch


def fake_detect(_path: Path):
    return [Box(cls_id=2, name="carrot", conf=0.8, xyxy=(0, 0, 10, 10))], 100, 80


def test_batch_writes_draft_and_reports_progress(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")
    events = []
    items = [(tmp_path / "a.jpg", "a.jpg"), (tmp_path / "b.jpg", "b.jpg")]
    summary = run_batch(items, fake_detect, store, on_progress=lambda *a: events.append(a))

    assert (summary.done, summary.failed, summary.stopped) == (2, 0, False)
    assert [e[3] for e in events] == ["done", "done"]
    assert store.get("a.jpg").width == 100


def test_edited_images_are_skipped_unless_forced(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")
    store.set_prediction("a.jpg", [], 10, 10, "m", 0.25, 640)
    store.mark_edited("a.jpg")
    calls = []

    def counting_detect(path):
        calls.append(path)
        return [], 10, 10

    summary = run_batch([(tmp_path / "a.jpg", "a.jpg")], counting_detect, store)
    assert summary.skipped == 1 and summary.done == 0
    assert calls == []

    run_batch([(tmp_path / "a.jpg", "a.jpg")], counting_detect, store, force=True)
    assert len(calls) == 1


def test_single_failure_does_not_stop_the_batch(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")

    def flaky(path):
        if path.name == "bad.jpg":
            raise RuntimeError("解不开")
        return [], 5, 5

    items = [(tmp_path / "bad.jpg", "bad.jpg"), (tmp_path / "ok.jpg", "ok.jpg")]
    summary = run_batch(items, flaky, store)
    assert summary.failed == 1 and summary.done == 1
    assert summary.failures[0][0] == "bad.jpg"


def test_stop_request_ends_batch_and_keeps_progress(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")
    items = [(tmp_path / f"{i}.jpg", f"{i}.jpg") for i in range(5)]
    seen = []

    def detect(path):
        seen.append(path)
        return [], 5, 5

    summary = run_batch(items, detect, store, should_stop=lambda: len(seen) >= 2)
    assert summary.stopped is True
    assert summary.done == 2
    assert DraftStore.load(store.path).get("0.jpg") is not None


def test_failed_image_is_recorded_and_absent_from_draft(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")
    events = []

    def flaky(path):
        if path.name == "bad.jpg":
            raise RuntimeError("解不开")
        return [], 5, 5

    items = [(tmp_path / "bad.jpg", "bad.jpg"), (tmp_path / "ok.jpg", "ok.jpg")]
    summary = run_batch(items, flaky, store, on_progress=lambda *a: events.append(a))

    assert summary.failures == [("bad.jpg", "RuntimeError: 解不开")]
    assert "bad.jpg" not in DraftStore.load(store.path).images
    assert "ok.jpg" in DraftStore.load(store.path).images
    assert [e[3] for e in events] == ["failed", "done"]


def test_stopped_batch_leaves_only_processed_images_on_disk(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")
    items = [(tmp_path / f"{i}.jpg", f"{i}.jpg") for i in range(4)]
    calls = []

    def detect(path):
        calls.append(path)
        return [], 5, 5

    summary = run_batch(items, detect, store, should_stop=lambda: len(calls) >= 2)

    assert summary.stopped is True and summary.done == 2
    assert sorted(DraftStore.load(store.path).images) == ["0.jpg", "1.jpg"]


# ---------------------------------------------------------------- 重跑守卫
def test_force_rerun_overwrites_and_clears_the_hand_edited_mark(tmp_path):
    """勾了「强制重跑」才覆盖；覆盖后这张图不再算已人工修改。"""
    store = DraftStore.load(tmp_path / "drafts.json")
    store.set_prediction("a.jpg", [Box(cls_id=0, name="old", conf=0.9, xyxy=(0, 0, 5, 5))], 10, 10, "m", 0.25, 640)
    store.set_boxes("a.jpg", [], 10, 10)
    store.mark_edited("a.jpg")

    summary = run_batch([(tmp_path / "a.jpg", "a.jpg")], fake_detect, store, force=True)

    assert (summary.done, summary.skipped) == (1, 0)
    entry = DraftStore.load(store.path).get("a.jpg")
    assert entry is not None
    assert entry.edited is False
    assert [b.name for b in entry.boxes] == ["carrot"]
    assert store.is_edited("a.jpg") is False


def test_skipping_an_edited_image_leaves_its_boxes_untouched(tmp_path):
    """被跳过的图不是"重跑后没框"，它的删除成果必须原样留在草稿里。"""
    store = DraftStore.load(tmp_path / "drafts.json")
    kept = Box(cls_id=1, name="kept", conf=0.8, xyxy=(1, 1, 4, 4))
    store.set_prediction("a.jpg", [kept], 10, 10, "m", 0.25, 640)
    store.set_boxes("a.jpg", [kept], 10, 10)
    store.mark_edited("a.jpg")

    summary = run_batch([(tmp_path / "a.jpg", "a.jpg")], fake_detect, store)

    assert (summary.skipped, summary.done) == (1, 0)
    entry = DraftStore.load(store.path).get("a.jpg")
    assert entry is not None
    assert [b.name for b in entry.boxes] == ["kept"]
    assert entry.edited is True


def test_skip_count_includes_only_edited_images(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")
    store.set_prediction("edited.jpg", [], 10, 10, "m", 0.25, 640)
    store.mark_edited("edited.jpg")
    store.set_prediction("fresh.jpg", [], 10, 10, "m", 0.25, 640)
    items = [(tmp_path / "edited.jpg", "edited.jpg"), (tmp_path / "fresh.jpg", "fresh.jpg")]

    summary = run_batch(items, fake_detect, store)

    assert (summary.skipped, summary.done, summary.total) == (1, 1, 2)


def test_skip_event_is_announced_with_a_reason(tmp_path):
    """进度回调要为被跳过的图给出原因，界面才能显示"已人工修改，跳过"。"""
    store = DraftStore.load(tmp_path / "drafts.json")
    store.set_prediction("a.jpg", [], 10, 10, "m", 0.25, 640)
    store.mark_edited("a.jpg")
    events = []

    run_batch([(tmp_path / "a.jpg", "a.jpg")], fake_detect, store, on_progress=lambda *a: events.append(a))

    assert [e[3] for e in events] == ["skipped"]
    assert "人工修改" in events[0][4]


# ---------------------------------------------------------------- 换模型与调阈值
def test_rerun_with_a_new_model_records_it_and_says_what_it_overwrote(tmp_path):
    """换模型重跑后，草稿记的是新模型；完成统计能说出旧模型被覆盖了几张。"""
    store = DraftStore.load(tmp_path / "drafts.json")
    store.set_prediction(
        "a.jpg",
        [Box(cls_id=0, name="old", conf=0.9, xyxy=(0, 0, 5, 5))],
        10,
        10,
        "yolo11s.pt",
        0.25,
        640,
    )
    store.save()

    summary = run_batch(
        [(tmp_path / "a.jpg", "a.jpg")],
        fake_detect,
        store,
        model_name="yolo11m.pt",
        conf=0.4,
        imgsz=960,
    )

    entry = DraftStore.load(store.path).get("a.jpg")
    assert entry is not None
    assert (entry.model, entry.conf, entry.imgsz) == ("yolo11m.pt", 0.4, 960)
    # 旧模型要留在草稿里，重启后仍看得出这张图被新模型覆盖过
    assert (entry.prev_model, entry.prev_conf) == ("yolo11s.pt", 0.25)
    assert summary.overwrites == {"yolo11s.pt": 1}


def test_a_rerun_with_the_same_model_is_not_reported_as_an_overwrite(tmp_path):
    store = DraftStore.load(tmp_path / "drafts.json")
    store.set_prediction("a.jpg", [], 10, 10, "yolo11s.pt", 0.25, 640)
    store.save()

    summary = run_batch(
        [(tmp_path / "a.jpg", "a.jpg")], fake_detect, store, model_name="yolo11s.pt"
    )

    assert summary.overwrites == {}
    assert summary.overwritten == 0
    assert store.get("a.jpg").prev_model == ""


def test_changing_confidence_merges_with_the_rerun_policy(tmp_path):
    """调完置信度重跑：没动过的图换成新结果，人工改过的图原样保留。"""
    store = DraftStore.load(tmp_path / "drafts.json")
    store.set_prediction("fresh.jpg", [], 10, 10, "yolo11s.pt", 0.25, 640)
    store.set_prediction("edited.jpg", [], 10, 10, "yolo11s.pt", 0.25, 640)
    store.mark_edited("edited.jpg")
    store.save()

    items = [(tmp_path / "fresh.jpg", "fresh.jpg"), (tmp_path / "edited.jpg", "edited.jpg")]
    summary = run_batch(
        items, fake_detect, store, model_name="yolo11s.pt", conf=0.6, imgsz=960
    )

    fresh = store.get("fresh.jpg")
    edited = store.get("edited.jpg")
    assert fresh is not None and edited is not None
    assert (fresh.conf, fresh.imgsz) == (0.6, 960)
    assert (edited.conf, edited.imgsz) == (0.25, 640)
    assert summary.skipped == 1

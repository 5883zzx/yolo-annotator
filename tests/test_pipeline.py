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


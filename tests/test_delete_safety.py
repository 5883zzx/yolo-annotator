"""#9 删除安全：删除必须把图标记为人工修改，且标记在保存前后都保持。

界面层的对话框/切换行为用离屏脚本人工核对，这里只锁定草稿这一层的持久化契约。
"""

from __future__ import annotations

from yolo_annotator.draft import DraftStore
from yolo_annotator.models import Box


def box(cls_id=0):
    return Box(cls_id=cls_id, name="weed", conf=0.5, xyxy=(1, 2, 30, 40))


def test_delete_persists_remaining_boxes_and_edited_flag(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("a.jpg", [box(), box(1)], 100, 100, "m", 0.25, 640)
    store.set_boxes("a.jpg", [box()], 100, 100)
    store.mark_edited("a.jpg")
    store.save()

    reloaded = DraftStore.load(path)
    entry = reloaded.get("a.jpg")
    assert entry is not None
    assert entry.edited is True
    assert entry.saved is False
    assert [b.cls_id for b in entry.boxes] == [0]


def test_edited_flag_stays_after_save(tmp_path):
    path = tmp_path / "drafts.json"
    store = DraftStore.load(path)
    store.set_prediction("a.jpg", [box(), box(1)], 100, 100, "m", 0.25, 640)
    store.set_boxes("a.jpg", [box()], 100, 100)
    store.mark_edited("a.jpg")
    store.mark_saved("a.jpg")
    store.save()

    entry = DraftStore.load(path).get("a.jpg")
    assert entry is not None
    assert entry.edited is True, "保存后仍要记住这是人工改过的图，重跑才会跳过"
    assert entry.saved is True
    assert len(entry.boxes) == 1

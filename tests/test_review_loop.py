"""#4 的步行骨架：预标注 -> 删框 -> 保存 YOLO txt，全程在无界面接缝上跑。

这里用注入的假 detect 代替模型，只断言对外行为：写出的 txt 数值、
草稿里留下的框与标记，以及“重启后还能读回”。
"""

from __future__ import annotations

from pathlib import Path

from yolo_annotator.draft import DraftStore
from yolo_annotator.models import Box
from yolo_annotator.paths import list_images, resolve
from yolo_annotator.pipeline import run_batch
from yolo_annotator.review import save_review


def box(cls_id: int, xyxy, conf: float = 0.9, name: str = "person") -> Box:
    return Box(cls_id=cls_id, name=name, conf=conf, xyxy=xyxy)


def fake_detect(_path: Path):
    return [
        box(0, (10, 20, 110, 220)),
        box(0, (200, 200, 200, 200), conf=0.3),  # 零面积误检，审核时删掉
        box(2, (0, 0, 50, 50), conf=0.8, name="car"),
    ], 200, 400


def test_walking_skeleton_prelabel_delete_save(tmp_path):
    folder = tmp_path / "杂草 图片"
    folder.mkdir()
    for name in ("001 图.jpg", "002.png"):
        (folder / name).write_bytes(b"stub")  # list_images 只看后缀

    paths = resolve(folder)
    store = DraftStore.load(paths.draft_file)
    items = [(p, paths.rel_of(p)) for p in list_images(folder)]
    assert [rel for _, rel in items] == ["001 图.jpg", "002.png"]

    # 预标注两张
    summary = run_batch(items, fake_detect, store, model_name="yolo11s.pt", conf=0.25, imgsz=640)
    assert (summary.done, summary.total) == (2, 2)

    rel = items[0][1]
    entry = store.get(rel)
    assert entry is not None
    assert (entry.width, entry.height) == (200, 400)
    # 内存里始终是原图像素 xyxy，不做归一化
    assert entry.boxes[0].xyxy == (10.0, 20.0, 110.0, 220.0)

    # 审核：删掉零面积误检，然后走真实的保存入口
    kept = [entry.boxes[0], entry.boxes[2]]
    store.set_boxes(rel, kept, entry.width, entry.height)
    store.mark_edited(rel)
    label_file = save_review(paths, store, items[0][0], rel, kept, entry.width, entry.height)

    assert label_file == paths.label_file(items[0][0])
    assert label_file.parent.name == "labels"
    assert label_file.name == "001 图.txt"
    assert label_file.read_text(encoding="utf-8").splitlines() == [
        "0 0.300000 0.300000 0.500000 0.500000",
        "2 0.125000 0.062500 0.250000 0.125000",
    ]

    # 保存不改变内存坐标：仍然是原图像素 xyxy
    assert [b.xyxy for b in kept] == [(10.0, 20.0, 110.0, 220.0), (0.0, 0.0, 50.0, 50.0)]

    # 删光全部框后保存，写出空 txt（合法的“审核过、无目标”）
    second = items[1][1]
    store.set_boxes(second, [], 200, 400)
    store.mark_edited(second)
    empty_file = save_review(paths, store, items[1][0], second, [], 200, 400)
    assert empty_file.read_text(encoding="utf-8") == ""

    # 重启应用后读回同样的框、尺寸与标记
    reloaded = DraftStore.load(paths.draft_file)
    first = reloaded.get(rel)
    assert first is not None
    assert (first.width, first.height) == (200, 400)
    assert [b.xyxy for b in first.boxes] == [(10.0, 20.0, 110.0, 220.0), (0.0, 0.0, 50.0, 50.0)]
    assert (first.edited, first.saved) == (True, True)
    assert (first.model, first.conf, first.imgsz) == ("yolo11s.pt", 0.25, 640)
    assert reloaded.get(second).saved is True

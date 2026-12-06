from __future__ import annotations

from yolo_annotator.labels import read_labels, to_text, to_yolo_line, write_labels
from yolo_annotator.models import Box


def make_box(x1, y1, x2, y2, cls_id=0, name="weed", conf=0.9):
    return Box(cls_id=cls_id, name=name, conf=conf, xyxy=(x1, y1, x2, y2))


def test_center_and_size_are_normalized():
    line = to_yolo_line(make_box(10, 20, 110, 220), img_w=200, img_h=400)
    assert line == "0 0.300000 0.300000 0.500000 0.500000"


def test_clipping_keeps_values_inside_unit_square():
    line = to_yolo_line(make_box(-50, -50, 250, 250), img_w=200, img_h=200)
    assert line == "0 0.500000 0.500000 1.000000 1.000000"


def test_degenerate_box_is_dropped():
    assert to_yolo_line(make_box(10, 10, 10, 50), img_w=100, img_h=100) is None
    assert to_yolo_line(make_box(10, 10, 50, 50), img_w=0, img_h=100) is None


def test_degenerate_box_is_dropped_from_text():
    """零宽、零高都算零面积：丢弃它们，但不影响留下的那行。"""
    boxes = [
        make_box(0, 0, 10, 10),
        make_box(5, 5, 5, 9),   # 零宽
        make_box(2, 2, 8, 2),   # 零高
    ]
    assert to_text(boxes, 10, 10).splitlines() == [
        "0 0.500000 0.500000 1.000000 1.000000",
    ]


def test_text_uses_class_id_from_model():
    text = to_text([make_box(0, 0, 50, 50, cls_id=7, name="carrot")], 100, 100)
    assert text.splitlines() == ["7 0.250000 0.250000 0.500000 0.500000"]


def test_write_then_read_roundtrip(tmp_path):
    path = tmp_path / "labels" / "a.txt"
    boxes = [make_box(0, 0, 64, 64), make_box(64, 64, 128, 128, cls_id=3)]
    write_labels(path, boxes, 128, 128)
    rows = read_labels(path)
    assert [r[0] for r in rows] == [0, 3]
    assert abs(rows[0][1] - 0.25) < 1e-6


def test_empty_boxes_write_empty_file(tmp_path):
    path = tmp_path / "b.txt"
    write_labels(path, [], 100, 100)
    assert path.read_text(encoding="utf-8") == ""

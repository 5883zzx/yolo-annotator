"""重叠命中：点在哪几个框里时，选面积最小的那个。

这是纯函数，界面的 ImageView 只负责把鼠标换算成原图坐标后调用它。
"""

from __future__ import annotations

from yolo_annotator.models import Box, hit_test


def box(x1, y1, x2, y2, cls_id=0):
    return Box(cls_id=cls_id, name="weed", conf=0.5, xyxy=(x1, y1, x2, y2))


def test_point_outside_every_box_returns_none():
    assert hit_test([box(0, 0, 100, 100)], 150, 50) == -1


def test_point_inside_a_single_box_selects_it():
    outer = box(0, 0, 100, 100)
    far = box(200, 200, 300, 300)
    assert hit_test([outer, far], 50, 50) == 0


def test_overlap_selects_smallest_area_regardless_of_order():
    big = box(0, 0, 100, 100)
    small = box(20, 20, 40, 40)
    assert hit_test([big, small], 30, 30) == 1
    assert hit_test([small, big], 30, 30) == 0


def test_large_box_does_not_steal_the_click_when_small_box_is_inside():
    # 大框把整张小框包住时，点在两者重叠区也必须命中面积更小的小框。
    big = box(10, 10, 500, 500)
    medium = box(20, 20, 120, 120)
    tiny = box(30, 30, 60, 60)
    assert hit_test([big, medium, tiny], 40, 40) == 2
    assert hit_test([big, medium, tiny], 100, 100) == 1
    assert hit_test([big, medium, tiny], 200, 200) == 0


def test_box_edges_are_inclusive():
    assert hit_test([box(10, 10, 20, 20)], 10, 10) == 0
    assert hit_test([box(10, 10, 20, 20)], 20, 20) == 0


def test_zero_area_box_can_still_be_targeted():
    # 退化框虽然不会被写进 txt，但审核阶段仍要能点到并删掉它。
    zero = box(50, 50, 50, 50)
    big = box(0, 0, 100, 100)
    assert hit_test([big, zero], 50, 50) == 1

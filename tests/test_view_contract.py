"""#11 视图契约：缩放、回正、框贴住目标、缩放平移后点选仍准确、线宽恒定。

这些是"看得见对不对"的部分，所以测的是几何与像素，不是内部标志位：
- 场景坐标 == 原图像素坐标，画与点两个方向都要换算正确
- 缩放的唯一效果是把框的角挪到新屏幕位置，线宽/字号不受影响
- 窗口尺寸变化后（适应模式）框跟着重新贴合
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from yolo_annotator.models import Box
from yolo_annotator.ui.image_view import BOX_COLOR, ImageView

IMAGE_W, IMAGE_H = 200, 100
VIEW_W, VIEW_H = 400, 400


def make_box(x1, y1, x2, y2) -> Box:
    return Box(cls_id=0, name="weed", conf=0.5, xyxy=(x1, y1, x2, y2))


@pytest.fixture
def view(qapp):
    widget = ImageView()
    widget.resize(VIEW_W, VIEW_H)
    image = QImage(IMAGE_W, IMAGE_H, QImage.Format_RGB32)
    image.fill(QColor(20, 20, 20))
    widget.set_image(image)
    widget.show()
    qapp.processEvents()
    return widget


def wheel(view, notches: int) -> None:
    """往 viewport 真发一个滚轮事件：正数放大，负数缩小。"""
    center = QPointF(view.viewport().rect().center())
    delta = 120 * notches
    event = QWheelEvent(
        center,
        QPointF(view.viewport().mapToGlobal(center.toPoint())),
        QPoint(0, 0),
        QPoint(0, delta),
        Qt.NoButton,
        Qt.NoModifier,
        Qt.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(view.viewport(), event)


def render(view) -> QImage:
    canvas = QImage(view.size(), QImage.Format_RGB32)
    canvas.fill(QColor(0, 0, 0))
    painter = QPainter(canvas)
    try:
        view.render(painter)
    finally:
        painter.end()
    return canvas


def is_box_pixel(color: QColor) -> bool:
    """框线像素判定：绿色明显高于红色（深色底与黑色边距都不满足）。"""
    return color.green() - color.red() > 40 and color.green() - color.blue() > 40


def border_runs(view, box: Box) -> list[int]:
    """渲染后量出该框左右两条竖边框在屏幕上的粗细（像素列数）。"""
    canvas = render(view)
    top_left = view.mapFromScene(QPointF(box.x1, box.y1))
    bottom_right = view.mapFromScene(QPointF(box.x2, box.y2))
    row = (top_left.y() + bottom_right.y()) // 2
    columns = [
        x
        for x in range(canvas.width())
        if is_box_pixel(QColor(canvas.pixel(x, row)))
    ]
    # 把连续的列切成段，段长就是线宽
    runs: list[int] = []
    if columns:
        run = 1
        for previous, current in zip(columns, columns[1:]):
            if current == previous + 1:
                run += 1
            else:
                runs.append(run)
                run = 1
        runs.append(run)
    return runs


# --------------------------------------------------------------- 适应窗口
def test_image_starts_fitted(view):
    assert view._fit_mode is True
    # 200x100 的图放进 400x400 的视口：横向刚好铺满，纵向留白
    assert view.zoom_factor() == pytest.approx(VIEW_W / IMAGE_W, rel=0.02)


def test_every_corner_of_the_image_is_visible_when_fitted(view):
    for scene_x, scene_y in ((0, 0), (IMAGE_W, 0), (0, IMAGE_H), (IMAGE_W, IMAGE_H)):
        point = view.mapFromScene(QPointF(scene_x, scene_y))
        assert 0 <= point.x() <= VIEW_W
        assert 0 <= point.y() <= VIEW_H


# --------------------------------------------------------------- 缩放
def test_wheel_zooms_in_and_out_by_a_fixed_ratio(view):
    start = view.zoom_factor()
    wheel(view, 1)
    assert view.zoom_factor() == pytest.approx(start * 1.15, rel=1e-3)
    wheel(view, -1)
    assert view.zoom_factor() == pytest.approx(start, rel=1e-3)


def test_wheel_zoom_leaves_fit_mode(view):
    wheel(view, 1)
    assert view._fit_mode is False


def test_one_big_wheel_event_zooms_as_much_as_many_small_ones(qapp, view):
    """滚轮增量要按大小折算：高分辨率滚轮一格分成 8 个 15 单位的小事件，
    不该比一次 120 单位的大事件放大得更多（反之亦然）。"""
    little = ImageView()
    little.resize(VIEW_W, VIEW_H)
    image = QImage(IMAGE_W, IMAGE_H, QImage.Format_RGB32)
    image.fill(QColor(20, 20, 20))
    little.set_image(image)
    little.show()
    qapp.processEvents()

    for _ in range(8):
        wheel(little, 1)
    wheel(view, 8)
    assert view.zoom_factor() == pytest.approx(little.zoom_factor(), rel=1e-3)


def test_zoom_keeps_the_pixel_under_the_cursor_in_place(view):
    """放大看细节：鼠标指着的那个像素不该跑掉。

    只在图比视口大（两个方向都能滚动）时成立 —— 图比视口小时 View 会居中显示，
    此时无处可滚，锚点必然跟着居中走。
    """
    view.set_boxes([])
    wheel(view, 8)  # 先放大到两个方向都能滚动
    assert view.horizontalScrollBar().maximum() > 0
    assert view.verticalScrollBar().maximum() > 0

    cursor = QPoint(120, 260)
    anchor_scene = view.scene_pos_of(cursor)
    before = view.mapFromScene(anchor_scene)

    center = QPointF(cursor)
    event = QWheelEvent(
        center,
        QPointF(view.viewport().mapToGlobal(cursor)),
        QPoint(0, 0),
        QPoint(0, 120 * 2),
        Qt.NoButton,
        Qt.NoModifier,
        Qt.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(view.viewport(), event)

    after = view.mapFromScene(anchor_scene)
    assert abs(after.x() - before.x()) <= 2
    assert abs(after.y() - before.y()) <= 2


def test_zoom_is_clamped_so_the_image_cannot_vanish_or_explode(view):
    for _ in range(80):
        wheel(view, 1)
    assert view.zoom_factor() <= 40 + 1e-6
    for _ in range(400):
        wheel(view, -1)
    assert view.zoom_factor() >= 0.02 - 1e-9


def test_wheel_without_an_image_is_ignored(qapp):
    widget = ImageView()
    widget.resize(VIEW_W, VIEW_H)
    widget.show()
    qapp.processEvents()
    wheel(widget, 3)
    assert widget.zoom_factor() == pytest.approx(1.0)


def test_double_click_returns_to_fit(view):
    wheel(view, 3)
    assert view._fit_mode is False
    QTest.mouseDClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(5, 5))
    assert view._fit_mode is True
    assert view.zoom_factor() == pytest.approx(VIEW_W / IMAGE_W, rel=0.02)


# --------------------------------------------------------------- 尺寸变化
def test_resize_refits_while_in_fit_mode(view, qapp):
    view.resize(800, 800)
    qapp.processEvents()
    assert view.zoom_factor() == pytest.approx(800 / IMAGE_W, rel=0.02)


def test_resize_keeps_the_user_zoom_out_of_fit_mode(view, qapp):
    wheel(view, 2)
    zoomed = view.zoom_factor()
    view.resize(800, 800)
    qapp.processEvents()
    assert view.zoom_factor() == pytest.approx(zoomed, rel=1e-6)


# --------------------------------------------------------------- 框贴住目标
@pytest.mark.parametrize("notches", [0, 2, -2, 6])
def test_box_corners_map_back_to_the_same_image_pixels(view, notches):
    wheel(view, notches)
    box = make_box(10, 20, 110, 80)
    view.set_boxes([box])
    zoom = view.zoom_factor()
    for scene_x, scene_y in ((box.x1, box.y1), (box.x2, box.y2)):
        screen_point = view.mapFromScene(QPointF(scene_x, scene_y))
        back = view.scene_pos_of(screen_point)
        # 屏幕坐标是整数，所以反算误差最多半个屏幕像素
        tolerance = 0.5 / zoom + 1e-6
        assert abs(back.x() - scene_x) <= tolerance
        assert abs(back.y() - scene_y) <= tolerance


@pytest.mark.parametrize("notches", [0, 4])
def test_border_thickness_does_not_grow_with_zoom(view, notches):
    """框画在视口坐标系：放大 4 档后线宽仍然是屏幕像素，不跟着变粗。"""
    box = make_box(10, 20, 110, 80)
    view.set_boxes([box])
    baseline = border_runs(view, box)
    assert baseline, "没有画出框线，渲染路径有问题"
    assert max(baseline) >= 2

    wheel(view, notches)
    after = border_runs(view, box)
    assert after, "缩放后框不见了"
    assert abs(max(after) - max(baseline)) <= 1


def test_caption_font_size_is_independent_of_zoom(view):
    """字号固定：放大后标签文字的高度（以像素行计）不应随缩放变化。"""
    box = make_box(10, 20, 110, 80)
    view.set_boxes([box])

    def caption_height() -> int:
        canvas = render(view)
        top_left = view.mapFromScene(QPointF(box.x1, box.y1))
        rows = [
            y
            for y in range(max(0, top_left.y() - 40), max(0, top_left.y()))
            if any(is_box_pixel(QColor(canvas.pixel(x, y))) for x in range(canvas.width()))
        ]
        return len(rows)

    fitted = caption_height()
    wheel(view, 3)
    zoomed = caption_height()
    assert fitted > 0
    assert abs(zoomed - fitted) <= 2


# --------------------------------------------------------------- 平移
def pan(view, delta: QPoint, start: QPoint) -> None:
    QTest.mousePress(view.viewport(), Qt.MiddleButton, Qt.NoModifier, start)
    QTest.mouseMove(view.viewport(), start + delta)
    QTest.mouseRelease(view.viewport(), Qt.MiddleButton, Qt.NoModifier, start + delta)


def test_middle_drag_scrolls_without_touching_the_transform(view):
    wheel(view, 8)  # 放大到两个方向都出现滚动条
    before_zoom = view.zoom_factor()
    start = QPoint(VIEW_W // 2, VIEW_H // 2)
    horizontal_before = view.horizontalScrollBar().value()
    vertical_before = view.verticalScrollBar().value()

    pan(view, QPoint(-40, -30), start)

    assert view.zoom_factor() == pytest.approx(before_zoom, rel=1e-9)
    assert view.horizontalScrollBar().value() > horizontal_before
    assert view.verticalScrollBar().value() > vertical_before


def test_pan_shifts_where_the_same_image_pixel_lands(view):
    wheel(view, 8)
    point = QPointF(120, 60)
    before = view.mapFromScene(point)
    pan(view, QPoint(-30, -20), QPoint(VIEW_W // 2, VIEW_H // 2))
    after = view.mapFromScene(point)
    assert after.x() != before.x() or after.y() != before.y()


# --------------------------------------------------------------- 点选
def test_click_inside_a_box_selects_it_after_zoom(view):
    box = make_box(10, 20, 110, 80)
    view.set_boxes([box])
    wheel(view, 2)

    top_left = view.mapFromScene(QPointF(box.x1, box.y1))
    bottom_right = view.mapFromScene(QPointF(box.x2, box.y2))
    center = QPoint(
        (top_left.x() + bottom_right.x()) // 2,
        (top_left.y() + bottom_right.y()) // 2,
    )
    QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, center)
    assert view.selected_index() == 0


def test_click_outside_every_box_clears_the_selection_after_pan(view):
    box = make_box(10, 20, 110, 80)
    view.set_boxes([box])
    view.select(0)
    wheel(view, 4)
    pan(view, QPoint(-10, -10), QPoint(VIEW_W // 2, VIEW_H // 2))

    # 原图左上角外的空白处：换算回原图坐标后必定不在任何框里
    outside = view.mapFromScene(QPointF(-20, -20))
    if 0 <= outside.x() < VIEW_W and 0 <= outside.y() < VIEW_H:
        QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, outside)
        assert view.selected_index() == -1


def test_click_lands_on_the_box_under_the_cursor_not_the_big_one(view):
    """重叠时点小框：缩放前后命中结果必须一致，这条最容易因换算错误而变。"""
    big = make_box(0, 0, IMAGE_W, IMAGE_H)
    small = make_box(40, 30, 60, 50)
    view.set_boxes([big, small])
    for notches in (0, 2, 5):
        wheel(view, notches)
        point = view.mapFromScene(QPointF(50, 40))
        QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, point)
        assert view.selected_index() == 1

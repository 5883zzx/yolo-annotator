"""#11 视图契约：缩放、回正、框贴住目标、缩放平移后点选仍准确、线宽恒定。

这些是"看得见对不对"的部分，所以测的是几何与像素：场景坐标 == 原图像素坐标，
画与点两个方向都要换算正确；缩放的唯一效果是把框的角挪到新屏幕位置。
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from yolo_annotator.models import Box
from yolo_annotator.ui.image_view import ImageView

IMAGE_W, IMAGE_H = 200, 100
VIEW_W, VIEW_H = 400, 400

ZOOM_STEP = ImageView.ZOOM_STEP


def make_box(x1, y1, x2, y2) -> Box:
    return Box(cls_id=0, name="weed", conf=0.5, xyxy=(x1, y1, x2, y2))


def make_view(qapp, width: int = VIEW_W, height: int = VIEW_H) -> ImageView:
    view = ImageView()
    view.resize(width, height)
    image = QImage(IMAGE_W, IMAGE_H, QImage.Format_RGB32)
    image.fill(QColor(20, 20, 20))
    view.set_image(image)
    view.show()
    qapp.processEvents()
    return view


@pytest.fixture
def view(qapp):
    widget = make_view(qapp)
    yield widget
    widget.close()
    widget.deleteLater()


def fit_zoom(view: ImageView, width: int = VIEW_W, height: int = VIEW_H) -> float:
    """按 fitInView(KeepAspectRatio) 的定义算该尺寸下应有的倍数。"""
    return min(width / IMAGE_W, height / IMAGE_H)


def wheel_at(view: ImageView, notches: int, pos: QPoint | None = None) -> None:
    """往 viewport 真发一个滚轮事件：正数放大，负数缩小。"""
    if pos is None:
        pos = QPoint(*view.viewport().rect().center().toTuple())
    event = QWheelEvent(
        QPointF(pos),
        QPointF(view.viewport().mapToGlobal(pos)),
        QPoint(0, 0),
        QPoint(0, 120 * notches),
        Qt.NoButton,
        Qt.NoModifier,
        Qt.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(view.viewport(), event)


def render(view: ImageView) -> QImage:
    canvas = QImage(view.size(), QImage.Format_RGB32)
    canvas.fill(QColor(0, 0, 0))
    painter = QPainter(canvas)
    try:
        view.render(painter)
    finally:
        painter.end()
    return canvas


def is_box_pixel(color: QColor) -> bool:
    """框线像素判定：绿色明显高于红与蓝（深色底、黑色边距都不满足）。"""
    return color.green() - color.red() > 40 and color.green() - color.blue() > 40


def border_runs(view: ImageView, box: Box) -> list[int]:
    """渲染后量出该框两条竖边框在屏幕上的粗细（像素列数）。"""
    canvas = render(view)
    top_left = view.mapFromScene(QPointF(box.x1, box.y1))
    bottom_right = view.mapFromScene(QPointF(box.x2, box.y2))
    row = (top_left.y() + bottom_right.y()) // 2
    columns = [x for x in range(canvas.width()) if is_box_pixel(QColor(canvas.pixel(x, row)))]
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


def click_scene_point(view: ImageView, scene_x: float, scene_y: float) -> None:
    point = view.mapFromScene(QPointF(scene_x, scene_y))
    QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, point)
    QApplication.processEvents()


# --------------------------------------------------------------- 适应窗口
def test_image_starts_fitted(view):
    assert view.zoom_factor() == pytest.approx(fit_zoom(view), rel=0.02)


def test_every_corner_of_the_image_is_visible_when_fitted(view):
    for scene_x, scene_y in ((0, 0), (IMAGE_W, 0), (0, IMAGE_H), (IMAGE_W, IMAGE_H)):
        point = view.mapFromScene(QPointF(scene_x, scene_y))
        assert 0 <= point.x() <= VIEW_W
        assert 0 <= point.y() <= VIEW_H


# --------------------------------------------------------------- 缩放
def test_wheel_zooms_in_and_out_by_a_fixed_ratio(view):
    start = view.zoom_factor()
    wheel_at(view, 1)
    assert view.zoom_factor() == pytest.approx(start * ZOOM_STEP, rel=1e-3)
    wheel_at(view, -1)
    assert view.zoom_factor() == pytest.approx(start, rel=1e-3)


def test_one_big_wheel_event_zooms_as_much_as_many_small_ones(qapp, view):
    """滚轮增量按大小折算：高分辨率滚轮把一格拆成 8 个 15 单位的小事件，
    累计放大倍数必须和一次 120 单位的整格一致。"""
    little = make_view(qapp)
    try:
        for _ in range(8):
            wheel_at(little, 1)
        wheel_at(view, 8)
        assert view.zoom_factor() == pytest.approx(little.zoom_factor(), rel=1e-3)
    finally:
        little.close()
        little.deleteLater()


@pytest.mark.parametrize("notches", [1, 2, 3, 5])
def test_zooming_from_fit_keeps_the_pixel_under_the_cursor(view, notches):
    """放大看细节：刚打开（适应窗口）时鼠标指着的像素也不该跑掉。"""
    cursor = QPoint(120, 260)
    anchor_scene = view.scene_pos_of(cursor)
    before = view.mapFromScene(anchor_scene)

    wheel_at(view, notches, cursor)

    after = view.mapFromScene(anchor_scene)
    assert abs(after.x() - before.x()) <= 2
    assert abs(after.y() - before.y()) <= 2


@pytest.mark.parametrize("cursor", [QPoint(40, 150), QPoint(360, 150), QPoint(200, 290)])
def test_zooming_at_the_edges_keeps_the_pixel_under_the_cursor(view, cursor):
    anchor_scene = view.scene_pos_of(cursor)
    before = view.mapFromScene(anchor_scene)
    wheel_at(view, 2, cursor)
    after = view.mapFromScene(anchor_scene)
    assert abs(after.x() - before.x()) <= 2
    assert abs(after.y() - before.y()) <= 2


def test_zoom_is_clamped_so_the_image_cannot_vanish_or_explode(view):
    for _ in range(80):
        wheel_at(view, 1)
    assert view.zoom_factor() <= ImageView.MAX_ZOOM + 1e-6
    for _ in range(400):
        wheel_at(view, -1)
    assert view.zoom_factor() >= ImageView.MIN_ZOOM - 1e-9


def test_wheel_without_an_image_is_ignored(qapp):
    widget = ImageView()
    widget.resize(VIEW_W, VIEW_H)
    widget.show()
    qapp.processEvents()
    try:
        wheel_at(widget, 3)
        assert widget.zoom_factor() == pytest.approx(1.0)
    finally:
        widget.close()
        widget.deleteLater()


# --------------------------------------------------------------- 回正
def test_left_double_click_returns_to_fit_and_rearms_autofit(view, qapp):
    wheel_at(view, 3)
    QTest.mouseDClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(5, 5))
    assert view.zoom_factor() == pytest.approx(fit_zoom(view), rel=0.02)

    view.resize(800, 800)
    qapp.processEvents()
    assert view.zoom_factor() == pytest.approx(fit_zoom(view, 800, 800), rel=0.02)


def test_other_buttons_do_not_reset_the_zoom(view):
    wheel_at(view, 3)
    zoomed = view.zoom_factor()
    QTest.mouseDClick(view.viewport(), Qt.MiddleButton, Qt.NoModifier, QPoint(200, 200))
    assert view.zoom_factor() == pytest.approx(zoomed, rel=1e-9)


# --------------------------------------------------------------- 窗口尺寸
def test_resize_refits_while_in_fit_mode(view, qapp):
    view.resize(800, 800)
    qapp.processEvents()
    assert view.zoom_factor() == pytest.approx(fit_zoom(view, 800, 800), rel=0.02)


def test_resize_does_not_throw_away_a_manual_zoom(view, qapp):
    wheel_at(view, 2)
    zoomed = view.zoom_factor()
    view.resize(800, 800)
    qapp.processEvents()
    assert view.zoom_factor() == pytest.approx(zoomed, rel=1e-6)


def test_resize_keeps_the_same_content_in_the_middle_of_the_view(view, qapp):
    wheel_at(view, 6)
    center_before = view.mapToScene(view.viewport().rect().center())
    view.resize(800, 620)
    qapp.processEvents()
    center_after = view.mapToScene(view.viewport().rect().center())
    # 视口中心盯着的那块图不该因为窗口变大就跑掉
    assert abs(center_after.x() - center_before.x()) <= 2
    assert abs(center_after.y() - center_before.y()) <= 2


# --------------------------------------------------------------- 框贴住目标
@pytest.mark.parametrize("notches", [0, 2, -2, 6])
def test_box_corners_map_back_to_the_same_image_pixels(view, notches):
    wheel_at(view, notches)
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

    wheel_at(view, notches)
    after = border_runs(view, box)
    assert after, "缩放后框不见了"
    assert abs(max(after) - max(baseline)) <= 1


def test_caption_font_size_is_independent_of_zoom(view):
    """字号固定：放大后标签文字占的像素行数不应随缩放变化。"""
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
    wheel_at(view, 3)
    zoomed = caption_height()
    assert fitted > 0
    assert abs(zoomed - fitted) <= 2


# --------------------------------------------------------------- 平移
def pan(view: ImageView, delta: QPoint, start: QPoint) -> None:
    QTest.mousePress(view.viewport(), Qt.MiddleButton, Qt.NoModifier, start)
    QTest.mouseMove(view.viewport(), start + delta)
    QTest.mouseRelease(view.viewport(), Qt.MiddleButton, Qt.NoModifier, start + delta)
    QApplication.processEvents()


def test_middle_drag_scrolls_without_touching_the_transform(view):
    wheel_at(view, 8)
    before_zoom = view.zoom_factor()
    start = QPoint(VIEW_W // 2, VIEW_H // 2)
    horizontal_before = view.horizontalScrollBar().value()
    vertical_before = view.verticalScrollBar().value()

    pan(view, QPoint(-40, -30), start)

    assert view.zoom_factor() == pytest.approx(before_zoom, rel=1e-9)
    assert view.horizontalScrollBar().value() > horizontal_before
    assert view.verticalScrollBar().value() > vertical_before


def test_pan_shifts_where_the_same_image_pixel_lands(view):
    wheel_at(view, 8)
    before = view.mapFromScene(QPointF(120, 60))
    pan(view, QPoint(-30, -20), QPoint(VIEW_W // 2, VIEW_H // 2))
    after = view.mapFromScene(QPointF(120, 60))
    assert (after.x(), after.y()) != (before.x(), before.y())


# --------------------------------------------------------------- 点选
def test_click_inside_a_box_selects_it_after_zoom(view):
    box = make_box(10, 20, 110, 80)
    view.set_boxes([box])
    wheel_at(view, 2)

    click_scene_point(view, (box.x1 + box.x2) / 2, (box.y1 + box.y2) / 2)
    assert view.selected_index() == 0


def test_click_outside_every_box_clears_the_selection_after_pan(view):
    box = make_box(10, 20, 110, 80)
    view.set_boxes([box])
    view.select(0)
    wheel_at(view, 4)
    pan(view, QPoint(-10, -10), QPoint(VIEW_W // 2, VIEW_H // 2))

    # 视口坐标 (0,0) 会被 QTest 当成"未指定位置"而落到控件中心，
    # 所以从内缩几个像素的地方开始找空白点。
    area = view.viewport().rect().adjusted(3, 3, -3, -3)
    outside = next(
        point
        for point in (
            QPoint(x, y)
            for y in range(area.top(), area.bottom(), 13)
            for x in range(area.left(), area.right(), 13)
        )
        if not box.contains(*_xy(view.scene_pos_of(point)))
    )
    QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, outside)
    assert view.selected_index() == -1


def _xy(point: QPointF) -> tuple[float, float]:
    return point.x(), point.y()


@pytest.mark.parametrize("notches", [0, 2, 5])
def test_overlapping_boxes_select_the_small_one_at_any_zoom(view, notches):
    big = make_box(0, 0, IMAGE_W, IMAGE_H)
    small = make_box(40, 30, 60, 50)
    view.set_boxes([big, small])
    wheel_at(view, notches)
    click_scene_point(view, 50, 40)
    assert view.selected_index() == 1

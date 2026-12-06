"""图片视图：缩放、平移、画框、点选框。

坐标系只有一套：场景坐标 == 原图像素坐标（与模型读图、YOLO txt 完全一致）。
所有交互都在两个方向上换算：
- 画：mapFromScene(框的原图坐标) -> 视口像素
- 点：mapToScene(鼠标) -> 原图像素，再交给 hit_test

框直接画在视口坐标系里（drawForeground + setWorldMatrixEnabled(False)），
所以无论怎么缩放，线宽和类别字号都不变；缩放的唯一效果是把框的四个角挪到
新算出来的屏幕位置，框与目标像素始终对齐。平移只动滚动条，不动变换。
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from ..models import Box, hit_test

BOX_COLOR = QColor(80, 220, 120)
SELECTED_COLOR = QColor(255, 200, 40)
LABEL_BG = QColor(0, 0, 0, 170)


class ImageView(QGraphicsView):
    boxClicked = Signal(int)  # 被点中的框序号；-1 表示点在空白处

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._pixmap_item: QGraphicsPixmapItem | None = None
        self._boxes: list[Box] = []
        self._selected: int = -1
        self._fit_mode = True
        self._pan_anchor: QPoint | None = None

        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        # 左键留给点选框，所以平移走中键拖动（见 mousePressEvent）。
        self.setDragMode(QGraphicsView.NoDrag)
        # 缩放锚点自己算（见 _zoom_at）：Qt 的 AnchorUnderMouse 只对它自己
        # 的 mouseMove 状态生效，而放大时锚点必须就是滚轮事件的位置。
        self.setTransformationAnchor(QGraphicsView.NoAnchor)
        self.setBackgroundBrush(QColor(28, 28, 32))
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setFocusPolicy(Qt.StrongFocus)

    # ---------- 内容 ----------
    def set_image(self, image: QImage) -> None:
        self._scene.clear()
        self._pixmap_item = QGraphicsPixmapItem(QPixmap.fromImage(image))
        self._scene.addItem(self._pixmap_item)
        self._scene.setSceneRect(QRectF(0, 0, image.width(), image.height()))
        self._boxes = []
        self._selected = -1
        self._fit_mode = True
        self.fit()

    def clear_image(self) -> None:
        self._scene.clear()
        self._pixmap_item = None
        self._boxes = []
        self._selected = -1
        self._pan_anchor = None
        self._fit_mode = True
        self.resetTransform()

    def set_boxes(self, boxes: list[Box]) -> None:
        self._boxes = list(boxes)
        self._selected = -1
        self.viewport().update()

    @property
    def boxes(self) -> list[Box]:
        return self._boxes

    def selected_index(self) -> int:
        return self._selected

    def select(self, index: int) -> None:
        if index < -1 or index >= len(self._boxes):
            index = -1
        self._selected = index
        self.viewport().update()

    # ---------- 缩放 / 平移 ----------
    def fit(self) -> None:
        """适应窗口。之后窗口尺寸变化会继续自动适应，直到用户手动缩放。"""
        self._fit_mode = True
        if self._pixmap_item is None:
            return
        # 视口退化（刚创建、被压到 0 像素）时 fitInView 会算不出比例并刷警告；
        # 等真正拿到尺寸的 resizeEvent 再来一次即可。
        if self.viewport().width() < 2 or self.viewport().height() < 2:
            return
        self.fitInView(self._pixmap_item, Qt.KeepAspectRatio)

    def zoom_factor(self) -> float:
        """当前缩放倍数（1.0 == 原图像素 1:1 显示）。"""
        return self.transform().m11()

    #: 一格滚轮（120 单位）放大 15%；触摸板的零碎小增量按同样比例折算。
    ZOOM_STEP = 1.15
    MIN_ZOOM = 0.02
    MAX_ZOOM = 40.0

    def wheelEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if self._pixmap_item is None:
            event.ignore()
            return
        delta = event.angleDelta().y()
        if delta == 0:
            event.accept()
            return
        factor = self.ZOOM_STEP ** (delta / 120.0)
        current = self.zoom_factor()
        target = min(max(current * factor, self.MIN_ZOOM), self.MAX_ZOOM)
        if target == current:
            # 已经到边界：吞掉事件，别让滚动条接管
            event.accept()
            return
        self._fit_mode = False
        self._zoom_at(target / current, event.position().toPoint())
        event.accept()

    def _zoom_at(self, ratio: float, anchor: QPoint) -> None:
        """以视口里的 anchor 不动为条件缩放。

        先记下 anchor 下面是哪个原图像素，缩放后再把滚动条挪回去 ——
        否则放大时 View 会从左上角开始变，鼠标指着的地方直接跑出屏幕。
        """
        anchor_scene = self.mapToScene(anchor)
        self.scale(ratio, ratio)
        drift = self.mapFromScene(anchor_scene) - anchor
        horizontal = self.horizontalScrollBar()
        vertical = self.verticalScrollBar()
        horizontal.setValue(horizontal.value() + drift.x())
        vertical.setValue(vertical.value() + drift.y())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._fit_mode:
            self.fit()

    def _begin_pan(self, pos: QPoint) -> None:
        self._pan_anchor = pos
        self.setCursor(Qt.ClosedHandCursor)

    def _pan_to(self, pos: QPoint) -> None:
        """拖动平移：只改滚动条，不动 transform。

        变换不动，mapFromScene / mapToScene 的换算就不会漂移；
        框的屏幕位置由滚动条偏移自动跟着走。
        """
        if self._pan_anchor is None:
            return
        delta = pos - self._pan_anchor
        self._pan_anchor = pos
        horizontal = self.horizontalScrollBar()
        vertical = self.verticalScrollBar()
        horizontal.setValue(horizontal.value() - delta.x())
        vertical.setValue(vertical.value() - delta.y())

    def _end_pan(self) -> None:
        self._pan_anchor = None
        self.unsetCursor()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.fit()

    # ---------- 命中 ----------
    def scene_pos_of(self, viewport_pos: QPoint) -> QPointF:
        """把视口像素反算回原图像素。

        这是命中测试的唯一入口，也是"缩放/平移后点选仍准确"的保证：
        缩放与平移都体现在 mapToScene 里，调用方不需要知道当前倍数。
        """
        return self.mapToScene(viewport_pos)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MiddleButton and self._pixmap_item is not None:
            self._begin_pan(event.position().toPoint())
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._pixmap_item is not None:
            scene_pos = self.scene_pos_of(event.position().toPoint())
            hit = hit_test(self._boxes, scene_pos.x(), scene_pos.y())
            self.select(hit)
            self.boxClicked.emit(hit)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._pan_anchor is not None and event.buttons() & Qt.MiddleButton:
            self._pan_to(event.position().toPoint())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MiddleButton and self._pan_anchor is not None:
            self._end_pan()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ---------- 绘制 ----------
    def drawForeground(self, painter: QPainter, rect) -> None:  # noqa: N802
        super().drawForeground(painter, rect)
        if self._pixmap_item is None or not self._boxes:
            return
        painter.save()
        painter.setWorldMatrixEnabled(False)  # 之后一切单位都是视口像素
        font = QFont(painter.font())
        font.setPointSize(9)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        for index, box in enumerate(self._boxes):
            top_left = self.mapFromScene(QPointF(box.x1, box.y1))
            bottom_right = self.mapFromScene(QPointF(box.x2, box.y2))
            rect_f = QRectF(QPointF(top_left), QPointF(bottom_right)).normalized()
            selected = index == self._selected
            pen = QPen(SELECTED_COLOR if selected else BOX_COLOR)
            pen.setWidth(3 if selected else 2)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(rect_f)

            caption = box.caption()
            text_rect = QRectF(metrics.boundingRect(caption)).adjusted(-3, -2, 3, 2)
            text_rect.moveBottomLeft(rect_f.topLeft())
            if text_rect.top() < 0:
                text_rect.moveTop(rect_f.top())
            painter.fillRect(text_rect, LABEL_BG)
            painter.setPen(QPen(SELECTED_COLOR if selected else BOX_COLOR))
            painter.drawText(text_rect, Qt.AlignCenter, caption)
        painter.restore()

"""图片视图：缩放、画框、点选框。

框直接画在视口坐标系里（drawForeground + setWorldMatrixEnabled(False)），
所以无论窗口怎么缩放，线宽和字号都不变；而框本身的位置由 mapFromScene 换算，
永远是原图像素坐标 -> 屏幕像素，不会漂移。
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from ..models import Box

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

        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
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

    # ---------- 缩放 ----------
    def fit(self) -> None:
        if self._pixmap_item is None:
            return
        self._fit_mode = True
        self.fitInView(self._pixmap_item, Qt.KeepAspectRatio)

    def wheelEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        current = self.transform().m11()
        target = current * factor
        if target < 0.02 or target > 40:
            return
        self._fit_mode = False
        self.scale(factor, factor)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._fit_mode:
            self.fit()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.fit()

    # ---------- 命中 ----------
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self._pixmap_item is not None:
            scene_pos = self.mapToScene(event.position().toPoint())
            hit = self._hit_test(scene_pos.x(), scene_pos.y())
            self.select(hit)
            self.boxClicked.emit(hit)
            event.accept()
            return
        super().mousePressEvent(event)

    def _hit_test(self, x: float, y: float) -> int:
        """重叠时选面积最小的那个，否则大框会把小框彻底挡住。"""
        best, best_area = -1, float("inf")
        for index, box in enumerate(self._boxes):
            if box.contains(x, y) and box.area < best_area:
                best, best_area = index, box.area
        return best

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

"""Qt 与 numpy 之间的桥。"""

from __future__ import annotations

import numpy as np
from PySide6.QtGui import QImage


def bgr_to_qimage(image: np.ndarray) -> QImage:
    """BGR ndarray -> QImage，不复制像素（调用方负责让 ndarray 活着）。"""
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError(f"期望 HxWx3 的 BGR 图像，拿到 {image.shape}")
    height, width = image.shape[:2]
    bytes_per_line = int(image.strides[0])
    if not image.flags["C_CONTIGUOUS"]:
        image = np.ascontiguousarray(image)
        bytes_per_line = width * 3
    qimage = QImage(image.data, width, height, bytes_per_line, QImage.Format_BGR888)
    # QImage 不持有 ndarray 的所有权：拷一份，避免原数组被回收后画出花屏
    return qimage.copy()

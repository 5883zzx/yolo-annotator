"""读图：必须扛得住中文路径和空格。

cv2.imread 在 Windows 上用窄字符 API，遇到中文路径会静默返回 None；
这里统一走 np.fromfile + cv2.imdecode。

刻意不做 EXIF 方向矫正：ultralytics 内部用 cv2 读图，同样不矫正，
所以框的坐标与这里显示出来的像素是同一套坐标系。若这里转正了，框就会错位。
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


class ImageLoadError(RuntimeError):
    pass


def _read_bytes(path: Path) -> np.ndarray:
    try:
        buffer = np.fromfile(str(path), dtype=np.uint8)
    except OSError as exc:
        raise ImageLoadError(f"读不到文件：{path}（{exc}）") from exc
    if buffer.size == 0:
        raise ImageLoadError(f"空文件：{path}")
    return buffer


def load_bgr(path: str | Path) -> np.ndarray:
    """读成 BGR ndarray（H, W, 3）。失败抛 ImageLoadError。"""
    image = cv2.imdecode(_read_bytes(Path(path)), cv2.IMREAD_COLOR)
    if image is None:
        raise ImageLoadError(f"不是可解码的图片：{path}")
    return image


def image_size(path: str | Path) -> tuple[int, int]:
    """返回 (width, height)。"""
    image = load_bgr(path)
    height, width = image.shape[:2]
    return int(width), int(height)

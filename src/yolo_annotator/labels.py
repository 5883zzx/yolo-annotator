"""YOLO txt 的序列化与解析。

每行：class_id x_center y_center width height，全部归一化到 0~1。
输入是原图像素坐标的 xyxy，因此必须先知道原图宽高。
"""

from __future__ import annotations

import os
from pathlib import Path

from .models import Box


def to_yolo_line(box: Box, img_w: int, img_h: int) -> str | None:
    """把像素框转成一行 YOLO 标注；退化成零面积的框返回 None。"""
    if img_w <= 0 or img_h <= 0:
        return None
    x1 = min(max(box.x1, 0.0), float(img_w))
    x2 = min(max(box.x2, 0.0), float(img_w))
    y1 = min(max(box.y1, 0.0), float(img_h))
    y2 = min(max(box.y2, 0.0), float(img_h))
    w = (x2 - x1) / img_w
    h = (y2 - y1) / img_h
    if w <= 0.0 or h <= 0.0:
        return None
    xc = (x1 + x2) / 2.0 / img_w
    yc = (y1 + y2) / 2.0 / img_h
    return f"{int(box.cls_id)} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}"


def to_text(boxes: list[Box], img_w: int, img_h: int) -> str:
    lines = [line for line in (to_yolo_line(b, img_w, img_h) for b in boxes) if line]
    return "".join(line + "\n" for line in lines)


def write_labels(path: Path, boxes: list[Box], img_w: int, img_h: int) -> Path:
    """原子写入 txt；没有框时写空文件（这是"这张图审核完了、没有目标"的合法表达）。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = to_text(boxes, img_w, img_h)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    return path


def read_labels(path: Path) -> list[tuple[int, float, float, float, float]]:
    """解析已有 txt，供将来"导入既有标注"扩展点使用。坏行直接跳过。"""
    path = Path(path)
    if not path.exists():
        return []
    rows: list[tuple[int, float, float, float, float]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        try:
            rows.append((int(float(parts[0])), *(float(v) for v in parts[1:])))
        except ValueError:
            continue
    return rows

"""审核保存：把一次审核结果同时落到 YOLO txt 与草稿。

两层持久化必须成对更新：`labels/<同名>.txt` 是交付物，草稿是工作区。
界面层只把内存里的框交进来，不在自己的线程里拼写盘顺序。
坐标在这里仍是原图像素 xyxy，归一化只发生在 write_labels 内部。
"""

from __future__ import annotations

from pathlib import Path

from .draft import DraftStore
from .labels import write_labels
from .models import Box
from .paths import AnnotationPaths


def save_review(
    paths: AnnotationPaths,
    store: DraftStore,
    image_path: Path,
    rel: str,
    boxes: list[Box],
    width: int,
    height: int,
) -> Path:
    """写出 txt、把框与 saved 标记记进草稿并落盘；返回 txt 路径。

    写盘失败抛 OSError，由调用方决定怎么提示。
    """
    label_file = write_labels(paths.label_file(image_path), boxes, width, height)
    store.set_boxes(rel, boxes, width, height)
    store.mark_saved(rel)
    store.save()
    return label_file

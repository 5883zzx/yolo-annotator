"""一张图在审核流水线里的位置：四态推导与整批统计。

状态不另存一份状态机，而是每次从两处事实推导：
草稿（`.annotator/drafts.json`）说明这张图被预标注成什么样、人动过没有；
`labels/` 下有没有同名 txt 说明交付物写出去了没有。
推导规则集中在这里，界面只负责把它们画出来。
"""

from __future__ import annotations

from collections.abc import Iterable

from .models import ImageEntry, ImageItem, ImageStatus

EMPTY_TEXT = "尚未导入图片"


def derive_status(entry: ImageEntry | None, has_label_file: bool) -> ImageStatus:
    """由草稿条目 + 是否有同名 txt 推出四态之一。

    有草稿条目时草稿说了算：已保存 > 人工修改未保存 > 已预标注。
    重跑预标注会把 saved 归零，此时磁盘上的旧 txt 属于上一轮，不能再算「已保存」。
    没有草稿条目（只有 txt 的老数据）才用 txt 的存在性兜底。
    """
    if entry is not None:
        if entry.saved:
            return ImageStatus.SAVED
        if entry.edited:
            return ImageStatus.EDITED
        return ImageStatus.PREDICTED
    return ImageStatus.SAVED if has_label_file else ImageStatus.PENDING


def count_statuses(items: Iterable[ImageItem]) -> dict[ImageStatus, int]:
    """逐行统计四态数量；总数等于列表长度。"""
    counts = dict.fromkeys(ImageStatus, 0)
    for item in items:
        counts[item.status] += 1
    return counts


def stats_text(items: Iterable[ImageItem]) -> str:
    """状态栏文案；空列表给一句提示，而不是「共 0 张」。"""
    rows = list(items)
    if not rows:
        return EMPTY_TEXT
    counts = count_statuses(rows)
    return (
        f"共 {len(rows)} 张 · "
        f"已保存 {counts[ImageStatus.SAVED]} · "
        f"未保存 {counts[ImageStatus.EDITED]} · "
        f"已预标注 {counts[ImageStatus.PREDICTED]} · "
        f"待预标注 {counts[ImageStatus.PENDING]}"
    )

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

# 状态栏只列规格要求的三个数；已预标注 = 总数 - 其余三项，行内仍然显示。
_SUMMARY_ORDER = (ImageStatus.SAVED, ImageStatus.EDITED, ImageStatus.PENDING)


def derive_status(entry: ImageEntry | None, has_label_file: bool) -> ImageStatus:
    """由草稿条目 + 是否有同名 txt 推出四态之一。

    「已保存」要求两件事同时成立：草稿里 saved 为真，且 txt 真的在磁盘上。
    txt 被外部删掉后不能再报已保存；此时没有人工修改的图退回「已预标注」，
    有人工修改的图才算「未保存」。
    重跑预标注会把 saved 归零，此时磁盘上的旧 txt 属于上一轮，只算「已预标注」。
    没有草稿条目（只有 txt 的老数据）才用 txt 的存在性兜底。
    """
    if entry is not None:
        if entry.saved and has_label_file:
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
    """状态栏文案：共 N 张 · 已保存 x · 未保存 y · 待预标注 z。

    文案里的标签统一取 ImageStatus.label，这里只决定顺序与排版；
    空列表给一句提示，而不是「共 0 张」。
    """
    rows = list(items)
    if not rows:
        return EMPTY_TEXT
    counts = count_statuses(rows)
    parts = " · ".join(
        f"{status.label} {counts[status]}" for status in _SUMMARY_ORDER
    )
    return f"共 {len(rows)} 张 · {parts}"

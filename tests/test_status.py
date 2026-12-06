from __future__ import annotations

from pathlib import Path

import pytest

from yolo_annotator.models import ImageEntry, ImageItem, ImageStatus
from yolo_annotator.status import count_statuses, derive_status, stats_text


def entry(*, edited: bool = False, saved: bool = False, boxes=None) -> ImageEntry:
    return ImageEntry(rel="a.jpg", width=100, height=100, boxes=boxes or [], edited=edited, saved=saved)


def item(name: str, status: ImageStatus) -> ImageItem:
    return ImageItem(path=Path(name), rel=name, status=status)


def test_no_draft_and_no_txt_is_pending():
    assert derive_status(None, has_label_file=False) is ImageStatus.PENDING


def test_fresh_prediction_is_predicted():
    assert derive_status(entry(), has_label_file=False) is ImageStatus.PREDICTED


def test_deleted_boxes_are_unsaved_even_when_a_stale_txt_exists():
    """删过框但没保存：labels/ 下可能还留着上一次的 txt，也不能显示成已保存。"""
    assert derive_status(entry(edited=True), has_label_file=True) is ImageStatus.EDITED


def test_saved_entry_is_saved():
    assert derive_status(entry(saved=True), has_label_file=True) is ImageStatus.SAVED


def test_saved_wins_over_edited_when_txt_is_on_disk():
    assert derive_status(entry(edited=True, saved=True), has_label_file=True) is ImageStatus.SAVED


def test_saved_without_txt_and_unedited_is_predicted():
    """草稿说存过，但 txt 被外部删了；人没改过框，退回已预标注，不能报已保存。"""
    assert derive_status(entry(saved=True), has_label_file=False) is ImageStatus.PREDICTED


def test_saved_without_txt_and_edited_is_unsaved():
    """txt 被外部删了，草稿里还有没落盘的人工修改：算未保存。"""
    assert derive_status(entry(saved=True, edited=True), has_label_file=False) is ImageStatus.EDITED


@pytest.mark.parametrize(
    ("has_draft", "saved", "edited", "has_label_file", "expected"),
    [
        (False, False, False, False, ImageStatus.PENDING),
        (False, False, False, True, ImageStatus.SAVED),
        (True, False, False, False, ImageStatus.PREDICTED),
        (True, False, False, True, ImageStatus.PREDICTED),
        (True, False, True, False, ImageStatus.EDITED),
        (True, False, True, True, ImageStatus.EDITED),
        (True, True, False, False, ImageStatus.PREDICTED),
        (True, True, False, True, ImageStatus.SAVED),
        (True, True, True, False, ImageStatus.EDITED),
        (True, True, True, True, ImageStatus.SAVED),
    ],
)
def test_derive_status_truth_table(has_draft, saved, edited, has_label_file, expected):
    """无草稿看 txt；有草稿时 saved 只在 txt 在盘时算已保存，否则看 edited。"""
    draft = ImageEntry(rel="a.jpg", saved=saved, edited=edited) if has_draft else None
    assert derive_status(draft, has_label_file) is expected


def test_txt_without_draft_is_saved_for_legacy_data():
    """只有 txt 没有草稿的老数据仍算已保存，不能退化成待预标注。"""
    assert derive_status(None, has_label_file=True) is ImageStatus.SAVED


def test_rerun_resets_a_saved_image_back_to_predicted():
    """重跑预标注把 saved 归零；磁盘上的旧 txt 不算这张图已经审过。"""
    assert derive_status(entry(saved=False, edited=False), has_label_file=True) is ImageStatus.PREDICTED


def five_images() -> list[ImageItem]:
    return [
        item("1.jpg", ImageStatus.SAVED),
        item("2.jpg", ImageStatus.SAVED),
        item("3.jpg", ImageStatus.EDITED),
        item("4.jpg", ImageStatus.PREDICTED),
        item("5.jpg", ImageStatus.PENDING),
    ]


def test_counts_follow_each_row_status():
    rows = five_images()
    counts = count_statuses(rows)
    assert counts == {
        ImageStatus.SAVED: 2,
        ImageStatus.EDITED: 1,
        ImageStatus.PREDICTED: 1,
        ImageStatus.PENDING: 1,
    }
    assert sum(counts.values()) == len(rows)


def test_stats_text_is_consistent_with_the_list():
    # 状态栏只列这三项；第 5 张是已预标注，所以三个数加起来比总数少 1。
    assert stats_text(five_images()) == "共 5 张 · 已保存 2 · 未保存 1 · 待预标注 1"


def test_stats_text_for_empty_list_is_a_hint_not_a_crash():
    assert stats_text([]) == "尚未导入图片"

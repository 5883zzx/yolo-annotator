"""#11 的解码缓存：只留最近访问的少数几张，翻很多图内存不持续增长。

测的是 MainWindow 这一层的行为：切换图片不该每次重新解码，但也不能把所有
图片都留在内存里（一张 4K 图解码后就是几十 MB）。
"""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from yolo_annotator.ui import main_window as mw

IMAGE_COUNT = 6


def write_png(path, width: int = 16, height: int = 12) -> None:
    """写一张真图片。走 imencode+tofile，避免 cv2 在中文/空格路径上的窄字符 API。"""
    ok, buffer = cv2.imencode(".png", np.zeros((height, width, 3), np.uint8))
    assert ok
    buffer.tofile(str(path))


@pytest.fixture
def images(tmp_path):
    folder = tmp_path / "杂草 图片"
    folder.mkdir()
    for index in range(IMAGE_COUNT):
        write_png(folder / f"{index:02d} 图.png")
    return folder


@pytest.fixture
def window(qapp, images):
    widget = mw.MainWindow()
    widget._open_folder(images)
    yield widget
    widget.close()
    widget.deleteLater()
    qapp.processEvents()


def test_importing_a_folder_shows_every_image(window):
    assert [item.rel for item in window._items] == [
        f"{index:02d} 图.png" for index in range(IMAGE_COUNT)
    ]


def test_cache_never_grows_past_the_limit_while_browsing(window):
    for row in range(len(window._items)):
        window._goto(row)
    assert len(window._cache) <= mw.IMAGE_CACHE_SIZE


def test_cache_keeps_the_most_recently_viewed_images(window):
    for row in range(len(window._items)):
        window._goto(row)
    kept = list(window._cache)
    expected = [str(item.path) for item in window._items[-mw.IMAGE_CACHE_SIZE :]]
    assert kept == expected


def test_revisiting_the_previous_image_does_not_decode_it_again(window, monkeypatch):
    calls: list[str] = []
    real_load = mw.load_bgr

    def counting_load(path):
        calls.append(str(path))
        return real_load(path)

    monkeypatch.setattr(mw, "load_bgr", counting_load)
    window._cache.clear()

    window._goto(0)
    window._goto(1)
    window._goto(0)
    window._goto(1)

    assert len(calls) == 2, f"来回翻两张图只该解码 2 次，实际 {len(calls)} 次：{calls}"


def test_reopening_a_folder_drops_the_old_decoded_images(window, tmp_path):
    window._goto(3)
    other = tmp_path / "另一批"
    other.mkdir()
    write_png(other / "only.png")

    window._open_folder(other)

    assert list(window._cache) == [str(window._items[0].path)]

"""解码缓存：只留最近访问的少数几张，翻很多图内存不持续增长。

测的是可观察的行为，不碰缓存的内部结构：同一张图来回翻不该重复解码，
而翻过的图多到一定数量后，最早那张必须重新解码 —— 说明它已经被放掉了。
"""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from yolo_annotator.ui import main_window as mw

IMAGE_COUNT = 6


def write_png(path, width: int = 16, height: int = 12) -> None:
    """写一张真图片。走 imencode+tofile，避开 cv2 在中文/空格路径上的窄字符 API。"""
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


class DecodeCounter:
    """把 main_window 用的读图函数换成会计数的版本。"""

    def __init__(self, monkeypatch):
        self.paths: list[str] = []
        real_load = mw.load_bgr

        def counting_load(path):
            self.paths.append(str(path))
            return real_load(path)

        monkeypatch.setattr(mw, "load_bgr", counting_load)

    def count(self, item) -> int:
        return self.paths.count(str(item.path))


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


def test_revisiting_a_recent_image_does_not_decode_it_again(window, monkeypatch):
    counter = DecodeCounter(monkeypatch)
    window._goto(1)  # 首次访问：解码
    window._goto(0)  # 导入时已解码过：命中缓存
    window._goto(1)  # 还在缓存里：命中
    assert counter.count(window._items[0]) == 0
    assert counter.count(window._items[1]) == 1


def test_walking_a_long_folder_keeps_only_a_few_decoded_images(window, monkeypatch):
    counter = DecodeCounter(monkeypatch)
    for row in range(len(window._items)):
        window._goto(row)
    # 第一张在导入时已经解码过（计数前），其余 5 张各解码一次
    assert len(counter.paths) == IMAGE_COUNT - 1

    # 回到最早那张：它早该被放掉，必须重新解码
    window._goto(0)
    assert counter.count(window._items[0]) == 1


def test_the_most_recent_images_stay_decoded(window, monkeypatch):
    counter = DecodeCounter(monkeypatch)
    for row in range(len(window._items)):
        window._goto(row)
    window._goto(len(window._items) - 1)
    decoded_before = len(counter.paths)

    # 连翻最近几张来回：都不该再解码
    for row in range(len(window._items) - mw.IMAGE_CACHE_SIZE, len(window._items)):
        window._goto(row)
    assert len(counter.paths) == decoded_before


def test_reopening_a_folder_drops_the_old_decoded_images(window, tmp_path, monkeypatch):
    other = tmp_path / "另一批"
    other.mkdir()
    write_png(other / "only.png")
    window._open_folder(other)
    assert [item.rel for item in window._items] == ["only.png"]

    counter = DecodeCounter(monkeypatch)
    window._open_folder(other)
    # 换目录后旧缓存必须清掉：重新导入同一批也要重新解码
    assert len(counter.paths) == 1

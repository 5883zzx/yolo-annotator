"""测试公共夹具。

Qt 走离屏后端：测试不需要真窗口、不需要显示器，也不会在 CI 上弹窗。
必须在任何模块 import PySide6 之前设置环境变量，所以放在 conftest 顶层。
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
import pytest


@pytest.fixture(scope="session")
def qapp():
    """整个测试会话共用一个 QApplication —— Qt 只允许存在一个。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()


@pytest.fixture
def write_png():
    """写一张真图片。

    走 imencode + tofile，避开 cv2 在中文/空格路径上的窄字符 API（见 imageio 的注释）。
    """

    def factory(path, width: int = 16, height: int = 12) -> None:
        ok, buffer = cv2.imencode(".png", np.zeros((height, width, 3), np.uint8))
        assert ok
        buffer.tofile(str(path))

    return factory


@pytest.fixture
def make_window(qapp):
    """建主窗口，并在测试结束后收拾干净；一个测试可以要多个窗口。"""
    from PySide6.QtWidgets import QApplication

    from yolo_annotator.ui.main_window import MainWindow

    made: list[MainWindow] = []

    def factory() -> MainWindow:
        widget = MainWindow()
        made.append(widget)
        return widget

    yield factory
    for widget in made:
        widget.close()
        widget.deleteLater()
    QApplication.processEvents()

"""测试公共夹具。

Qt 走离屏后端：测试不需要真窗口、不需要显示器，也不会在 CI 上弹窗。
必须在任何模块 import PySide6 之前设置环境变量，所以放在 conftest 顶层。
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


@pytest.fixture(scope="session")
def qapp():
    """整个测试会话共用一个 QApplication —— Qt 只允许存在一个。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()

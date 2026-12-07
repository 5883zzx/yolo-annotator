"""启动时的轻量环境自检：后台线程跑，界面线程不 import torch。"""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal


class StartupCheck(QThread):
    problem = Signal(str)

    def run(self) -> None:  # noqa: D401 - Qt 回调
        try:
            from ..selfcheck import quick_problem

            message = quick_problem()
        except Exception as exc:  # 自检自己炸了也要给出可读原因
            from ..diagnostics import describe_runtime_failure

            message = describe_runtime_failure("启动自检", exc)
        if message:
            self.problem.emit(message)

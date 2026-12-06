"""把模型加载与 pipeline.run_batch 塞进 QThread。

界面线程只收信号，从不 import torch —— 这既是"预标注时界面不卡死"的全部秘密，
也遵守 ultralytics 的"一个线程一个模型实例"约束：Detector 在这里创建、加载、使用。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from PySide6.QtCore import QThread, Signal

from ..detector import ModelUnavailable
from ..draft import DraftStore
from ..pipeline import BatchSummary, run_batch


class BatchWorker(QThread):
    loading = Signal(str)                          # 模型加载中的提示
    progressed = Signal(int, int, str, str, str)   # index, total, name, state, message
    completed = Signal(object)                     # BatchSummary
    crashed = Signal(str)

    def __init__(
        self,
        items: Sequence[tuple[Path, str]],
        detector,
        store: DraftStore,
        *,
        force: bool,
        conf: float,
        imgsz: int,
        parent=None,
    ):
        super().__init__(parent)
        self._items = list(items)
        self._detector = detector
        self._store = store
        self._force = force
        self._conf = conf
        self._imgsz = imgsz
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:  # noqa: D401 - Qt 回调
        try:
            if self._stop:
                self.completed.emit(BatchSummary(total=len(self._items), stopped=True))
                return
            self.loading.emit(f"正在加载模型 {self._detector.display_name}（首次使用会联网下载权重）…")
            self._detector.load()
        except ModelUnavailable as exc:
            self.crashed.emit(str(exc))
            return
        except Exception as exc:  # 兜底：别把异常烂在子线程里
            self.crashed.emit(f"{type(exc).__name__}: {exc}")
            return

        try:
            summary = run_batch(
                self._items,
                self._detector.detect,
                self._store,
                force=self._force,
                on_progress=self.progressed.emit,
                should_stop=lambda: self._stop,
                model_name=self._detector.display_name,
                conf=self._conf,
                imgsz=self._imgsz,
            )
        except Exception as exc:
            self.crashed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.completed.emit(summary)

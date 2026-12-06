"""把模型加载与 pipeline.run_batch 塞进 QThread。

界面线程只收信号，从不 import torch —— 这既是"预标注时界面不卡死"的全部秘密，
也遵守 ultralytics 的"一个线程一个模型实例"约束：Detector 由这个线程调用工厂创建、
加载、推理，界面线程连引用都不持有。
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Sequence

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
        detector_factory: Callable[[], object],
        store: DraftStore,
        *,
        force: bool,
        conf: float,
        imgsz: int,
        model_name: str,
        parent=None,
    ):
        super().__init__(parent)
        self._items = list(items)
        self._make_detector = detector_factory
        self._store = store
        self._force = force
        self._conf = conf
        self._imgsz = imgsz
        self._model_name = model_name
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:  # noqa: D401 - Qt 回调
        try:
            if self._stop:
                self.completed.emit(BatchSummary(total=len(self._items), stopped=True))
                return
            self.loading.emit(f"正在加载模型 {self._model_name}（首次使用会联网下载权重）…")
            detector = self._make_detector()
            detector.load()
            device_reason = getattr(detector, "device_reason", "")
            if device_reason:
                self.loading.emit(f"模型已加载：{self._model_name} · {device_reason}")
        except ModelUnavailable as exc:
            self.crashed.emit(str(exc))
            return
        except Exception as exc:  # 兜底：别把异常烂在子线程里
            self.crashed.emit(f"{type(exc).__name__}: {exc}")
            return

        try:
            summary = run_batch(
                self._items,
                detector.detect,
                self._store,
                force=self._force,
                on_progress=self.progressed.emit,
                should_stop=lambda: self._stop,
                model_name=self._model_name,
                conf=self._conf,
                imgsz=self._imgsz,
                device_note=getattr(detector, "device_reason", ""),
            )
        except Exception as exc:
            self.crashed.emit(f"{type(exc).__name__}: {exc}")
            return
        # 推理中途可能因为 CUDA OOM 回落到 CPU；完成提示要用最终设备，不是开局设备。
        summary.device_note = getattr(detector, "device_reason", summary.device_note)
        self.completed.emit(summary)

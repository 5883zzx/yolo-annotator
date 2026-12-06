"""批量预标注的执行体：纯 Python，不依赖 Qt，方便单测。

UI 只负责把它塞进 QThread，并把 on_progress 接到进度条上。

重跑策略（Q3=A）：草稿里 edited=True 的图默认跳过，除非 force=True。
人工删过框的图绝不会被一次"重新预标注"静默覆盖。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence

from .config import DRAFT_FLUSH_EVERY
from .draft import DraftStore
from .models import Box

DetectFn = Callable[[Path], tuple[list[Box], int, int]]
ProgressFn = Callable[[int, int, str, str, str], None]
StopFn = Callable[[], bool]


@dataclass
class BatchSummary:
    total: int = 0
    done: int = 0
    skipped: int = 0
    failed: int = 0
    stopped: bool = False
    failures: list[tuple[str, str]] = field(default_factory=list)

    @property
    def processed(self) -> int:
        return self.done + self.skipped + self.failed


def run_batch(
    items: Sequence[tuple[Path, str]],
    detect: DetectFn,
    store: DraftStore,
    *,
    force: bool = False,
    on_progress: ProgressFn | None = None,
    should_stop: StopFn | None = None,
    flush_every: int = DRAFT_FLUSH_EVERY,
    model_name: str = "",
    conf: float = 0.0,
    imgsz: int = 0,
) -> BatchSummary:
    """逐张跑 detect 并写进草稿。

    on_progress(index, total, name, state, message)，
    state 取 done / skipped / failed。
    """
    summary = BatchSummary(total=len(items))
    since_flush = 0

    for index, (path, rel) in enumerate(items, start=1):
        if should_stop is not None and should_stop():
            summary.stopped = True
            break

        if not force and store.is_edited(rel):
            summary.skipped += 1
            _emit(on_progress, index, summary.total, path.name, "skipped", "已人工修改，跳过")
            continue

        try:
            boxes, width, height = detect(path)
        except Exception as exc:  # 单张失败不拖垮整批
            summary.failed += 1
            message = f"{type(exc).__name__}: {exc}"
            summary.failures.append((path.name, message))
            _emit(on_progress, index, summary.total, path.name, "failed", message)
            continue

        store.set_prediction(
            rel,
            boxes,
            width,
            height,
            model=model_name,
            conf=conf,
            imgsz=imgsz,
        )
        summary.done += 1
        since_flush += 1
        _emit(on_progress, index, summary.total, path.name, "done", f"{len(boxes)} 个框")

        if flush_every > 0 and since_flush >= flush_every:
            store.save()
            since_flush = 0

    store.save()
    return summary


def _emit(fn: ProgressFn | None, index: int, total: int, name: str, state: str, message: str) -> None:
    if fn is not None:
        fn(index, total, name, state, message)


def iter_items(paths: Iterable[Path], rel_of: Callable[[Path], str]) -> list[tuple[Path, str]]:
    return [(p, rel_of(p)) for p in paths]

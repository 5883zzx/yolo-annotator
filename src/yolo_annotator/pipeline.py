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
# 草稿落盘失败时的救援：把 store 换到可写位置并返回 True；返回 False 表示救不了。
SaveErrorFn = Callable[[DraftStore], bool]


@dataclass
class BatchSummary:
    total: int = 0
    done: int = 0
    skipped: int = 0
    failed: int = 0
    stopped: bool = False
    failures: list[tuple[str, str]] = field(default_factory=list)
    model_name: str = ""
    device_note: str = ""
    # 旧模型名 -> 本次被新模型覆盖的张数；换模型重跑后用它给出可见的交代。
    overwrites: dict[str, int] = field(default_factory=dict)

    @property
    def processed(self) -> int:
        return self.done + self.skipped + self.failed

    @property
    def overwritten(self) -> int:
        return sum(self.overwrites.values())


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
    device_note: str = "",
    on_save_error: SaveErrorFn | None = None,
) -> BatchSummary:
    """逐张跑 detect 并写进草稿。

    on_progress(index, total, name, state, message)，
    state 取 done / skipped / failed。
    """
    summary = BatchSummary(
        total=len(items), model_name=model_name, device_note=device_note
    )
    since_flush = 0

    for index, (path, rel) in enumerate(items, start=1):
        if should_stop is not None and should_stop():
            summary.stopped = True
            break

        if not force and store.is_edited(rel):
            summary.skipped += 1
            _emit(on_progress, index, summary.total, path.name, "skipped", "已人工修改，跳过")
            continue

        # 先把旧模型名抄出来：set_prediction 改的就是同一个 ImageEntry 对象，
        # 留着引用会在覆盖后再比较，永远相等。
        existing = store.get(rel)
        previous_model = existing.model if existing is not None else ""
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
        if previous_model and model_name and previous_model != model_name:
            summary.overwrites[previous_model] = summary.overwrites.get(previous_model, 0) + 1
        summary.done += 1
        since_flush += 1
        _emit(on_progress, index, summary.total, path.name, "done", f"{len(boxes)} 个框")

        if flush_every > 0 and since_flush >= flush_every:
            _flush(store, on_save_error)
            since_flush = 0

    _flush(store, on_save_error)
    return summary


def _flush(store: DraftStore, on_save_error: SaveErrorFn | None) -> None:
    """把草稿刷盘；目录中途不可写时先让调用方换位置，成功后再写一次。

    救援失败或没提供救援就直接抛 OSError —— 让批次以"预标注中断"结束，
    而不是假装保存成功。
    """
    try:
        store.save()
        return
    except OSError:
        if on_save_error is None or not on_save_error(store):
            raise
        store.save()


def _emit(fn: ProgressFn | None, index: int, total: int, name: str, state: str, message: str) -> None:
    if fn is not None:
        fn(index, total, name, state, message)


def iter_items(paths: Iterable[Path], rel_of: Callable[[Path], str]) -> list[tuple[Path, str]]:
    return [(p, rel_of(p)) for p in paths]

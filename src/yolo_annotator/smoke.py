"""真实 exe 的离屏冒烟驱动（--smoke）。

verify.ps1 用它驱动 build/installer-stage 或安装后的 yolo-annotator.exe：
离屏 Qt 打开一个图片目录，跑完预标注、逐张保存、关闭窗口，把结果写进
一份 JSON。它只在命令行出现 --smoke 时进入，不改变正常启动路径。

为什么结果写文件而不是打印：发布产物是 windowed exe（console=False），
没有可读的 stdout；verify.ps1 读 JSON 做断言，失败时也能看到原因。

用法（内部接口，供 verify.ps1 调用）：

    yolo-annotator.exe --smoke <图片目录> <结果.json> [--model yolo11n.pt]
                       [--timeout-seconds 600]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

SMOKE_FLAG = "--smoke"
DEFAULT_TIMEOUT_SECONDS = 600.0
SUCCESS_EXIT_CODE = 0
FAILURE_EXIT_CODE = 2


class SmokeUsageError(ValueError):
    """命令行用法不对；由 main 转成非零退出码。"""


class SmokeRunError(RuntimeError):
    """冒烟本身没跑完（超时、目录为空等）；写进 JSON 的 fatal。"""


@dataclass(frozen=True)
class SmokeOptions:
    images_dir: Path
    result_path: Path
    model: str = ""
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS


def parse_args(argv: list[str]) -> SmokeOptions:
    """解析 --smoke 的参数；任何用法问题都抛 SmokeUsageError。"""
    parser = argparse.ArgumentParser(
        prog="yolo-annotator.exe --smoke", add_help=False, allow_abbrev=False
    )
    parser.add_argument(SMOKE_FLAG, action="store_true")
    parser.add_argument("images_dir")
    parser.add_argument("result_path")
    parser.add_argument("--model", default="")
    parser.add_argument(
        "--timeout-seconds", type=float, default=DEFAULT_TIMEOUT_SECONDS
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        raise SmokeUsageError(f"参数无法解析：{argv!r}") from exc
    if not args.smoke:
        raise SmokeUsageError(f"缺少 {SMOKE_FLAG} 标志")
    if not args.timeout_seconds > 0:
        raise SmokeUsageError("--timeout-seconds 必须大于 0")
    return SmokeOptions(
        images_dir=Path(args.images_dir).expanduser(),
        result_path=Path(args.result_path).expanduser(),
        model=args.model,
        timeout_seconds=float(args.timeout_seconds),
    )


def count_label_lines(path: Path) -> int | None:
    """数 txt 里的非空行；文件不存在返回 None（区分"没写"与"写了 0 个框"）。"""
    path = Path(path)
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    return sum(1 for line in lines if line.strip())


def image_row(
    *,
    name: str,
    boxes: int | None,
    pre_state: str,
    saved: bool,
    label_file: Path | None,
    state: str,
    error: str | None,
) -> dict:
    """一张图的结果行；boxes 是保存前草稿里的框数，txtLines 是落盘后的行数。"""
    label = Path(label_file) if label_file is not None else None
    return {
        "name": name,
        "boxes": boxes,
        "preState": pre_state,
        "saved": bool(saved),
        "labelFile": str(label) if label is not None else "",
        "txtLines": count_label_lines(label) if label is not None else None,
        "state": state,
        "error": error,
    }


def write_result(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def main(argv: list[str]) -> int:
    try:
        options = parse_args(argv)
    except SmokeUsageError as exc:
        print(f"smoke: {exc}", file=sys.stderr)
        return FAILURE_EXIT_CODE
    return run(options)


def run(options: SmokeOptions) -> int:
    """跑一次完整冒烟；结果始终落盘，退出码只表示驱动有没有跑到底。"""
    started = datetime.now(timezone.utc)
    payload: dict = {
        "smokeVersion": 1,
        "startedAt": started.isoformat(),
        "finishedAt": "",
        "durationSeconds": 0.0,
        "exe": sys.executable,
        "frozen": bool(getattr(sys, "frozen", False)),
        "imagesDir": str(options.images_dir.resolve()),
        "labelsDir": "",
        "draftFile": "",
        "model": options.model,
        "qtPlatform": "offscreen",
        "batch": {},
        "images": [],
        "dialogs": [],
        "fatal": "",
    }
    app = None
    window = None
    guard = None
    clock = time.monotonic()
    try:
        if not options.images_dir.is_dir():
            raise SmokeRunError(f"图片目录不存在：{options.images_dir}")

        # 必须在 QApplication 构造前设置：平台插件是在那时候选的。
        os.environ["QT_QPA_PLATFORM"] = "offscreen"

        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QApplication

        from .ui.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        # 不写死 offscreen：读实际的平台插件名，verify.ps1 才有得可查。
        payload["qtPlatform"] = QGuiApplication.platformName()
        guard = _ModalGuard(app)
        guard.start()

        window = MainWindow()
        if options.model:
            window.model_combo.setCurrentText(options.model)
        window._open_folder(options.images_dir)
        if not window._items:
            raise SmokeRunError(f"目录里没有可导入的图片：{options.images_dir}")

        payload["labelsDir"] = str(window._paths.labels_dir)
        payload["draftFile"] = str(window._paths.draft_file)
        payload["model"] = window.model_combo.currentText().strip()

        window._start_batch()
        _wait_for_batch(window, options.timeout_seconds)
        guard.close_active_modal()

        payload["batch"] = _batch_payload(window, guard)
        payload["images"] = _save_all(window)
    except Exception as exc:  # 驱动自身没跑完：把现场写进 fatal
        payload["fatal"] = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
    finally:
        # 先关窗口再停对话框看护：closeEvent 在批次未收尾时还会问一句。
        if window is not None:
            try:
                window.close()
                if app is not None:
                    app.processEvents()
            except Exception:
                pass
        if guard is not None:
            guard.stop()
        payload["dialogs"] = guard.records if guard is not None else []
        payload["finishedAt"] = datetime.now(timezone.utc).isoformat()
        payload["durationSeconds"] = round(time.monotonic() - clock, 2)
        try:
            write_result(options.result_path, payload)
        except Exception as exc:
            print(f"smoke: 写结果失败：{exc}", file=sys.stderr)
            return FAILURE_EXIT_CODE

    return SUCCESS_EXIT_CODE if not payload["fatal"] else FAILURE_EXIT_CODE


def _wait_for_batch(window, timeout_seconds: float) -> None:
    """等后台批次收尾，期间持续泵事件（模型在 QThread 里跑）。"""
    from PySide6.QtCore import QCoreApplication

    deadline = time.monotonic() + timeout_seconds
    while window._worker is not None:
        if time.monotonic() >= deadline:
            worker = window._worker
            worker.stop()
            worker.wait(8000)
            raise SmokeRunError(f"等待预标注超时（{timeout_seconds:g} 秒）")
        QCoreApplication.processEvents()
        time.sleep(0.05)
    QCoreApplication.processEvents()


def _batch_payload(window, guard) -> dict:
    items = list(window._items)
    crashed = " | ".join(dialog["text"] for dialog in guard.records if dialog["kind"] == "critical")
    entries = [item.entry for item in items]
    done = sum(1 for entry in entries if entry is not None and entry.model)
    skipped = sum(1 for entry in entries if entry is not None and entry.edited)
    errors = [f"{item.name}: {item.error}" for item in items if item.error]
    # 同一张失败图既没有 entry 又可能有 error：按图计数，别重复加。
    failed = sum(1 for item in items if item.error or item.entry is None)
    if not crashed and items and done == 0:
        crashed = "批次没有产生任何预标注结果"
    return {
        "total": len(items),
        "done": done,
        "skipped": skipped,
        "failed": failed,
        "errors": errors,
        "crashed": crashed,
    }


def _save_all(window) -> list[dict]:
    """逐张走真实保存路径；保存前先记下这张图实际有多少个预标注框。"""
    rows: list[dict] = []
    for index, item in enumerate(window._items):
        entry = window._store.get(item.rel) if window._store is not None else None
        boxes = len(entry.boxes) if entry is not None else None
        pre_state = item.status.value
        if entry is None:
            rows.append(
                image_row(
                    name=item.name,
                    boxes=boxes,
                    pre_state=pre_state,
                    saved=False,
                    label_file=None,
                    state=item.status.value,
                    error=item.error,
                )
            )
            continue

        window._goto(index, prompt=False)
        saved = window._save_current(advance=False)
        label_file = (
            window._paths.label_file(item.path)
            if saved and window._paths is not None
            else None
        )
        rows.append(
            image_row(
                name=item.name,
                boxes=boxes,
                pre_state=pre_state,
                saved=bool(saved),
                label_file=label_file,
                state=item.status.value,
                error=item.error,
            )
        )
    return rows


class _ModalGuard:
    """冒烟期间自动关掉模态对话框。

    真实界面在预标注失败时会弹窗，离屏跑必须有人把它按掉，否则 exec()
    永远不返回。这里按"关掉并记录"处理，把弹窗内容写进结果 JSON。
    """

    def __init__(self, app):
        from PySide6.QtCore import QTimer

        self._app = app
        self.records: list[dict] = []
        self._timer = QTimer()
        self._timer.setInterval(100)
        self._timer.timeout.connect(self.close_active_modal)

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def close_active_modal(self) -> None:
        widget = self._app.activeModalWidget()
        if widget is None:
            return
        title = widget.windowTitle()
        text = widget.text() if hasattr(widget, "text") else ""
        info = widget.informativeText() if hasattr(widget, "informativeText") else ""
        is_message_box = widget.__class__.__name__ == "QMessageBox"
        kind = "critical" if is_message_box and _is_critical(widget) else "warning"
        self.records.append(
            {
                "kind": kind,
                "title": str(title),
                "text": str(text) + (f"\n{info}" if info else ""),
            }
        )
        widget.close()


def _is_critical(box) -> bool:
    """QMessageBox 的 icon 区分不了 critical/warning 的静态入口，靠 icon 判。"""
    try:
        from PySide6.QtWidgets import QMessageBox

        return box.icon() == QMessageBox.Critical
    except Exception:
        return False

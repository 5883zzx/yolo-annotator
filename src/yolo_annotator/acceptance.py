"""干净机验收的探针入口（--acceptance-probe，#35）。

accept.ps1 自动化 A/B/C 时，有两项靠"人看一眼"不算数，交给这里用程序自己的
代码去做：

    weights  三个权重都从安装目录离线加载（C2）
    samples  示例图真实预标注并逐张保存，框数与 txt 行数逐图对上（C3）

探针只在命令行出现 --acceptance-probe 时进入，不改变正常启动路径；与
verify.ps1 的 --smoke 是两条缝：--smoke 断言"这批图能跑完"，探针回答"这一项
验收事实是什么"，把答案写进一份 JSON 事实文件，由 PowerShell 侧再拿文件系统
交叉核对。

用法（内部接口，由 installer/acceptance/accept.ps1 调用）：

    yolo-annotator.exe --acceptance-probe weights|samples
                       --acceptance-facts <facts.json>
                       [--acceptance-images <图片目录>]
                       [--acceptance-model yolo11n.pt]
                       [--timeout-seconds 600]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

PROBE_FLAG = "--acceptance-probe"
DEFAULT_TIMEOUT_SECONDS = 600.0
SUCCESS_EXIT_CODE = 0
FAILURE_EXIT_CODE = 2
FACTS_SCHEMA = 1

PROBES = ("weights", "samples")


class ProbeUsageError(ValueError):
    """命令行用法不对；由 main 转成非零退出码。"""


class FactsError(RuntimeError):
    """事实文件不是本探针写的（schema 不对或已损坏）。"""


@dataclass(frozen=True)
class ProbeOptions:
    probe: str
    facts_path: Path
    images_dir: Path | None = None
    model: str = ""
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS


def parse_args(argv: list[str]) -> ProbeOptions:
    parser = argparse.ArgumentParser(
        prog="yolo-annotator.exe --acceptance-probe", add_help=False, allow_abbrev=False
    )
    parser.add_argument(PROBE_FLAG, action="store_true")
    parser.add_argument("probe")
    parser.add_argument("--acceptance-facts", required=True)
    parser.add_argument("--acceptance-images", default="")
    parser.add_argument("--acceptance-model", default="")
    parser.add_argument("--timeout-seconds", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        raise ProbeUsageError(f"参数无法解析：{argv!r}") from exc
    if not args.acceptance_probe:
        raise ProbeUsageError(f"缺少 {PROBE_FLAG} 标志")
    if args.probe not in PROBES:
        raise ProbeUsageError(f"未知探针：{args.probe}（可用：{', '.join(PROBES)}）")
    if not args.timeout_seconds > 0:
        raise ProbeUsageError("--timeout-seconds 必须大于 0")
    return ProbeOptions(
        probe=args.probe,
        facts_path=Path(args.acceptance_facts).expanduser().resolve(),
        images_dir=(
            Path(args.acceptance_images).expanduser() if args.acceptance_images else None
        ),
        model=args.acceptance_model,
        timeout_seconds=float(args.timeout_seconds),
    )


# ---------- 事实文件 ----------
# 与 installer/acceptance/lib.ps1 同一份格式：
#   {"schema":1,"records":[{"check":"C2","key":"weights","value":<任意 JSON>,"at":"..."}]}
# 值保持成 JSON 值而不是字符串：PowerShell 侧要拿它当对象读字段。


def read_facts(path: Path) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return []
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise FactsError(f"事实文件不是合法 JSON：{path}（{exc}）") from exc
    if not isinstance(data, dict) or data.get("schema") != FACTS_SCHEMA:
        raise FactsError(f"事实文件 schema 不对：{path}")
    records = data.get("records")
    if not isinstance(records, list):
        raise FactsError(f"事实文件缺少 records：{path}")
    return records


def write_fact(path: Path, check: str, key: str, value) -> None:
    """追加一条事实；同一份文件里别的记录原样保留。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    records = read_facts(path)
    records.append(
        {
            "check": check,
            "key": key,
            "value": value,
            "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    )
    path.write_text(
        json.dumps({"schema": FACTS_SCHEMA, "records": records}, ensure_ascii=False),
        encoding="utf-8",
    )


# ---------- 权重：证明"离线加载自安装目录" ----------


@contextmanager
def weight_download_disabled(settings):
    """只在上下文里把 download 关掉，退出时原样还原（异常也还原）。"""
    previous = getattr(settings, "assets", None)
    setattr(settings, "assets", False)
    try:
        yield
    finally:
        setattr(settings, "assets", previous)


def weight_result(
    loaded,
    *,
    requested: str,
    resolved: str,
    app_dir: Path,
    downloads_attempted: bool,
) -> dict:
    """把一次加载转成一条可写进事实文件的记录。

    ok 的口径是"这次加载没有依赖联网"：要么权重名解析到了程序目录，要么用户
    显式给了本地路径且文件在。关掉下载只是保险，不参与判定。
    """
    requested_by_path = os.sep in requested or "/" in requested
    resolved_path = Path(resolved)
    try:
        in_app_dir = resolved_path.is_file() and resolved_path.resolve().parent == Path(
            app_dir
        ).resolve()
    except OSError:
        in_app_dir = False
    local_path_ok = resolved_path.is_file()
    offline = (not downloads_attempted) and (
        (not requested_by_path and in_app_dir) or (requested_by_path and local_path_ok)
    )
    return {
        "requested": requested,
        "requestedByPath": requested_by_path,
        "resolved": str(resolved_path),
        "inAppDir": in_app_dir,
        "downloadsAttempted": bool(downloads_attempted),
        "loaded": True,
        "device": str(getattr(loaded, "device", "")),
        "deviceFellBack": bool(getattr(loaded, "device_fell_back", False)),
        "offline": bool(offline),
        "ok": bool(offline),
    }


# ---------- 示例图：框数与 txt 行数逐图对账 ----------


def judge_sample_rows(rows: list[dict]) -> dict:
    """C3 的判定：每张都要保存成功，且 txt 行数等于那张图实际的框数。

    不锁定固定框数：示例图换过一次，写死 5 行会让清单在换图后假通过。
    """
    reasons: list[str] = []
    total = 0
    for row in rows:
        name = row.get("name", "?")
        boxes = row.get("boxes")
        lines = row.get("txtLines")
        if isinstance(boxes, int):
            total += boxes
        if not row.get("saved"):
            reasons.append(f"{name} 没有保存（{row.get('error') or '未说明'}）")
            continue
        if lines is None:
            reasons.append(f"{name} 缺少 labels txt")
        elif lines != boxes:
            reasons.append(f"{name}: txt 行数 {lines} != 预标注框数 {boxes}")
    return {"ok": not reasons, "totalBoxes": total, "reasons": reasons}


# ---------- 入口 ----------


def main(argv: list[str]) -> int:
    try:
        options = parse_args(argv)
    except ProbeUsageError as exc:
        print(f"acceptance: {exc}", file=sys.stderr)
        return FAILURE_EXIT_CODE
    try:
        if options.probe == "weights":
            run_weight_probe(options)
        else:
            run_sample_probe(options)
    except Exception as exc:  # 探针没跑完也要留痕，否则 PowerShell 侧只能看到退出码
        detail = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
        print(f"acceptance: {detail}", file=sys.stderr)
        try:
            write_fact(options.facts_path, options.probe, "fatal", detail)
        except Exception:
            pass
        return FAILURE_EXIT_CODE
    return SUCCESS_EXIT_CODE


def run_weight_probe(options: ProbeOptions) -> None:
    """C2：三个权重都从程序目录加载，且没有触发下载。"""
    from . import detector as detector_mod
    from .config import MODEL_PRESETS

    names = [options.model] if options.model else list(MODEL_PRESETS)
    settings = None
    try:
        from ultralytics import settings as ultralytics_settings  # type: ignore

        settings = ultralytics_settings
    except Exception:
        settings = None

    app_dir = detector_mod.app_dir()
    results: dict[str, dict] = {}
    for name in names:
        resolved_before = Path(detector_mod.resolve_weights(name))
        previous_mtime = (
            resolved_before.stat().st_mtime if resolved_before.is_file() else None
        )

        probe = detector_mod.Detector(weights=name)
        try:
            if settings is not None:
                with weight_download_disabled(settings):
                    probe.load()
            else:
                probe.load()
        except Exception as exc:
            results[name] = {
                "requested": name,
                "resolved": str(resolved_before),
                "inAppDir": False,
                "downloadsAttempted": False,
                "loaded": False,
                "error": f"{type(exc).__name__}: {exc}",
                "offline": False,
                "ok": False,
            }
            write_fact(options.facts_path, "C2", "weight:" + name, results[name])
            continue

        resolved_after = Path(detector_mod.resolve_weights(name))
        downloaded = False
        if previous_mtime is not None and resolved_after.is_file():
            downloaded = resolved_after.stat().st_mtime > previous_mtime
        results[name] = weight_result(
            probe,
            requested=name,
            resolved=str(resolved_after),
            app_dir=app_dir,
            downloads_attempted=downloaded,
        )
        # 每加载完一个就落盘：中途崩掉，已证明的那几个也不会丢。
        write_fact(options.facts_path, "C2", "weight:" + name, results[name])

    write_fact(options.facts_path, "C2", "weights", results)


def run_sample_probe(options: ProbeOptions) -> None:
    """C3：把示例图真实预标注一遍并逐张保存，回写逐图事实。"""
    images = options.images_dir
    if images is None or not images.is_dir():
        raise SystemExit(f"验收探针需要有效的 --acceptance-images：{images}")

    # 干净机上没有人替我们按弹窗：探针必须离屏，出错写进事实文件。
    os.environ["QT_QPA_PLATFORM"] = "offscreen"

    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import QApplication

    from .smoke import count_label_lines
    from .ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    if options.model:
        window.model_combo.setCurrentText(options.model)
    try:
        window._open_folder(images)
        if not window._items:
            raise SystemExit(f"目录里没有可导入的图片：{images}")
        window._start_batch()
        _wait_for_batch(window, options.timeout_seconds)

        rows: list[dict] = []
        for index, item in enumerate(window._items):
            entry = window._store.get(item.rel) if window._store is not None else None
            boxes = len(entry.boxes) if entry is not None else None
            saved = False
            label_file = None
            if entry is not None:
                window._goto(index, prompt=False)
                saved = bool(window._save_current(advance=False))
                if saved and window._paths is not None:
                    label_file = window._paths.label_file(item.path)
            rows.append(
                {
                    "name": item.name,
                    "boxes": boxes,
                    "saved": saved,
                    "txtLines": count_label_lines(label_file) if label_file else None,
                    "error": item.error,
                }
            )
        write_fact(options.facts_path, "C3", "images", rows)
        write_fact(options.facts_path, "C3", "verdict", judge_sample_rows(rows))
        write_fact(options.facts_path, "C3", "labelsDir", str(window._paths.labels_dir))
        write_fact(options.facts_path, "C3", "draftFile", str(window._paths.draft_file))
    finally:
        try:
            window.close()
        except Exception:
            pass
        app.processEvents()


def _wait_for_batch(window, timeout_seconds: float) -> None:
    """等后台批次收尾；期间持续泵事件（模型在 QThread 里跑）。"""
    from PySide6.QtWidgets import QApplication

    deadline = time.monotonic() + timeout_seconds
    while window._worker is not None:
        if time.monotonic() >= deadline:
            worker = window._worker
            worker.stop()
            worker.wait(8000)
            raise RuntimeError(f"等待预标注超时（{timeout_seconds:g} 秒）")
        QApplication.processEvents()
        time.sleep(0.05)
    QApplication.processEvents()

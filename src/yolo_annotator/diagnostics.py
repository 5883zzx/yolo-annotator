"""运行环境诊断：把加载失败翻译成用户能照着做的字，并留下可回传的日志。

安装版（PyInstaller）里「import torch 失败」不是缺依赖，而是安装文件被安全软件
拦截或已损坏；源码运行才是缺依赖。这里只碰标准库与文件系统，不 import torch，
所以启动自检、模型加载失败、安装器回读都能安全调用。
"""

from __future__ import annotations

import json
import platform
import sys
import traceback
import zipfile
from datetime import datetime
from pathlib import Path

from .config import APP_NAME, local_app_data_dir

LOG_FILENAME = "startup-error.log"
SELFCHECK_FILENAME = "selfcheck.json"
SELFCHECK_RESULT_FILENAME = "selfcheck-result.txt"
SYSTEM_INFO_FILENAME = "system-info.json"


def is_frozen() -> bool:
    """PyInstaller 打包后 sys.frozen 为真。"""
    return bool(getattr(sys, "frozen", False))


def diagnostics_dir() -> Path:
    """诊断文件落点：%LOCALAPPDATA%\\<APP_NAME>（安装目录是只读资源目录）。"""
    return local_app_data_dir()


def app_version() -> str:
    try:
        from . import __version__

        return str(__version__)
    except Exception:  # pragma: no cover - 版本号缺失不该挡住诊断
        return "unknown"


def _describe_exception(exc: BaseException | None) -> str:
    if exc is None:
        return "未知错误"
    return f"{type(exc).__name__}: {exc}"


def describe_runtime_failure(stage: str, exc: BaseException | None) -> str:
    """把阶段 + 异常翻成一段中文，说明下一步做什么。

    关键区分：安装版永远不给 pip 建议（用户没有 Python，也没法 pip）；
    源码运行才指向 requirements.txt。
    """
    detail = _describe_exception(exc)
    if is_frozen():
        return (
            f"程序自带的运行环境加载失败（{stage}）。\n\n"
            f"原因：{detail}\n\n"
            "这通常说明安装文件被杀毒软件拦截，或者安装包本身损坏。\n"
            "请重新运行安装包修复安装；如果还是不行，点「导出诊断信息」，"
            "把生成的 zip 发给分发者。"
        )
    if stage == "导入 torch":
        return (
            "没有找到 torch。请先激活虚拟环境并安装依赖：pip install -r requirements.txt"
            f"\n\n原因：{detail}"
        )
    return f"{stage}失败：{detail}\n\n源码运行请先安装依赖：pip install -r requirements.txt"


def write_startup_log(stage: str, exc: BaseException | None, *, detail: str = "") -> Path | None:
    """追加一条启动错误日志。任何异常都吞掉：诊断不能反过来弄挂程序。"""
    try:
        folder = diagnostics_dir()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / LOG_FILENAME
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            f"[{stamp}] {APP_NAME} {app_version()} frozen={is_frozen()}",
            f"阶段: {stage}",
        ]
        if detail:
            lines.append(f"说明: {detail}")
        lines.append("异常: " + _describe_exception(exc))
        if exc is not None:
            text = "".join(
                traceback.format_exception(type(exc), exc, exc.__traceback__)
            )
            lines.append(text.rstrip())
        lines.append("---")
        with path.open("a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        return path
    except Exception:
        return None


def write_selfcheck_result(ok: bool, stage: str, message: str, log_path: Path | None) -> Path | None:
    """两行式结果文件，给 Inno 的 Pascal Script 回读（JSON 在安装器里不好解析）。"""
    try:
        folder = diagnostics_dir()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / SELFCHECK_RESULT_FILENAME
        flat = message.replace("\n", " ").replace("\r", " ")
        text = (
            f"ok={1 if ok else 0}\n"
            f"stage={stage}\n"
            f"message={flat}\n"
            f"log={log_path if log_path else ''}\n"
        )
        path.write_text(text, encoding="utf-8-sig")
        return path
    except Exception:
        return None


def system_info() -> dict:
    """诊断 zip 里的系统与安装信息：足够定位，不含图片/标注。"""
    info: dict = {
        "version": app_version(),
        "frozen": is_frozen(),
        "executable": sys.executable,
        "cwd": str(Path.cwd()),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    try:
        from .detector import app_dir

        root = app_dir()
    except Exception:
        root = None
    if root is not None and root.is_dir():
        info["app_dir"] = str(root)
        counts = {"files": 0, "bytes": 0}
        entries: list[str] = []
        try:
            for item in root.rglob("*"):
                if item.is_file():
                    counts["files"] += 1
                    try:
                        counts["bytes"] += item.stat().st_size
                    except OSError:
                        pass
                    if len(entries) < 5000:
                        try:
                            entries.append(
                                f"{item.relative_to(root)}\t{item.stat().st_size}"
                            )
                        except OSError:
                            pass
        except OSError:
            pass
        info["install"] = counts
        info["files"] = entries
    return info


def export_diagnostics(dest: Path | str) -> Path:
    """把诊断文件与系统信息打成一个 zip。目标路径由调用方给（桌面/另存为）。"""
    target = Path(dest).expanduser()
    if target.suffix.lower() != ".zip":
        target = target.with_suffix(".zip")
    target.parent.mkdir(parents=True, exist_ok=True)

    folder = diagnostics_dir()
    sources: list[Path] = []
    for name in (SELFCHECK_FILENAME, SELFCHECK_RESULT_FILENAME, LOG_FILENAME):
        candidate = folder / name
        if candidate.is_file():
            sources.append(candidate)
    # SOURCE.txt / 许可证：安装目录里有的话一并带上，便于确认对应源码。
    try:
        from .detector import app_dir

        for name in ("SOURCE.txt", "LICENSE"):
            candidate = app_dir() / name
            if candidate.is_file():
                sources.append(candidate)
    except Exception:
        pass

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as bundle:
        for source in sources:
            try:
                bundle.write(source, arcname=source.name)
            except OSError:
                continue
        bundle.writestr(
            SYSTEM_INFO_FILENAME,
            json.dumps(system_info(), ensure_ascii=False, indent=2),
        )
    return target


def export_main(argv: list[str]) -> int:
    """--export-diagnostics <zip 路径> 的入口：成功返回 0，失败返回 2。"""
    dest = ""
    for index, item in enumerate(argv):
        if item == "--export-diagnostics" and index + 1 < len(argv):
            dest = argv[index + 1]
            break
        if item.startswith("--export-diagnostics="):
            dest = item.split("=", 1)[1]
            break
    if not dest:
        dest = str(Path.home() / "yolo-annotator-诊断.zip")
    try:
        export_diagnostics(dest)
        return 0
    except Exception as exc:  # pragma: no cover - 磁盘满/无权限
        write_startup_log("导出诊断信息", exc)
        return 2

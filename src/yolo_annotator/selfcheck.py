"""安装/启动自检：证明「这台机器装完真能跑」，失败时留下可回传的证据。

安装器在写完文件后调用一次（--self-check），程序每次启动也在后台做一次轻量
检查。检查覆盖：torch 能导入、ultralytics/torchvision C 扩展能导入、权重在
程序目录、模型能加载、示例图能推理出框。任何一步失败都会写
%LOCALAPPDATA%\\yolo-annotator\\selfcheck.json 与 startup-error.log。

这里不在模块导入时碰 torch：CLI 与界面都可能在 torch 坏掉的环境里调用它。
"""

from __future__ import annotations

import json
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from . import diagnostics
from .config import DEFAULT_MODEL, IMAGE_SUFFIXES


@dataclass(frozen=True)
class SelfCheckStep:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class SelfCheckResult:
    ok: bool
    stage: str
    message: str
    steps: tuple[SelfCheckStep, ...]
    started_at: str
    duration_seconds: float
    log_path: Path | None


class Probe(Protocol):
    """外部世界的最小接口；测试用 FakeProbe 替代真实 torch。"""

    def import_torch(self) -> str: ...

    def import_backend(self) -> str: ...

    def weights(self) -> str | Path: ...

    def load(self, weights: str | Path) -> object: ...

    def detect(self, detector: object, image: Path) -> int: ...


class RealProbe:
    def __init__(self, model: str = DEFAULT_MODEL):
        self.model = model

    def import_torch(self) -> str:
        import torch

        return f"torch {torch.__version__}"

    def import_backend(self) -> str:
        import ultralytics
        import torchvision
        from torchvision.ops import nms  # noqa: F401  触发 C 扩展加载

        return (
            f"ultralytics {getattr(ultralytics, '__version__', '?')}"
            f" / torchvision {torchvision.__version__}"
        )

    def weights(self) -> Path:
        from .detector import resolve_weights, weights_problem

        path = resolve_weights(self.model)
        problem = weights_problem(path)
        if problem:
            raise FileNotFoundError(problem)
        candidate = Path(path)
        # 预置权重名解析失败时 resolve_weights 会把裸名字原样还回来；这里必须自己
        # 断言文件真的在，否则「查找权重」会假通过，直到加载模型（或联网下载）才暴露。
        if not candidate.is_file():
            raise FileNotFoundError(
                f"权重文件不存在：{path}（程序目录里也没有 {Path(self.model).name}）"
            )
        return candidate

    def load(self, weights: str | Path) -> object:
        from .detector import Detector

        detector = Detector(str(weights), device="cpu")
        detector.load()
        return detector

    def detect(self, detector: object, image: Path) -> int:
        boxes, _width, _height = detector.detect(str(image))  # type: ignore[attr-defined]
        return len(boxes)


def _sample_image(images_dir: Path | None) -> Path | None:
    if images_dir is None:
        from .detector import app_dir

        base = app_dir() / "sample-data"
    else:
        base = Path(images_dir)
    if not base.is_dir():
        return None
    for item in sorted(base.iterdir()):
        if item.is_file() and item.suffix.lower() in IMAGE_SUFFIXES:
            return item
    return None


def _friendly(stage: str, exc: BaseException) -> str:
    if stage == "查找权重" and not diagnostics.is_frozen():
        return (
            f"{exc}\n\n"
            "源码运行请先下载权重：先跑 .\\download_weights.ps1，"
            "或点界面上的「浏览…」选择本地 .pt 文件。"
        )
    return diagnostics.describe_runtime_failure(stage, exc)


def _persist(result: SelfCheckResult) -> None:
    try:
        folder = diagnostics.diagnostics_dir()
        folder.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": 1,
            "ok": result.ok,
            "stage": result.stage,
            "message": result.message,
            "steps": [
                {"name": step.name, "ok": step.ok, "detail": step.detail}
                for step in result.steps
            ],
            "version": diagnostics.app_version(),
            "frozen": diagnostics.is_frozen(),
            "startedAt": result.started_at,
            "durationSeconds": round(result.duration_seconds, 2),
            "log": str(result.log_path) if result.log_path else "",
        }
        (folder / diagnostics.SELFCHECK_FILENAME).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass
    diagnostics.write_selfcheck_result(
        result.ok, result.stage, result.message, result.log_path
    )


def run_self_check(
    images_dir: Path | None = None,
    model: str = DEFAULT_MODEL,
    probe: Probe | None = None,
) -> SelfCheckResult:
    """跑完整自检并落盘。任何失败都返回结果，不抛异常。"""
    started = datetime.now()
    clock = time.monotonic()
    probe = probe if probe is not None else RealProbe(model)
    steps: list[SelfCheckStep] = []

    def finish(ok: bool, stage: str, message: str, log_path: Path | None) -> SelfCheckResult:
        result = SelfCheckResult(
            ok=ok,
            stage=stage,
            message=message,
            steps=tuple(steps),
            started_at=started.strftime("%Y-%m-%d %H:%M:%S"),
            duration_seconds=time.monotonic() - clock,
            log_path=log_path,
        )
        _persist(result)
        return result

    def fail(stage: str, exc: BaseException) -> SelfCheckResult:
        steps.append(SelfCheckStep(stage, False, f"{type(exc).__name__}: {exc}"))
        log_path = diagnostics.write_startup_log(stage, exc)
        return finish(False, stage, _friendly(stage, exc), log_path)

    try:
        detail = probe.import_torch()
    except Exception as exc:
        return fail("导入 torch", exc)
    steps.append(SelfCheckStep("导入 torch", True, str(detail)))

    try:
        detail = probe.import_backend()
    except Exception as exc:
        return fail("导入推理依赖", exc)
    steps.append(SelfCheckStep("导入推理依赖", True, str(detail)))

    try:
        weights = probe.weights()
    except Exception as exc:
        return fail("查找权重", exc)
    steps.append(SelfCheckStep("查找权重", True, str(weights)))

    try:
        detector = probe.load(weights)
    except Exception as exc:
        return fail("加载模型", exc)
    steps.append(SelfCheckStep("加载模型", True, Path(str(weights)).name))

    try:
        image = _sample_image(images_dir)
    except Exception as exc:
        return fail("示例推理", exc)
    if image is None:
        # 「装完就能跑」必须包含一次真实推理；找不到示例图说明安装树不完整，
        # 不能报通过，否则完成页会骗人。
        return fail(
            "示例推理",
            FileNotFoundError("在 sample-data 里没有找到可用的示例图，无法完成推理自检"),
        )

    try:
        count = probe.detect(detector, image)
    except Exception as exc:
        return fail("示例推理", exc)
    steps.append(SelfCheckStep("示例推理", True, f"{image.name}：{count} 个框"))
    return finish(True, "完成", "运行环境自检通过", None)


def quick_problem(model: str = DEFAULT_MODEL, probe: Probe | None = None) -> str | None:
    """启动时的轻量检查：不加载模型，只证明 torch/推理后端/权重在位。"""
    probe = probe if probe is not None else RealProbe(model)
    for stage, action in (
        ("导入 torch", probe.import_torch),
        ("导入推理依赖", probe.import_backend),
        ("查找权重", probe.weights),
    ):
        try:
            action()
        except Exception as exc:
            log_path = diagnostics.write_startup_log("启动自检 - " + stage, exc)
            diagnostics.write_selfcheck_result(False, stage, _friendly(stage, exc), log_path)
            return _friendly(stage, exc)
    return None


def _parse(argv: list[str]) -> dict:
    options = {"images": None, "model": DEFAULT_MODEL, "timeout": 180.0}
    index = 0
    while index < len(argv):
        item = argv[index]
        if item == "--self-check-images" and index + 1 < len(argv):
            options["images"] = Path(argv[index + 1])
            index += 2
        elif item == "--self-check-model" and index + 1 < len(argv):
            options["model"] = argv[index + 1]
            index += 2
        elif item == "--self-check-timeout" and index + 1 < len(argv):
            try:
                options["timeout"] = max(10.0, float(argv[index + 1]))
            except ValueError:
                pass
            index += 2
        else:
            index += 1
    return options


def main(argv: list[str] | None = None) -> int:
    """--self-check 的 CLI 入口：0 通过、2 失败（含超时）。不抛异常。"""
    options = _parse(list(argv if argv is not None else sys.argv))
    results: dict[str, SelfCheckResult] = {}

    def work() -> None:
        results["result"] = run_self_check(
            images_dir=options["images"], model=options["model"]
        )

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(options["timeout"])

    result = results.get("result")
    if result is None:
        message = (
            "运行环境自检超时。电脑可能太慢，或安装文件被安全软件拦截。\n"
            "请重新运行安装包；如果还不行，点「导出诊断信息」把日志发给分发者。"
        )
        timeout_result = SelfCheckResult(
            ok=False,
            stage="自检超时",
            message=message,
            steps=(),
            started_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            duration_seconds=float(options["timeout"]),
            log_path=diagnostics.write_startup_log(
                "自检超时", TimeoutError(message)
            ),
        )
        _persist(timeout_result)
        return 2
    return 0 if result.ok else 2

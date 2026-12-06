"""推理设备选择：auto 什么时候真的用 GPU。

规则（#16）：
- 用户选 cpu → 永远 CPU。
- 用户选数字（0、1…）→ 尊重用户，显式指定；不看显存。
- auto → 只有 CUDA 可用且 0 号卡显存足够才用 GPU，否则安静地回落到 CPU，
  并把原因说出来。"在设置里选 auto 却收到一个 CUDA 异常"不是可接受的体验。

显存门槛按"换模型后不炸"来定：yolo11s/640 约需 1 GiB，yolo11m/960 约需
2.5 GiB；2 GiB 的小卡（母票点名了 MX250）跑大一点的模型很容易 OOM，
而同样的图在 CPU 上往往只慢一点。宁可保守，也不要在用户切到 yolo11m 时才失败。
"""

from __future__ import annotations

from dataclasses import dataclass

MIN_GPU_MEMORY_BYTES = 3 * 1024**3
"""低于 3 GiB 的显卡在 auto 下回落到 CPU。"""

_GB = 1024**3


@dataclass(frozen=True)
class DeviceChoice:
    """一次设备决策：最终用哪个设备、为什么、是否从 auto 回落。"""

    device: str
    reason: str
    fell_back: bool = False


def is_auto(requested: str | int | None) -> bool:
    """界面上的这个值是不是"让工具自己选"。"""
    text = "" if requested is None else str(requested).strip().lower()
    return text in ("", "auto", "none")


def choose_device(
    requested: str | int | None,
    *,
    cuda_available: bool,
    total_memory_bytes: int | None = None,
    min_gpu_memory: int = MIN_GPU_MEMORY_BYTES,
) -> DeviceChoice:
    """把界面上的设备选项翻译成 ultralytics 的 device 参数。

    ``total_memory_bytes`` 为 None 表示"CUDA 可用但读不出显存"——这种情况
    继续用 GPU，不要因为探测失败把一张能用的卡丢掉。
    """
    text = "" if requested is None else str(requested).strip().lower()
    if is_auto(requested):
        return _choose_auto(cuda_available, total_memory_bytes, min_gpu_memory)
    if text == "cpu":
        return DeviceChoice("cpu", "已强制使用 CPU")
    if text.isdigit():
        return DeviceChoice(text, f"已指定 GPU {text}")
    return DeviceChoice(text, f"已指定设备 {text}")


def _choose_auto(
    cuda_available: bool,
    total_memory_bytes: int | None,
    min_gpu_memory: int,
) -> DeviceChoice:
    if not cuda_available:
        return DeviceChoice("cpu", "未检测到可用 GPU，自动使用 CPU", fell_back=True)
    if not total_memory_bytes:
        return DeviceChoice("0", "自动使用 GPU 0（读不出显存，按可用处理）")
    gb = total_memory_bytes / _GB
    if total_memory_bytes < min_gpu_memory:
        return DeviceChoice(
            "cpu",
            f"GPU 显存 {gb:.1f} GiB 偏小（低于 {min_gpu_memory / _GB:.0f} GiB），自动回落到 CPU",
            fell_back=True,
        )
    return DeviceChoice("0", f"自动使用 GPU 0（显存 {gb:.1f} GiB）")

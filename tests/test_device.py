"""#16 设备选择：auto 什么时候真的用 GPU。

auto 的承诺是「能用 GPU 就用，用不了就安静地回落到 CPU」，
而不是把一个 CUDA 异常甩到用户脸上。规则做成纯函数，这里只断言行为。
"""

from __future__ import annotations

from yolo_annotator.device import MIN_GPU_MEMORY_BYTES, choose_device

GB = 1024**3


def test_auto_without_cuda_falls_back_to_cpu():
    choice = choose_device("auto", cuda_available=False, total_memory_bytes=None)

    assert choice.device == "cpu"
    assert choice.fell_back is True
    assert "GPU" in choice.reason


def test_auto_with_a_small_gpu_falls_back_to_cpu():
    choice = choose_device("auto", cuda_available=True, total_memory_bytes=2 * GB)

    assert choice.device == "cpu"
    assert choice.fell_back is True
    assert "显存" in choice.reason
    # 阈值是可解释的，不是拍脑袋的魔法数字
    assert f"{2 * GB / GB:.1f} GiB" in choice.reason


def test_auto_with_enough_vram_uses_gpu_zero():
    choice = choose_device("auto", cuda_available=True, total_memory_bytes=8 * GB)

    assert choice.device == "0"
    assert choice.fell_back is False
    assert "GPU 0" in choice.reason
    assert "8.0 GiB" in choice.reason


def test_auto_with_unknown_vram_still_uses_the_gpu():
    """读不出显存时不该把一张可用的卡白白丢掉。"""
    for unknown in (None, 0):
        choice = choose_device("auto", cuda_available=True, total_memory_bytes=unknown)

        assert choice.device == "0", unknown
        assert choice.fell_back is False, unknown


def test_is_auto_accepts_only_the_auto_spellings():
    from yolo_annotator.device import is_auto

    assert is_auto("auto")
    assert is_auto(" AUTO ")
    assert is_auto(None)
    assert not is_auto("cpu")
    assert not is_auto("0")


def test_forced_cpu_stays_cpu_even_with_a_big_gpu():
    choice = choose_device("cpu", cuda_available=True, total_memory_bytes=16 * GB)

    assert choice.device == "cpu"
    assert choice.fell_back is False
    assert "强制" in choice.reason


def test_an_explicit_gpu_is_respected_even_if_small():
    """用户明确指定 0 号卡时别替他做决定。"""
    choice = choose_device("0", cuda_available=True, total_memory_bytes=2 * GB)

    assert choice.device == "0"
    assert choice.fell_back is False


def test_the_threshold_covers_the_2gb_cards_this_project_mentions():
    # 母票里点名了 2GB 显存的 MX250：它必须落在「偏小」这一侧。
    assert MIN_GPU_MEMORY_BYTES > 2 * GB

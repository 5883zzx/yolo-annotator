"""#16 权重加载失败要能照着做，而不是甩一个看不懂的异常。"""

from __future__ import annotations

import ssl

from yolo_annotator.detector import _is_cuda_failure, describe_load_failure


def test_certificate_failure_gives_copyable_manual_steps(tmp_path):
    error = ssl.SSLCertVerificationError(
        "certificate verify failed: unable to get local issuer certificate"
    )

    text = describe_load_failure("yolo11s.pt", error, project_root=tmp_path)

    assert "证书" in text or "吊销" in text
    assert "curl.exe --ssl-no-revoke" in text
    assert "yolo11s.pt" in text
    assert str(tmp_path) in text
    assert "浏览" in text


def test_windows_revocation_error_is_recognized_as_a_certificate_problem(tmp_path):
    error = RuntimeError("CRYPT_E_NO_REVOCATION_CHECK (0x80092012)")

    text = describe_load_failure("yolo11m.pt", error, project_root=tmp_path)

    assert "curl.exe --ssl-no-revoke" in text


def test_a_plain_tls_reset_is_not_reported_as_a_certificate_problem(tmp_path):
    """TLS 连接被重置也走 SSL 异常，但它不是证书/吊销问题，别给吊销绕行方案。"""
    error = ssl.SSLError("EOF occurred in violation of protocol")

    text = describe_load_failure("yolo11s.pt", error, project_root=tmp_path)

    assert "curl.exe --ssl-no-revoke" not in text
    assert "浏览" in text


def test_a_wrapped_certificate_error_still_counts(tmp_path):
    inner = ssl.SSLError("CERTIFICATE_VERIFY_FAILED")
    outer = RuntimeError("下载失败")
    outer.__cause__ = inner

    text = describe_load_failure("yolo11s.pt", outer, project_root=tmp_path)

    assert "证书" in text or "吊销" in text
    assert "curl.exe --ssl-no-revoke" in text


def test_a_local_weight_failure_is_not_sent_to_a_download(tmp_path):
    """本地权重坏了，再让他下载同名官方权重是南辕北辙。"""
    error = ValueError("权重文件损坏")

    text = describe_load_failure("weights/my.pt", error, project_root=tmp_path)

    assert "weights/my.pt" in text
    assert "本地" in text
    assert "项目根目录" not in text
    assert "浏览" in text


def test_a_bundled_weight_failure_still_names_the_download_route(tmp_path):
    text = describe_load_failure("yolo11s.pt", ValueError("网络不可用"), project_root=tmp_path)

    assert "项目根目录" in text
    assert str(tmp_path) in text
    assert "浏览" in text


def test_a_certificate_error_on_a_local_weight_does_not_blame_the_network(tmp_path):
    error = ssl.SSLCertVerificationError("certificate verify failed")

    text = describe_load_failure("weights/weed.pt", error, project_root=tmp_path)

    assert "本地" in text
    assert "curl.exe --ssl-no-revoke" not in text
    assert "浏览" in text


def test_known_official_weights_get_a_direct_download_url(tmp_path):
    text = describe_load_failure(
        "yolo11m.pt", ssl.SSLError("certificate verify failed"), project_root=tmp_path
    )

    assert "assets/releases/download" in text
    assert "yolo11m.pt" in text


def test_cuda_failures_are_recognized_so_auto_can_retry_on_cpu():
    assert _is_cuda_failure(RuntimeError("CUDA out of memory. Tried to allocate 2 GiB"))
    assert _is_cuda_failure(RuntimeError("CUDA error: no kernel image is available"))
    # cublas/cufft 这类 CUDA 库错误文案里不一定有 "cuda"，也要能触发回落
    assert _is_cuda_failure(RuntimeError("CUBLAS_STATUS_ALLOC_FAILED"))
    assert _is_cuda_failure(RuntimeError("cuFFT error: CUFFT_INTERNAL_ERROR"))
    assert not _is_cuda_failure(ValueError("这张图解不开"))


class _EmptyBoxes:
    def __len__(self):
        return 0


class _FakeResult:
    orig_shape = (12, 16)
    boxes = _EmptyBoxes()


class _FakeModel:
    def __init__(self):
        self.calls = 0

    def predict(self, **_kwargs):
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("CUDA out of memory. Tried to allocate 2 GiB")
        return [_FakeResult()]


def _detector(device: str):
    from yolo_annotator.classmap import ClassMap
    from yolo_annotator.detector import Detector

    detector = Detector("yolo11s.pt", device=device)
    detector._model = _FakeModel()
    detector._names = ClassMap.from_model_names({0: "weed"})
    return detector


def test_auto_falls_back_to_cpu_when_gpu_predicts_into_an_oom():
    detector = _detector("auto")
    detector.device = "0"

    boxes, width, height = detector.detect("whatever.jpg")

    assert boxes == []
    assert (width, height) == (16, 12)
    assert detector.device == "cpu"
    assert detector.device_fell_back is True
    assert "回落" in detector.device_reason


def test_an_explicitly_requested_gpu_is_not_silently_downgraded():
    import pytest

    detector = _detector("0")
    detector.device = "0"

    with pytest.raises(RuntimeError, match="CUDA"):
        detector.detect("whatever.jpg")
    assert detector.device == "0"



def test_load_uses_the_device_probe_and_keeps_the_reason(monkeypatch):
    """load() 的接线：探测结果要真的进 choose_device，而不是只测纯函数。"""
    import sys
    import types

    from yolo_annotator import detector as detector_module

    monkeypatch.setattr(detector_module, "_torch_probe", lambda: (True, None))
    monkeypatch.setattr(detector_module, "_probe_cuda", lambda: (False, None))

    class FakeYOLO:
        names = {0: "weed"}

        def __init__(self, weights):
            self.weights = weights

    monkeypatch.setitem(sys.modules, "ultralytics", types.SimpleNamespace(YOLO=FakeYOLO))

    detector = detector_module.Detector("yolo11s.pt", device="auto")
    detector.load()

    assert detector.device == "cpu"
    assert detector.device_fell_back is True
    assert "GPU" in detector.device_reason


def test_load_respects_an_explicit_cpu(monkeypatch):
    import sys
    import types

    from yolo_annotator import detector as detector_module

    monkeypatch.setattr(detector_module, "_torch_available", lambda: True)
    monkeypatch.setattr(detector_module, "_probe_cuda", lambda: (True, 8 * 1024**3))

    class FakeYOLO:
        names = {0: "weed"}

        def __init__(self, weights):
            self.weights = weights

    monkeypatch.setitem(sys.modules, "ultralytics", types.SimpleNamespace(YOLO=FakeYOLO))

    detector = detector_module.Detector("yolo11s.pt", device="cpu")
    detector.load()

    assert detector.device == "cpu"
    assert detector.device_fell_back is False


def test_frozen_load_without_torch_tells_the_user_to_reinstall(monkeypatch, tmp_path):
    """安装版里 import torch 失败不是缺依赖，不能再让人 pip install。"""
    import sys

    import pytest

    from yolo_annotator import detector as detector_module
    from yolo_annotator.detector import Detector, ModelUnavailable

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setitem(sys.modules, "torch", None)  # 让 import torch 真的失败

    detector = Detector("yolo11s.pt", device="cpu")

    with pytest.raises(ModelUnavailable) as info:
        detector.load()

    text = str(info.value)
    assert "重新运行安装包" in text
    assert "pip install" not in text
    assert (tmp_path / "yolo-annotator" / "startup-error.log").is_file()

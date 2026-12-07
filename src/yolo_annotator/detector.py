"""YOLO11 推理封装。

ultralytics 只在第一次真正加载模型时才 import：单元测试和"只看界面"的场景
不需要背着 torch 的启动成本。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .classmap import ClassMap
from .config import (
    DEFAULT_CONF,
    DEFAULT_IMGSZ,
    DEFAULT_IOU,
    DEFAULT_MAX_DET,
    DEFAULT_MODEL,
    OFFICIAL_WEIGHTS,
)
from .device import choose_device, is_auto
from .models import Box


class ModelUnavailable(RuntimeError):
    """权重拿不到、依赖没装、或 ultralytics 起不来。"""


def _torch_probe() -> tuple[bool, BaseException | None]:
    """试导入 torch，连原因一起返回；调用方决定怎么翻译给用户。"""
    try:
        import torch  # noqa: F401
    except Exception as exc:
        return False, exc
    return True, None


def _torch_available() -> bool:
    return _torch_probe()[0]


_OFFICIAL_ASSET_URL = "https://github.com/ultralytics/assets/releases/download/v8.4.0/{name}"

# 权重下载失败时提示「放到项目根目录」，落点必须是仓库根而不是启动时的 CWD
# （从快捷方式或别的目录启动时 CWD 不是仓库）。
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def app_dir() -> Path:
    """程序「自己的目录」：源码跑是仓库根，打包成 exe 后是 exe 所在目录。

    权重、示例数据都放在这里，提示文案里的落点也跟着走 —— 否则老师把 exe
    放到桌面，报错还让人去 D:\\yolo-annotator 找文件。
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return PROJECT_ROOT


def weights_search_dirs() -> tuple[Path, ...]:
    """预置权重名的查找顺序：程序目录（含 PyInstaller 解包目录）→ 仓库根 → 当前目录。"""
    dirs: list[Path] = []
    if getattr(sys, "frozen", False):
        dirs.append(Path(sys.executable).resolve().parent)
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            dirs.append(Path(meipass))
    dirs.append(PROJECT_ROOT)
    dirs.append(Path.cwd())
    seen: set[Path] = set()
    unique: list[Path] = []
    for folder in dirs:
        resolved = folder.resolve()
        if resolved not in seen:
            seen.add(resolved)
            unique.append(resolved)
    return tuple(unique)


def resolve_weights(weights: str | os.PathLike[str]) -> str:
    """把预置权重名（yolo11s.pt）解析成本机真实存在的绝对路径。

    只对「光名字、没带路径分隔符」的输入做查找：显式路径原样返回，找不到也原样
    返回（交给 ultralytics 下载，失败文案会把放置位置说清楚）。这样从任何目录
    启动都不会因为找不到权重而意外触发联网下载。
    """
    text = str(weights)
    if not text or _looks_like_local_path(text):
        return text
    name = Path(text).name
    for folder in weights_search_dirs():
        candidate = folder / name
        if candidate.is_file():
            return str(candidate.resolve())
    return text

# 证书链不全、代理、Windows schannel 吊销检查，最后都会落成这些字样之一。
# 这里刻意只收"证书/吊销"字样：TLS 连接被重置之类的普通网络错误不该被说成证书问题。
_CERT_MARKERS = (
    "certificate verify failed",
    "certificate_verify_failed",
    "certificateverificationerror",
    "crypt_e_no_revocation_check",
    "sslcertverification",
    "schannel",
    "revocation",
    "unable to get local issuer certificate",
)


def _probe_cuda() -> tuple[bool, int | None]:
    """只在 worker 线程里调用；这里 import torch 是安全的。"""
    try:
        import torch
    except Exception:
        return False, None
    try:
        available = torch.cuda.is_available()
    except Exception:
        # is_available() 自己都炸了（驱动损坏）：当作没有 GPU，别把异常甩给用户
        return False, None
    if not available:
        return False, None
    try:
        if torch.cuda.device_count() < 1:
            return False, None
        props = torch.cuda.get_device_properties(0)
        total = int(getattr(props, "total_memory", 0) or 0)
        # 读不出显存时返回 None，交给 choose_device 按"能用的卡"处理
        return True, (total or None)
    except Exception:
        # CUDA 说可用但读不出显存：别把一张可能能用的卡丢掉
        return True, None


def _exception_text(exc: BaseException) -> str:
    """把异常自身与 cause/context 链并成一段可搜索的文字。"""
    parts: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen and len(parts) < 6:
        seen.add(id(current))
        parts.append(f"{type(current).__name__}: {current}")
        current = current.__cause__ or current.__context__
    return " | ".join(parts)


def _looks_like_certificate_failure(exc: BaseException) -> bool:
    text = _exception_text(exc).lower()
    return any(marker in text for marker in _CERT_MARKERS)


def _asset_url(name: str) -> str | None:
    return _OFFICIAL_ASSET_URL.format(name=name) if name in OFFICIAL_WEIGHTS else None


def _looks_like_local_path(weights: str | os.PathLike[str]) -> bool:
    """用户给的是文件路径（而不是官方权重名）。"""
    text = str(weights)
    separators = {os.sep}
    if os.altsep:
        separators.add(os.altsep)
    return any(sep in text for sep in separators)


def model_identity(weights: str | os.PathLike[str]) -> str:
    """草稿里记录模型身份用的字符串。

    官方权重名（yolo11s.pt）原样保留；本地权重用解析后的绝对路径 ——
    两个不同目录下的 best.pt 必须被当成两个模型，否则"换模型覆盖"会漏报。
    """
    text = str(weights)
    if _looks_like_local_path(text):
        return str(Path(text).expanduser().resolve())
    return Path(text).name


def describe_load_failure(
    weights: str | os.PathLike[str],
    exc: BaseException,
    *,
    project_root: str | os.PathLike[str] | None = None,
) -> str:
    """把加载权重时的异常翻译成能照着做的中文提示。

    本地权重与在线下载权重的补救办法不同：本地文件再"下载一次同名官方权重"
    只会把用户带偏，所以按来源分开说。
    """
    root = Path(project_root) if project_root is not None else app_dir()
    name = Path(str(weights)).name or str(weights)
    local = _looks_like_local_path(weights)
    detail = f"{type(exc).__name__}: {exc}"
    if _looks_like_certificate_failure(exc):
        if local:
            return (
                f"加载本地权重 {weights} 失败：{detail}\n\n"
                "错误里带证书/吊销字样，但这是一份本地文件，通常说明文件损坏或与当前"
                " ultralytics 版本不兼容。请确认 .pt 文件完整，或重新下载后点「浏览…」另选一份。"
            )
        url = _asset_url(name)
        download = (
            f"   curl.exe --ssl-no-revoke -L -o {name} {url}\n"
            if url
            else "   从任意能上网的机器把该权重文件下载下来\n"
        )
        return (
            f"加载权重 {weights} 失败：{detail}\n\n"
            "这看起来是下载权重时的证书/吊销检查被拦截（常见于公司代理或证书链不全的网络）。"
            "可以手动下载后直接使用：\n"
            f"1) 下载 {name}（本机可试）：\n"
            f"{download}"
            f"2) 把 {name} 放到项目根目录：{root}\n"
            "3) 或者点界面上的「浏览…」选择本地 .pt 文件，再开始预标注。"
        )
    if local:
        return (
            f"加载本地权重 {weights} 失败：{detail}\n"
            "请确认文件完整、是有效的 .pt，且与当前 ultralytics 版本兼容；"
            "也可以重新下载或点「浏览…」另选一份。"
        )
    return (
        f"加载权重 {weights} 失败：{detail}\n"
        "首次使用需要联网下载预训练权重。若网络受限，可以手动下载后放到项目根目录"
        f"（{root}），或点「浏览…」选择本地 .pt 文件。"
    )


# CUDA 生态的错误不一定带 "cuda" 字样（cublas/cufft 等库会自报家门），
# 运行时回落 CPU 的判定要把这些也算进去。
_CUDA_MARKERS = (
    "cuda",
    "cudnn",
    "cublas",
    "cufft",
    "curand",
    "nvml",
    "device-side assert",
    "no kernel image",
)


def _is_cuda_failure(exc: BaseException) -> bool:
    text = _exception_text(exc).lower()
    return any(marker in text for marker in _CUDA_MARKERS)


def weights_problem(weights: str | os.PathLike[str]) -> str | None:
    """启动前的廉价检查：只碰文件系统，不 import torch。返回错误文案或 None。

    放在模块级，是为了让界面线程不必先造一个 Detector 才能校验路径 ——
    模型实例应当在线程里创建。
    """
    text = str(weights)
    candidate = Path(text).expanduser()
    looks_like_path = os.sep in text or "/" in text
    if looks_like_path and not candidate.is_file():
        return f"权重文件不存在：{candidate}"
    return None


class Detector:
    """一次加载，反复 predict。只能在单线程内使用。"""

    def __init__(
        self,
        weights: str | os.PathLike[str] = DEFAULT_MODEL,
        conf: float = DEFAULT_CONF,
        imgsz: int = DEFAULT_IMGSZ,
        device: str | int | None = "auto",
        iou: float = DEFAULT_IOU,
        max_det: int = DEFAULT_MAX_DET,
    ):
        self.weights = str(weights)
        self.conf = float(conf)
        self.imgsz = int(imgsz)
        self.iou = float(iou)
        self.max_det = int(max_det)
        # 设备在 load() 里根据 CUDA/显存决定；界面上的 auto 不能直接交给 ultralytics，
        # 否则小显存卡会抛 CUDA OOM 而不是回落到 CPU。
        self.device_request = str(device if device is not None else "auto")
        self.device = ""
        self.device_reason = ""
        self.device_fell_back = False
        self._model = None
        self._names: ClassMap | None = None

    # ---------- 加载 ----------
    def load(self) -> "Detector":
        if self._model is not None:
            return self
        ok, torch_error = _torch_probe()
        if not ok:
            # 安装版里给 pip 建议是错的：把真实异常和「重新安装」写清楚，同时留日志。
            from .diagnostics import describe_runtime_failure, write_startup_log

            write_startup_log("导入 torch", torch_error)
            raise ModelUnavailable(describe_runtime_failure("导入 torch", torch_error))

        # 只给路径不给文件名时，尽早报错，别让它去下载一个不存在的文件
        problem = weights_problem(self.weights)
        if problem:
            raise ModelUnavailable(problem)

        cuda_available, total_memory = _probe_cuda()
        choice = choose_device(
            self.device_request,
            cuda_available=cuda_available,
            total_memory_bytes=total_memory,
        )
        self.device = choice.device
        self.device_reason = choice.reason
        self.device_fell_back = choice.fell_back

        try:
            from ultralytics import YOLO
        except Exception as exc:  # pragma: no cover - 环境问题
            raise ModelUnavailable(f"导入 ultralytics 失败：{exc}") from exc

        try:
            # 预置权重名先在本机解析：从任何目录启动、或打包成 exe 后，
            # 只要权重在程序目录旁边就不会去联网下载。
            self._model = YOLO(resolve_weights(self.weights))
        except Exception as exc:  # 覆盖下载失败、权重损坏、版本不兼容
            raise ModelUnavailable(describe_load_failure(self.weights, exc)) from exc

        self._names = ClassMap.from_model_names(getattr(self._model, "names", {}) or {})
        return self

    @property
    def names(self) -> ClassMap:
        if self._names is None:
            raise ModelUnavailable("模型还没加载，先调用 load()。")
        return self._names

    # ---------- 推理 ----------
    def detect(self, image_path: str | os.PathLike[str]) -> tuple[list[Box], int, int]:
        """返回 (框列表, 原图宽, 原图高)；框坐标是原图像素坐标。"""
        if self._model is None:
            self.load()
        try:
            results = self._predict(image_path)
        except Exception as exc:
            # auto 已经替用户选了 GPU，运行时却撞上 OOM / 驱动错误：同一份权重
            # 换 CPU 再试一次。显式指定 GPU 时不替用户降级，让错误如实抛出去。
            if (
                self.device == "cpu"
                or not is_auto(self.device_request)
                or not _is_cuda_failure(exc)
            ):
                raise
            self.device = "cpu"
            self.device_fell_back = True
            self.device_reason = (
                f"GPU 推理失败（{type(exc).__name__}: {exc}），本次已自动回落到 CPU"
            )
            results = self._predict(image_path)
        if not results:
            raise RuntimeError("模型没有返回结果")
        result = results[0]
        height, width = result.orig_shape[:2]
        names = self.names
        boxes: list[Box] = []
        raw = result.boxes
        if raw is not None and len(raw) > 0:
            xyxy = raw.xyxy.tolist()
            confs = raw.conf.tolist()
            classes = raw.cls.tolist()
            for coords, score, cls_id in zip(xyxy, confs, classes):
                cls_int = int(cls_id)
                boxes.append(
                    Box(
                        cls_id=cls_int,
                        name=names.name(cls_int),
                        conf=float(score),
                        xyxy=tuple(float(v) for v in coords[:4]),
                    )
                )
        return boxes, int(width), int(height)

    def _predict(self, image_path: str | os.PathLike[str]):
        return self._model.predict(  # type: ignore[union-attr]
            source=str(image_path),
            conf=self.conf,
            iou=self.iou,
            imgsz=self.imgsz,
            device=self.device,
            max_det=self.max_det,
            verbose=False,
        )

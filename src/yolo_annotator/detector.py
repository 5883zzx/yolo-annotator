"""YOLO11 推理封装。

ultralytics 只在第一次真正加载模型时才 import：单元测试和"只看界面"的场景
不需要背着 torch 的启动成本。
"""

from __future__ import annotations

import os
from pathlib import Path

from .classmap import ClassMap
from .config import (
    DEFAULT_CONF,
    DEFAULT_IMGSZ,
    DEFAULT_IOU,
    DEFAULT_MAX_DET,
    DEFAULT_MODEL,
)
from .models import Box


class ModelUnavailable(RuntimeError):
    """权重拿不到、依赖没装、或 ultralytics 起不来。"""


def _torch_available() -> bool:
    try:
        import torch  # noqa: F401
    except Exception:
        return False
    return True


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
        self.device = _normalize_device(device)
        self._model = None
        self._names: ClassMap | None = None

    # ---------- 加载 ----------
    def validate_weights(self) -> str | None:
        """启动前的廉价检查：只碰文件系统，不 import torch。返回错误文案或 None。"""
        return weights_problem(self.weights)

    def load(self) -> "Detector":
        if self._model is not None:
            return self
        if not _torch_available():
            raise ModelUnavailable(
                "没有找到 torch。请先激活虚拟环境并安装依赖：pip install -r requirements.txt"
            )

        # 只给路径不给文件名时，尽早报错，别让它去下载一个不存在的文件
        candidate = Path(self.weights).expanduser()
        looks_like_path = os.sep in self.weights or "/" in self.weights
        if looks_like_path and not candidate.is_file():
            raise ModelUnavailable(f"权重文件不存在：{candidate}")

        try:
            from ultralytics import YOLO
        except Exception as exc:  # pragma: no cover - 环境问题
            raise ModelUnavailable(f"导入 ultralytics 失败：{exc}") from exc

        try:
            self._model = YOLO(self.weights)
        except Exception as exc:  # 覆盖下载失败、权重损坏、版本不兼容
            raise ModelUnavailable(
                f"加载权重 {self.weights} 失败：{exc}\n"
                "如果是首次使用，需要联网下载预训练权重；也可以点“浏览”选择本地的 .pt 文件。"
            ) from exc

        self._names = ClassMap.from_model_names(getattr(self._model, "names", {}) or {})
        return self

    @property
    def names(self) -> ClassMap:
        if self._names is None:
            raise ModelUnavailable("模型还没加载，先调用 load()。")
        return self._names

    @property
    def display_name(self) -> str:
        return Path(self.weights).name

    # ---------- 推理 ----------
    def detect(self, image_path: str | os.PathLike[str]) -> tuple[list[Box], int, int]:
        """返回 (框列表, 原图宽, 原图高)；框坐标是原图像素坐标。"""
        if self._model is None:
            self.load()
        results = self._model.predict(  # type: ignore[union-attr]
            source=str(image_path),
            conf=self.conf,
            iou=self.iou,
            imgsz=self.imgsz,
            device=self.device,
            max_det=self.max_det,
            verbose=False,
        )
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


def _normalize_device(device: str | int | None):
    if device is None:
        return None
    text = str(device).strip().lower()
    if text in ("", "auto", "none"):
        return None  # 交给 ultralytics 自己挑（有 CUDA 就用）
    if text == "cpu":
        return "cpu"
    if text.isdigit():
        return int(text)
    return text

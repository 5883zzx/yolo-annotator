"""全局常量与默认值。"""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "yolo-annotator"

# 导入支持的图片后缀（比较时统一小写）
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png")

# 官方预训练权重（用于首次下载失败时给出下载地址）；界面下拉只放常用的三个
OFFICIAL_WEIGHTS = (
    "yolo11n.pt",
    "yolo11s.pt",
    "yolo11m.pt",
    "yolo11l.pt",
    "yolo11x.pt",
)
MODEL_PRESETS = OFFICIAL_WEIGHTS[:3]
DEFAULT_MODEL = "yolo11s.pt"

# 推理预设
DEFAULT_CONF = 0.25
DEFAULT_IOU = 0.45
DEFAULT_IMGSZ = 640
IMGSZ_CHOICES = (640, 960)
DEFAULT_MAX_DET = 300
DEVICE_CHOICES = ("auto", "cpu", "0")

# 数据落盘（相对图片目录）
ANNOTATOR_DIRNAME = ".annotator"
DRAFT_FILENAME = "drafts.json"
LABELS_DIRNAME = "labels"

# 批量预标注时每处理多少张把草稿刷盘一次
DRAFT_FLUSH_EVERY = 10


def local_app_data_dir() -> Path:
    """图片目录不可写时的回落根目录。"""
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME")
    if base:
        return Path(base) / APP_NAME
    return Path.home() / ("." + APP_NAME)

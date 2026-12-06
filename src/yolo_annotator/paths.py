"""输出位置解析：labels/、草稿文件，以及只读目录的回落。

约定（Q2=A）：
    图片目录/labels/<同名>.txt          导出给训练用
    图片目录/.annotator/drafts.json     草稿，唯一事实来源

图片目录不可写（只读盘、网络盘、权限不足）时，两者一起回落到
%LOCALAPPDATA%/yolo-annotator/<图片目录哈希>/，并在目录里留下 source.txt
写明原始图片目录，方便人肉排查。
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from .config import (
    ANNOTATOR_DIRNAME,
    DRAFT_FILENAME,
    LABELS_DIRNAME,
    local_app_data_dir,
)


@dataclass(frozen=True)
class AnnotationPaths:
    """一个图片目录对应的全部输出位置。"""

    image_dir: Path
    root: Path
    labels_dir: Path
    draft_file: Path
    fell_back: bool = False

    def label_file(self, image_path: Path) -> Path:
        return self.labels_dir / (image_path.stem + ".txt")

    def rel_of(self, image_path: Path) -> str:
        return image_path.relative_to(self.image_dir).as_posix()


def _is_writable(path: Path) -> bool:
    """真的写一个文件再删掉，避免 os.access 在 Windows 上的假阳性。"""
    probe = path / ".write-probe"
    try:
        probe.write_bytes(b"ok")
        probe.unlink()
        return True
    except OSError:
        return False


def _dir_key(image_dir: Path) -> str:
    raw = str(image_dir.resolve()).lower().encode("utf-8", "replace")
    return hashlib.sha1(raw).hexdigest()[:12]


def resolve(image_dir: Path) -> AnnotationPaths:
    """解析输出位置；必要时回落到 LOCALAPPDATA。"""
    image_dir = Path(image_dir)
    annotator_dir = image_dir / ANNOTATOR_DIRNAME
    try:
        annotator_dir.mkdir(parents=True, exist_ok=True)
        writable = _is_writable(annotator_dir)
    except OSError:
        writable = False

    if writable:
        return AnnotationPaths(
            image_dir=image_dir,
            root=image_dir,
            labels_dir=image_dir / LABELS_DIRNAME,
            draft_file=annotator_dir / DRAFT_FILENAME,
            fell_back=False,
        )

    root = local_app_data_dir() / _dir_key(image_dir)
    (root / ANNOTATOR_DIRNAME).mkdir(parents=True, exist_ok=True)
    try:
        (root / "source.txt").write_text(str(image_dir.resolve()), encoding="utf-8")
    except OSError:
        pass
    return AnnotationPaths(
        image_dir=image_dir,
        root=root,
        labels_dir=root / LABELS_DIRNAME,
        draft_file=root / ANNOTATOR_DIRNAME / DRAFT_FILENAME,
        fell_back=True,
    )


def list_images(image_dir: Path, suffixes=(".jpg", ".jpeg", ".png")) -> list[Path]:
    """列出目录顶层的图片，按文件名自然排序。"""
    from .config import IMAGE_SUFFIXES

    image_dir = Path(image_dir)
    if not image_dir.is_dir():
        return []
    wanted = tuple(s.lower() for s in (suffixes or IMAGE_SUFFIXES))
    items = [p for p in image_dir.iterdir() if p.is_file() and p.suffix.lower() in wanted]
    return sorted(items, key=lambda p: _natural_key(p.name))


def _natural_key(name: str):
    import re

    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]

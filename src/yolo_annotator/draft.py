"""草稿：预标注结果的唯一事实来源。

一份 JSON 记整个图片目录，逐图一条；写盘用"临时文件 + os.replace"，
进程被杀或断电都不会留下半个文件。读取遇到坏文件时先备份成 .bak，
再从空草稿开始，绝不因为一份坏草稿让人丢掉整个目录的进度。
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .models import Box, ImageEntry

DRAFT_VERSION = 1


class DraftStore:
    def __init__(self, path: Path, images: dict[str, ImageEntry] | None = None):
        self.path = Path(path)
        self.images: dict[str, ImageEntry] = images or {}

    # ---------- 读写 ----------
    @classmethod
    def load(cls, path: Path) -> "DraftStore":
        path = Path(path)
        if not path.exists():
            return cls(path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            backup = path.with_name(path.name + f".bak-{int(time.time())}")
            try:
                path.replace(backup)
            except OSError:
                pass
            return cls(path)
        images: dict[str, ImageEntry] = {}
        for rel, data in (raw.get("images") or {}).items():
            try:
                images[rel] = ImageEntry.from_dict(rel, data)
            except (KeyError, TypeError, ValueError):
                continue
        return cls(path, images)

    def save(self) -> None:
        payload = {
            "version": DRAFT_VERSION,
            "images": {rel: entry.to_dict() for rel, entry in sorted(self.images.items())},
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        text = json.dumps(payload, ensure_ascii=False, indent=1)
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.path)

    # ---------- 查询 ----------
    def get(self, rel: str) -> ImageEntry | None:
        return self.images.get(rel)

    def boxes(self, rel: str) -> list[Box]:
        entry = self.images.get(rel)
        return list(entry.boxes) if entry else []

    def is_edited(self, rel: str) -> bool:
        entry = self.images.get(rel)
        return bool(entry and entry.edited)

    # ---------- 写入 ----------
    def set_prediction(
        self,
        rel: str,
        boxes: list[Box],
        width: int,
        height: int,
        model: str,
        conf: float,
        imgsz: int,
    ) -> ImageEntry:
        entry = self.images.get(rel) or ImageEntry(rel=rel)
        entry.boxes = list(boxes)
        entry.width = int(width)
        entry.height = int(height)
        entry.model = model
        entry.conf = float(conf)
        entry.imgsz = int(imgsz)
        entry.edited = False
        entry.saved = False
        self.images[rel] = entry
        return entry

    def set_boxes(self, rel: str, boxes: list[Box], width: int = 0, height: int = 0) -> ImageEntry:
        entry = self.images.get(rel) or ImageEntry(rel=rel)
        entry.boxes = list(boxes)
        if width:
            entry.width = int(width)
        if height:
            entry.height = int(height)
        self.images[rel] = entry
        return entry

    def mark_edited(self, rel: str) -> None:
        entry = self.images.get(rel)
        if entry is None:
            entry = ImageEntry(rel=rel)
            self.images[rel] = entry
        entry.edited = True
        entry.saved = False

    def mark_saved(self, rel: str) -> None:
        entry = self.images.get(rel)
        if entry is None:
            entry = ImageEntry(rel=rel)
            self.images[rel] = entry
        entry.saved = True

    def remove(self, rel: str) -> None:
        self.images.pop(rel, None)

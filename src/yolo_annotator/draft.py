"""草稿：预标注结果的唯一事实来源。

一份 JSON 记整个图片目录，逐图一条；写盘用"临时文件 + os.replace"，
进程被杀或断电都不会留下半个文件。读取遇到坏文件时先备份成带时间戳的 .bak，
再从空草稿开始，绝不因为一份坏草稿让人丢掉整个目录的进度。

"坏"不止是 JSON 语法错：手改、格式迁移、半截写入都可能留下能解析但形状
不对的内容。这里把三种情况一视同仁 —— 整个文件不像草稿就备份并从空开始，
个别记录读不出来就丢掉那几条并计数，两种情况都会记进 `recovered`，
让界面能如实交代，而不是静默清空。
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from .models import Box, ImageEntry

DRAFT_VERSION = 1


@dataclass(frozen=True)
class DraftRecovery:
    """一次"草稿自救"的现场：备份去哪了、丢了几条记录。"""

    backup: Path | None = None
    dropped_entries: int = 0

    def describe(self) -> str:
        """给人看的一句话；界面直接拿去显示。"""
        parts: list[str] = []
        if self.backup is not None:
            parts.append(f"草稿损坏，原文件已备份为 {self.backup.name}，已从空草稿继续")
        if self.dropped_entries:
            parts.append(f"草稿里有 {self.dropped_entries} 条记录读不出来，已跳过")
        return "；".join(parts)


def _backup_path(path: Path) -> Path:
    """带可读时间戳的备份名；同一秒里再坏一次也不覆盖上一份。"""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    candidate = path.with_name(f"{path.name}.bak-{stamp}")
    counter = 2
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.bak-{stamp}-{counter}")
        counter += 1
    return candidate


class DraftStore:
    def __init__(
        self,
        path: Path,
        images: dict[str, ImageEntry] | None = None,
        recovered: DraftRecovery | None = None,
    ):
        self.path = Path(path)
        self.images: dict[str, ImageEntry] = images or {}
        self.recovered = recovered

    # ---------- 读写 ----------
    @classmethod
    def load(cls, path: Path) -> "DraftStore":
        path = Path(path)
        if not path.exists():
            return cls(path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls._from_broken_file(path)
        if not isinstance(raw, dict):
            return cls._from_broken_file(path)
        records = raw.get("images") or {}
        if not isinstance(records, dict):
            return cls._from_broken_file(path)

        images: dict[str, ImageEntry] = {}
        dropped = 0
        for rel, data in records.items():
            try:
                images[str(rel)] = ImageEntry.from_dict(str(rel), data)
            except (AttributeError, KeyError, IndexError, TypeError, ValueError):
                # 单条记录坏掉不该让整批进度和界面陪葬；只吞"数据形状不对"
                # 这一类异常，系统级错误（内存、中断）仍然往上抛。
                dropped += 1
        recovery = DraftRecovery(dropped_entries=dropped) if dropped else None
        return cls(path, images, recovery)

    @classmethod
    def _from_broken_file(cls, path: Path) -> "DraftStore":
        """整份草稿不像草稿：备份（尽力而为）后从空草稿继续。"""
        backup = _backup_path(path)
        try:
            path.replace(backup)
        except OSError:
            backup = None
        return cls(path, recovered=DraftRecovery(backup=backup))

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

"""草稿：预标注结果的唯一事实来源。

一份 JSON 记整个图片目录，逐图一条；写盘用"临时文件 + os.replace"，
进程被杀或断电都不会留下半个文件。读取遇到坏文件时先备份成带时间戳的 .bak，
再从空草稿开始，绝不因为一份坏草稿让人丢掉整个目录的进度。

"坏"有三种，别混为一谈：
- 整份文件不像草稿（语法错、手改成数组、images 不是对象）→ 备份后从空草稿继续
- 个别记录读不出来（值不是对象、字段类型不对、坐标不足四个数）→ 只丢那几条，
  其余照用，并且同样备份原文件 —— 丢掉的那几条还在备份里
- 文件根本打不开（被占用、没权限）→ 这不叫损坏，别把可能还好的文件搬走，
  如实报"打不开"，原文件原地不动

每种情况都记进 `recovery`，界面据此如实交代。静默清空和崩溃一样糟。
"""

from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .fsutil import atomic_write_text
from .models import Box, ImageEntry

DRAFT_VERSION = 1


class RecoveryReason(str, Enum):
    """草稿为什么需要自救。"""

    BROKEN_FILE = "broken_file"   # 整份文件不像草稿
    BAD_ENTRIES = "bad_entries"   # 个别记录读不出来
    UNREADABLE = "unreadable"     # 读文件本身失败：占用、权限


@dataclass(frozen=True)
class DraftRecovery:
    """一次草稿自救的现场：为什么自救、备份落在哪、丢了几条。"""

    reason: RecoveryReason
    backup: Path | None = None
    dropped_entries: int = 0

    def describe(self) -> str:
        """给人看的一句话；界面直接拿去显示。"""
        if self.reason is RecoveryReason.UNREADABLE:
            return "草稿这次打不开（可能被占用或没有权限），本次从空草稿开始，原文件没有动"
        if self.reason is RecoveryReason.BROKEN_FILE:
            note = self._backup_note("没能备份，原文件保持不动")
            return f"草稿损坏，{note}，已从空草稿继续"
        if self.reason is RecoveryReason.BAD_ENTRIES:
            note = self._backup_note("没能备份，原文件保持不动")
            return f"草稿里有 {self.dropped_entries} 条记录读不出来，已跳过（{note}）"
        raise ValueError(f"未知的草稿自救原因：{self.reason!r}")

    def _backup_note(self, when_missing: str) -> str:
        """备份落在哪；没备份成就把给定的实话原样说出来。"""
        if self.backup is not None:
            return f"原文件已备份为 {self.backup.name}"
        return when_missing


def _backup_path(path: Path, stamp: str | None = None) -> Path:
    """带可读时间戳的备份名；同一秒里再坏一次也不覆盖上一份。"""
    stamp = stamp or time.strftime("%Y%m%d-%H%M%S")
    candidate = path.with_name(f"{path.name}.bak-{stamp}")
    counter = 2
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.bak-{stamp}-{counter}")
        counter += 1
    return candidate


def _backup_copy(path: Path) -> Path | None:
    """复制一份原文件当证据。失败返回 None —— 宁可不搬，也不能没有证据就覆盖。"""
    backup = _backup_path(path)
    try:
        shutil.copyfile(path, backup)
    except OSError:
        return None
    return backup


class DraftStore:
    def __init__(
        self,
        path: Path,
        images: dict[str, ImageEntry] | None = None,
        recovery: DraftRecovery | None = None,
    ):
        self.path = Path(path)
        self.images: dict[str, ImageEntry] = images or {}
        self.recovery = recovery

    # ---------- 读写 ----------
    @classmethod
    def load(cls, path: Path) -> "DraftStore":
        path = Path(path)
        if not path.exists():
            return cls(path)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return cls(path, recovery=DraftRecovery(RecoveryReason.UNREADABLE))
        except UnicodeDecodeError:
            return cls._from_broken_file(path)
        try:
            raw = json.loads(text)
        except ValueError:
            return cls._from_broken_file(path)
        if not isinstance(raw, dict):
            return cls._from_broken_file(path)

        records = cls._image_records(raw)
        if records is None:
            return cls._from_broken_file(path)

        images: dict[str, ImageEntry] = {}
        dropped = 0
        for rel, data in records.items():
            try:
                images[str(rel)] = ImageEntry.from_dict(str(rel), data)
            except (AttributeError, KeyError, OverflowError, TypeError, ValueError):
                # 单条记录坏掉不该让整批进度和界面陪葬；只吞"数据形状不对"
                # 这一类异常，系统级错误（内存、中断）仍然往上抛。
                dropped += 1
        if not dropped:
            return cls(path, images)

        # 丢掉的那几条也要留下证据，否则下次 save 就把它们永久覆盖了
        return cls(
            path,
            images,
            DraftRecovery(RecoveryReason.BAD_ENTRIES, _backup_copy(path), dropped),
        )

    @staticmethod
    def _image_records(raw: dict) -> dict | None:
        """取出逐图记录。返回 None 表示形状坏到没法用，交给坏文件流程。

        没有 images 字段（或为 null）就当空草稿：里面没有任何一条记录，
        备份它并不会救回什么，说成"损坏"反而误导人。
        """
        if "images" not in raw or raw["images"] is None:
            return {}
        records = raw["images"]
        return records if isinstance(records, dict) else None

    @classmethod
    def _from_broken_file(cls, path: Path) -> "DraftStore":
        """整份草稿不像草稿：备份（尽力而为）后从空草稿继续。"""
        backup = _backup_copy(path)
        if backup is not None:
            # 证据已经在备份里，把坏文件挪开，免得每次打开都再"自救"一遍
            try:
                path.unlink()
            except OSError:
                pass
        return cls(path, recovery=DraftRecovery(RecoveryReason.BROKEN_FILE, backup))

    def save(self) -> None:
        payload = {
            "version": DRAFT_VERSION,
            "images": {rel: entry.to_dict() for rel, entry in sorted(self.images.items())},
        }
        atomic_write_text(self.path, json.dumps(payload, ensure_ascii=False, indent=1))
    # ---------- 查询 ----------
    def get(self, rel: str) -> ImageEntry | None:
        return self.images.get(rel)

    def boxes(self, rel: str) -> list[Box]:
        entry = self.images.get(rel)
        return list(entry.boxes) if entry else []

    def is_edited(self, rel: str) -> bool:
        entry = self.images.get(rel)
        return bool(entry and entry.edited)

    def model_of(self, rel: str) -> str:
        """这张图上一次预标注用的模型身份；没有记录返回空串。"""
        entry = self.images.get(rel)
        return entry.model if entry is not None else ""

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
        if entry.model and model and entry.model != model:
            # 在覆盖前留一份旧模型，重跑后仍能看出这张图被新模型换过
            entry.prev_model = entry.model
            entry.prev_conf = entry.conf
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

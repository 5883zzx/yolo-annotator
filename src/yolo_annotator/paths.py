"""输出位置解析：labels/、草稿文件，以及只读目录的回落。

约定（Q2=A）：
    图片目录/labels/<同名>.txt          导出给训练用
    图片目录/.annotator/drafts.json     草稿，唯一事实来源

图片目录不可写（只读盘、网络盘、权限不足）时，两者一起回落到
%LOCALAPPDATA%/yolo-annotator/<图片目录哈希>/，并在目录里留下 source.txt
写明原始图片目录，方便人肉排查。

回落不是"从零开始"：图片目录下原有的草稿会先搬进回落目录，原有的 txt
仍然算数（见 existing_label_file / has_label），否则一次只读打开就会
把上一轮审核成果显示成"待预标注"，等于静默丢进度。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from pathlib import Path

from .config import (
    ANNOTATOR_DIRNAME,
    DRAFT_FILENAME,
    LABELS_DIRNAME,
    local_app_data_dir,
)
from .fsutil import atomic_write_text

SOURCE_FILENAME = "source.txt"


@dataclass(frozen=True)
class AnnotationPaths:
    """一个图片目录对应的全部输出位置。"""

    image_dir: Path
    root: Path
    labels_dir: Path
    draft_file: Path
    fell_back: bool = False
    # 回落时图片目录下原有产出的位置：那边只读，但已有 txt / 草稿仍然可读。
    source_labels_dir: Path | None = None
    source_draft_file: Path | None = None
    # 回落时没能把上一轮草稿搬进来：界面必须说出来，不能假装是从旧状态开始。
    adopt_failed: bool = False

    def label_file(self, image_path: Path) -> Path:
        """这条标注现在应该写到哪。"""
        return self.labels_dir / _label_name(image_path)

    def label_candidates(self, image_path: Path) -> list[Path]:
        """能回答"这张图有没有标注"的所有位置，当前写入位置排第一。"""
        candidates = [self.label_file(image_path)]
        if self.fell_back and self.source_labels_dir is not None:
            candidate = self.source_labels_dir / _label_name(image_path)
            if candidate != candidates[0]:
                candidates.append(candidate)
        return candidates

    def existing_label_file(self, image_path: Path) -> Path | None:
        """返回实际存在的标注文件；没有就返回 None。"""
        for candidate in self.label_candidates(image_path):
            if candidate.exists():
                return candidate
        return None

    def has_label(self, image_path: Path) -> bool:
        return self.existing_label_file(image_path) is not None

    def rel_of(self, image_path: Path) -> str:
        return image_path.relative_to(self.image_dir).as_posix()

    def is_writable(self) -> bool:
        """当前草稿位置还能不能写；用来把"目录变只读"和别的失败区分开。"""
        return _is_writable(self.draft_file.parent)

    def describe_output(self) -> str:
        """给人看的落点说明，状态栏直接拿去显示。"""
        if self.fell_back:
            return f"图片目录不可写，标注与草稿已回落到 {self.root}"
        return f"标注与草稿写在 {self.root}"


def _label_name(image_path: Path) -> str:
    return image_path.stem + ".txt"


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


def _write_source(root: Path, image_dir: Path) -> None:
    """留下"这些标注属于哪个原始目录"的线索；写不进去也不影响标注本身。"""
    try:
        (root / SOURCE_FILENAME).write_text(str(image_dir.resolve()), encoding="utf-8")
    except OSError:
        pass


def _adopt_source_draft(paths: AnnotationPaths) -> bool:
    """把图片目录里比回落草稿更新的一份搬进来；返回 False 表示搬失败。

    两边都有草稿时取较新的：回落目录可能是更早一次只读会话留下的工作区，
    而图片目录里的草稿可能是后来目录恢复可写时写的，不能一律让旧的赢。
    搬失败不能装没事，界面要据此说明"本轮可能从旧状态开始"。
    """
    source = paths.source_draft_file
    if source is None or not source.is_file():
        return True
    target = paths.draft_file
    try:
        if target.is_file() and target.stat().st_mtime >= source.stat().st_mtime:
            return True
        atomic_write_text(target, source.read_text(encoding="utf-8"))
    except OSError:
        return False
    return True


def _fallback_paths(
    image_dir: Path,
    *,
    source_labels_dir: Path | None = None,
    source_draft_file: Path | None = None,
) -> AnnotationPaths:
    image_dir = Path(image_dir)
    root = local_app_data_dir() / _dir_key(image_dir)
    (root / ANNOTATOR_DIRNAME).mkdir(parents=True, exist_ok=True)
    _write_source(root, image_dir)
    return AnnotationPaths(
        image_dir=image_dir,
        root=root,
        labels_dir=root / LABELS_DIRNAME,
        draft_file=root / ANNOTATOR_DIRNAME / DRAFT_FILENAME,
        fell_back=True,
        source_labels_dir=(
            image_dir / LABELS_DIRNAME if source_labels_dir is None else source_labels_dir
        ),
        source_draft_file=(
            image_dir / ANNOTATOR_DIRNAME / DRAFT_FILENAME
            if source_draft_file is None
            else source_draft_file
        ),
    )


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
            source_labels_dir=image_dir / LABELS_DIRNAME,
            source_draft_file=annotator_dir / DRAFT_FILENAME,
        )

    fallback = _fallback_paths(image_dir)
    if not _adopt_source_draft(fallback):
        fallback = replace(fallback, adopt_failed=True)
    return fallback


def fallback_for(paths: AnnotationPaths) -> AnnotationPaths:
    """把一次已经打开的会话切到回落位置；已经是回落就原样返回。

    切换时会把图片目录的既有产出登记成只读来源，并把旧草稿搬进回落目录，
    这样"目录写到一半变只读"不会表现为丢框或状态归零。
    """
    if paths.fell_back:
        return paths
    fallback = _fallback_paths(
        paths.image_dir,
        source_labels_dir=paths.labels_dir,
        source_draft_file=paths.draft_file,
    )
    if not _adopt_source_draft(fallback):
        fallback = replace(fallback, adopt_failed=True)
    return fallback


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

"""磁盘写入的公共小工具。

「整体写一个文件」在本仓有两个调用点（草稿保存、回落时搬草稿），
都必须是"临时文件 + fsync + os.replace"：进程被杀或断电都不会留下半截。
放一处，避免两份实现慢慢走样。
"""

from __future__ import annotations

import os
from pathlib import Path


def atomic_write_text(path: Path, text: str) -> None:
    """把 text 整体写到 path：先写同目录临时文件，落盘后一次性替换。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise

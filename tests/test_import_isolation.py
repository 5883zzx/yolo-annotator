from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_batch_executor_and_detector_import_without_qt_or_torch():
    """批量执行体与 detector 模块本身不拖 Qt/torch 进来：模型只在工作线程 load() 时才导入。"""
    root = Path(__file__).resolve().parents[1]
    code = (
        "import sys; "
        "import yolo_annotator.pipeline; "
        "import yolo_annotator.detector; "
        "assert 'PySide6' not in sys.modules, 'PySide6 imported'; "
        "assert 'torch' not in sys.modules, 'torch imported'"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(root / "src"), env.get("PYTHONPATH", "")) if part
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
    )
    assert result.returncode == 0, result.stderr

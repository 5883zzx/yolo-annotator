"""启动脚本：python app.py

不用先 pip install 本项目：把 src/ 加进 sys.path 就够了。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from yolo_annotator.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())

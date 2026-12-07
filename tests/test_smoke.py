"""--smoke 离屏驱动的纯逻辑契约（#33）。

真实 exe 的端到端断言在 verify.ps1；这里只固定不依赖 Qt/torch 的部分：
命令行参数、txt 行数统计与结果 JSON 的落盘。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from yolo_annotator import smoke


def test_parse_args_reads_images_and_result(tmp_path: Path):
    options = smoke.parse_args(
        ["--smoke", str(tmp_path / "images"), str(tmp_path / "out.json")]
    )

    assert options.images_dir == tmp_path / "images"
    assert options.result_path == tmp_path / "out.json"
    assert options.model == ""
    assert options.timeout_seconds == 600.0


def test_parse_args_reads_model_and_timeout(tmp_path: Path):
    options = smoke.parse_args(
        [
            "--smoke",
            "images",
            "out.json",
            "--model",
            "yolo11n.pt",
            "--timeout-seconds",
            "42.5",
        ]
    )

    assert options.model == "yolo11n.pt"
    assert options.timeout_seconds == 42.5


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--smoke"],
        ["--smoke", "only-images"],
        ["--smoke", "images", "out.json", "--timeout-seconds", "0"],
        ["--smoke", "images", "out.json", "--timeout-seconds", "not-a-number"],
        ["--smoke", "images", "out.json", "--unknown", "x"],
    ],
)
def test_parse_args_rejects_bad_input(argv):
    with pytest.raises(smoke.SmokeUsageError):
        smoke.parse_args(argv)


def test_count_label_lines_distinguishes_missing_empty_and_content(tmp_path: Path):
    missing = tmp_path / "missing.txt"
    empty = tmp_path / "empty.txt"
    content = tmp_path / "labels.txt"

    empty.write_text("", encoding="utf-8")
    content.write_text("0 0.5 0.5 0.1 0.1\n1 0.2 0.3 0.4 0.5\n\n", encoding="utf-8")

    assert smoke.count_label_lines(missing) is None
    assert smoke.count_label_lines(empty) == 0
    assert smoke.count_label_lines(content) == 2


def test_write_result_creates_parent_and_roundtrips(tmp_path: Path):
    result_path = tmp_path / "nested" / "smoke-result.json"

    smoke.write_result(result_path, {"images": [], "fatal": ""})

    assert json.loads(result_path.read_text(encoding="utf-8")) == {
        "images": [],
        "fatal": "",
    }


def test_image_row_keeps_preannotation_count_and_label_lines(tmp_path: Path):
    label = tmp_path / "labels" / "01-街景.txt"
    label.parent.mkdir()
    label.write_text("0 0.1 0.1 0.1 0.1\n0 0.2 0.2 0.2 0.2\n", encoding="utf-8")

    row = smoke.image_row(
        name="01-街景.jpg",
        boxes=2,
        pre_state="predicted",
        saved=True,
        label_file=label,
        state="saved",
        error=None,
    )

    assert row == {
        "name": "01-街景.jpg",
        "boxes": 2,
        "preState": "predicted",
        "saved": True,
        "labelFile": str(label),
        "txtLines": 2,
        "state": "saved",
        "error": None,
    }

# -*- coding: utf-8 -*-
"""--acceptance-probe 的纯逻辑契约（#35）。

A–C 里有两项靠人眼看不算数：C2「三个权重都从安装目录离线加载」和 C3「示例
预标注后保存的 txt 行数等于那张图实际的框数」。探针用程序自己的 Detector 与
主窗口去做这两件事，把结论写成 JSON 事实；accept.ps1 再拿文件系统交叉核对。

这里只固定不依赖 torch 的部分：命令行解析、下载开关的还原、事实文件读写与
离线判定的口径。真实推理由 accept.ps1 驱动安装后的 exe 跑。
"""

from __future__ import annotations

import pytest

from yolo_annotator import acceptance

ROOT = pytest.importorskip("pathlib").Path(__file__).resolve().parents[1]


def test_parse_args_reads_probe_options(tmp_path):
    options = acceptance.parse_args(
        [
            "--acceptance-probe",
            "weights",
            "--acceptance-facts",
            str(tmp_path / "facts.json"),
            "--acceptance-images",
            str(tmp_path / "images"),
            "--acceptance-model",
            "yolo11n.pt",
            "--timeout-seconds",
            "120",
        ]
    )

    assert options.probe == "weights"
    assert options.facts_path == tmp_path / "facts.json"
    assert options.images_dir == tmp_path / "images"
    assert options.model == "yolo11n.pt"
    assert options.timeout_seconds == 120.0


@pytest.mark.parametrize(
    "argv",
    [
        ["--acceptance-probe"],
        ["--acceptance-probe", "nonsense"],
        ["--acceptance-probe", "weights"],
        ["--acceptance-probe", "weights", "--acceptance-facts", "f.json", "--timeout-seconds", "0"],
        ["--acceptance-probe", "weights", "--acceptance-facts", "f.json", "--unknown", "x"],
    ],
)
def test_parse_args_rejects_bad_input(argv):
    with pytest.raises(acceptance.ProbeUsageError):
        acceptance.parse_args(argv)


class _FakeSettings:
    def __init__(self, *, assets: bool):
        self.assets = assets
        self.datasets_dir = "/home/user/datasets"
        self.sync = True


def test_weight_download_switch_is_off_and_restored():
    """探针期间只关 download，用完原样还原。

    C2 要证明的是"安装目录里的权重能离线加载"，不是"关掉下载后恰好能用"：
    探针跑完把 ultralytics 的全局设置改回原值，用户下次正常启动不受影响。
    同一个 settings 文件里的数据目录/HUB 开关不能被动到。
    """
    settings = _FakeSettings(assets=True)
    with acceptance.weight_download_disabled(settings):
        assert settings.assets is False
        assert settings.datasets_dir == "/home/user/datasets"
        assert settings.sync is True
    assert settings.assets is True
    assert settings.datasets_dir == "/home/user/datasets"
    assert settings.sync is True


def test_weight_download_switch_restored_on_error():
    settings = _FakeSettings(assets=True)
    with pytest.raises(RuntimeError):
        with acceptance.weight_download_disabled(settings):
            raise RuntimeError("boom")
    assert settings.assets is True


def test_facts_roundtrip_keeps_chinese_and_newlines(tmp_path):
    facts = tmp_path / "facts" / "demo.json"
    acceptance.write_fact(facts, "C2", "weights", {"notes": "输出（回落）：C:\\Users\\zzx"})
    acceptance.write_fact(facts, "C3", "images", "line one\n中文 路径\tend")

    records = acceptance.read_facts(facts)

    assert [r["check"] for r in records] == ["C2", "C3"]
    assert records[0]["key"] == "weights"
    assert records[0]["value"]["notes"].startswith("输出（回落）")
    assert records[1]["value"] == "line one\n中文 路径\tend"


def test_facts_reader_rejects_a_foreign_schema(tmp_path):
    facts = tmp_path / "facts.json"
    facts.write_text('{"schema":999,"records":[]}', encoding="utf-8")

    with pytest.raises(acceptance.FactsError):
        acceptance.read_facts(facts)


def test_weight_offline_verdict():
    """离线加载的判定：加载过 + 没开过下载 + 解析到程序目录（或显式本地路径）。"""

    class Loaded:
        device = "cpu"
        device_fell_back = False

    info = acceptance.weight_result(
        Loaded(),
        requested="yolo11n.pt",
        resolved=str(ROOT / "yolo11n.pt"),
        app_dir=ROOT,
        downloads_attempted=False,
    )

    assert info["ok"] is True
    assert info["offline"] is True
    assert info["inAppDir"] is True
    assert info["requestedByPath"] is False


def test_weight_offline_verdict_fails_when_it_downloaded():
    class Loaded:
        device = "cpu"
        device_fell_back = False

    info = acceptance.weight_result(
        Loaded(),
        requested="yolo11n.pt",
        resolved="yolo11n.pt",
        app_dir=ROOT,
        downloads_attempted=True,
    )

    assert info["ok"] is False
    assert info["offline"] is False


def test_box_rows_compare_txt_lines_with_box_count():
    rows = [
        {"name": "01-街景.jpg", "boxes": 7, "saved": True, "txtLines": 7, "error": None},
        {"name": "02-街景.jpg", "boxes": 3, "saved": True, "txtLines": 2, "error": None},
        {"name": "03-空白.png", "boxes": 0, "saved": False, "txtLines": None, "error": "skip"},
    ]

    verdict = acceptance.judge_sample_rows(rows)

    assert verdict["ok"] is False
    assert verdict["totalBoxes"] == 10
    assert any("02-街景.jpg" in reason for reason in verdict["reasons"])
    assert any("03-空白.png" in reason for reason in verdict["reasons"])


def test_box_rows_pass_when_every_row_saves_what_it_detected():
    rows = [
        {"name": "01-街景.jpg", "boxes": 7, "saved": True, "txtLines": 7, "error": None},
        {"name": "02-街景.jpg", "boxes": 3, "saved": True, "txtLines": 3, "error": None},
        {"name": "03-空白.png", "boxes": 0, "saved": True, "txtLines": 0, "error": None},
    ]

    verdict = acceptance.judge_sample_rows(rows)

    assert verdict["ok"] is True
    assert verdict["totalBoxes"] == 10
    assert verdict["reasons"] == []


def test_probe_entry_is_wired_into_app_main():
    app = (ROOT / "src" / "yolo_annotator" / "app.py").read_text(encoding="utf-8")
    assert "--acceptance-probe" in app
    assert acceptance.PROBE_FLAG == "--acceptance-probe"


def test_pyinstaller_spec_bundles_the_probe_module():
    spec = (ROOT / "yolo-annotator.spec").read_text(encoding="utf-8")
    assert "yolo_annotator.acceptance" in spec
    assert "yolo_annotator.smoke" in spec

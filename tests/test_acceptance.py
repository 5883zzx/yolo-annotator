# -*- coding: utf-8 -*-
"""A–C 验收工具（#35）的机器可读契约。

清单 docs/installer/clean-machine-acceptance.md 是 A–F 编号与阻断判定的唯一来源；
工具只自动化 A/B/C，D–F 留人工。这个文件挡两类会悄悄漂掉的东西：

1. 编号漂移：清单加了项、工具没跟上（或反过来），这里红。
2. 口径漂移：工具自己的阈值与判定（体积 197–241 MB、C5 的 60 秒）必须和清单
   写的数字一致；写死两份就会有一天对不上，而结果表看起来还是"通过"。
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKLIST = ROOT / "docs" / "installer" / "clean-machine-acceptance.md"
TOOL = ROOT / "installer" / "acceptance"

# §5 结果记录表里的全部行（G 归 #36，不在清单 §5）。
ALL_IDS = [
    "A1", "A2", "A3",
    "B1", "B2", "B3", "B4", "B5",
    "C1", "C2", "C3", "C4", "C5",
    "D1", "D2", "D3", "D4", "D5",
    "E1", "E2", "E3", "E4", "E5", "E6",
    "F1", "F2", "F3", "F4", "F5", "F6",
]
# 工具自动化的是这三组；D–F 要另一台干净机或第二个账户，工具只出人工清单。
AUTOMATED_IDS = [i for i in ALL_IDS if i.startswith(("A", "B", "C"))]
MANUAL_IDS = [i for i in ALL_IDS if i.startswith(("D", "E", "F"))]

# 两台机器拿同一份 {app}，这是清单 §2.1 的要求：验收机拿到的必须是发出去的包。
MACHINES = {"win11": "Win11 主验收机", "win10": "Win10 兼容机"}


def _checklist_text() -> str:
    return CHECKLIST.read_text(encoding="utf-8-sig")


def _result_table_ids() -> list[str]:
    section = _checklist_text().split("## 5.", 1)[1].split("## 6.", 1)[0]
    return re.findall(r"^\| ([A-F][0-9]) \|", section, flags=re.MULTILINE)


def test_checklist_defines_exactly_the_expected_rows():
    assert _result_table_ids() == ALL_IDS


def test_tool_ids_match_checklist():
    common = (TOOL / "common.ps1").read_text(encoding="utf-8-sig")
    block = common.split("$script:RowTable = [ordered]@{", 1)[1]
    block = block.split("return $script:RowTable", 1)[0]
    keys = re.findall(r"^\s+([A-F][0-9]) = @\{", block, flags=re.MULTILINE)
    assert keys == ALL_IDS


def test_tool_automates_only_a_b_c():
    common = (TOOL / "common.ps1").read_text(encoding="utf-8-sig")
    assert 'Automated = @("A", "B", "C")' in common
    assert 'Manual    = @("D", "E", "F")' in common


def test_volume_threshold_matches_checklist():
    checklist = _checklist_text()
    match = re.search(r"197–241 MB", checklist)
    assert match, "checklist must state the 197-241 MB setup range"
    common = (TOOL / "common.ps1").read_text(encoding="utf-8-sig")
    assert re.search(r"\$script:SetupSizeMinMb = 197", common)
    assert re.search(r"\$script:SetupSizeMaxMb = 241", common)
    assert re.search(r"\$script:SlowSeconds = 60", common)
    assert "A3" in checklist and "观察" in checklist


def test_scripts_are_ascii():
    """脚本本身保持纯 ASCII，中文只在运行时从数字拼出来。

    构建机、干净机、编辑器与 git 的 autocrlf 都可能按系统代码页重写脚本里的
    非 ASCII 字节；ID 一旦被这样改掉，报告标题就静默变成乱码，而结果表看着还是
    "已完成"。
    """
    for path in sorted(TOOL.glob("*.ps1")):
        text = path.read_text(encoding="utf-8")
        bad = sorted({ch for ch in text if ord(ch) > 127})
        assert not bad, f"{path.name} must be ASCII, found {bad}"


def test_manual_handbook_covers_every_manual_row():
    handbook = (TOOL / "manual-acceptance.md").read_text(encoding="utf-8-sig")
    for item in MANUAL_IDS:
        assert f"| {item} |" in handbook or f"### {item}" in handbook, item


def test_entry_script_documents_the_three_commands():
    entry = (SCHOOL := TOOL / "accept.ps1").read_text(encoding="utf-8-sig")
    for command in ("init", "run", "report"):
        assert command in entry

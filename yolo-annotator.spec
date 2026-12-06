# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 构建配置：打成一个免安装的 onedir 目录。

构建（Windows）：
    pip install pyinstaller
    pyinstaller yolo-annotator.spec --noconfirm --clean

产物在 dist/yolo-annotator/：把 yolo11*.pt 放到 yolo-annotator.exe 旁边，
双击就能用。权重不入库，用 download_weights.ps1 补齐。

踩过的坑（改本文件前先看）：
- collect_all 的 hiddenimports 是混合清单：字符串是模块名、二元组是 (源, 目标目录)，
  PyInstaller 6.x 的 Analysis 只认模块名，二元组必须拆去 datas，否则 tuple 过 re.search 直接崩。
- collect_all 的 binaries 里全是模块名而不是文件（DLL 由依赖分析自己收），不能交给 Analysis.binaries，
  只把 hiddenimports 并进 hiddenimports 即可。
- torchvision 的 C 扩展 torchvision/_C_stable.pyd 是间接加载的，PyInstaller 看不到，
  缺了它推理时 NMS 报 "operator torchvision::nms does not exist"。这里显式把它的 .pyd/.dll 收进来。
"""

import os

from PyInstaller.utils.hooks import collect_all, collect_data_files, get_package_paths

_datas, _binaries, _hidden = [], [], []

_bundle_modules = ("ultralytics", "torchvision")
for _package in _bundle_modules:
    _h, _d, _b = collect_all(_package)
    for _item in _h + _b:
        if isinstance(_item, str):
            _hidden.append(_item)
        elif isinstance(_item, tuple) and len(_item) == 2:
            _datas.append(_item)
    _datas += _d

# ultralytics 的配置 yaml 与资产是运行时按路径读的，再兜一次数据文件。
_datas += collect_data_files("ultralytics")

# torchvision 原生扩展：.pyd 是二进制，必须进 binaries 才会被收集。
_tv_pkg, _tv_parent = get_package_paths("torchvision")
for _name in os.listdir(_tv_pkg):
    if _name.endswith((".pyd", ".dll")):
        _binaries.append((os.path.join(_tv_pkg, _name), "torchvision"))

a = Analysis(
    ["app.py"],
    pathex=["src"],
    binaries=_binaries,
    datas=_datas,
    hiddenimports=_hidden
    + [
        "yolo_annotator",
        "yolo_annotator.ui.main_window",
        "yolo_annotator.ui.image_view",
        "yolo_annotator.ui.worker",
        "torchvision._C",
        "torchvision._C_stable",
        "ultralytics",
        "cv2",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "PySide6.QtWebEngineCore"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="yolo-annotator",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="app.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="yolo-annotator",
)

# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 构建配置：打成一个 onedir 目录。

构建（Windows）：
    .\build.ps1

build.ps1 会先按 src/yolo_annotator/__init__.py 的 __version__ 生成
build/version_info.txt，再调用 PyInstaller；直接手动运行本 spec 前必须先有
这个文件。

产物在 dist/yolo-annotator/：权重、示例、文档与许可由 build.ps1 的 staging
步骤加入，本 spec 只负责程序本体。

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


def _normalize(name):
    """把 PyInstaller TOC 的目标路径规整成小写、正斜杠、去掉 _internal 前缀。"""
    normalized = name.replace("\\", "/").lower()
    if normalized.startswith("_internal/"):
        normalized = normalized[len("_internal/"):]
    return normalized


# 这些目录/文件名来自《盘点并裁剪安装内容》#25 §4 与构建规格 #23。
_EXCLUDED_PREFIXES = (
    "_polars_runtime_32/",
    "polars/",
    "matplotlib/",
    "pyside6/translations/",
    "pyside6/qml/",
    "pyside6/plugins/tls/",
    "pyside6/plugins/generic/",
    "pyside6/plugins/networkinformation/",
    "pyside6/plugins/iconengines/",
    "pyside6/plugins/platforminputcontexts/",
    "pyside6/plugins/platforms/qdirect2d",
    "pyside6/plugins/platforms/qminimal",
    "pyside6/plugins/imageformats/qpdf",
    "pyside6/plugins/imageformats/qsvg",
    "torch/include/",
)

_EXCLUDED_NAMES = (
    "torch/bin/protoc.exe",
)

# PySide6 的 Qt6*.dll / Qt*.pyd；只删盘点确认不用的模块。
_EXCLUDED_QT_MODULES = (
    "qml",
    "quick",
    "pdf",
    "opengl",
    "network",
    "svg",
    "virtualkeyboard",
)


def _is_excluded(name):
    normalized = _normalize(name)

    # 盘点确认不用的 FFmpeg 视频后端；安装包只读图片。
    if normalized.endswith(".dll"):
        basename = os.path.basename(normalized)
        if "ffmpeg" in normalized or basename.startswith("avcodec-"):
            return True

    if normalized in _EXCLUDED_NAMES:
        return True
    if any(normalized.startswith(prefix) for prefix in _EXCLUDED_PREFIXES):
        return True

    if normalized.startswith("pyside6/"):
        rest = normalized[len("pyside6/"):]
        if rest.startswith("qt6"):
            for module in _EXCLUDED_QT_MODULES:
                if rest.startswith("qt6" + module):
                    return True
        for module in _EXCLUDED_QT_MODULES:
            if rest == "qt" + module + ".pyd":
                return True

    return False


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
        "yolo_annotator.smoke",
        "yolo_annotator.acceptance",
        "torchvision._C",
        "torchvision._C_stable",
        "ultralytics",
        "cv2",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "polars",
        "matplotlib",
        "pygments",
        "networkx",
        "_pytest",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtPdf",
        "PySide6.QtNetwork",
        "PySide6.QtSvg",
        "PySide6.QtOpenGL",
        "PySide6.QtVirtualKeyboard",
    ],
    noarchive=False,
)

# 依赖分析收进来的文件里仍可能包含排除模块的 DLL/数据，按 TOC 目标路径过滤。
a.binaries = [item for item in a.binaries if not _is_excluded(item[0])]
a.datas = [item for item in a.datas if not _is_excluded(item[0])]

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
    version=os.path.join("build", "version_info.txt"),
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

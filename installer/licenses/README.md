# 许可素材（#30）

这里只放**模板与固定全文**，不手工维护最终安装目录里的 `licenses\`。
最终文件由 `installer/build_licenses.py` 按最终打包树生成：

    .\installer\build-licenses.ps1 -Tree dist\yolo-annotator -Out build\installer-stage -Tag v1.1.0

- `templates/THIRD-PARTY-NOTICES.template.txt`：声明母本；`{{VERSION}}`、`{{COMPONENT_ROWS}}`、
  `{{ULTRALYTICS_VERSION}}`、`{{PYSIDE6_VERSION}}`、`{{OPENCV_VERSION}}`、`{{PYINSTALLER_VERSION}}`、
  `{{PYTHON_VERSION}}`、`{{REPO_URL}}` 由生成器替换。
- `texts/`：AGPL-3.0 / LGPL-3.0 / GPL-3.0 / Apache-2.0 / PSF-Python-3.12 全文；本项目 MIT 全文直接取仓库根 `LICENSE`，不另存副本。
- `upstream/`：ultralytics 与 OpenCV 随包原样许可文件。

生成器会做自检：每个随包 `*.dist-info` 在组件表里有且仅有一行；固定全文齐全；
PySide6 只允许 Core/Gui/Widgets 与白名单插件；出现 FFmpeg DLL 即失败；
版本必须等于 `__version__`，源码 tag 必须是 `v<版本>`。任一不满足退出码非零。

注意：本项目 MIT 全文以仓库根 `LICENSE` 为唯一来源，生成时直接复制为 `licenses\MIT-yolo-annotator.txt`。

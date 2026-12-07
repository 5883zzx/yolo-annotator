# 安装目录内容盘点与裁剪清单

> 盘点日期：2026-12-07（wayfinder 票「盘点并裁剪安装内容」#25）。对象：仓库本机构建产物 `dist/yolo-annotator`（PyInstaller onedir，Python 3.12）。
> 本文件只记录实测事实与裁剪决定，不改代码；把结论落到构建脚本是「构建脚本规格」票的事。
> 体积单位：MB = 1 MiB = 1,048,576 字节（与资源管理器口径一致）；压缩体积为 xz 输出字节数。

## 0. 结论速览

| 项目 | 原样 | 裁剪后 | 变化 |
| --- | --- | --- | --- |
| 文件数 | 4243 | 3907 | -336 |
| 原始体积 | 944.4 MB | 701.3 MB | -243.1 MB（-25.7%） |
| LZMA2 固体压缩（实测，见 §6） | 272.7 MB | 218.7 MB | -54.0 MB（-19.8%） |

- **CPU-only 已成立**：torch 是 `2.15.0+cpu`，无 cuda/cudnn/cublas 任何 DLL，`torch.version.cuda is None`（见 §2）。
- 可安全删除 336 个文件 / 243.1 MB：polars 运行时、matplotlib、OpenCV 的 ffmpeg 视频后端、Qt 的 Qml/Quick/Pdf/Network/OpenGL/VirtualKeyboard 与翻译文件、torch 的 protoc 与头文件（见 §4）。
- 裁剪后的目录已在本机用**真实 exe 端到端跑通**：启动 → 导入文件夹 → 3 张预标注（5 个框）→ 保存 YOLO txt（见 §4 的证据 E3）。
- 两个最大的单项无法再降：`torch/lib/torch_cpu.dll` 295.2 MB、`cv2/cv2.pyd` 86.3 MB，二者是 CPU 推理与读图的硬成本。

## 1. 现状清单（原样 944.4 MB / 4243 文件）

按组件汇总（`dist/yolo-annotator` 顶层 + `_internal` 一级目录；>=0.5 MB 的才列出）：

| 组件 | 文件数 | 体积 | 说明 |
| --- | --- | --- | --- |
| `_internal/torch` | 2519 | 372.9 MB | 其中 `torch_cpu.dll` 295.2 MB、`torch_python.dll` 19.5 MB；另有 52.1 MB 是 `pyz+py` 模式下重复的 .py 源码 |
| `_internal/_polars_runtime_32` | 1 | 155.9 MB | polars 的原生运行时 pyd；**polars 包本身没有进包**，这份运行时是孤儿（见 §4） |
| `_internal/cv2` | 13 | 125.6 MB | `cv2.pyd` 86.3 MB + `opencv_videoio_ffmpeg510_64.dll` 39.3 MB |
| `_internal/PySide6` | 145 | 93.3 MB | Qt6 核心 DLL、Qt 插件、99 个翻译 .qm、`opengl32sw.dll` 19.7 MB |
| `yolo-annotator.exe` | 1 | 49.0 MB | PyInstaller 引导 + PYZ 归档（纯 Python 模块都在这） |
| `yolo11m.pt` / `yolo11s.pt` / `yolo11n.pt` | 3 | 62.6 MB | 38.8 + 18.4 + 5.4，按地图决定随包分发 |
| `_internal/numpy` + `numpy.libs` | 15 | 26.3 MB | 其中 OpenBLAS 19.6 MB |
| `_internal/matplotlib` | 211 | 13.7 MB | 7.2 MB 是字体，其余是 mpl-data 与扩展；运行路径不 import（见 §4） |
| `_internal/PIL` | 6 | 12.9 MB | `_imaging`/`_imagingft` 必需，`_avif` 7.5 MB 只在打开 AVIF 时用 |
| `_internal/python312.dll` | 1 | 6.6 MB | 解释器本体 |
| `_internal/libcrypto-3.dll` + `libssl-3.dll` | 2 | 5.8 MB | 权重下载/HTTPS 用 |
| `_internal/ultralytics` | 368 | 4.1 MB | cfg yaml、资产与 .py 源码（同样 `pyz+py` 重复） |
| `_internal/torchvision` | 192 | 4.1 MB | NMS 的 `_C_stable.pyd` 必需，其余是 import 链上的模型代码 |
| 其他（sqlite3、base_library.zip、shiboken6、unicodedata.pyd、tzdata、contourpy 等） | — | ~12 MB | 逐个 <2 MB |
| 示例图 `01-街景.jpg` / `02-街景.jpg` / `03-空白.png` | 3 | 0.47 MB | 构建时放在 exe 旁；#27 换图后由 0.18 MB 变为 0.47 MB |

## 2. CPU-only 核查：已成立

| 检查项 | 结果 |
| --- | --- |
| `torch.__version__` | `2.15.0+cpu` |
| `torch.version.cuda` | `None` |
| `_internal/torch/lib` 内容 | `torch_cpu.dll`(295.2) `torch_python.dll`(19.5) `libiomp5md.dll`(1.6) `c10.dll`(1.1) `uv.dll` `shm.dll` `torch.dll` `torch_global_deps.dll` `libiompstubs5md.dll` |
| 含 cud/cublas/cudnn/nvrtc/npp 字样的 DLL | 0 个 |
| 运行时实际加载 | `torch_cpu.dll`、`torch_python.dll`、`c10.dll`、`libiomp5md.dll`（进程模块实测） |

结论：安装包按 **CPU 推理** 准备，包内没有 GPU 栈，体积里也没有可删的 CUDA 运行时。有 N 卡的机器上 `device=auto` 会走 `torch.cuda.is_available()` 判否后回落 CPU，这条路径本机无卡、未实测（§8）。

## 3. 必须留（裁剪不得触碰）

| 路径 | 体积 | 不能删的原因 |
| --- | --- | --- |
| `yolo-annotator.exe` | 49.0 MB | 引导器 + PYZ（纯 Python 模块全在归档里） |
| `_internal/python312.dll`、`base_library.zip`、`*.pyd` 运行时 | ~12 MB | 解释器与标准库扩展 |
| `_internal/torch/**`（除 `bin/protoc.exe`、`include/`） | 370.2 MB | 推理本体；`torch_cpu.dll` 295.2 MB 是硬成本。`torch.onnx`、`torch.fx`、`torch.distributed` 看似无关，实测**必需**（见 §4 反证） |
| `_internal/torchvision/**` | 4.1 MB | `_C_stable.pyd` 提供 NMS；`torchvision/__init__` 会拉起 `models`、`ops`、`torch._dynamo` |
| `_internal/cv2/cv2.pyd` | 86.3 MB | 读图（`cv2.imread`） |
| `_internal/PIL/_imaging*.pyd` | 5.4 MB | ultralytics 读图链路 |
| `_internal/numpy/**`、`numpy.libs/**` | 26.3 MB | OpenBLAS 是 torch/numpy 的数学后端 |
| `_internal/PySide6` 的 Qt6Core/Gui/Widgets DLL + 对应 .pyd + `pyside6.abi3.dll` + `shiboken6` | ~38 MB | 界面本体 |
| `_internal/PySide6/plugins/platforms/qwindows.dll` | 0.96 MB | Windows 平台插件，缺了起不来窗口 |
| `_internal/PySide6/plugins/styles/qmodernwindowsstyle.dll` | 0.23 MB | 默认控件样式 |
| `_internal/PySide6/plugins/imageformats/{qjpeg,qwebp,qtiff,qgif,qico,…}` + 其依赖的 libpng/libjpeg/libwebp | ~2 MB | QImage 解 jpg/png/webp；删了预览会黑屏 |
| `_internal/PySide6/opengl32sw.dll` | 19.7 MB | Qt 软件 OpenGL 兜底；本机有硬件 GL 没触发，见 §7 |
| `_internal/ultralytics/**` | 4.1 MB | cfg yaml 与资产在运行时按路径读 |
| `_internal/certifi/**`、`libcrypto-3.dll`、`libssl-3.dll`、`_ssl.pyd` | ~6.3 MB | 首次权重下载/HTTPS 与证书链（票 #4 修过的坑） |
| `yolo11n/s/m.pt` + 三张示例图 | 62.8 MB | 地图已定：三个权重与示例数据随包 |

## 4. 可删清单（本次裁剪的 336 个文件 / 243.1 MB）

证据代号：
- **E1** 运行时加载实测：本机跑完整预标注，用 psutil 列出进程真实加载的 DLL/.pyd 与 `sys.modules`。
- **E2** 导入阻断实测：审计钩子让 `import polars/matplotlib/pandas/scipy/torchaudio/tensorflow/IPython/pytest` 直接抛 ImportError，随后跑完整「加载模型 + 3 张预标注」仍通过（3 张、5 个框）。
- **E3** 裁剪副本端到端：把下列删除项从 `dist/yolo-annotator` 的副本里删掉，启动真实 exe → 导入 `bundlecase`（3 张）→ 预标注完成（3 张、0 失败）→ 保存 `labels/01-街景.txt`（5 行）。
- **E4** 打包器来源：`_pyinstaller_hooks_contrib/stdhooks/hook-torch.py` 设 `module_collection_mode = "pyz+py"`；`hook-ultralytics.py` 用 `collect_data_files('ultralytics')`；ultralytics 在函数体内 `import polars`，PyInstaller 字节码扫描把它算成隐藏依赖，于是 polars 进了包。

| 删除项 | 文件数 | 体积 | 证据 | 说明 |
| --- | --- | --- | --- | --- |
| `_internal/_polars_runtime_32/` | 1 | 155.9 MB | E1 E2 E3 | 包里**没有 polars 的 Python 包**，这份运行时本来就加载不到，纯死重 |
| `_internal/cv2/opencv_videoio_ffmpeg510_64.dll` | 1 | 39.3 MB | E1 E3 | 只服务视频后端；本程序只读图片，E1 中未被加载，删后 `cv2.imread` 与预标注正常 |
| `_internal/matplotlib/` | 211 | 13.7 MB | E2 E3 | 只被 ultralytics 的绘图函数用到；本程序从不 `.plot()` |
| `_internal/PySide6/translations/` | 99 | 6.8 MB | E3 | 程序不装 QTranslator；Windows 原生对话框用系统语言 |
| `_internal/PySide6/Qt6Quick.dll` | 1 | 6.4 MB | E1 E3 | 程序只用 QtWidgets |
| `_internal/PySide6/Qt6Qml.dll` | 1 | 5.1 MB | E1 E3 | 同上；QML 引擎未加载 |
| `_internal/PySide6/Qt6Pdf.dll` | 1 | 4.4 MB | E1 E3 | 无 PDF 功能 |
| `_internal/torch/bin/protoc.exe` | 1 | 2.7 MB | E3 | protobuf 编译器，运行期不需要 |
| `_internal/PySide6/Qt6OpenGL.dll` | 1 | 1.9 MB | E1 E3 | `QGraphicsView` 走 raster 视口 |
| `_internal/PySide6/Qt6Network.dll` + `QtNetwork.pyd` | 2 | 2.7 MB | E1 E3 | 程序不联网（权重下载走 Python 的 ssl/urllib） |
| `_internal/PySide6/plugins/platforms/qdirect2d.dll` | 1 | 1.0 MB | E3 | 备用平台插件；只用 qwindows |
| `_internal/PySide6/Qt6QmlModels.dll` + `Qt6QmlMeta.dll` + `Qt6QmlWorkerScript.dll` | 3 | 1.2 MB | E3 | QML 附带模块 |
| `_internal/PySide6/Qt6Svg.dll` + `plugins/iconengines/` + `imageformats/qsvg.dll` | 3 | 0.7 MB | E3 | 程序不用 SVG 图标 |
| `_internal/PySide6/Qt6VirtualKeyboard.dll` + `plugins/platforminputcontexts/` | 2 | 0.4 MB | E3 | 触屏虚拟键盘 |
| `_internal/PySide6/plugins/{tls,generic,networkinformation}/` | 5 | 0.8 MB | E3 | TLS/输入设备/网络状态插件，未使用 |
| `_internal/PySide6/plugins/platforms/qminimal.dll` | 1 | 0.06 MB | E3 | 最小平台插件（调试用） |
| `_internal/PySide6/plugins/imageformats/{qpdf,qsvg}.dll` | 2 | 0.08 MB | E3 | 无 PDF/SVG 读图需求 |
| `_internal/torch/include/` | 1 | ~0 MB | E3 | C 头文件，构建期才用 |
| **合计** | **336** | **243.1 MB** | | |

### 反证：看起来可删、实测**不能删**的

| 项目 | 体积 | 实测结果 |
| --- | --- | --- |
| `_internal/torch/onnx/` | 1.1 MB | 删掉后预标注每张失败：`ModuleNotFoundError: No module named 'torch.onnx'`（ultralytics 在 warmup 路径上碰它） |
| `_internal/torch/fx/` | 2.0 MB | `import torch` 直接失败：`torch.quantization → torch.fx` |
| `_internal/torch/distributed/` | 5.7 MB | `import torch` 直接失败：`torch.utils.data → torch.distributed` |
| `_internal/torch/_dynamo/`、`_inductor/` | 5.8 / 12.0 MB | `torchvision` 的 import 链会拉 `torch._dynamo`；`_inductor` 与其同组，留着 |
| `_internal/torchvision/**` | 4.1 MB | NMS 与 import 链必需 |

## 5. 裁剪后的最终目录树（701.3 MB / 3907 文件）

```text
dist/yolo-annotator/
├─ yolo-annotator.exe            49.0 MB   ← 引导 + PYZ
├─ yolo11n.pt                     5.4 MB   ← 三个权重与示例图在 exe 旁
├─ yolo11s.pt                    18.4 MB
├─ yolo11m.pt                    38.8 MB
├─ 01-街景.jpg / 02-街景.jpg / 03-空白.png  0.47 MB（#27 换图后）
└─ _internal/                  589.6 MB
   ├─ torch/                    370.2 MB   （torch_cpu.dll 295.2、torch_python.dll 19.5、其余 .py/.dll）
   ├─ cv2/                       86.3 MB   （只剩 cv2.pyd）
   ├─ PySide6/                   61.8 MB   （24 个文件：Qt6Core/Gui/Widgets、pyd、5 个插件目录、opengl32sw）
   ├─ numpy.libs/                20.2 MB   （OpenBLAS）
   ├─ PIL/                       12.9 MB
   ├─ python312.dll               6.6 MB
   ├─ numpy/                      6.1 MB
   ├─ libcrypto-3.dll / libssl-3.dll  5.9 MB
   ├─ torchvision/                4.1 MB
   ├─ ultralytics/                4.1 MB
   ├─ torch-2.15.0.dist-info/     1.7 MB
   └─ 其余（sqlite3.dll、base_library.zip、shiboken6、unicodedata、tzdata、certifi 等） ~14 MB
```

## 6. LZMA2 压缩后体积（实测）

方法（可复现，本机没有 7-Zip / Inno Setup，用 Python 标准库）：
```
tarfile 遍历目录（按路径排序，固体流）→ lzma/tar 的 xz 封装，preset=9（LZMA2，64 MB 字典）
```
Inno Setup 的 `lzma2/ultra64` 也是 LZMA2 固体压缩，二者压缩率同量级；安装器还要放少量脚本/图标，通常再 +1~3 MB。

| 对象 | 原始 | LZMA2(xz, preset 9) | 压缩率 |
| --- | --- | --- | --- |
| 原样 `dist/yolo-annotator` | 944.4 MB | 272.7 MB | 28.9% |
| 裁剪后 | 701.3 MB | 218.7 MB | 31.2% |

实测原始字节（可复核）：原样 990,269,377 → 285,982,760 字节（1011 秒）；裁剪后 735,376,579 → 229,352,500 字节（561 秒）。单线程 xz preset 9，路径排序的固体流，tar 头开销 <0.1 MB。

压缩率偏低是因为最大头都已被压缩或高度随机：`torch_cpu.dll`（代码+常量）、`cv2.pyd`、三个 `.pt` 权重（zip 容器）、`libcrypto` 等。

## 7. 不值得裁 / 需要另行决定

| 项目 | 体积 | 判断 |
| --- | --- | --- |
| `_internal/PySide6/opengl32sw.dll` | 19.7 MB | **保留**。本机有硬件 GL、未被加载；但无 GL 驱动的机器（老核显、远程桌面、部分虚拟机）靠它兜底。要省这 8 MB 压缩体积，需先在干净机验证 QtWidgets 无 GL 能跑 |
| torch 与 ultralytics 的 `.py` 源码 | 52.1 + 4.1 MB | PyInstaller `pyz+py` 模式让源码与 PYZ 同时存在（实测 PYZ 里 torch 有 2470 个模块），落盘 .py 是重复内容；删了只能靠整包重建 + 回归兜底，不建议手删 |
| `_internal/PIL/_avif.cp312-win_amd64.pyd` | 7.5 MB | 程序只支持 jpg/jpeg/png（`IMAGE_SUFFIXES`），理论上可删；未单独实测，属可选 |
| `contourpy`、`kiwisolver`、`markupsafe`、`pluggy`、`setuptools`、`tzdata` | ~1.3 MB | matplotlib/jinja 的残留依赖，删了也无碍，但收益可忽略；打包时用 excludes 控制更干净 |
| 三个 `.pt` 权重 | 62.6 MB | 按地图决定随包；若要再瘦身，可只带 n/s、m 让用户按需下载（会牺牲「打开即用」，不建议） |
| exe 的 PYZ 里不属于运行路径的纯 Python 模块 | 未压缩 7.8 MB | 见下方「PYZ 清单」：`polars` 1.61、`matplotlib` 1.96、`pygments` 1.77、`networkx` 1.70、`_pytest` 0.76 MB（未压缩）。这些不在磁盘上，删不了文件；只能在构建时 `excludes` 掉，exe 估计再减 2~3 MB |

## 8. 对「构建脚本规格」（#23）的落点

构建期（而不是事后手删）应保证同样的结果，建议顺序：

1. `Analysis.excludes` 加 `polars`、`matplotlib`（顺带 `contourpy`、`kiwisolver` 不会再被拉进来）；确认日志里不再出现 `_polars_runtime`。
2. PySide6：excludes 加 `PySide6.QtQml/QtQuick/QtPdf/QtNetwork/QtSvg/QtOpenGL/QtVirtualKeyboard`；用 `Collect`/`Tree` 过滤 `PySide6/translations`、`plugins/{tls,generic,networkinformation,iconengines,platforminputcontexts}`、`plugins/platforms/qdirect2d.dll`、`qminimal.dll` 与 `imageformats/{qpdf,qsvg}.dll`。
3. cv2：从 binaries 中剔除 `opencv_videoio_ffmpeg*.dll`（`a.binaries` 过滤即可）。
4. torch：剔除 `torch/bin/protoc.exe` 与 `torch/include`；**不要**碰 `torch/{onnx,fx,distributed,_dynamo,_inductor}`。
5. 构建后自检：记录文件数/体积，对着本文件的 §5 树核对；再跑一次「导入 3 张 → 预标注 → 保存 txt」。

## 9. 残余风险与未验证项

- **GPU 路径**：本机无 CUDA 卡，`device=auto → torch.cuda.is_available()=False` 的回落在源环境与打包 exe 都跑过；真 CUDA 机器未测（安装包本身不含 CUDA，预期用 CPU）。
- **首次权重下载**：`certifi/libcrypto/libssl/_ssl` 保留，但下载失败/证书错误提示路径未在打包版实测。
- **无 OpenGL 的机器**：保留了 `opengl32sw.dll`，但未在无 GL 环境实测。
- **杀软/Defender**：未测（按地图属于后续票）。
- **体积数字**：LZMA2 实测是 `tar+xz preset 9` 的近似，Inno 的 `lzma2/ultra64` 与文件排序不同，实际安装包体积预计在此基础上 ±5%。
- 本次裁剪**没有**改动 `yolo-annotator.spec`/源码；§8 的排除项需在 #23 落地并用真实构建复验。

### 附：PYZ 清单（exe 内部，未压缩合计 50.7 MB / 5741 个模块）

用 `PyInstaller.archive.readers` 读 `yolo-annotator.exe` 里的 `PYZ.pyz` 得到（前 8 名）：torch 23.0、sympy 6.1、ultralytics 2.0、matplotlib 2.0、pygments 1.8、networkx 1.7、polars 1.6、numpy 1.4 MB（未压缩）。

- 与运行路径无关、可在构建期 `excludes` 掉的：`polars`、`matplotlib`、`pygments`、`networkx`、`_pytest`（审计钩子阻断后预标注仍通过，见 §4 E2/E3 的同款实验）。
- **不能** exclusion 的：`sympy`（`torch.fx.experimental.symbolic_shapes` 在 import 时就 `import sympy`，阻断后 `import torch` 失败）、`mpmath`（sympy 依赖）。
- 注意：PYZ 只有整包重建才能改，本次裁剪没有动它；这是给 #23 的构建期建议，不要手工改 exe。
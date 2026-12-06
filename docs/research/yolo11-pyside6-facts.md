# YOLO11 + PySide6 事实核查（预标注/审核工具）

> 核查日期：2026-12-06。软件基线：ultralytics **8.4.228**（PyPI 最新版）、Python 3.12、PySide6（Qt 6）。
> 原则：只记录能从官方文档或对应版本源码直接读到的事实；未能核实的条目显式标 TODO。

## 1. YOLO11 权重、自动下载与 names

**事实**
- 官方文档列出 YOLO11 检测权重文件名为 `yolo11n.pt / yolo11s.pt / yolo11m.pt / yolo11l.pt / yolo11x.pt`；COCO 预训练检测模型含 **80 类**。
  来源：<https://docs.ultralytics.com/models/yolo11/>
- 当前源码的官方资产清单 `GITHUB_ASSETS_NAMES` 显式包含 `yolo11{k}{suffix}.pt`（k = n/s/m/l/x），下载仓库为 `ultralytics/assets` 的 GitHub Releases。
  来源：<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/utils/downloads.py>
- 加载 `.pt` 时 `load_checkpoint()` → `torch_safe_load()` → `attempt_download_asset(weight)`：本地文件存在就直接用；本地不存在且文件名在官方资产清单中，就自动从 GitHub Releases 下载。文件缺失时首次加载会联网。
  来源：<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/nn/tasks.py>、<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/utils/downloads.py>
- `model.names` 的类型标注是 `dict[int, str]`；`check_class_names()` 会把 list 转成 `dict(enumerate(names))`，并把字符串键 `"0"` 转成整数 `0`。
  来源：<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/engine/model.py>、<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/nn/autobackend.py>
- COCO 类别表在 `ultralytics/cfg/datasets/coco.yaml`，键为整数 0..79。
  来源：<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/cfg/datasets/coco.yaml>

**对本项目的结论**
- 直接使用 `YOLO("yolo11s.pt")` 等文件名即可；首次运行需联网，离线部署要预先把权重放到工作目录或 `SETTINGS["weights_dir"]`。
- 类别名用 `model.names[int(cls_id)]` 取，**不要**用字符串键；保存 YOLO txt 只需要整数 cls。

## 2. predict 调用、boxes 类型与坐标

**事实**
- `model.predict(source)` 接受单张路径；传 `list[str]` 即批量，默认返回 `list[Results]`，顺序与输入一致；`stream=True` 时返回生成器。
  来源：<https://docs.ultralytics.com/modes/predict/>
- 官方结果字段表：`result.boxes.xyxy` 为 `torch.float32 (N,4)`，`result.boxes.conf` 为 `torch.float32 (N,)`，`result.boxes.cls` 为 `torch.float32 (N,)`；文档明确提示 cls "cast to int for names"。
  来源：<https://docs.ultralytics.com/modes/predict/#inference-arguments>（Results/Boxes 字段表）
- 检测后处理执行 `ops.scale_boxes(img.shape[2:], pred[:, :4], orig_img.shape)` 后再构造 `Results`；`Boxes.xyxy` 就是 `data[:, :4]`。因此返回坐标是**原图像素坐标**，与 `imgsz`/letterbox 无关；`imgsz` 只影响内部缩放和精度。
  来源：<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/models/yolo/detect/predict.py>、<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/engine/results.py>
- `Boxes` 是 `torch.Tensor` 的包装（`BaseTensor`）；转 Python 值用 `.cpu().numpy()` 再 `.tolist()`，或直接 `.tolist()`。导出模型（ONNX 等）时底层可能是 numpy，同样有 `.tolist()`。
  来源：<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/engine/results.py>
- 归一化：`x_center/w`、`y_center/h` 可直接由 `xyxy` 除以原图宽高；官方也提供 `boxes.xyxyn`/`xywhn`。
  来源：<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/engine/results.py>

**对本项目的结论**
- 后台一次传一个图片路径列表做批量推理，返回 list 与路径一一对应；审核界面直接使用 `xyxy` 原图像素坐标画框，保存时除以图片 w/h 转 YOLO 格式，不需要关心 `imgsz`。
- 跨线程传结果前先 `.cpu().numpy()`，不要在主线程里持有 GPU tensor。

## 3. 推理设备与 Windows 安装 PyTorch

**事实**
- `device` 接受 PyTorch 设备名；官方表格对 PyTorch `.pt` 写明：**不设置时 → 有 CUDA 用 CUDA GPU，否则 CPU**；`cpu` → CPU；`0` 或 `cuda:0` → NVIDIA GPU。文档原文 "Leave it unset to use the best available device"。
  来源：<https://docs.ultralytics.com/modes/predict/#inference-devices>
- PyTorch 官方安装页按 OS/Pip/Compute Platform 生成命令，CPU 与 CUDA 是不同 wheel 源；CPU wheel 索引与 CUDA 12.6 wheel 索引均存在（含 Windows 产物）。
  来源：<https://pytorch.org/get-started/locally/>、<https://download.pytorch.org/whl/cpu/torch/>、<https://download.pytorch.org/whl/cu126/torch/>

**对本项目的结论**
- 代码里默认 `device=None` 让 ultralytics 自动选择；设置项可覆盖为 `"cpu"` 或 `0`。启动时打印 `torch.cuda.is_available()` 供排查。
- Windows 安装示例（CUDA 12.6）：`pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126`；纯 CPU：`pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`。cuXXX 需按 PyTorch 选择器与显卡驱动替换，不能混装。

## 4. QThread 中推理与全局状态

**事实**
- 官方《Thread-Safe Inference》指南明确：不要跨线程共享同一个 YOLO 实例；应在**每个线程内创建自己的 YOLO 实例**，或对共享实例加锁（`ThreadingLocked`）。共享实例会导致内部状态竞态。
  来源：<https://docs.ultralytics.com/guides/yolo-thread-safe-inference/>
- 当前版本的 predictor 内部已有 `threading.Lock`，同一实例的并发 `predict` 调用会串行执行；但 tracker、YOLOE/SAM 提示词等实例状态仍共享，官方仍建议一线程一实例。
  来源：<https://github.com/ultralytics/ultralytics/blob/v8.4.228/ultralytics/engine/predictor.py>、<https://docs.ultralytics.com/guides/yolo-thread-safe-inference/>
- 推理本身是阻塞的 Python/C++ 调用；Qt 规定 GUI 对象只能在主线程操作（信号槽跨线程投递是标准做法）。
  来源：<https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html>

**对本项目的结论**
- 用**一个** QThread worker，在 `run()` 里创建 `YOLO(...)` 并循环 `predict`，模型只属于该线程；主线程只收信号更新界面。不要为每张图新建模型（加载权重很慢），也不要把模型对象传给主线程。

## 5. PySide6 图片 + 可点击框

**事实**
- 推荐组合：`QGraphicsView` + `QGraphicsScene` + `QGraphicsPixmapItem`（底图）+ 每框一个 `QGraphicsRectItem`。场景坐标设为原图像素：`scene.setSceneRect(0, 0, w, h)`，pixmap item 放在 `(0,0)`。
  来源：<https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QGraphicsPixmapItem.html>、<https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QGraphicsRectItem.html>
- `QGraphicsView.fitInView(rect, aspectRatioMode)` 缩放视图以适配；**Qt for Python 文档中默认参数是 `Qt.IgnoreAspectRatio`**，要保比例必须显式传 `Qt.AspectRatioMode.KeepAspectRatio`。通常在该 view 的 `resizeEvent` 里调用。
  来源：<https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QGraphicsView.html#PySide6.QtWidgets.QGraphicsView.fitInView>
- 视图坐标↔场景坐标用 `mapToScene()` / `mapFromScene()`；场景坐标即原图像素，点击后可精确命中框。
  来源：<https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QGraphicsView.html>
- 缩放后 pen 会随视图变换变粗/变细。`QPen` 宽度为 0 时是 cosmetic pen，"always drawn one pixel wide, independent of the transformation"；也可 `pen.setCosmetic(True)` 显式设置。
  来源：<https://doc.qt.io/qtforpython-6/PySide6/QtGui/QPen.html#PySide6.QtGui.QPen.isCosmetic>
- `ItemIgnoresTransformations` 让 item 忽略视图缩放（位置仍锚定父项），适合文字标签；开启后必须用 `deviceTransform()` 做坐标映射。**不要**给矩形框用它，否则框的几何不再随图缩放。
  来源：<https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QGraphicsItem.html#PySide6.QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations>

**对本项目的结论**
- 场景单位 = 原图像素；框的 `setRect(x1, y1, x2-x1, y2-y1)` 直接用 YOLO 的 `xyxy`。每框 pen 设 `width=0`（或 `setCosmetic(True)`）保证任何缩放都是 1px 细线；类别文字可用 `ItemIgnoresTransformations`。点击选中用 `mapToScene`，再判定点是否在矩形内。

## 6. Windows 中文路径读图

**事实**
- OpenCV 的 `imread` 在探测解码器时执行 `FILE* f = fopen(filename.c_str(), "rb")`（4.x 源码），即把路径当窄字节 C 字符串交给 CRT；Windows 默认按 ANSI 代码页解释，UTF-8 中文路径会打不开（返回空 Mat）。
  来源：<https://github.com/opencv/opencv/blob/4.x/modules/imgcodecs/src/loadsave.cpp#L274>
- `imdecode` 直接解码内存缓冲区，不访问文件系统，因此不受路径编码影响。
  来源：<https://docs.opencv.org/4.x/d4/da8/group__imgcodecs.html>
- Qt 的 `QImage(path)` / `QImageReader` 接收 `str`（QString，Unicode），走 Qt 自己的文件读取，不经过 OpenCV 的 `fopen`；可作为显示与读图的另一条路径。
  来源：<https://doc.qt.io/qtforpython-6/PySide6/QtGui/QImage.html>

**对本项目的结论**
- 统一用"先读字节、再解码"：`data = Path(p).read_bytes()`，`img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)`；这是最稳的路径，且与中文/空格/长路径无关。
- `np.fromfile(p, np.uint8)` 是常见写法，但本次未逐行核实 NumPy 在 Windows 上的路径打开实现，**标 TODO**：在目标机器用中文目录实测后再决定是否采用。
- 界面显示可直接 `QImage(p)`/QPixmap；若还要用 OpenCV 处理，仍走上面的 imdecode 路径，不要用 `cv2.imread`。

## 附：核查边界 / TODO

- TODO：`np.fromfile` 在 Windows 中文路径下的行为（建议实测；不稳就用 `Path.read_bytes()`）。
- TODO：不同 PySide6 小版本的 `fitInView` 默认参数在 C++ 文档中标注为 `IgnoreAspectRatio`，实际项目统一显式传 `KeepAspectRatio`，避免版本差异。
- 本文只做事实核查，未修改任何代码；版本与行为以 2026-12-06 的 ultralytics 8.4.228 / Qt 6 文档为准。

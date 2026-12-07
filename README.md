# yolo-annotator

PC 端批量图片预标注工具：导入一个文件夹 → YOLO11 在后台生成预标注框 → 逐张审核删掉误检 → 导出 YOLO 格式 txt。

为杂草这类"目标多、误检多、人工只需要删框"的数据集设计。不做手动画框、不做拖拽调整、不做通用标注平台。

- **普通用户**：下载安装版 setup.exe，双击安装即可，见 [docs/使用说明.md](docs/使用说明.md)。
- **开发者**：从源码安装、运行和测试，见下面的「源码安装」「运行」与「测试」。

## 界面

| 导入图片文件夹 | 一键预标注，结果按状态上色 |
| --- | --- |
| ![导入](docs/images/01-导入图片.png) | ![预标注](docs/images/02-预标注完成.png) |
| **点选框按 Delete 删误检，S 保存** | **保存后列表状态与输出落点** |
| ![审核](docs/images/03-审核选中一个框.png) | ![保存](docs/images/04-保存后列表状态.png) |

## 功能

- 批量导入文件夹顶层的 `.jpg` / `.jpeg` / `.png`
- 后台线程跑 YOLO11（默认 `yolo11s.pt`，可换 `yolo11m.pt` 或任意本地 `.pt`），带进度条，主界面不卡
- 左侧列表显示每张图的审核状态，支持上一张 / 下一张
- 点选框（重叠时选面积最小的那个），`Delete` 删除；「删除本图全部框」二次确认
- `S` 保存并下一张，写 `labels/<同名>.txt`
- 预标注结果缓存为 JSON 草稿，审核只读写草稿与 txt，绝不重复跑模型
- 切换图片 / 关闭窗口时，有未保存的删除会弹窗拦一下

## 安装版（普通用户）

Windows 10/11 x64，双击分发来的 `yolo-annotator-<版本>-setup.exe`，按向导点「下一步」：

- 默认装到当前用户的 `%LOCALAPPDATA%\Programs\yolo-annotator`，全程不需要管理员权限，不弹 UAC；
- 自带 `yolo11n.pt` / `yolo11s.pt` / `yolo11m.pt` 三个权重和示例数据，装完断网也能用，不需要装 Python；
- 桌面和开始菜单有快捷方式，卸载在「设置 → 应用」；
- 安装包未签名，首次运行可能遇到 SmartScreen 或 Smart App Control，处理步骤见 [docs/使用说明.md](docs/使用说明.md)。

安装、升级、卸载、包内文件与许可说明都在 [docs/使用说明.md](docs/使用说明.md)。版本变化见 [变更记录](docs/CHANGELOG.md)，发布时用 [发布说明模板](docs/发布说明模板.md) 生成随包的安装说明。

## 源码安装（开发者）

以下内容只对从源码运行有效；安装版用户不需要。

需要 Python 3.10+（开发机为 3.12）。

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

国内网络卡住时加清华源：

```powershell
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

`requirements.txt` 是直接依赖的精确版本。要装出和开发机**完全一致**的环境
（含传递依赖，测试、复现别人报的问题都建议用这个），装锁文件：

```powershell
pip install -r requirements.lock -i https://pypi.tuna.tsinghua.edu.cn/simple
```

`ultralytics` 会顺带装上 CPU 版 torch（约 130MB 下载）。要 GPU 推理，按
[PyTorch 官网](https://pytorch.org/get-started/locally/) 的 CUDA 版本重装 torch；
注意 CUDA 版 torch 会覆盖锁文件里的 `torch==2.15.0`，这是唯一一处刻意偏离。
2GB 显存的小卡（如 MX250）上，CPU 往往比 GPU 更稳，界面里选 `cpu` 即可。

## 运行（源码）

```powershell
python app.py
```

安装版用户直接点桌面或开始菜单的快捷方式，不需要这一节。

首次用 `yolo11s.pt` 会联网下载权重（约 19MB），之后离线可用。权重文件会落在当前目录。

## 首次运行下载权重失败怎么办（仅源码运行）

安装版已内置三个权重，本节只对源码运行有效。

有些网络环境（公司代理、证书链不全）下 ultralytics 自动下载会报
`SSLCertVerificationError` / `CRYPT_E_NO_REVOCATION_CHECK`。手动下载一样的效果：

```powershell
curl.exe --ssl-no-revoke -L -o yolo11s.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo11s.pt
```

或者直接用仓库里的脚本，一条命令把界面下拉里的三个权重补齐（已存在且校验通过会跳过）：

```powershell
.\download_weights.ps1
```

只补某一个、或强制重下：

```powershell
.\download_weights.ps1 -Models yolo11m.pt
.\download_weights.ps1 -Force
```

脚本用 `curl.exe --ssl-no-revoke` 绕开证书吊销检查，下载后校验文件是不是完整的权重
（代理劫持成 HTML 页面会被丢掉），失败时退出码非 0 并列出没下成的名字。
`-BaseUrl` 可以换镜像地址。

或者从任意能上网的机器下载 `yolo11s.pt`，放进项目根目录，或点界面上的「浏览…」选中它。
权重文件已经加进 `.gitignore`，不会误提交。

## 换模型与设备

- 「模型」下拉默认 `yolo11s.pt`，可以填 `yolo11m.pt`，也可以点「浏览…」选本地任意 `.pt`。
  类别名直接来自权重自带的 `names`，换杂草专用权重不用改代码。
- 「设备」默认 `auto`：只有检测到可用 CUDA 且 0 号卡显存不低于 3 GiB 时才用 GPU，
  否则自动回落到 CPU；`auto` 下推理途中 GPU 报 CUDA 错误也会换 CPU 重试一次，不会中断整批。
  也可以直接选 `cpu` 强制用 CPU，或选 `0` 指定 GPU（显式选择不会自动降级）。
- 每张图的草稿会记录本次使用的模型、置信度与推理尺寸，列表悬停可看。
  换模型重跑后，完成提示会说明本次用的模型、设备，以及覆盖了多少张旧模型的结果。
- 调「置信度」后重跑仍遵守重跑策略：人工改过的图默认跳过，没动过的图用新结果覆盖；
  要全量重来请勾「强制重跑已人工修改的图」。

## 输出

以图片目录 `D:\data\weeds\` 为例：

```
D:\data\weeds\
├── 0001.jpg
├── 0002.jpg
├── labels\
│   ├── 0001.txt            ← YOLO 标注：cls xc yc w h（归一化）
│   └── 0002.txt
└── .annotator\
    └── drafts.json         ← 草稿：每张图的框、类别、是否人工改过
```

- txt 每行 `class_id x_center y_center width height`，坐标归一化到 0~1，按原图像素框换算。
- 没有目标也要保存一张空 txt —— 这是"审核过、确认无目标"的合法表达，训练时是负样本。
- 图片目录不可写（只读盘 / 网络盘）时，`labels/` 与草稿整体回落到
  `%LOCALAPPDATA%\yolo-annotator\<目录哈希>\`，并在该目录留下 `source.txt` 记录原始路径；
  状态栏常驻显示落点。回落不是从零开始：图片目录里上一轮的草稿会先搬过来，已有 txt 仍然算数。
  目录写到一半变只读（网络盘掉线、权限被收回）时，下一次保存/删除会自动切到回落位置并重试，
  不会把已经删掉的框丢在内存里。

## 快捷键

| 键 | 作用 |
| --- | --- |
| `S` | 保存并下一张 |
| `Delete` | 删除选中的框 |
| `←` / `→` | 上一张 / 下一张 |
| 滚轮 | 以鼠标位置为中心缩放 |
| 中键拖动 | 平移画布 |
| 双击画布 | 回到适应窗口 |

## 几个刻意的取舍

- **重跑不覆盖人工修改**：草稿里被删过框的图（`edited`）在再次「开始预标注」时自动跳过，
  跳过数量写在完成提示里；想全部重来才勾「强制重跑已人工修改的图」。删半小时的框不该被一次手滑抹掉。
- **坏草稿不丢进度**：草稿读不出来时先备份再继续，分三种情况 ——
  整份坏（语法错、被改成别的形状、被杀进程留下半截）就备份成 `drafts.json.bak-<年月日-时分秒>`
  （同一秒里再坏一次加序号，不覆盖上一份）后从空草稿开始；只是个别记录读不出来（值不是对象、
  坐标不足四个数）就丢掉那几条、其余照用，原文件同样备份；文件只是打不开（被占用、没权限）
  则原文件原地不动，只报告。所有情况都在状态栏说明白，备份失败也会说「没能备份」，
  不会静默清空。写盘走「临时文件 + `os.replace`」，强杀进程也不会留下半截 JSON。
- **类别来自模型本身**：`class_id` 就是模型的输出索引，换自定义杂草权重后不需要改代码。
  若以后要按 `classes.txt` 的名字重新映射，只改 `src/yolo_annotator/classmap.py`。
- **预标注期间锁定编辑**：批处理跑着的时候可以翻图，但删除/保存按钮暂时不可用，避免和后台线程抢同一份草稿。
- **只导入顶层图片**：不做递归扫描，避免 `labels/`、缓存目录被误当数据。

## 测试

```powershell
pip install pytest
python -m pytest
```

单元测试不加载 torch；界面测试用 Qt 的离屏后端（`QT_QPA_PLATFORM=offscreen`），
不弹真窗口。覆盖坐标换算、视图缩放/平移/命中、草稿读写与坏草稿自救、重开目录的状态一致性、
重跑守卫与强制重跑、路径回落、批处理策略。

发版前另跑真实 exe 的端到端冒烟（默认用 `build\installer-stage`，即构建时加 `-KeepStage` 保留的 staging；`-SkipInstall` 改用安装后的 exe）：

```powershell
.\verify.ps1
.\verify.ps1 -SkipInstall
```

它用离屏 Qt 的 `--smoke` 入口跑 3 张示例图，断言 0 失败、至少 5 个框、保存后的
txt 行数等于该图实际预标注框数，并检查退出后没有残留进程与 `%TEMP%\_MEI*`。

## 许可证

本仓库自有代码是 [MIT](LICENSE)：保留版权声明和许可声明即可使用、修改、分发。

但随安装包分发的产物包含 **ultralytics 库与 `yolo11*.pt` 权重（AGPL-3.0）**，因此**分发产物整体按 AGPL-3.0 提供**，不是 MIT。自己本地或作业使用不受影响；对外分发安装包时，须按 AGPL-3.0 提供对应源码。

随包的第三方声明与各许可证全文在安装目录 `licenses\`（汇总见 `licenses\THIRD-PARTY-NOTICES.txt`），源码获取方式见安装目录 `SOURCE.txt`。仓库地址：https://github.com/5883zzx/yolo-annotator

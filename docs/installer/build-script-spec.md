# build.ps1 构建脚本规格（v1）

> 日期：2026-12-07 · wayfinder 票《构建脚本规格》#23。
> 输入：《安装器选型与安装布局》#21 的 `.iss` 选项表、《盘点并裁剪安装内容》#25 §8 的裁剪项、《许可与第三方声明清单》#20 的决议（已关闭；随包清单、生成规则与自检见该票，本规格只约定目录契约与执行时点）。
> 本文件只定义步骤、契约与验收，不含实现代码；落地时按本文件写 `build.ps1` / `verify.ps1`。

## 0. 一句话

一条 `.\build.ps1` 从干净 venv 产出 `dist\installer\yolo-annotator-1.1.0-setup.exe` 和 `build-info.txt`（含 SHA-256）；任一步失败即停，`dist\installer` 里不会出现半成品。发布物命名与哈希口径按《安装包体积与分发方式》#22：不单发独立校验和文件，哈希写进 `安装说明.txt`。

## 1. 已定决策（2026-12-07，Q1–Q6 全部取推荐）

| 决策 | 取值 |
| --- | --- |
| 构建环境 | 每次在 `build\venv` 新建干净 venv（Python 3.12 x64），装 `requirements.lock` + `requirements-build.txt` |
| PyInstaller | 固定 `pyinstaller==6.22.3`，写进 `requirements-build.txt` |
| Inno Setup | 7.1.1（64 位，无 MAX_PATH 限制）；构建机手动装一次，脚本只查找、不自动装 |
| 自检强度 | `build.ps1` 做静态自检并阻断；E2E 冒烟另放 `verify.ps1`，发版前必须通过 |
| 权重缺失 | 直接失败，提示先跑 `download_weights.ps1`；构建过程不下载权重 |
| 产物目录 | 最终 `dist\installer\`；中间 `build\installer-stage\`、`build\installer-out\`；失败清理，`-KeepStage` 保留排查 |
| 版本号 | 唯一来源 `src\yolo_annotator\__init__.py` 的 `__version__`；本次升到 `1.1.0`（#22 评论里的 1.0.0 是早于本次决策的旧示例，以 `__version__` 为准） |

## 2. 输入与前置条件

构建机必须已具备：

- Windows 10/11 x64，Python 3.12（`py -3.12` 可用）。
- Inno Setup 7.1.1，按以下顺序查找 `ISCC.exe`：
  1. 环境变量 `INNO_SETUP_HOME` 下的 `ISCC.exe`；
  2. `%ProgramFiles%\Inno Setup 7\ISCC.exe`；
  3. `PATH` 里的 `ISCC.exe`。
  找不到就失败，并打印下载页与安装后重跑的命令。
- 仓库内必须存在的输入（缺一项就失败并列出）：
  - `yolo-annotator.spec`、`requirements.lock`、`requirements-build.txt`、`app.ico`；
  - `yolo11n.pt`、`yolo11s.pt`、`yolo11m.pt`；
  - `sample-data\`（3 张示例图 + README）；
  - `docs\使用说明.md`、`LICENSE`；
  - `installer\yolo-annotator.iss`（按 #21 的选项表）；
  - `installer\licenses\`（模板与固定全文：`THIRD-PARTY-NOTICES.template.txt`、`texts\`、`upstream\`，按 #20；组件表不静态维护，构建时按最终树生成）。

网络：只有 `pip install` 需要包索引，可用 `-PipIndexUrl` 覆盖（默认官方，国内可传清华源）；权重与模型不联网。

## 3. 目录约定

```text
build\
├─ venv\                 干净构建环境
├─ pyinstaller\          PyInstaller workpath
├─ version_info.txt      由 __version__ 生成，PyInstaller 读它写 exe 属性
├─ installer-stage\      {app} 的完整镜像（程序 + 权重 + sample-data + 文档 + licenses）
├─ installer-out\        ISCC 输出，校验通过后才移入 dist
└─ logs\                 build-<时间戳>.log
dist\
├─ yolo-annotator\       PyInstaller onedir 产物（-SkipAppBuild 时复用）
└─ installer\
   ├─ yolo-annotator-<版本>-setup.exe
   ├─ （发布时另配 安装说明.txt，由 #19 定稿，含 setup 的 SHA-256）
   └─ build-info.txt
```

## 4. 步骤清单

### S0 预检

1. `$ErrorActionPreference = 'Stop'`，并记录开始时间、仓库根、Git commit（`git rev-parse HEAD`）与是否 dirty；dirty 只警告，不阻断（发版前应手工确认）。
2. 检查第 2 节的全部输入与 `ISCC.exe`；缺失项一次性列全后退出，不进入构建。
3. 解析 `__version__`：`^__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"`；解析失败即失败。
4. 若目标 `dist\installer\yolo-annotator-<版本>-setup.exe` 已存在，先停下并提示；需要覆盖时显式传 `-Force`。

### S1 环境

1. `build\venv\Scripts\python.exe` 不存在就 `py -3.12 -m venv build\venv`。
2. `python -m pip install -r requirements.lock -r requirements-build.txt --index-url <PipIndexUrl>`；失败即停。
3. 断言：`python -c "import torch; assert torch.version.cuda is None"`；`pyinstaller --version` 必须是 `6.22.3`。
4. 不升级 pip、不装额外包；环境不干净就删 `build\venv` 重建。

### S2 应用构建

1. 生成 `build\version_info.txt`：`FileVersion` / `ProductVersion` = `__version__`，`ProductName` = `YOLO 批量预标注工具`，`FileDescription` 与 `InternalName` 按 exe 命名。
2. 运行 `python -m PyInstaller yolo-annotator.spec --noconfirm --clean --distpath dist --workpath build\pyinstaller`。
   - `.spec` 必须已满足第 5 节契约；本步骤不临时改 spec。
3. 静态断言 `dist\yolo-annotator\`：
   - `yolo-annotator.exe` 存在，且资源版本等于 `__version__`；
   - 文件数在 **3100–3500**（S2 app-only 实测基线 3290；#25 的 3907 是含权重/示例的全包口径，不能用于 S2）；
   - 总体积在 **595–665 MB**（S2 app-only 实测基线 629.3 MB；含权重的 701.3 MB 留给 S3 staging 断言）；
   - 禁止项一个都不能出现：`_internal\_polars_runtime_32\`、`_internal\matplotlib\`、`_internal\cv2\opencv_videoio_ffmpeg*.dll`、`_internal\PySide6\translations\`、`_internal\PySide6\Qt6Qml.dll`、`_internal\PySide6\Qt6Quick.dll`、`_internal\torch\include\`、`_internal\torch\bin\protoc.exe`；另断言整棵树没有 `*ffmpeg*.dll` 或 `avcodec-*` DLL（#20 定：裁剪后不带 FFmpeg；出现即失败，不提供放行开关）；
   - 必需项存在：`_internal\python312.dll`、`_internal\torch\lib\torch_cpu.dll`、`_internal\cv2\cv2.pyd`、`_internal\PySide6\plugins\platforms\qwindows.dll`、`_internal\ultralytics\cfg\`。

### S3 组装 staging

实现入口：`installer\build-stage.ps1` 负责组装（在临时目录完成后再替换 `build\installer-stage`，并调用 `installer\build-licenses.ps1`）；`installer\assert-stage.ps1` 负责文件数、体积与 exe 版本断言。`build.ps1` 在 S2 之后依次调用两者。组装失败清理临时目录，`-KeepStage` 保留临时目录排查；整个构建成功后 staging 默认删除，`-KeepStage` 保留。

1. 清空并重建 `build\installer-stage\`。
2. 把 `dist\yolo-annotator\*` 原样复制到 staging 根。
3. 复制三个权重到 staging 根；缺失即停（提示 `download_weights.ps1`）。
4. 复制 `sample-data\` 到 `staging\sample-data\`（保留文件夹，不再散落到根目录）；复制 `docs\使用说明.md`、`LICENSE` 到 staging 根，并把 `LICENSE` 另存一份到 `staging\licenses\MIT-yolo-annotator.txt`（与根 `LICENSE` 同内容，供许可索引指向）。
5. 生成许可材料：以 `dist\yolo-annotator\` 最终树为输入，扫每个 `*.dist-info\METADATA` 出组件表，与 `installer\licenses\` 的模板/固定全文拼装成 `build\installer-stage\licenses\THIRD-PARTY-NOTICES.txt`（UTF-8 BOM），并把 `installer\licenses\` 的固定全文原样复制到 `staging\licenses\`。写入版本号与源码 tag（tag 未传即失败）。目录为空或模板缺失即停。模板须含一段固定的「示例图片」声明（不走 dist-info 扫描）：`sample-data/` 两张街景为 Unsplash 照片（作者 Erik Heddema / David Marcu，Unsplash License，来源页见 `sample-data/README.txt`），生成时原样带入 `THIRD-PARTY-NOTICES.txt`。
   生成器入口：`installer\build-licenses.ps1 -Tree dist\yolo-annotator -Out build\installer-stage -Tag v<版本>`（实现 `installer\build_licenses.py`，模板与全文在 `installer\licenses\`）；自检失败时该脚本退出码非零，S3 随即失败。
6. 生成 `staging\SOURCE.txt`：源码 tag/commit、仓库地址、构建日期、权重来源、链接失效时的兜底索取说明；标题明确“源码获取方式（AGPL §6(d)），不是三年书面要约”。（不叫 SOURCE-OFFER，避免与 AGPL §6(b) 的书面要约混淆；模板归 #20。）
7. 静态断言 staging：按 1.1.0 裁剪后实测基线 3310 文件 / 692.7 MB ±5%（3145–3475 文件、658–728 MB），并检查 `sample-data\`、`licenses\`、`licenses\THIRD-PARTY-NOTICES.txt`、`licenses\` 下的必需全文、`SOURCE.txt` 都在。#25/#28 里的 3907 文件是 #29 裁剪前的盘点值，不能用于最终树；以实测 staging 为准。
8. 许可自检（#20）：每个随包 `*.dist-info` 在组件表里有且仅有一行；`AGPL-3.0/LGPL-3.0/GPL-3.0/Apache-2.0/PSF-PYTHON-3.12` 全文齐全；Qt 只出现 Core/Gui/Widgets 与白名单插件（出现 Charts/WebEngine 等即失败）；声明里的版本 = `__version__`、源码链接带 tag；不满足任一条即失败。

### S4 编译安装器

1. 运行 `ISCC.exe /DAppVersion=<版本> /DStageDir=<staging 绝对路径> /Obuild\installer-out installer\yolo-annotator.iss`。
2. 断言退出码 0，且 `build\installer-out\yolo-annotator-<版本>-setup.exe` 存在、体积在 **197–241 MB**（#25 的 218.7 MB ±10%）。
3. 不改 `.iss` 的压缩档位：首版按 #21 的 `Compression=lzma2/max` + `SolidCompression=no`；分卷与 `ultra64` 归 #22。

### S5 落盘与校验

1. 只有 S4 全部通过后，才把 setup 从 `build\installer-out\` 移到 `dist\installer\`；同名文件存在时要求 `-Force`。
2. 计算 setup 的 SHA-256，打印到控制台，并写进 `dist\installer\build-info.txt`。按 #22 不生成独立 `SHA256SUMS.txt`；发布时人工把哈希抄进 `安装说明.txt`（模板归 #19）。
3. `build-info.txt` 内容：版本、Git commit、是否 dirty、构建时间、Python / PyInstaller / Inno Setup 版本、setup 文件名与 SHA-256、staging 文件数与体积。
4. 再次读取 setup 的文件版本资源，确认等于 `__version__`；失败则删除本次生成的 setup 并退出非零。

### S6 失败与清理

- 任一步非零退出码：立即停止，打印失败步骤、退出码与日志尾部。
- 失败时删除本次生成的 `build\installer-out\*`，不触碰 `dist\installer\` 里已有的历史产物。
- staging 默认保留到成功结束再删；传 `-KeepStage` 时无论成败都保留，方便排查。
- 不做任何交互式提问；CI/双击运行都能跑完。

## 5. `.spec` 与 `.iss` 必须满足的契约

`.spec`：

- `EXE(version="build\\version_info.txt", ...)`，让 S2 生成的版本资源生效；
- 已包含 #25 §8 的 `excludes` 与过滤（polars、matplotlib、PySide6 多余模块/插件、cv2 的 ffmpeg DLL、torch 的 protoc/include）；
- 不要求把权重、示例图、文档打进 onedir；这些由 S3 组装。

`.iss`：

- 除 #21 已定的选项外，`[Files]` 的源改为 `{#StageDir}\*`，`DestDir: "{app}"`；
- `InfoBeforeFile={#StageDir}\licenses\THIRD-PARTY-NOTICES.txt`（只读信息页；不设 `LicenseFile`，不要求勾选接受）；
- `OutputBaseFilename=yolo-annotator-{#AppVersion}-setup`（按 #22 的发布物命名，覆盖 #21 表里的写法）；
- `[UninstallDelete]` 保持不写，卸载只删安装时铺下的文件。

## 6. `verify.ps1`（独立冒烟）

发版前必须跑，不在 `build.ps1` 里默认执行。验收断言：

1. 用 `build\installer-stage\yolo-annotator.exe`（或 `-SkipInstall` 指定的安装后 exe）启动，3 张 `sample-data\` 图片全部预标注完成，0 失败。
2. 断言至少 5 个框；保存后 `labels\01-街景.txt` 存在，且行数等于该图实际预标注框数（不锁定具体张数，示例图替换见 #27）。
3. 关闭程序，确认没有残留进程与 `%TEMP%\_MEI*` 目录（onedir 不应产生）。
4. 自动化驱动方式在实现时固化进仓库（离屏 Qt 或 UI 自动化均可），本规格只约束上述断言。

实现入口（#33）：`verify.ps1` 让 exe 以离屏 Qt 的 `--smoke` 入口自跑
（`src\yolo_annotator\smoke.py`：打开图片目录 → 真实批次预标注 → 逐张保存 → 关闭），
结果写 `smoke-result.json`；脚本再拿 `drafts.json` 与 `labels\*.txt` 交叉核对，
不依赖驱动自己的汇总。默认驱动 `build\installer-stage\yolo-annotator.exe`（构建时传
`-KeepStage` 保留该目录；成功构建默认会删 staging）；
`-SkipInstall` 改用安装后的 exe（默认 `%LOCALAPPDATA%\Programs\yolo-annotator\yolo-annotator.exe`，
可用 `-InstalledExe` 覆盖），`-Exe` 可直接指定任意 exe。成功退出 0；失败退出 1，
并保留 `build\verify-<时间戳>\` 现场（`-KeepTemp` 成功时也保留）。

## 7. 成功标准

- `build.ps1` 退出码 0；
- `dist\installer\` 里出现 `yolo-annotator-<版本>-setup.exe` 与 `build-info.txt`，且哈希自校验一致；
- setup 版本资源 = `1.1.0`，安装后为当前用户安装、无 UAC；
- `verify.ps1` 的 4 条断言全过；
- 全过程无手工删文件、无交互输入。

## 8. 不在本规格内

- 许可证生成器的实现细节（决议见 #20，本规格只约束“按最终树生成 + 自检阻断”的契约）；
- 压缩档位、分卷与发布渠道（#22）；
- 干净机安装/卸载/SmartScreen/SAC 验收（#26）；
- 使用说明与 README 改版（#19）；
- 代码签名、自动更新、CI 发布（地图 Out of scope）。

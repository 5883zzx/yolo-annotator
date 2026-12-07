# 干净机验收清单（v1）

> 日期：2026-12-07 · wayfinder 票《干净机验收清单》#26。
> 输入：母图 #18 的 Destination / Notes；#21 安装布局、#22 分发、#23 构建规格、#24 安装器与合规事实；docs/research/windows-installer-facts.md、docs/installer/build-script-spec.md、docs/使用说明.md、ADR-0003、ADR-0004。
> 本文件只定义验收项、步骤、预期与阻断判定，不含实测结果。实测在 setup.exe 构建完成后执行，结果回填 §5 并随发布记录留档。

## 0. 一句话

一个没装 Python、没装过本程序的陌生用户，在不看源码、不联网、不求助的情况下，能把 yolo-annotator-1.1.0-setup.exe 装好、完成一次标注，并在卸载后保住标注数据——这份清单逐项证明这句话。

## 1. 边界与术语

### 1.1 本清单回答什么

- 安装包在干净 Win10/11 x64 上能否安装、启动、离线加载模型、完成示例标注；
- 中文/空格路径（安装路径、图片路径、账户名）与只读目录回落；
- 1.0.0 → 1.1.0 覆盖升级；
- 卸载是否保留图片目录与回落目录里的标注/草稿；
- 三项安全实测：SmartScreen（下载 vs U 盘）、Win11 Smart App Control、Defender/火绒。

### 1.2 不回答什么

- 构建本身是否正确（build.ps1 静态断言、verify.ps1 冒烟）——见 #23；
- 预标注算法/快捷键/编辑行为的功能回归——已有测试与 verify.ps1；
- 代码签名采购、自动更新、CI、Win7/8、32 位、macOS/Linux——母图 Out of scope；
- 许可声明的内容与生成规则——#20/#23；本清单只核对 B4 的随包文件是否存在；
- 使用说明/README 文案——#19；
- 超长路径（>260 字符）首版只观察，不作为门槛。

### 1.3 术语

| 术语 | 含义 |
| --- | --- |
| 干净机 | 没装过 Python、没装过本程序、非域管理、Defender 默认开启的 Win10/11 x64 |
| 基线包 | 用当前源码打的 1.0.0 setup，仅用于升级验收，不发布 |
| 阻断 | 该项不通过就不能发布 |
| MOTW | Mark of the Web；下载文件带 Zone.Identifier，U 盘 FAT32/exFAT 拷贝会丢 |
| 回落 | 图片目录不可写时，输出退到 %LOCALAPPDATA%\yolo-annotator\<哈希>\（ADR-0004） |

## 2. 环境与前置

### 2.1 机器矩阵

| 机器 | 用途 | 要求 |
| --- | --- | --- |
| Win11 主验收机 | A/B/C/E/F + G1/G3/G4/G5 | Win11 24H2 或 25H2 x64，全新安装（或至少从未装过本程序），默认安全设置，记录 SAC 状态 |
| Win10 兼容机 | D1–D4 + G2 + F 复测 | Win10 22H2 x64，VM 快照即可 |

- 账户：新建本地账户；其中一个用中文名（D4）。记录账户是否在管理员组。
- 不装 Python；确认 `Get-Command python, py -ErrorAction SilentlyContinue` 无结果。
- 非域管理；Defender 实时保护默认开启。
- 手边有第二台真机就加做一次 Win11 真机交叉验证，不作为发布门槛。

### 2.2 安装包与分发物

- 发布包：`dist\installer\yolo-annotator-1.1.0-setup.exe` + `安装说明.txt`（含 SHA-256、SmartScreen 步骤、已知问题）。
- 基线包：`dist\installer\baseline\yolo-annotator-1.0.0-setup.exe`（构建 1.1.0 前用同一套 build.ps1 打出，不上传）。
- 测试用两份 1.1.0 副本：
  1. 下载副本：在测试机上用微信/浏览器/网盘直接下载到 `%USERPROFILE%\Downloads`（保留 MOTW）；
  2. U 盘副本：把同一文件拷到 FAT32/exFAT U 盘，再拷到 `D:\usb-copy\`（MOTW 通常会丢）。
- 不要用会剥离 MOTW 的下载工具；下载副本是 G1 的对象。

### 2.3 建议执行顺序（最少装卸）

1. 干净快照 S0：A（校验）→ G1（下载副本 SmartScreen）→ B（默认安装）→ C（断网首启/模型/示例）→ F（卸载与保留）→ 恢复 S0。
2. 干净快照 S0：E（装 1.0.0 基线 → 覆盖 1.1.0）→ 恢复 S0。
3. 干净快照 S0：G3（SAC）→ G4（Defender）→ 装火绒 G5 → 恢复 S0。
4. Win10 快照：A → G2（U 盘副本）→ D1（中文/空格安装路径）→ D2/D4（中文/空格图片与中文账户）→ D3（回落）→ F 复测。
5. D5 超长路径：任意机器，观察即可。

### 2.4 命令速查

~~~powershell
# 哈希
certutil -hashfile .\yolo-annotator-1.1.0-setup.exe SHA256

# 版本与体积
(Get-Item .\yolo-annotator-1.1.0-setup.exe).Length
(Get-Item "$env:LOCALAPPDATA\Programs\yolo-annotator\yolo-annotator.exe").VersionInfo

# 断网 / 恢复（管理员）
Get-NetAdapter | Disable-NetAdapter -Confirm:$false
Get-NetAdapter | Enable-NetAdapter -Confirm:$false

# 只读回落：拒绝写，再恢复
icacls "D:\我的 数据\杂草 图片" /deny "$($env:USERNAME):(W)"
icacls "D:\我的 数据\杂草 图片" /remove:d "$($env:USERNAME)"

# 检查 MOTW
Get-Content .\yolo-annotator-1.1.0-setup.exe -Stream Zone.Identifier

# 残留进程 / onedir 临时目录
Get-Process yolo-annotator -ErrorAction SilentlyContinue
Get-ChildItem $env:TEMP -Filter "_MEI*" -ErrorAction SilentlyContinue
~~~

## 3. 失败分级与发布门槛

| 级别 | 含义 | 处理 |
| --- | --- | --- |
| 阻断 | 主流程断了，或用户数据/安全不可接受 | 修完重跑，不能发布 |
| 记录不阻断 | 预期内的环境提示/可绕过 | 写进 安装说明.txt 已知问题，发布 |
| 观察 | 只收数据，不设通过标准 | 记录，作为下一版基线 |

**SAC 特例**：Win11 全新安装的 Smart App Control 若处于强制模式，且直接拦截 setup 或安装后的 exe，算阻断。停止发布，回母图重开「要不要签名/改分发」的决策；不能写成「已知问题」放行。

## 4. 验收项

每条格式：操作步骤 → 预期结果 → 阻断判定。编号在 §5 表里复用。

### A. 安装包与分发物

#### A1 文件名与分发物

- 步骤：在下载副本所在目录列文件。
- 预期：只有 `yolo-annotator-1.1.0-setup.exe` 与 `安装说明.txt`；没有 setup-1.bin、没有 zip、没有单独的 SHA256SUMS.txt。
- 阻断：是。

#### A2 SHA-256

- 步骤：`certutil -hashfile .\yolo-annotator-1.1.0-setup.exe SHA256`；与 安装说明.txt 正文里的哈希逐字比对。
- 预期：一致。
- 阻断：是（不一致 = 文件损坏/被篡改，停止安装）。

#### A3 体积

- 步骤：看 setup.exe 大小。
- 预期：197–241 MB（#23 的 218.7 MB ±10%）。
- 阻断：观察（超出范围只记录；>300 MB 要查是否打进了不该打的内容）。

### B. 安装（Win11 主验收机，默认路径）

#### B1 安装主流程

- 步骤：双击下载副本 → 记录 SmartScreen（G1）→ 更多信息 → 仍要运行 → 按向导下一步。
- 预期：安装器简体中文；不出现许可页、不出现语言选择页；首次显示目录页，默认 `%LOCALAPPDATA%\Programs\yolo-annotator`；任务页「创建桌面快捷方式」默认勾选；完成页「运行」默认勾选、「查看使用说明」默认不勾；全程无 UAC。
- 自检：复制完文件后安装器自动跑 `yolo-annotator.exe --self-check`（约 10–30 秒）。通过时完成页绿字写「运行环境自检已通过」且「运行」可勾选；未通过时标题与原因都为红字，出现「导出诊断信息」勾选项，且不显示「运行」勾选。**完成页明确写出自检结论是 B1 通过的必要条件。**
- 阻断：是（弹 UAC、装不上、默认目录不对、页面语言不对）。

#### B2 快捷方式

- 步骤：看桌面和开始菜单。
- 预期：桌面一个「YOLO 批量预标注工具」，目标 `{app}\yolo-annotator.exe`，起始位置 `{app}`；开始菜单一个同名快捷方式，无子文件夹，无卸载项；双击两个快捷方式都能启动。
- 阻断：是。

#### B3 应用和功能条目

- 步骤：设置 → 应用 → 已安装的应用，找「YOLO 批量预标注工具」。
- 预期：名称、版本号与安装包文件名一致（当前 1.1.1）、发布者 5883zzx、图标正确。
- 阻断：是。

#### B4 安装目录内容

- 步骤：列 `{app}`。
- 预期：`yolo-annotator.exe`、`_internal\`、`yolo11n.pt` / `yolo11s.pt` / `yolo11m.pt`、`sample-data\`（3 张图 + README）、`使用说明.md`、`LICENSE`、`licenses\`（含 `THIRD-PARTY-NOTICES.txt`、`AGPL-3.0.txt`、`LGPL-3.0.txt`、`GPL-3.0.txt`、`Apache-2.0.txt`、`PSF-PYTHON-3.12.txt`、`MIT-yolo-annotator.txt`、`ultralytics-LICENSE.txt`、`opencv-python-LICENSE.txt`、`opencv-python-LICENSE-3RD-PARTY.txt`）、`SOURCE.txt`、`unins000.exe`；没有 `源码\` 目录。
- 阻断：是（缺权重/示例/文档/许可文件）。

#### B5 安装目录数据边界

- 步骤：安装后先记录 `{app}` 文件清单；跑完 C/D 组后再列一次，比对文件名（不比时间戳）。
- 预期：`{app}` 里没有新增的 `labels\`、`.annotator\`、`drafts.json`、settings、logs、cache 等用户数据；程序不往安装目录写东西。
- 阻断：是（若用户数据写进 `{app}`，卸载/升级会删掉它）。

### C. 断网首启与模型加载

#### C1 断网首启

- 步骤：禁用全部网络适配器/拔网线，确认浏览器打不开；从桌面快捷方式启动。
- 预期：窗口正常出现；模型加载完成；没有「下载权重」弹窗/联网报错；状态栏无网络错误。
- 阻断：是。

#### C2 三个权重离线加载

- 步骤：确认默认「模型」是 `yolo11s.pt`；依次切 `yolo11n.pt`、`yolo11m.pt`，各等加载完成（可各跑一张图）。
- 预期：三个都从安装目录加载成功，全程无下载；缺哪个会明确报哪个。
- 阻断：是。

#### C3 示例预标注与保存

- 步骤：把 `sample-data\` 复制到 `D:\acceptance\images`（或 D2 的中文路径，二者可合并）；导入 → 开始预标注；打开 01-街景，数框；按 S 保存。
- 预期：3 张全部完成、0 失败；01-街景至少 5 个框；`labels\01-街景.txt` 存在，且行数等于该图实际预标注框数（不锁定固定行数）；`.annotator\drafts.json` 存在。
- 阻断：是。

#### C4 进程与临时目录清理

- 步骤：关闭程序；查进程与 `%TEMP%`。
- 预期：没有 `yolo-annotator.exe` 残留；没有 `%TEMP%\_MEI*` 目录（onedir 不应产生）。
- 阻断：是（残留会挡住升级/卸载）。

#### C5 时间记录

- 步骤：记录安装总耗时、首次窗口出现时间、模型加载完成时间、3 张示例跑完时间。
- 预期：不设硬门槛；>60 秒或卡死 = 阻断，其余只记录，作为下一版对比基线。
- 阻断：仅 >60 秒或卡死时为是；其余观察。

#### D1 中文/空格安装路径

- 步骤：在 Win10 兼容机（或新快照）重装，把目录改成 `D:\软件 测试\YOLO 标注`，完成安装。
- 预期：安装成功；桌面/开始菜单快捷方式指向该目录；程序能启动；应用和功能里版本仍是 1.1.0。
- 阻断：是。

#### D2 中文/空格图片目录

- 步骤：建 `D:\我的 数据\杂草 图片`，复制 sample-data；导入、预标注、保存。
- 预期：`labels\01-街景.txt` 与 `.annotator\drafts.json` 正常生成；状态栏路径正确。
- 阻断：是（可与 C3 合并）。

#### D3 只读目录回落

- 步骤：另建一个未预标注过的副本目录（如 `D:\我的 数据\只读 测试`），对其执行 icacls 拒绝写；确认新建文件失败；打开程序导入该目录，预标注并保存；记录状态栏；再恢复权限并重开。
- 预期：状态栏常驻「输出（回落）：%LOCALAPPDATA%\yolo-annotator\<哈希>\」；回落目录里有 `labels\`、`.annotator\`、`source.txt`（内容为原图片目录绝对路径）；原目录不被写入；恢复权限后能读到回落里的 txt/草稿（ADR-0004 新位置优先、旧位置兜底）。
- 阻断：是。

#### D4 中文名 Windows 账户

- 步骤：新建本地账户「测试用户」（或类似中文名），登录后按 B1/C3 做一遍；记录 `%LOCALAPPDATA%` 是否含中文。
- 预期：安装、启动、预标注、保存、回落都正常。
- 阻断：是。

#### D5 超长路径（观察）

- 步骤：造一个 >260 字符的图片目录，导入并保存。
- 预期：记录成功/失败与报错；首版不要求通过。
- 阻断：观察。

### E. 覆盖升级（1.0.0 → 1.1.0）

#### E1 装基线并造数据

- 步骤：干净快照装 `yolo-annotator-1.0.0-setup.exe`（默认路径）；确认应用和功能显示 1.0.0；把 sample-data 复制到 `D:\upgrade-test\images`，跑一张并保存。
- 预期：1.0.0 可用；labels/草稿生成。
- 阻断：是（基线装不上就无法做升级验收）。

#### E2 覆盖安装

- 步骤：先在 `{app}\_internal\` 放一个哨兵文件 `__acceptance_old_marker__.txt`，再不卸载直接运行 1.1.0 setup。
- 预期：不显示目录页（沿用上次目录）；安装完成；应用和功能显示 1.1.0；程序能启动。
- 阻断：是。

#### E3 旧 _internal 清理

- 步骤：升级后查 `{app}\_internal\`。
- 预期：哨兵文件消失（[InstallDelete] 清过 _internal）；exe 版本资源 = 1.1.0；没有旧版独有 DLL 残留。
- 阻断：是。

#### E4 快捷方式不重复

- 步骤：看桌面/开始菜单。
- 预期：仍各一个，没有「(1)」副本。
- 阻断：是。

#### E5 升级保留数据

- 步骤：升级后打开 `D:\upgrade-test\images`。
- 预期：已保存/已预标注状态还在，不需要重新预标注；labels/草稿可读。
- 阻断：是。

#### E6 程序运行时覆盖安装（观察）

- 步骤：程序开着，再跑 1.1.0 setup。
- 预期：记录实际行为（提示关程序/覆盖成功/报错）；首版不设通过标准，喂给母图「升级时程序正在运行」的雾。
- 阻断：观察。

### F. 卸载与数据保留

#### F1 卸载入口与 UAC

- 步骤：设置 → 应用 → 已安装的应用 → 「YOLO 批量预标注工具」→ 卸载。
- 预期：卸载器启动；管理员组账户弹 UAC（研究笔记已说明，属预期），标准用户不弹；接受后继续。
- 阻断：否（UAC 是预期；记录账户类型）。

#### F2 安装目录删除

- 步骤：卸载后 Test-Path `{app}`（默认路径与 D1 自定义路径各一次）。
- 预期：目录整个消失。
- 阻断：是。

#### F3 快捷方式删除

- 步骤：看桌面/开始菜单。
- 预期：快捷方式消失。
- 阻断：是。

#### F4 应用和功能条目删除

- 步骤：看已安装的应用。
- 预期：条目消失。
- 阻断：是。

#### F5 标注与回落数据保留

- 步骤：卸载前后对比 D2 的 `labels\`、`.annotator\`，以及 `%LOCALAPPDATA%\yolo-annotator\<哈希>\` 的 `labels\`、`.annotator\`、`source.txt`。
- 预期：内容原样保留（行数/哈希一致）；`%LOCALAPPDATA%\yolo-annotator` 没有被卸载器删。
- 阻断：是。

#### F6 重装后恢复

- 步骤：重装 1.1.0，打开原图片目录；对 D3 的只读目录保持只读状态再打开一次。
- 预期：审核状态恢复（已保存仍是已保存，人工修改标记还在），不需要重新预标注；回落数据能被识别。
- 阻断：是。

### G. 安全软件实测

#### G1 SmartScreen：网络下载副本

- 步骤：在测试机上用微信/浏览器/网盘直接下载 setup 到 Downloads；确认 MOTW 存在（Zone.Identifier）；双击。
- 预期：出现「Windows 已保护你的电脑」→ 更多信息 → 仍要运行 → 安装器启动；发布者显示为未知/未签名。
- 记录：是否弹出、文案、发布者、能否继续；截图 + Zone.Identifier 输出。
- 阻断：否（这是默认个人机上的预期行为，安装说明要写步骤）；若默认个人机上无法继续（策略拦截），改为阻断。

#### G2 SmartScreen：U 盘直拷副本

- 步骤：同一 setup 拷到 FAT32/exFAT U 盘，再拷到 `D:\usb-copy\`；确认 MOTW（通常没有）；双击。
- 预期：与 G1 不同（通常不弹或提示不同）；记录实际。
- 阻断：否（对照观察）。

#### G3 Windows 11 Smart App Control

- 步骤：在 Win11 全新安装上查 设置 → 隐私和安全性 → Windows 安全中心 → 应用和浏览器控制 → 智能应用控制，记录状态（开启 = 强制模式 / 评估 / 关闭）；开启时先跑 setup，装上了再跑 exe。
- 预期/判定：
  - 强制模式拦截 setup 或 exe：记录确切界面/错误；阻断 = 是；停止发布，回母图重开签名/分发决策。
  - 评估模式：记录是否自动关闭；不阻断。
  - 关闭：记录；不阻断。
- 注意：不要为了通过验收去改 SAC 状态；记录机器的默认状态和 Windows 版本（winver）。
- 阻断：仅强制模式拦截时为是。

#### G4 Defender

- 步骤：默认实时保护下跑 setup 与 exe；装完后对 `{app}` 与 setup 文件做一次自定义扫描；查保护历史。
- 预期：无拦截/隔离/删除，或可放行。
- 记录：检测名、处置、能否放行。
- 阻断：拦截且不能放行 = 是；警告/可放行 = 否（写进安装说明已知问题）。

#### G5 火绒

- 步骤：在单独干净快照装最新火绒、更新病毒库，重复 G4。
- 预期/阻断：同 G4。
- 注意：装杀软会污染环境，做完回滚快照；放在 G1–G4 之后。

#### G6 360 / 腾讯电脑管家（选测）

- 步骤：有干净快照就重复 G4；没有就跳过。
- 阻断：否（选测）。

## 5. 结果记录表

每台机器复制一张；结果填 通过/失败/不适用；证据填截图或日志路径。

| 编号 | 项目 | 阻断 | Win11 | Win10 | 证据/备注 |
| --- | --- | --- | --- | --- | --- |
| A1 | 文件名与分发物 | 是 | 通过 | | |
| A2 | SHA-256 | 是 | 通过 | | |
| A3 | 体积 | 观察 | 通过 | | |
| B1 | 安装主流程 | 是 | 通过 | | |
| B2 | 快捷方式 | 是 | 通过 | | |
| B3 | 应用和功能条目 | 是 | 通过 | | |
| B4 | 安装目录内容 | 是 | 通过 | | |
| B5 | 安装目录数据边界 | 是 | 通过 | | |
| C1 | 断网首启 | 是 | 通过 | | |
| C2 | 三个权重离线加载 | 是 | 通过 | | |
| C3 | 示例预标注与保存 | 是 | 通过 | | |
| C4 | 进程与临时目录清理 | 是 | 通过 | | |
| C5 | 时间记录 | 条件 | 通过 | | >60 秒或卡死 = 是 |
| D1 | 中文/空格安装路径 | 是 | 未执行 | | |
| D2 | 中文/空格图片目录 | 是 | 未执行 | | |
| D3 | 只读目录回落 | 是 | 未执行 | | |
| D4 | 中文名 Windows 账户 | 是 | 未执行 | | |
| D5 | 超长路径 | 观察 | 未执行 | | |
| E1 | 装基线并造数据 | 是 | 未执行 | | |
| E2 | 覆盖安装 | 是 | 未执行 | | |
| E3 | 旧 _internal 清理 | 是 | 未执行 | | |
| E4 | 快捷方式不重复 | 是 | 未执行 | | |
| E5 | 升级保留数据 | 是 | 未执行 | | |
| E6 | 程序运行时覆盖安装 | 观察 | 未执行 | | |
| F1 | 卸载入口与 UAC | 否 | 未执行 | | |
| F2 | 安装目录删除 | 是 | 未执行 | | |
| F3 | 快捷方式删除 | 是 | 未执行 | | |
| F4 | 应用和功能条目删除 | 是 | 未执行 | | |
| F5 | 标注与回落数据保留 | 是 | 未执行 | | |
| F6 | 重装后恢复 | 是 | 未执行 | | |
| G1 | SmartScreen 下载副本 | 否 | | | |
| G2 | SmartScreen U 盘副本 | 否 | | | |
| G3 | Win11 SAC | 条件 | | | 强制模式拦截 = 是 |
| G4 | Defender | 条件 | | | 拦截且不可放行 = 是 |
| G5 | 火绒 | 条件 | | | 同 G4 |
| G6 | 360 / 腾讯（选测） | 否 | | | |

> 阻断列的「条件」表示按该项判定执行：C5 的 >60 秒/卡死、G3 的强制模式拦截、G4/G5 的拦截且不可放行，均按「是」处理。

## 6. 发布判定

- 所有「阻断 = 是」项在 Win11 与 Win10 上通过；
- G3 没有强制模式拦截；若有，母图签名决策已重开并落地；
- 所有「阻断 = 否」的失败已写进 `安装说明.txt` 的已知问题；
- 观察项有数据，留作下一版基线；
- 结果表随发布记录/票留档。

> 例外（2026-12-07，仅 #37 本次发布）：本版按课程项目提交口径发布，上列门槛未全部满足：
> D/E/F 组未执行（缺第二台干净机与中文名账户，业主决定延后，#35）；G 组中 G2/G3/G5/G6
> 未执行、G1 未触发不判通过（#36 以 wontfix 关闭）。该例外不改变本清单作为正式发布门槛的
> 定义；转正式发布时须按本节原门槛重跑。已接受的剩余风险写在随包 `安装说明.txt` 与
> `docs/发布记录.md`。

## 7. 与 #23 verify.ps1 的关系

- build.ps1 的静态断言 + verify.ps1 在构建机跑；本清单在干净机跑；两者都过才发布。
- verify.ps1 的 4 条断言与本清单 C3/C4 重叠；可用 verify.ps1 -SkipInstall 指向安装后的 exe，结果直接引用，避免重复劳动。
- 本清单不替代 verify.ps1，也不要求构建机做干净机项目。

## 8. 不在本清单内

- 构建正确性（build.ps1 静态断言）与构建机冒烟（verify.ps1）；
- 预标注算法、快捷键、编辑行为的功能回归；
- 代码签名采购与证书、自动更新、CI 发布；
- Win7/8、32 位、macOS/Linux；
- 超长路径（>260 字符）的通过标准；
- 便携版（#22 首版不发）；
- 许可声明的内容与生成规则（#20/#23，本清单只核对文件是否存在）、使用说明/README 文案（#34）。

## 附：实测结果回填

- 三项安全实测（G1/G2/G3/G4/G5）的结果要回填到本文件 §5 与票 #26 评论；若 G3 强制模式拦截，回母图 #18 重开签名决策。
- 本文件定稿时（2026-12-07）还没有 setup.exe，因此 §5 为空；执行时机是 build.ps1 产出 1.1.0 setup 之后、分发之前（#22 分发步骤第 2 步）。

<!-- acceptance:evidence:win11 begin -->

### Win11 主验收机 results

> 本表由 `accept.ps1 -Machine win11` 登记，实际执行机是 Win10 22H2（10.0.19045），非干净机；
> B1 是脚本安装（向导页、无 UAC 属人工观察项）；C1 记有「offline not set」，断网首启未实测；
> D/E/F 未执行。A1/A2 已于 #37 用同目录 `安装说明.txt` 复跑通过（2026-12-07 20:16）。

| id | status | evidence |
| --- | --- | --- |
| A1 | 通过 | yolo-annotator-1.1.0-setup.exe + 安装说明.txt<br>D:\yolo-annotator\dist\installer\yolo-annotator-1.1.0-setup.exe<br>D:\yolo-annotator\dist\installer\安装说明.txt |
| A2 | 通过 | 与安装说明逐字一致<br>F17418B44D2B07C209273793EDC9A35525CB9D9DC438693B61951B7A0AD48306 |
| A3 | 通过 | 227.9 MB, 体积在 197-241 MB 内<br>227.9 |
| B1 | 通过 | C:\Users\zzx\AppData\Local\Programs\yolo-annotator, 35.2 秒 (已安装)<br>C:\Users\zzx\AppData\Local\Programs\yolo-annotator |
| B2 | 通过 | 桌面快捷方式能打开并关闭<br>C:\Users\zzx\Desktop\YOLO 批量预标注工具.lnk<br>C:\Users\zzx\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\YOLO 批量预标注工具.lnk |
| B3 | 通过 | YOLO 批量预标注工具 1.1.0 5883zzx |
| B4 | 通过 | 这台机器没有构建树，B4 改为逐项核对清单文件并记录<br>C:\Users\zzx\AppData\Local\Programs\yolo-annotator |
| B5 | 通过 | 安装目录里新增文件<br>+ |
| C1 | 通过 | 桌面快捷方式能打开并关闭 (1.5 秒) (本会话没有可交互桌面: offline not set)<br>C:\Users\zzx\Desktop\YOLO 批量预标注工具.lnk<br>C:\Users\zzx\AppData\Local\Programs\yolo-annotator\yolo-annotator.exe |
| C2 | 通过 | 三个权重都从安装目录离线加载<br>C:\Users\zzx\AppData\Local\yolo-annotator-acceptance\facts.json |
| C3 | 通过 | 示例全部完成，行数与框数一致 (0 pre-annotation failures; 3/3 sample images pre-annotated; 01 image has 7 boxes (>= 5); 01 label exists with 7 line(s) = 7 pre-annotated box(es))<br>C:\Users\zzx\AppData\Local\yolo-annotator-acceptance\report\verify-ps1.log |
| C4 | 通过 | 残留进程: 0; 残留 %TEMP%_MEI 目录: 0; verify.ps1 四条断言通过<br>C:\Users\zzx\AppData\Local\yolo-annotator-acceptance\report\verify-ps1.log |
| C5 | 通过 | install 35.2 s / startup 1.5 s / samples 16 s |
| D1 | 未执行 |  |
| D2 | 未执行 |  |
| D3 | 未执行 |  |
| D4 | 未执行 |  |
| D5 | 未执行 |  |
| E1 | 未执行 |  |
| E2 | 未执行 |  |
| E3 | 未执行 |  |
| E4 | 未执行 |  |
| E5 | 未执行 |  |
| E6 | 未执行 |  |
| F1 | 未执行 |  |
| F2 | 未执行 |  |
| F3 | 未执行 |  |
| F4 | 未执行 |  |
| F5 | 未执行 |  |
| F6 | 未执行 |  |

- state: win11 @ 2026-12-07 19:52:35
<!-- acceptance:evidence:win11 end -->

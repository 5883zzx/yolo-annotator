# Windows 一键安装包事实核查（Inno Setup / NSIS / MSIX / PyInstaller / 代码签名 / SmartScreen）

> 分发合规（AGPL 义务、第三方声明、源码获取方式）另见专篇 [agpl-3.0-distribution-facts.md](agpl-3.0-distribution-facts.md)，本文只留结论与链接。

> 核查日期：2026-12-07。软件基线：Inno Setup **7.1.1**（2026-10-28 发布，官方推荐版本；6.x 见旧版下载页）、NSIS 3.x（官方手册）、PyInstaller **6.22.3**（文档站当前版本）、torch **2.15.0**（PyPI 当前版）、Ultralytics 文档站 2026-12 版（YOLO26 为最新代，YOLO11 为上一代）、Microsoft Learn（2026-11 更新）。
> 原则：只记录能从官方文档、官方源码/手册或许可证原文直接读到的事实；未能核实的条目显式标 TODO。本文只做事实核查，未安装任何软件、未修改代码。

## 0. 项目现状（核查对象）

- 现状：PyInstaller onedir，`dist\yolo-annotator` 约 **944 MB / 4243 个文件**；目标为中文 Windows 个人电脑；要求双击 setup.exe → 下一步 → 自动建快捷方式 → 装完离线可用，不装 Python。
- 本文所有“结论”只针对这个形态：**一个已经自带 Python 运行时与全部依赖的目录树**，安装器要做的事就是“把目录树铺到用户可写位置 + 建快捷方式 + 可卸载”。

## 1. Inno Setup

**事实**
- 官方推荐版本 7.1.1 于 2026-10-28 发布（另有 6.x 旧版下载页）；Inno Setup 7 增加了扩展长度路径支持，官方称“移除了 MAX_PATH 限制”，且 32/64 位安装器都可由任一版本构建。
  来源：<https://jrsoftware.org/isdl.php>
- 官方功能清单明确包含：非管理员（non administrative）安装、生成单个 EXE、磁盘分卷（disk spanning）、完整卸载、桌面/开始菜单快捷方式、LZMA/LZMA2 压缩、多语言、数字签名安装包与卸载器、静默安装。
  来源：<https://jrsoftware.org/inno-setup>
- `PrivilegesRequired` 取 `admin`（默认）或 `lowest`。`lowest` 时“即使由管理员组成员启动也不会请求提权，始终以非管理员安装模式运行”；文档同时警告：不确定安装能在无特权账户下成功时不要用。
  来源：<https://jrsoftware.org/ishelp/topic_setup_privilegesrequired.htm>
- `PrivilegesRequiredOverridesAllowed` 可放开 `commandline`（`/ALLUSERS`、`/CURRENTUSER`）或 `dialog`（让用户选安装范围）。
  来源：<https://jrsoftware.org/ishelp/topic_setup_privilegesrequiredoverridesallowed.htm>
- `DefaultDirName` 是必填指令；示例给出 `{autopf}\My Program`（通常显示为 `C:\Program Files\My Program`）与 `{sd}\MyProg`；`UsePreviousAppDir` 默认 yes，升级时沿用上次目录。
  来源：<https://jrsoftware.org/ishelp/topic_setup_defaultdirname.htm>
- 快捷方式在 `[Icons]` 段定义（`Name` + `Filename`，可用 shell 文件夹常数）；文档示例即“开始菜单项 + 卸载项”，并给出 `{commondesktop}`/`{commonprograms}`/`{group}` 等写法。
  来源：<https://jrsoftware.org/ishelp/topic_iconssection.htm>
- 安装范围常数：同名机制里 `autodesktop` 与 `commondesktop`/`userdesktop` 并列，`{group}` 在非管理员安装模式下改到当前用户配置；文档明确 `common*` 指所有用户、`user*` 指运行安装的账户。
  来源：<https://jrsoftware.org/ishelp/topic_consts.htm>
- 可选任务（桌面图标复选框等）用 `[Tasks]` 段，示例正是 `desktopicon` 与 `desktopicon\user`（`exclusive`、默认 `unchecked`），由 `[Icons]` 条目通过 `Tasks:` 参数关联。
  来源：<https://jrsoftware.org/ishelp/topic_taskssection.htm>
- 卸载器：`Uninstallable` 默认 **yes**，即自动包含卸载器并登记卸载信息；`[UninstallDelete]` 用于额外清理应用自建文件/目录。
  来源：<https://jrsoftware.org/ishelp/topic_setup_uninstallable.htm>、<https://jrsoftware.org/ishelp/topic_uninstalldeletesection.htm>
- 压缩：`Compression` 默认 **lzma2/max**；可选 `zip`/`bzip`/`lzma`/`lzma2` 及各级别（含 `ultra`/`ultra64`）。文档给出各级别字典大小与压缩内存（max: 解压 8 MB 字典 / 压缩约 98 MB；ultra64: 64 MB / 742 MB）；LZMA2 对不可压缩数据的膨胀约 0.005%。
  来源：<https://jrsoftware.org/ishelp/topic_setup_compression.htm>
- `SolidCompression` 默认 **no**；开启后所有文件压成一个流、压缩率更高，但失去随机访问、解压变慢。
  来源：<https://jrsoftware.org/ishelp/topic_setup_solidcompression.htm>
- 多语言：`[Languages]` 段按 `.isl` 文件加载；默认语言按用户 UI 语言匹配，简体中文与繁体中文在匹配时互斥排除；`ShowLanguageDialog` 默认 yes。
  来源：<https://jrsoftware.org/ishelp/topic_languagessection.htm>
- 简体中文是**官方翻译**（维护者 Zhenghan Yang，标注 6.5.0+），官方翻译随 Inno Setup 一起捆绑发布，无需另下载。
  来源：<https://jrsoftware.org/inno-setup/translations>
- 数字签名：`SignTool` 指令可签名 Setup、卸载器（及临时自拷贝，除非 `SignedUninstaller=no`）以及 `[Files]` 中带 `sign` 标记的源文件；文档提示“Setup 有有效签名时用户不会看到 unidentified program 警告”，并警告自行编译后手签会漏签临时自拷贝，可能被 Defender ASR 规则拦截。
  来源：<https://jrsoftware.org/ishelp/topic_setup_signtool.htm>
- 同一页明确：**如果使用 SignTool 且安装包数据量大，建议开启磁盘分卷并把 `DiskSliceSize` 设为 `max`**，否则“用户可能在启动 Setup 后经历很长延迟”，原因是 Windows 要对全部数据验证数字签名。
  来源：<https://jrsoftware.org/ishelp/topic_setup_signtool.htm>
- 许可：官网写明 Inno Setup 是受版权保护的软件，“分发与使用有一些限制，详见 LICENSE.TXT”，并写“所有商业用户被请求购买商业许可”。商业许可页 Q&A 明确：**并非强制**（"It is not strictly required"），但年收入超过 5000 美元的营利组织/个人属于商业用户；**部署/运行用 Inno 构建的安装包本身不算“使用” Inno**；尚未发布产品时可稍后购买。
  来源：<https://jrsoftware.org/inno-setup>、<https://jrsoftware.org/inno-setup/purchase>
- 官方 FAQ 明确：“Inno Setup places no arbitrary limits on how many files, shortcuts, registry entries, etc.”——文件数没有硬上限。
  来源：<https://jrsoftware.org/isfaq.php>
- 6.5.2（2025-09-10）的发布说明：“The size limit of 2 GB for a single Setup.exe and for disk slices has been removed”；不启用分卷时单个 Setup.exe 上限从近 2 GB 提到“nearly 4 GB”（接近 Windows 支持的极限）；但大体积（尤其是已签名的）exe 启动仍慢，官方因此仍建议对大包启用磁盘分卷。
  来源：<https://jrsoftware.org/files/is6-whatsnew.htm>（6.5.2 段）
- 非管理员安装模式有个反直觉细节：若安装时“管理员权限其实可用”（用户属于管理员组），卸载器会被标记为需要管理员权限（与管理员安装模式相同），即使安装本身没有提权。
  来源：<https://jrsoftware.org/ishelp/topic_admininstallmode.htm>

### 1.1 安装布局与身份（2026-12-07 补查，票 21 决策前提）

- 非管理员安装模式（`PrivilegesRequired=lowest`）下，`auto*` 常数走“非管理员”那一列：`{autopf}` → `{userpf}`，`{autoprograms}` → `{userprograms}`。`{userpf}` 在 Windows 7+ 是“当前用户的 Program Files”（Win10/11 即 `%LOCALAPPDATA%\Programs`）；只有 Win7 之前才回落到 `{localappdata}\Programs`。因此 `DefaultDirName={autopf}\yolo-annotator` 与写死 `{localappdata}\Programs` 在目标机器上是同一条路径。
  来源：<https://jrsoftware.org/ishelp/topic_consts.htm>
- `AppId` 默认等于 `AppName`；**不用于任何显示**；值写进 `unins???.dat`，后续安装只有 AppId 相同才会追加到同一份卸载日志；卸载注册表键名 = `AppId` + `_is1`。
  来源：<https://jrsoftware.org/ishelp/topic_setup_appid.htm>
- `AppVersion` 在未设 `AppVerName` 时必填，显示在“应用和功能”的 Version 列，并用于卸载注册表的 MajorVersion/MinorVersion。
  来源：<https://jrsoftware.org/ishelp/topic_setup_appversion.htm>
- `UsePreviousAppDir` 默认 yes：启动时查注册表，同一 AppId 已装则用旧目录作默认值；`Uninstallable=no` 的旧安装没有这些注册项，无法沿用。
  来源：<https://jrsoftware.org/ishelp/topic_setup_usepreviousappdir.htm>
- `DisableProgramGroupPage` 默认 auto：找到上次安装的开始菜单文件夹名时不显示该页。
  来源：<https://jrsoftware.org/ishelp/topic_setup_disableprogramgrouppage.htm>
**对本项目的结论**
- 选型：Inno Setup 7.1.1（官方推荐）或 6.x（保守），完全覆盖“当前用户安装 + 快捷方式 + 卸载 + LZMA2 + 简体中文 + 签名”全部需求，零运行时依赖。
- 关键指令：`PrivilegesRequired=lowest`、`DefaultDirName={autopf}\yolo-annotator`、`Compression=lzma2/max`、`[Languages] MessagesFile: "compiler:Languages\ChineseSimplified.isl"`、`[Tasks] Name: desktopicon`、`[Icons]` 用 `{autodesktop}\YOLO Annotator` 与 `{group}\...`、`Uninstallable=yes`（默认）。
- 4243 个文件没有数量上限（FAQ）；944 MB 远低于单文件 near-4 GB 的上限（6.5.2 起）。真正需要实测的是**压缩耗时、安装耗时与包体**（见第 7 节 TODO）。
- **“零 UAC”只保证安装过程**：在管理员组账户上，卸载器会被标记为需要管理员权限，卸载时会弹 UAC。这一条会写进干净机验收，不能向用户承诺“全程无 UAC”。
- 若签名：944 MB 的 Setup 会因签名校验在启动时明显变慢，官方给的解法是磁盘分卷——但这会变成 `setup.exe + setup-1.bin`，与“单个 setup.exe”体验冲突，需要在“签名”与“单文件”之间做取舍。
- 商业许可：个人/小规模（年收入 ≤ 5000 美元）不强制购买；如果是公司产品，按官方“请求”买商业许可即可，不买也不影响分发合法性表述（官网只说 requested）。

## 2. NSIS

**事实**
- `RequestExecutionLevel` 的值写入安装包/卸载器的 manifest：`user` 表示“请求用户普通权限、不提权”，`highest` 表示请求当前用户可用的最高权限。
  来源：<https://nsis.sourceforge.io/Reference/RequestExecutionLevel>（官方手册 4.9.x；本次直连被 Cloudflare 拦截，文本取自 NSIS 官方手册 PDF 同一段落）
- `SetShellVarContext current|all` 决定 `$SMPROGRAMS`、`$DESKTOP` 等 shell 文件夹指向当前用户还是所有用户；**默认 current**。
  来源：<https://nsis.sourceforge.io/Reference/SetShellVarContext>
- 默认安装目录由 `InstallDir` 指定（如 `$PROGRAMFILES\...`）；做当前用户安装时的通行写法是 `InstallDir "$LOCALAPPDATA\Programs\<App>"` 配合 `RequestExecutionLevel user`。
  来源：<https://nsis.sourceforge.io/Reference/InstallDir>、<https://nsis.sourceforge.io/Reference/RequestExecutionLevel>
- 快捷方式用 `CreateShortCut [/NoWorkingDir] link.lnk target.file [parameters [icon.file [icon_index_number [start_options ...]]]]`；建快捷方式前通常先 `SetOutPath` 以设定“起始位置”。
  来源：<https://nsis.sourceforge.io/Reference/CreateShortCut>
- 卸载器由 `WriteUninstaller [Path\]exename.exe` 生成，**只能写在安装 Section/函数里，且脚本必须已有 Uninstall Section**；卸载逻辑（删文件、删注册表、删快捷方式）要自己在 `[Uninstall]` 段写。
  来源：<https://nsis.sourceforge.io/Reference/WriteUninstaller>
- 压缩：`SetCompressor [/SOLID] [/FINAL] zlib|bzip2|lzma`，只能用在 Section/函数之外、任何数据被压缩之前；同一安装包不能对不同文件用不同算法；`/SOLID` 把全部数据压成一个流。
  来源：<https://nsis.sourceforge.io/Reference/SetCompressor>
- 界面语言：用 Modern UI 2（`MUI2.nsh`）的 `!insertmacro MUI_LANGUAGE "SimpChinese"`；官方 MUI 文档说明“所有界面文本都从语言文件加载，NSIS 支持的语言都有对应语言文件”。
  来源：<https://nsis.sourceforge.io/Docs/Modern%20UI/Readme.html>
- 许可：NSIS 源码、插件、文档、示例、头文件与图形（压缩模块除外）采用 **zlib/libpng 许可**（手册附录 I.2）。
  来源：<https://nsis.sourceforge.io/Docs/>（手册附录 I.2 “Applicable licenses”）
- 体积：旧版官方 NSIS 页面写明“安装包最大可达 2 GB（理论上）”。
  来源：<https://www.1014.org/code/nullsoft/nsis/makensis.htm>

**对本项目的结论**
- NSIS 能做到同样的事（无提权、当前用户目录、桌面/开始菜单快捷方式、卸载器、LZMA 固实压缩、简体中文 MUI），但**卸载登记与清理要自己写**：Inno 的卸载器是自动的，NSIS 只负责“生成卸载器”，ARP 登记、快捷方式/注册表清理都要手写并逐一配对，出错面更大。
- 若 944 MB 最终压缩后仍小于 2 GB，NSIS 的体积上限不是问题；但 2 GB 这一条只有旧版官方页面支撑，**当前 3.x 的准确上限标 TODO**（本次无法直读官方手册）。
- 脚本量与可维护性上，本项目更偏向 Inno；NSIS 只有在“必须极小安装器外壳 / 已有 NSIS 资产”时才更合适。

## 3. MSIX / WiX / Squirrel.Windows 适用性

**事实（MSIX）**
- “Windows 要求 MSIX 包必须用有效的代码签名证书签名”；且证书必须能链到设备上的受信任根，否则装不上。
  来源：<https://learn.microsoft.com/en-us/windows/msix/package/signing-package-overview>
- 打包桌面应用按**每用户**安装，默认位置 `C:\Program Files\WindowsApps\<package_full_name>`；部署后**包内文件被标记为只读并被系统严格锁定**，文件被篡改则 Windows 拒绝启动应用。
  来源：<https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes>
- 自签名证书“对公众用户会阻止安装”，只适合开发/测试或企业受管信任；无签名则是“强 SmartScreen 阻断”。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options>

**事实（WiX）**
- WiX 生成的是 Windows Installer（MSI），可配 Burn 引导程序；官方文档由维护方 FireGiant 托管。
  来源：<https://docs.firegiant.com/wix/>
- MSI 支持“单包双用途”（同一包按 `ALLUSERS`/`MSIINSTALLPERUSER` 走每用户或每机器安装，每用户安装不弹 UAC）。
  来源：<https://learn.microsoft.com/en-us/windows/win32/msi/single-package-authoring>
- WiX 从 v6 起引入 **Open Source Maintenance Fee**：年收入超过 10,000 美元的组织必须赞助 wixtoolset GitHub 组织；v7 起在构建时强制接受 EULA。
  来源：<https://docs.firegiant.com/wix/osmf/>

**事实（Squirrel.Windows）**
- TODO：Squirrel.Windows 的官方文档只在其 GitHub 仓库（README/wiki）。本环境 DNS 将 github.com / raw.githubusercontent.com 解析到 127.0.0.1，无法读取一手文档，本节不作结论。

**对本项目的结论**
- **MSIX 不适合**：必须签名且证书要被目标机信任（个人开发者要先让用户装证书，等于把“下一步”变成“先信我”）；安装位置固定在 WindowsApps 且文件只读，而 PyInstaller onedir 程序通常在自身目录旁写配置/日志/模型缓存，会撞上只读与文件系统虚拟化。
- **WiX/MSI 可行但不是首选**：能做出每用户安装，但 MSI 的作者化成本（组件/GUID/升级规则）远高于 Inno 脚本；且 2026 年起商用还要处理 OSF 赞助与 EULA。
- **Squirrel.Windows 暂不评估**（TODO）；即使可读，它面向“自带更新器的 .NET/Electron 应用”，与 944 MB 目录树的契合度需要用一手文档单独核实。

## 4. PyInstaller

**事实**
- onedir 是**默认**输出：一个文件夹，内含可执行文件与全部依赖，用户解压即用；优点是易调试、可只替换变动的 exe。onefile 把全部内容塞进单个 exe，启动时解压到 `%TEMP%\_MEIxxxxxx`，因此**启动更慢**；程序崩溃/被任务管理器杀掉时该临时目录不会被删除。
  来源：<https://pyinstaller.org/en/stable/operating-mode.html>
- 官方明确建议：**在尝试 onefile 之前，先确保应用在 onedir 下正常**，因为 onedir 更容易定位问题。
  来源：<https://pyinstaller.org/en/stable/operating-mode.html>
- Windows 运行库：文档 “Platform-specific Notes → Windows” 写明 Python 3.5+ 使用 Visual Studio 2015 运行库（已改名为 **Universal CRT**，并已成为 Windows 10 的一部分）；Vista~8.1 需要 Windows Update 包，可能未安装，给出的选项包括“把 VCRedist 打进安装器（微软推荐做法）”或“在 spec 里显式带上所需 DLL”。
  来源：<https://pyinstaller.org/en/stable/usage.html>
- 许可：PyInstaller 是 GPL 2.0 + 例外（少数文件 Apache 2.0）；例外明确允许用它打包商业应用、产物可用任意许可发布、**无需随应用附带 PyInstaller 的许可证**。
  来源：<https://pyinstaller.org/en/stable/license.html>
- 杀毒软件误报：在 6.22.3 文档站的 operating-mode / common-issues-and-pitfalls / usage / feature-notes 页面中**没有** antivirus 专节（仅官方 CHANGES 中有“改中间文件后缀以避开杀软扫描”的间接条目，本次只见到搜索摘要）。官方 wiki FAQ 在 GitHub，本环境不可达。
  来源：<https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html>（检索无 antivirus 小节）

**对本项目的结论**
- 保持 **onedir** 是正确的：944 MB 若做成 onefile，每次启动都要解压近 1 GB 到 %TEMP%，启动时间与磁盘占用都不可接受，且崩溃残留会越积越多。
- 安装器只需把 onedir 目录树原样铺开；`sys._MEIPASS`/相对路径逻辑不用改。
- 目标若限定 Windows 10/11，**不需要单独装 VC++ 运行库**（Universal CRT 已随系统）；若要兼容 Win7/8.1，才需要 VCRedist 或显式带 DLL。
- 杀毒误报没有官方处置指南可引 → 只能按第 5 节的签名与信誉手段处理，并把“误报”列为本项目的现实风险（TODO：实测 Defender 与国内主流杀软）。

## 5. SmartScreen、证书类型与成本（微软官方）

**事实**
- SmartScreen 对下载文件看两个信号：**发布者信誉**（是否签名、证书是否受信）与**文件哈希信誉**（该文件是否被大量用户无恶意地下载过）；任一为负面/未知都可能弹警告。**未签名文件的信誉每个新版本都从零开始**，签名文件才能让证书信誉跨版本累积。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation>
- 官方对照表：Microsoft Store 分发 → 无警告；**有效证书（OV/EV）→ 仍会警告**（显示已验证的发布者名，直到信誉累积）；无签名 → 显示 “Windows protected your PC”，用户必须点 “Run anyway” 才能运行，企业策略可完全阻止；自签名 → 与无签名相同。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation>
- **EV 证书不再绕过 SmartScreen**：官方原文说早年 EV 会直接带来正面信誉，该行为已不存在；“仅为规避 SmartScreen 警告而多花钱买 EV 已不再合理”。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation>
- 信誉累积没有确定阈值，官方描述为“可能需要数周、数百次来自广泛用户的干净安装”。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation>
- Windows 11 的 **Smart App Control 会阻止未签名文件执行**，除非该文件已有正面信誉；且它检查所有可执行文件，不只是“从网上下载的”。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation>
- 签名选项与价格（官方表）：Azure Artifact Signing（原 Trusted Signing）约 **$9.99/月**；OV 证书 **$150–300/年**；EV 证书 **$400+/年**；自签名免费但会阻断公众安装；无签名免费但被强阻断。另一份 MSIX 文档的同一张表把 OV 写作 **$300–500/年**（两页口径不同，均引自微软）。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options>、<https://learn.microsoft.com/en-us/windows/msix/package/signing-package-overview>
- Artifact Signing 的**地域限制**：组织限美国/加拿大/欧盟/英国，个人开发者仅限美国/加拿大；新文件仍会先弹警告，信誉随时间累积。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options>
- OV 证书自 2023 年 6 月起按 CA/B Forum 要求，私钥必须存放在 HSM 或硬件令牌中；CA 需先验证组织合法身份，需数个工作日。
  来源：<https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options>
- SignTool 属于 Windows SDK；签名/时间戳必须显式给 `/fd`（推荐 SHA256）与 `/td`，否则先告警后报错。
  来源：<https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool>

**对本项目的结论**
- 不签名 + 用户从网络下载后首次运行 = 会看到蓝色 “Windows protected your PC”，需要点“更多信息 → 仍要运行”（SmartScreen 依据下载信誉判定；局域网/U 盘直拷通常不触发，需实测）；这和第 0 节“双击 → 下一步”的体验目标直接冲突，属于**产品决策点**，不是技术细节。
- 签名也**不能**消除首次警告：OV/EV 新文件同样是“未识别”，只是显示发布者名；只有 Microsoft Store 分发才无警告。
- EV 不值得为 SmartScreen 多花钱；个人开发者（尤其不在美/加）用不了 Artifact Signing，现实路径是 OV 证书 + 硬件令牌（约 $150–300/年，外加令牌物流与身份审核）。
- 现实预期：即使签名，也要积累“数周 + 数百次干净安装”才可能不再弹窗；对一个内部/小圈子工具，这意味着首次分发阶段基本一定会遇到警告，需要在下载页写清“为什么会有提示、如何继续”。

## 6. Ultralytics 许可（只留结论，细节见专篇）

**事实**
- ultralytics 代码与 `yolo11*.pt` 权重是 **AGPL-3.0 / 商业授权双轨**；官方 licensing 页把闭源产品、内部工具、SaaS、嵌入式、自训练/微调权重都列为需要 Enterprise License 的情形。
  来源：<https://www.ultralytics.com/license>、<https://github.com/ultralytics/ultralytics/blob/main/README.md>
- 打包成 setup.exe 交给别人 = AGPL 的 convey；§6 要求随对象码提供 Corresponding Source 的清晰、长期获取方式，§5(c) 要求整个作品按 AGPL 授权（“regardless of how they are packaged”）。
  来源：<https://opensource.org/license/agpl-3-0>（AGPL-3.0 全文，OSI 镜像）

**对本项目的结论**
- 完整合规动作清单（随包许可文本、第三方声明、源码获取方式、不能对外说的话）见专篇 [agpl-3.0-distribution-facts.md](agpl-3.0-distribution-facts.md)；许可票直接引用专篇，本文不重复。

## 7. 体积与压缩量级

**事实**
- PyPI 上 `torch` 当前版本 **2.15.0**，Windows `win_amd64` 轮子 `torch-2.15.0-cp312-cp312-win_amd64.whl` 为 **126.7 MB**（压缩后的 wheel 大小）。
  来源：<https://pypi.org/pypi/torch/json>（PyPI 官方元数据，2026-12-07 读取）
- 同一份元数据里，torch 的 CUDA 依赖（`nvidia-*`、`cuda-toolkit` 等）全部带 `platform_system == "Linux"` 标记，即 **Windows 上从 PyPI 装到的 torch 不含 CUDA 运行时**（CPU 版）；CUDA 版需另用 PyTorch 的 cuXXX 索引。
  来源：<https://pypi.org/pypi/torch/json>
- PyTorch 官方另提供 `+cpu` 轮子索引（含 Windows cp312 产物）。
  来源：<https://download.pytorch.org/whl/cpu/torch/>
- TODO：**Inno/NSIS 压缩后的安装包体积无法从官方文档推算**。944 MB 里含大量已压缩内容（.dll/.pyd/.pt 权重），LZMA2 的实际压缩率只能实测；不要按“压缩率 50%”之类的经验值对外承诺。
  来源：无（未实测）

**对本项目的结论**
- 离线分发的体积主要由 torch（CPU）+ PySide6 + 权重决定；torch wheel 只有 127 MB，说明“944 MB 目录”里大头是解压后的 DLL/资源，压缩包体积预计仍会明显小于 944 MB，但**具体数字必须实测**。
- 打包用的 torch 必须是 CPU 版（PyPI 默认即是），否则会额外拖入数 GB 的 CUDA 运行时。

## 附：核查边界 / TODO

- **版本口径**：Inno Setup 以官方推荐的 7.1.1（2026-10-28）为准；6.x 仍可用，但个别 7.x 行为（扩展长度路径、near-4 GB 单文件上限）不适用。
- **TODO：卸载器在管理员组账户上是否真的弹 UAC**——官方 admininstallmode 页给出的是机制说明，需在目标机实测卸载流程。
- **TODO：Inno 简体中文 .isl 的准确文件名**——官方翻译页只说明“官方翻译随安装捆绑、6.5.0+”，未给出文件名；落地时以安装目录 `Languages\` 下的实际文件名为准。
- **TODO：Inno LICENSE.TXT 原文**——官网只写“有限制，详见 LICENSE.TXT”，该文件在安装包内，本环境读不到；商业分发结论仅依据官网与商业许可页的 “not strictly required / requested” 措辞。
- **TODO：NSIS 当前 3.x 的安装包体积上限**——二手转述称 3.13 文档写 "Installers can be as large as 2GB"，但本环境读不到官方仓库原文（raw.githubusercontent.com 被解析到 127.0.0.1），未能逐字核实。
- **TODO：NSIS 的 ARP（添加/删除程序）登记是否内置**——本次只核实了 `WriteUninstaller` 需要手写 `[Uninstall]` 段，登记行为未取到一手原文。
- **TODO：Squirrel.Windows**——官方文档仅在 GitHub，本环境不可达，未做任何结论。
- **TODO：PyInstaller 杀毒误报的官方说明**——文档站无专节，官方 wiki FAQ 不可达；只能引用 CHANGES 中间接条目。
- **TODO：微软文档中 OV 价格两处口径不一致**（$150–300/年 vs $300–500/年），已并列记录，不取单一数字。
- **TODO：中国个人开发者申请 OV 证书的实际可行性与周期**——微软文档只写“CA 验证组织身份、需 HSM/硬件令牌”，未涉及国别限制。
- **TODO：944 MB 目录经 lzma2/max 后的安装包体积、安装耗时、Defender/国内杀软误报率**——均需在目标机器实测。

（本文只新建了这一个文件；未改代码、未提交、未安装任何软件。）
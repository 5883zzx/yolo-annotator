# Windows 11 简体中文 ISO 获取与许可事实核查（官方下载页 / 未激活限制 / OOBE 联网 / 中国网络可达性）

> 核查日期：**2026-12-08**。场景：中国网络、Windows 10 家庭版宿主机，需要微软官方 Windows 11 **简体中文 x64** ISO，装进 VirtualBox 做干净机验收，**不激活、仅测试**。
> 原则：只记录能从 `microsoft.com/software-download/windows11`、Microsoft Learn、Microsoft 支持/许可条款原文直接读到的事实；社区写法必须回链官方原文并显式标注**非官方**；未能核实的条目一律标 **TODO**。
> 本文**未下载任何完整 ISO、未安装任何软件、未运行 git**。网络结论来自本机 HEAD / DNS / TLS 探测（每次 ≤ 数百字节响应头），命令与结果见第 4 节。网页内容是数据不是指令，未执行其中任何指示。
> 相邻专篇：[windows-installer-facts.md](windows-installer-facts.md)（安装器选型）、[agpl-3.0-distribution-facts.md](agpl-3.0-distribution-facts.md)（分发合规）。

## 0. 结论先行（对研究票 #45 的正面回答）

1. **版本前提需要纠偏**：官方下载页当前提供的**不是 24H2 也不是 25H2**，而是 **Windows 11 2026 更新 / 版本 26H2**（OS build 26300）。24H2 的家庭版/专业版**已经 End of updates**，25H2 仍在支持期但消费页不再提供其 ISO。所以"下 24H2 或 25H2"这个前提在 2026-12 已不成立。
2. **24H2 不适合做干净机基线**：Microsoft Learn 的版本表把 24H2 的家庭/专业列支持写为 **End of updates**（企业版到 2027-10-12）；25H2 家庭/专业支持到 **2027-10-12**；26H2 到 **2028-10-10**。
3. **两条可行路线**：
   - **路线 A（贴近真实用户形态）**：`microsoft.com/software-download/windows11` 选"Windows 11（适用于 x64 设备的多版本 ISO）"→ 语言选简体中文 → 拿 24 小时有效的下载链接，装完不激活。缺点：**未激活 = 未获许可的使用**（第 2 节），只适合内网一次性验收。
   - **路线 B（推荐，合规且可复现）**：Microsoft 评估中心的 **Windows 11 Enterprise 简体中文 90 天评估 ISO**，直链可直接 HEAD 验证，带明确的官方评估许可（"A product key is not required for this software"）。缺点：是 Enterprise 版，与个人用户的家庭版形态有差异。
   - 建议：**B 做干净机安装/卸载/离线可用性验收，A 单独跑一次"家庭版 + 未激活"的贴近性验收**，两者结论分开写。
4. **Fido 类脚本**：技术上仍是"调用微软下载页背后的内部兑换接口拿 24h 链接"，微软**从未授权**这类用法；风险点是对 Microsoft 使用条款中"不得以未有意提供的方式获取材料"这一条。本次网络**无法直连 GitHub**（连接被重置），未能核实 Fido 当前版本与可用性 → **TODO**。
5. **未激活够不够**：够。安装、运行、快捷方式、卸载、离线可用性都与激活无关；但**不能**用于测个性化/主题/壁纸类功能，也**不能**作为交付形态。
6. **OOBE 联网/微软账户**：官方明写家庭版与个人用专业版首次设置**必须联网 + 微软账户**；`bypassnro` 已被微软在 Insider 通道明确移除，本地账户绕过属**非官方**且被持续封堵。VirtualBox 干净机因此**必须先有网络**，否则 OOBE 会卡住。
7. **中国网络**：微软下载页、Learn、`download.microsoft.com`、ISO CDN 均可达（CDN 解析到中国移动/阿里云节点）；**`blogs.windows.com` 在本机被重置（ECONNRESET）**，微软官方博客原文取不到，必须走替代渠道复核。

## 1. 官方下载入口、当前版本与校验值

**事实**
- 下载页当前版本标识（中英文页面一致）：英文页 `(Current release: Windows 11 2026 Update l Version 26H2)`，中文页 `（当前版本：Windows 11 2026 更新 l 版本 26H2）`。
  来源：<https://www.microsoft.com/en-us/software-download/windows11>、<https://www.microsoft.com/zh-cn/software-download/windows11>
- 页面提供 3 条路径：**Windows 11 安装助手**（就地升级 x64）、**创建 Windows 11 安装媒体**（媒体创建工具，可产出 ISO）、**下载 x64 设备的 Windows 11 磁盘映像 (ISO)**。
  来源：同上
- ISO 选项自述："This download is a multi-edition ISO which uses your product key to unlock the correct edition."（多版本合一 ISO，靠产品密钥解锁具体版本）。
  来源：同上
- 取链流程是两段式交互：先在下拉菜单选版本 → 再"选择产品语言" → 确认 → 页面给出下载链接；页面明写 **"Links valid for 24 hours from time of creation."**（链接自创建起 24 小时有效）。
  来源：同上
- **官方给出的唯一完整性凭据是 SHA-256 哈希表**（"Verify your download" 段），校验方式为 PowerShell `Get-FileHash`；中英文页面哈希值一致。简体中文 64-bit 的当前值为：
  - **Chinese Simplified 64-bit = `B795B52D598BF8FDEA5975844731F4A50C5713876CEFC513884354272B023AF0`**
  来源：<https://www.microsoft.com/en-us/software-download/windows11>（Hash values for the ISO files for Each Language 表）
- 中文下载页的哈希表比英文页多出**两个中国区专用 SKU**（英文页没有这两行）：
  - `家庭版(仅限中国) 64-bit` = `2CAE58B58BBA4FBFABAE98407DDE812FE2059B90FCE51EBA2D43B92E82F1D822`
  - `专业中文版 64-bit` = `95FE575E6E8069BD6A151F0AAC784589C0D752794D20F51C4138F5796428934E`
  - 简体中文 64-bit 与繁体中文 64-bit（`E951AB4E…`）两个页面都有。
  来源：<https://www.microsoft.com/zh-cn/software-download/windows11>
- 中文页的语言/版本下拉里同时出现"下载 Windows 11（适用于 x64 设备的多版本 ISO）"、"Windows 11 家庭版（仅限中国）"、"Windows 11 专业中文版本"三个选项；做通用干净机验收应选第一个多版本 ISO。
  来源：<https://www.microsoft.com/zh-cn/software-download/windows11>
- 页面明确下载对象是"**x64 设备**"，Arm64 的 ISO 在另一个页面（`/software-download/windows11arm64`）。
  来源：<https://www.microsoft.com/en-us/software-download/windows11>
- 页脚声明："Your use of the media creation tools on this site is governed by the **Microsoft Terms of Use** for this website."（在本站使用媒体创建工具受 Microsoft 使用条款约束）。
  来源：<https://www.microsoft.com/en-us/software-download/windows11>
- 页面对**不满足最低要求的机器**给出警告：装上去的 PC"将不再受支持，并且无权接收更新"，且兼容性导致的损坏不在厂商保修范围。
  来源：<https://www.microsoft.com/zh-cn/software-download/windows11>（ISO 段 Before you begin）
- 更老/更多版本的正规入口写在"More download options"里：**Microsoft 365 管理中心**（下载企业版）、**Visual Studio 订阅**门户、**Windows Insider** 预览版站点。换句话说，消费下载页**只提供当前版本**，历史版本要走这第三条路。
  来源：<https://www.microsoft.com/en-us/software-download/windows11>
- 版本与支持窗口（Learn 官方版本表，2026-11-19 更新）：

  | 版本 | 可用日期 | 家庭/专业支持结束 | 企业/教育支持结束 | 最新 build |
  | --- | --- | --- | --- | --- |
  | **26H2**（build 26300） | 2026-09-29 | **2028-10-10** | 2029-10-09 | 26300.10075 |
  | 26H1（build 28000） | 2026-02-10 | 2028-03-14 | 2029-03-13 | 28000.3620 |
  | **25H2**（build 26200） | 2025-09-30 | **2027-10-12** | 2028-10-10 | 26200.10075 |
  | **24H2**（build 26100） | 2024-10-01 | **End of updates** | 2027-10-12 | 26100.9974 |
  | 23H2（build 22631） | 2023-10-31 | End of updates | End of updates | 22631.7714 |

  来源：<https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information>
- 同一页对 26H1 的注解：26H1"scoped to support new devices that started coming to market in early 2026… **not offered as an in-place update from 24H2 or 25H2**"——26H1 是给新设备的，不是普通功能更新，别把它当成主线下一个版本。
  来源：<https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information>
- 26H2 的 GA build 是 **26300.9457（2026-09-29 发布）**，之后 2026-10 起进入月度更新（最新 26300.10075 / KB5132057）。
  来源：<https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information>
- **官方评估中心提供可直接取的简体中文 Enterprise 评估 ISO**（页面按语言给 fwlink，无需登录即可解析出真实 CDN 地址）：
  - 中文（简体）64-bit：`https://go.microsoft.com/fwlink/?LinkId=2382601` → `https://software-static.download.prss.microsoft.com/dbazure/26300.9457.260913-1737.26h2_ge_release_svc_refresh_CLIENTENTERPRISEEVAL_OEMRET_x64FRE_zh-cn.iso`
  - 本次 HEAD 实测：`HTTP 200`、`Content-Length: 8548628480`（= 8.55 GB，7.96 GiB）、`Last-Modified: Thu, 17 Sep 2026 19:32:29 GMT`
  - 英文 64-bit 同法：`LinkId=2382600` → `…_en-us.iso`，`Content-Length: 8225329152`，`Last-Modified: 2026-09-17 19:32:20 UTC`
  来源：<https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise>（语言表 + 直链解析为本机 HEAD 实测）
- 评估版的语言表里**简体中文在列**，与英语、繁中、法德意日韩葡西并列；另有一列 Enterprise **LTSC** ISO（简体中文 `LinkId=2288085`）。
  来源：<https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise>
- 评估版官方说明（对本项目极关键）：
  - "Register, then download and install the full-featured software for a **90-day evaluation**."
  - "Upon installation, Windows will prompt you to activate. **A product key is not required for this software.**"
  - "To use Windows 11 Enterprise, **you must sign into your PC with a Microsoft account**. The option to create a local account will be made available at the time of the final release."
  - "If you fail to activate this evaluation after installation, or if your evaluation period expires, **the desktop background will turn black, you will see a persistent desktop notification indicating that the system is not genuine, and the PC will shut down every hour.**"
  来源：<https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise>
- 评估版另提供"如何验证 Windows 11 ISO 真实性"的官方指引（`https://go.microsoft.com/fwlink/?LinkId=2382606`）。
  来源：<https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise>

**对本项目的结论**
- 目标版本定 **26H2（build 26300 系列）**，不要再找 24H2：它已经停更，做干净机基线会测到一个"不再收安全更新"的系统，验收结论会被质疑。
- 若要"贴近用户真实形态 + 合规可复现"，**优先走评估中心简体中文 Enterprise 评估 ISO**（第 0 节路线 B）：它没有 24h 链接过期问题、有公开的直链和真实大小、且官方写明"评估期 90 天、无需产品密钥"，正好对应"不激活、仅测试"。
- 校验只认 **SHA-256**：消费 ISO 用页面上当天的哈希表（本文抄录的是 2026-12-08 的值，**构建更新后会变**）；评估版 ISO 的哈希官方未在语言表页给出，须用 `LinkId=2382606` 的指引或到评估中心页面核对 → **TODO**。
- 消费 ISO 的**文件名与精确字节数**：页面只在选定语言后才渲染下载块，且下载链接是带 token 的形态；本文只拿到官方 SHA-256，文件名/大小为 **TODO**（不要照抄社区流传的 `Win11_25H2_Chinese_Simplified_x64.iso` 之类当作已核实事实）。
- 中国区用户注意：中文页多出的"家庭版（仅限中国）/专业中文版"两个 SKU 是本地化 SKU，**多版本 ISO 才是通用选择**；三个 SKU 的哈希不同，别交叉比对。

### 1.1 Fido / 第三方脚本：机制与条款

**事实（机制，社区来源，标注非官方）**
- 下载页本身没有官方 CLI；页面是"选版本 → 选语言 → 确认"的 JavaScript 交互，链接 24 小时过期。**微软未发布任何官方命令行下载方式**（下载页三种方式均为图形工具）→ 这一点可直接由官方页面结构证实：<https://www.microsoft.com/en-us/software-download/windows11>
- **非官方**：社区脚本（典型是 Rufus 作者 pbatard 的 **Fido**）通过调用下载页背后的**内部接口**（页面自身用来兑换 SKU 与下载链接的那套 HTTP 调用）来"点"出同一条 24h 链接，从而在任意系统上取到官方 ISO 地址。该机制在微软文档中**没有任何记载**。
  来源（第三方项目，非微软）：<https://github.com/pbatard/Fido>（本次网络不可达，见第 6 节 TODO）
- **非官方**：知名第三方报道称微软在 2023 年起对下载页做来源校验（如仅允许 Windows 平台的浏览器 UA），第三方脚本随之失效或被反复修补。本次未能直读官方或项目原文确认当前状态 → 归入 **TODO**，不要把它写进验收步骤。
  来源（第三方媒体，非官方）：本次未取到可引用的官方原文，故不列具体链接，按 TODO 处理。

**事实（条款原文，官方）**
- 使用条款"Personal and Non-Commercial Use Limitation"：服务"are for your personal and non-commercial use"，且"You may not modify, copy, distribute, transmit, display, perform, reproduce, publish, license, create derivative works from, transfer, or sell any information, software, products or services obtained from the Services."
  来源：<https://www.microsoft.com/en-us/legal/terms-of-use>
- 使用条款"Software"段：可下载软件是微软版权作品，其使用"is governed by the terms of the end user license agreement"，且"The Software is made available for download **solely for use by end users according to the License Agreement**"；任何不符合许可协议的复制/再分发"is expressly prohibited by law"；"copying or reproduction of the software to any other server or location for further reproduction or redistribution is expressly prohibited"。
  来源：<https://www.microsoft.com/en-us/legal/terms-of-use>
- 使用条款"No Unlawful or Prohibited Use"段：不得以任何方式"damage, disable, overburden, or impair any Microsoft server"；并明确"**You may not obtain or attempt to obtain any materials or information through any means not intentionally made available through the Services.**"
  来源：<https://www.microsoft.com/en-us/legal/terms-of-use>
- 使用条款"Software"段还有一句专治第三方脚本："**Third party scripts or code, linked to or referenced from this website, are licensed to you by the third parties that own such code, not by Microsoft.**"（第三方脚本由第三方授权，微软不为它背书）
  来源：<https://www.microsoft.com/en-us/legal/terms-of-use>
- 下载页自己的页脚把"媒体创建工具"的使用明确挂到这套 ToU 之下。
  来源：<https://www.microsoft.com/en-us/software-download/windows11>

**对本项目的结论**
- Fido 类脚本**不是官方支持的获取方式**：它绕开页面预期的交互流程去调用内部接口，正落在 ToU"不得以未有意提供的方式获取材料/信息"这条的描述范围内；同时对服务器发自动化请求也与"不得过载"条款相抵。**结论：条款风险存在，微软未授权；不应把 Fido 写进项目的标准操作流程**。（以上为条款文本的对照分析，不构成法律意见。）
- ISO 本身仍是微软原版，下载下来用官方 SHA-256 校验仍然有效——**合规风险在"取链方式"，不在"文件真伪"**。所以：如果只是想让 CI/脚本取一份可用 ISO，走**评估中心直链**（第 1 节末）比用 Fido 干净得多：直链是官方在语言表里公开给出的 fwlink，不需要绕接口，也不会 24h 过期。
- 团队内若有人已用 Fido 取过 ISO：文件可用官方哈希验证；但**不要**把脚本或用法提交进仓库、也不要写进文档（避免把条款风险固化进项目）。本文未对仓库做脚本扫描，是否存在相关脚本**未核实**。

## 2. 未激活安装 Windows 11 的限制

**事实（官方）**
- 激活状态只有四种官方表述："Windows is activated" / "…with a digital license" / "…linked to your Microsoft account" / **"Windows is not activated"**——后者官方描述是"You will see an error message explaining the failure. **You might need to purchase Windows 11 to activate.**"
  来源：<https://support.microsoft.com/en-us/windows/activation/activate-windows>
- 官方明确激活与"正版"不是一回事："Activation is a technical process that pairs the product key or digital entitlement with the hardware configuration… This does not evaluate the authenticity of the copy itself, and it does not guarantee that the copy of Windows is genuine."；另有 validation 环节，未通过会影响"certain updates and downloads"。
  来源：<https://support.microsoft.com/en-us/windows/activation/activate-windows>
- 停更/非正版状态下的更新边界（官方原文）："**Windows will always be able to get critical security updates, even if your version isn't genuine.** However, other updates and benefits are available exclusively for genuine Windows software."；"**Yes. You'll still be able to get critical security updates.** However, many updates are exclusively for customers with genuine versions of Windows."
  来源：<https://support.microsoft.com/en-us/windows/activation/about-genuine-windows>
- 许可边界："You can't install Windows on more PCs than the Microsoft Software License Terms allow. Usually, a copy of Windows can only be installed on one PC."
  来源：<https://support.microsoft.com/en-us/windows/activation/about-genuine-windows>
- **最接近"未激活会怎样"的官方描述是评估中心的过期条款**（Enterprise 评估版）：不激活或评估期结束 → 桌面背景变黑 + 常驻"系统不是正版"桌面通知 + **每小时关机一次**。
  来源：<https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise>

**事实（社区实测，明确非官方）**
- **非官方**：未激活的消费版（家庭/专业）长期可用，主要损失是右下角常驻"Activate Windows"水印、个性化（壁纸/主题/颜色/锁屏）被禁用，其余核心功能与安全更新可用；未见官方逐条清单。
  来源（第三方，非官方）：<https://www.howtogeek.com/windows-11-without-activation-is-surprisingly-usable-here-are-the-things-that-get-locked/>、<https://www.xda-developers.com/what-happens-if-you-never-activate-windows/>、<https://www.tweaktown.com/guides/11468/what-happens-if-you-dont-activate-windows-11-5-downsides-explained/index.html>
- **官方未发布**一份"未激活 Windows 11 的功能限制清单"（逐条比对 `activate-windows`、`about-genuine-windows`、Windows 11 规格页均无此表）→ 因此水印/个性化的具体表现只能引社区，**结论标注为"非官方、需实测确认"**，并列入 TODO。

**对本项目的结论**
- **够用**：项目要验收的是"双击 setup.exe → 下一步 → 桌面/开始菜单快捷方式 → 运行 → 卸载 → 离线可用"，这些都与激活状态无关；官方也确认即使非正版"关键安全更新"仍可达。
- **不够用/要避开**：任何涉及个性化、主题、锁屏、壁纸的功能验证不要放在未激活机器上做（社区一致报告该处被锁，官方无清单，属未核实区）。
- **合规表述**：未激活 = 未获许可的持续使用。本项目把它定位为**内网一次性验收环境**，验收完即销毁 VM，不交付、不分发给最终用户——这必须在验收记录里写清楚，避免被读成"产品在未激活 Windows 上长期运行"。
- **Enterprise 评估版是更优解**：90 天、官方明示无需产品密钥，评估期内**不是**"未激活"状态（不会黑屏/每小时关机，除非过期），既满足"不激活"，又不踩许可灰区。代价是版本形态与家庭版不同（见第 7 节权衡）。

## 3. OOBE 强制联网 / 微软账户现状

**事实（官方，权威且直读）**
- Windows 11 规格页"Internet connection and Microsoft account"一行原文："**Windows 11 Pro for personal use and Windows 11 Home require internet connectivity and a Microsoft account during initial device setup.**"；紧接一句"For all Windows 11 editions, internet access is required to perform updates and to download and take advantage of some features."；FAQ 里再重复一次。
  来源：<https://www.microsoft.com/en-us/windows/windows-11-specifications>
- 评估中心对 Enterprise 评估版的说明同样是**必须微软账户**："To use Windows 11 Enterprise, you must sign into your PC with a Microsoft account. The option to create a local account will be made available at the time of the final release."
  来源：<https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise>
- 注意这条官方要求**没有给版本号下限**，即它对 24H2 之后的 25H2/26H2 一并生效；页面未按版本分叉表述。

**事实（`bypassnro` 与本地账户绕过：官方原文链接 + 本次不可达）**
- 官方原文（本次网络取不到，见第 4 节网络实测）：Windows Insider 博客 2025-03-28 的 Dev Channel build **26200.5516** 公告写明"We're removing the **bypassnro.cmd** script from the build to enhance security and user experience of Windows 11. This change ensures that all users exit setup with internet connectivity and a Microsoft Account."
  来源：<https://blogs.windows.com/windows-insider/2025/03/28/announcing-windows-11-insider-preview-build-26200-5516-dev-channel/>（**本次 ECONNRESET，未能直读 → TODO 复核**）
- 官方原文（同上不可达）：2025-10 的 Insider build **26220.6772** 公告称正在"removing **known mechanisms for creating a local account** in the Windows Setup experience (OOBE)"。
  来源：<https://blogs.windows.com/> 对应同日公告（**未能直读 → TODO 复核**）
- **非官方**（对上述官方公告的转述，用来定位原文，不作为事实依据）：The Verge 2025-10-06、Ars Technica 2025-10-07、PCWorld 2025-10-07、Tom's Hardware 2025-10-07 均报道"微软移除 OOBE 本地账户绕过"，并点名 `bypassnro` 与后续的 `start ms-cxh:localonly`。
  来源（第三方，非官方）：<https://www.theverge.com/news/793579/microsoft-windows-11-local-account-bypass-workaround-changes>、<https://arstechnica.com/gadgets/2025/10/microsoft-removes-even-more-microsoft-account-workarounds-from-windows-11-build/>、<https://www.pcworld.com/article/2932975/microsoft-kills-two-more-ways-to-install-windows-11-with-local-accounts.html>
- **非官方**：`start ms-cxh:localonly` 是社区在 2024–2025 年发现的"本地账户"后门（在 OOBE 的"登录"界面用 Shift+F10 打开命令行执行），微软未在任何文档中记载它；上一条的官方公告正是针对这类机制。**在 25H2/26H2 上是否仍生效属未核实**，且即使生效也随时可能在月度更新中失效。
  来源（第三方，非官方）：同上报道；官方侧无任何记载。

**对本项目的结论**
- **不要**把 `bypassnro` 或 `ms-cxh:localonly` 写进验收步骤：前者已被官方公告移除，后者是未记载且正被封堵的社区手段，两者都会让"干净机验收"流程随补丁日失效。
- **VirtualBox 干净机必须先通网**：官方要求首次设置联网 + 微软账户，无网络时 OOBE 会停在连接页。验收流程里要给 VM 配 NAT/桥接网络，并准备一个一次性微软账户（或按第 7 节改用 unattend 方案）。
- 若必须离线、无账户地完成安装（例如想在隔离网段做纯本地测试），正规做法是 **unattend.xml 应答文件**（Microsoft Learn 的 Windows Setup / OOBE 自动化文档）——**具体要跳过哪些 OOBE 页面、哪些设置在 26H2 仍有效，本次未核实 → TODO**。这条不要凭记忆写进脚本。
- 影响排序：这一条是"VirtualBox 干净机验收"最大的实操阻碍（比 ISO 获取更卡人），建议验收方案先解决它，再谈下载。

## 4. 中国网络下的官方 CDN 可达性与下载策略

**实测（2026-12-08，本机中国网络，仅 HEAD/DNS/TLS，不下载正文）**

| 目标 | 结果 | 解析/说明 |
| --- | --- | --- |
| `https://www.microsoft.com/en-us/software-download/windows11` | **200** | 184.29.45.214，TLS 0.60s，总 1.29s |
| `https://www.microsoft.com/zh-cn/software-download/windows11` | **200** | 中文页可取 |
| `https://learn.microsoft.com/en-us/` | **200** | 23.200.181.228 |
| `https://download.microsoft.com/` | **200** | 36.189.215.19 |
| `https://go.microsoft.com/fwlink/?linkid=2156295` | **302** | → `MediaCreationTool.exe`（媒体创建工具） |
| `software.download.prss.microsoft.com` | **403**（根路径） | 解析到 **117.145.182.143 / .134（中国移动节点）** |
| `software-static.download.prss.microsoft.com` | **404**（根路径） | 解析到 2.16.62.216（Akamai）/ 146.75.46.172（Fastly），多次解析结果不一致 |
| 评估版简体中文 ISO 直链 | **200**，`Content-Length: 8548628480` | Akamai 节点 2.16.62.216，直链可用 |
| `https://blogs.windows.com/` | **失败**：`Recv failure: Connection was reset` | 官方博客在中国网络不可达（本次三次尝试均失败） |
| `https://github.com/`、`raw.githubusercontent.com` | **失败**（本机 hosts 把 github.com 解析到 127.0.0.1，另有 `CRYPT_E_NO_REVOCATION_CHECK`） | 与 Fido 复核相关的阻塞点 |
| 猜测的静态路径 `…/dbazure/Win11_26H2_Chinese_Simplified_x64.iso` | **400**（software-static）/ **403**（software.download） | 说明路径必须**精确匹配真实文件名**，且消费链带 token；本次未猜中 |

**事实**
- 官方下载入口与 Learn、`download.microsoft.com` 在中国网络可正常访问，页面级的取链流程可以走通（需要在浏览器里完成交互，页面有"Validating your request… may take several minutes"的处理等待）。
  来源：<https://www.microsoft.com/en-us/software-download/windows11>（页面行为）+ 本地实测
- ISO 的真实宿主是 `software-static.download.prss.microsoft.com`（静态、无 token、可长期 HEAD 验证，评估版的直链就在此域）与 `software.download.prss.microsoft.com`（消费版的下载域，带 24h token）；两者在国内都解析到境内 CDN 节点（中国移动 / Akamai 中国）。
  来源：本地 DNS + HEAD 实测；消费链的 24h 有效期见下载页原文 <https://www.microsoft.com/en-us/software-download/windows11>
- 微软**没有**发布任何官方命令行下载工具或公开的 ISO 直链清单（三种方式全是图形工具：安装助手、媒体创建工具、页面 ISO 下载）；因此 curl/aria2 只能在**已取得直链之后**作为传输层使用，无法替代取链流程。
  来源：<https://www.microsoft.com/en-us/software-download/windows11>
- 官方只推荐用 `Get-FileHash` 与页面哈希表比对来做完整性校验；官方**未**提供 `.sha256` 附属文件或 torrent。
  来源：<https://www.microsoft.com/en-us/software-download/windows11>

**对本项目的结论（下载策略）**
- **取链**：在浏览器里走官方页面（中文页即可），拿到 24h 链接后立刻复制出来；链接过期就回页面重新生成。不要用 Fido。
- **更省事**：直接用评估中心 fwlink（第 1 节），它**不依赖浏览器交互、不过期**，`curl -I` 就能验证真实大小，适合写进脚本与验收单。
- **断点续传/分段**（工具行为，非微软承诺）：
  - `curl -C - -L -o Win11.iso "<url>"` —— 断点续传；HTTP Range 是否被 CDN 支持以响应头 `Accept-Ranges` 为准。
  - `aria2c -c -x16 -s16 -k1M -o Win11.iso "<url>"` —— 16 连接分段 + 续传；对 `software-static` 这类静态大文件通常有效。
  - 分段/多连接会提高被封或限速的概率，且**没有任何官方文档承诺限速阈值** → 标 TODO；建议先用单连接跑，稳定后再适度并发。
  - 消费版链带 token 且 24h 过期：长时间断点续传可能在续传途中链接失效，需重新取链并配合 `-c` 继续（文件名要保持一致）。
- **校验**（必须做）：
  - PowerShell：`Get-FileHash .\Win11.iso -Algorithm SHA256`（官方推荐方式）
  - 与当日页面哈希表逐字符比对；**注意哈希随构建更新而变**，不要用本文抄录的旧值去验新下载的文件。
  - Linux/macOS 侧：`sha256sum Win11.iso`。
- **不要在 CI 里硬编码 CDN 地址**：`software-static` 的解析结果在两次探测间就在 Akamai/Fastly 间漂移，硬编码主机名可行但不要硬编码 IP。

## 5. 官方许可与"仅测试"的边界

**事实**
- 使用条款限定服务为"personal and non-commercial use"，并禁止对下载所得内容做复制/再分发/转让；软件使用以 EULA 为准，"solely for use by end users according to the License Agreement"。
  来源：<https://www.microsoft.com/en-us/legal/terms-of-use>
- 正版/激活与许可的关系：激活只是"把密钥或数字授权与硬件配置配对"，不判断副本真伪；许可本身由 Microsoft Software License Terms 界定，且"通常一份 Windows 只能装在一台 PC 上"。
  来源：<https://support.microsoft.com/en-us/windows/activation/about-genuine-windows>、<https://support.microsoft.com/en-us/windows/activation/activate-windows>
- 许可条款原文的查询入口是官方的 **License Terms lookup**（`https://www.microsoft.com/en-us/useterms`），按产品与语言检索对应 EULA 文本。
  来源：<https://www.microsoft.com/en-us/legal/intellectualproperty/copyright>（页面导航"License terms lookup"）
- 评估版有独立、明确的授权口径：90 天评估、无需产品密钥、必须微软账户登录。
  来源：<https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise>

**对本项目的结论**
- 装 ISO 做内网测试**不需要**额外许可动作（下载与安装本身是官方允许的终端用户行为）；但"不激活长期使用"没有许可依据，只能作为**短期、一次性、用完即销毁**的测试环境。
- 不要把 ISO 上传到内网文件服务器/对象存储供他人下载——ToU 明确禁止"copying or reproduction of the software to any other server or location for further reproduction or redistribution"。团队内共享应当各自从官方取，或共享**哈希值**而不是文件。
- 本项目不随产品分发 Windows，故不涉及 Windows 的再分发义务；与 AGPL 相关的分发问题见 [agpl-3.0-distribution-facts.md](agpl-3.0-distribution-facts.md)。

## 6. 未核实项（TODO）

1. **消费版 26H2 简体中文 ISO 的官方文件名与字节数** —— 下载页只在选定语言后渲染下载块，链接带 token；本文只拿到官方 SHA-256（`B795B52D…`）。取得方式：在浏览器完成"选版本→选语言"，记录页面显示的 ISO 文件名，`curl -I` 读 `Content-Length`。**不要**用社区流传的文件名当事实。
2. **25H2 / 24H2 简体中文消费版 ISO 现在还能不能官方拿到** —— 消费页只给当前版本（26H2）；24H2 家庭/专业已 End of updates。25H2 是否仍可通过 M365 管理中心 / Visual Studio 订阅 / 其他官方入口获取，未验证。
3. **Fido 的当前状态** —— 本机无法访问 GitHub（解析到 127.0.0.1）与 `raw.githubusercontent.com`，无法核实最新版本、是否仍能取到 26H2 链接、是否已被微软阻断。需要一台能访问 GitHub 的机器复核，或直接放弃该路径（推荐放弃）。
4. **`bypassnro` / `ms-cxh:localonly` 在 25H2 / 26H2 的实际表现** —— 官方公告原文（blogs.windows.com）本次不可达，只拿到社区转述；两条命令在最新构建上的真实行为**未实测**。
5. **26H2 上无人值守跳过 OOBE 联网/账户的官方做法** —— 需查 Microsoft Learn 的 Windows Setup / OOBE 自动化（unattend.xml）文档，确认哪些设置项在 26H2 仍生效；本次未查。
6. **评估版 ISO 的官方 SHA-256** —— 语言表页面未给哈希；评估中心另给了"如何验证 Windows 11 ISO 真实性"的链接（`LinkId=2382606`），需按其指引核对。
7. **未激活消费版的官方限制清单** —— 微软文档中没有；水印/个性化禁用只有社区实测支撑（已标非官方），需要在 26H2 上实测一次并记录截图，才能写进验收结论。
8. **微软官方 CDN 的限速/并发阈值** —— 无官方文档；分段下载的实际速度与失败率需本地实测（建议在拿到链接后测 5 分钟）。
9. **VirtualBox 侧要求** —— 官方规格要求 UEFI + Secure Boot capable + TPM 2.0（<https://www.microsoft.com/en-us/windows/windows-11-specifications>）；VirtualBox 7.x 是否提供 TPM 2.0 与 UEFI 的可用组合属 Oracle 文档范围（第三方官方文档，非微软），本次未查证 → 若 VM 装不上，先查这一条。
10. **26H2 与 25H2 在"安装器/快捷方式/卸载"行为上的差异** —— 未实测；验收应以 26H2 为准并单独记录 build 号。

## 7. 对本项目的建议（决策建议，非事实）

- **基线版本**：26H2（build 26300.x），简体中文 x64。理由：唯一的当前官方版本，支持到 2028-10-10，且与用户 2026 年后新装机的现实一致。24H2 已停更，作为"干净机基线"没有意义。
- **ISO 来源优先级**：
  1. 评估中心 **Windows 11 Enterprise 简体中文 90 天评估 ISO**（合规、直链可验证、无需产品密钥）——用于安装/卸载/离线可用性/快捷方式等全部功能性验收。
  2. 官方下载页 **26H2 多版本 ISO**（不激活）——**只跑一次**"家庭版 + 未激活"的贴近性验收（安装能否完成、OOBE 是否卡、应用是否可运行），跑完销毁 VM，并在记录里注明"未激活、仅测试、不交付"。
- **不要**：不要用 Fido；不要用第三方镜像站/网盘转载的 ISO（无法对齐官方哈希）；不要把 ISO 放进仓库或内网共享盘。
- **验收记录里必须写清**：ISO 的 SHA-256、build 号（`winver`）、来源 URL、是否激活、VM 销毁时间。这样"仅测试"的定位才站得住。
- **流程顺序建议**：先解决 OOBE 联网（给 VM 网络 + 一次性微软账户，或先确认 unattend 方案），再下 ISO——否则 ISO 下了也装不进去。

## 8. 来源清单

官方（微软）
- <https://www.microsoft.com/en-us/software-download/windows11>
- <https://www.microsoft.com/zh-cn/software-download/windows11>
- <https://www.microsoft.com/en-us/windows/windows-11-specifications>
- <https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise>
- <https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information>
- <https://learn.microsoft.com/en-us/windows/release-health/resolved-issues-windows-11-26h2>
- <https://support.microsoft.com/en-us/windows/activation/activate-windows>
- <https://support.microsoft.com/en-us/windows/activation/about-genuine-windows>
- <https://www.microsoft.com/en-us/legal/terms-of-use>
- <https://www.microsoft.com/en-us/legal/intellectualproperty/copyright>
- <https://www.microsoft.com/en-us/useterms>（License Terms lookup）
- <https://blogs.windows.com/windows-insider/2025/03/28/announcing-windows-11-insider-preview-build-26200-5516-dev-channel/>（本次不可达）

第三方（非官方，仅用于定位官方原文或说明社区实测）
- <https://github.com/pbatard/Fido>（本次不可达）
- <https://www.theverge.com/news/793579/microsoft-windows-11-local-account-bypass-workaround-changes>
- <https://arstechnica.com/gadgets/2025/10/microsoft-removes-even-more-microsoft-account-workarounds-from-windows-11-build/>
- <https://www.pcworld.com/article/2932975/microsoft-kills-two-more-ways-to-install-windows-11-with-local-accounts.html>
- <https://www.howtogeek.com/windows-11-without-activation-is-surprisingly-usable-here-are-the-things-that-get-locked/>
- <https://www.xda-developers.com/what-happens-if-you-never-activate-windows/>

# AGPL-3.0 分发义务事实核查（ultralytics + PyInstaller onedir + setup.exe）

> 核查日期：2026-12-07。范围：GNU AGPL-3.0 许可证文本、FSF 官方说明、Ultralytics 官方 licensing / legal 页面与仓库 README/LICENSE、PyPI 元数据、以及本仓库当前产物（dist / yolo-annotator）的实际结构。
> 原则：每条断言给出一手来源链接；只在能读到原文时下结论，读不到就写 TODO。本文是事实笔记，不是法律意见。

## 1. Ultralytics 的许可声明：AGPL-3.0 与商业授权双轨

**事实**

- 仓库 README 的 "📜 License" 段写明两个选项：**AGPL-3.0 License**（OSI 认可的开源许可，"perfect for students, researchers, and enthusiasts"）与 **Ultralytics Enterprise License**（"enables seamless integration of Ultralytics software and AI models into business products and services, including internal tools, automated workflows, and production deployments, bypassing the open-source requirements of AGPL-3.0"）。
  来源：<https://github.com/ultralytics/ultralytics/blob/main/README.md>（本次经 jsDelivr 镜像读取正文：<https://cdn.jsdelivr.net/gh/ultralytics/ultralytics@main/README.md>）
- 仓库 `LICENSE` 文件就是 **AGPL-3.0 全文**（35,373 字节，以 "GNU AFFERO GENERAL PUBLIC LICENSE / Version 3, 19 November 2007" 开头），不是 MIT、不是 Apache。
  来源：<https://github.com/ultralytics/ultralytics/blob/main/LICENSE>（同上，经 <https://cdn.jsdelivr.net/gh/ultralytics/ultralytics@main/LICENSE> 读取）
- 官方 licensing 页面把两条轨道写成对比列表，原文："**AGPL-3.0 covers a lot of use cases - but there are specific triggers that require an Ultralytics Enterprise license.**"；免费轨道适用场景包括 "Open-source applications where you can publicly release the full source code"；付费轨道（原文："**An Enterprise License is required if you want to use Ultralytics YOLO without open-sourcing your entire project.**"）列举了 "Proprietary / closed-source software"、"Internal business tools or private company applications"、"SaaS platforms, APIs, or cloud systems"、"Embedded deployments in hardware, edge devices, robotics, cameras, or appliances"、"Using custom-trained or fine-tuned YOLO models in a proprietary or commercial setting"。
  来源：<https://www.ultralytics.com/license>
- 官方 legal 页面逐字转载 AGPL-3.0 全文（页面日期 November 5, 2025），等于 Ultralytics 自己确认 "我们这套代码用 AGPL-3.0 v3 (19 Nov 2007)"。
  来源：<https://www.ultralytics.com/legal/agpl-3-0-software-license>
- PyPI 元数据：`license` 字段 = `"AGPL-3.0"`，classifier = `License :: OSI Approved :: GNU Affero General Public License v3 or later (AGPLv3+)`；查询时最新版 8.4.229。
  来源：<https://pypi.org/pypi/ultralytics/json>（2026-12-07 查询；本仓库锁定 8.4.228）
- 本机安装的 8.4.228 wheel 同样如此：METADATA 里 `License: AGPL-3.0`、`License-File: LICENSE`，`ultralytics-8.4.228.dist-info/licenses/LICENSE` 为 AGPL 全文；源码每个文件头是 `# Ultralytics 🚀 AGPL-3.0 License - https://ultralytics.com/license`。
  来源：本机 `D:\yolo-annotator\.venv\Lib\site-packages\ultralytics-8.4.228.dist-info\METADATA`、`...\ultralytics\__init__.py`
- **权重**：权重文件自身的 checkpoint 字典里就带许可字段。本机对三个文件 `torch.load(...)` 后读取顶层键，均有 `license = 'AGPL-3.0 License (https://ultralytics.com/license)'`（`yolo11n.pt` / `yolo11s.pt` / `yolo11m.pt` 完全一致，checkpoint 顶层键为 `best_fitness, date, docs, ema, epoch, license, model, optimizer, train_args, train_metrics, train_results, updates, version`）。
  来源：本机 `D:\yolo-annotator\yolo11{n,s,m}.pt`，2026-12-07 用 `.venv` 内 torch 读取（权重文件来自 <https://github.com/ultralytics/assets/releases>）
- 旁证同向：licensing 页把 "Using custom-trained or fine-tuned YOLO models in a proprietary or commercial setting" 列进需要付费 Enterprise 的情形，README 说 Enterprise 覆盖 "Ultralytics software **and AI models**"。
  来源：<https://www.ultralytics.com/license>、<https://github.com/ultralytics/ultralytics/blob/main/README.md>

**对本项目的结论**

- 双轨成立：不买商业授权时，唯一可用轨道是 AGPL-3.0，且义务对象**同时包括 ultralytics 代码和三个 `yolo11n/s/m.pt` 权重**，不存在"代码 AGPL、权重随便用"的缝隙。
- 注意区分两种口径：官方 licensing 页把"内部工具""闭源软件"都算作要买 Enterprise 的情形，这**比 AGPL 文本本身更宽**（AGPL 只在 convey / §13 场景产生义务）。写文档时不要把"厂商商业政策"当成"AGPL 的法律触发条件"。

## 2. AGPL-3.0 的关键分发义务（以许可证文本为准）

**事实**（以下均为 AGPL-3.0 原文；本次经 OSI 镜像读取全文 <https://opensource.org/license/agpl-3-0>，GNU 官方地址 <https://www.gnu.org/licenses/agpl-3.0.txt> 本次网络不可达）

- §0 定义 **convey**："To 'convey' a work means any kind of propagation that enables other parties to make or receive copies. **Mere interaction with a user through a computer network, with no transfer of a copy, is not conveying.**"
- §0 定义 **propagate**：包括 "copying, distribution (with or without modification), **making available to the public**"。
- §0 定义 **Corresponding Source**："all the source code needed to **generate, install, and (for an executable work) run** the object code and to modify the work, **including scripts to control those activities**"；不含 System Libraries；明确包含 "interface definition files" 与 "the source code for shared libraries and dynamically linked subprograms that the work is specifically designed to require, such as by **intimate data communication or control flow**"。
- §4 分发逐字源码副本：须"conspicuously and appropriately publish on each copy an appropriate copyright notice"、保留许可与"no warranty"声明、并 "**give all recipients a copy of this License along with the Program**"。
- §5 分发修改版源码：(a) 显著标注"你修改过"并给出日期；(b) 显著声明以本许可发布；(c) "**You must license the entire work, as a whole, under this License to anyone who comes into possession of a copy. ... regardless of how they are packaged.**"；(d) 有交互界面的须显示 Appropriate Legal Notices（版权声明 + 无担保 + 如何取得许可副本）。
- §5 的 **aggregate** 例外：只有 "separate and independent works, which are not by their nature extensions of the covered work, and which are **not combined with it such as to form a larger program**" 才构成聚合，聚合不导致许可扩张到其他部分。
- §6 分发对象码：必须同时按规定方式传达机器可读的 Corresponding Source，五种方式之一。与网盘/官网分发最贴合的是 (d)："Convey the object code by offering access from a designated place ... and offer equivalent access to the Corresponding Source in the same way through the same place at no further charge. ... you maintain **clear directions next to the object code saying where to find the Corresponding Source**. Regardless of what server hosts the Corresponding Source, you remain obligated to ensure that it is available **for as long as needed**."
- §13 网络交互条款的**确切触发条件**（原文）："**if you modify the Program**, your modified version must prominently offer **all users interacting with it remotely through a computer network (if your version supports such interaction)** an opportunity to receive the Corresponding Source of your version by providing access to the Corresponding Source from a network server at no charge ..."。
- §8：违反许可即自动终止授权（"You may not propagate or modify a covered work except as expressly provided under this License"）。
- FSF 官方说明文章的对应表述：§4–§6 只在该程序被 "conveyed" 时适用；"**Using a program over a network is not 'conveying.'**"；§13 "does not adjust or expand the definition of conveying"，而是额外赋予"程序被明确设计为接受网络请求并返回响应"时用户取得所运行版本源码的权利。
  来源：<https://www.fsf.org/bulletin/2021/fall/the-fundamentals-of-the-agplv3>

**对本项目的结论**

- 把 setup.exe 通过网盘/私发交给别人 = 让对方能拿到副本 = **典型 convey**，§4/§5/§6 全部进入适用；分发规模（"小范围""免费"）不改变性质。
- 因此最小义务是：随包给 AGPL 全文 + 保留版权/无担保声明 + 标注修改 + 提供 Corresponding Source 的获取途径（§6(d) 的"清晰指引 + 长期可用"）。
- §13 对**当前形态**（单机桌面工具，不提供服务端）**不触发**：既没有"远程交互"，也没有"修改版对外交互"。但 §6 的义务与是否修改无关，别把两者混在一起。

## 3. 关键争议点：onedir 打包 + 分发 setup.exe 是否构成 convey / 衍生作品

**事实**

- 本项目 dist 实测：`dist\yolo-annotator` 下是 `_internal\` + `yolo-annotator.exe` + 三个 `.pt` + 示例图片，PyInstaller onedir 形态。`_internal\ultralytics\` 里是 **233 个 `.py` 源文件**（不是 pyc），`_internal\ultralytics-8.4.228.dist-info\licenses\LICENSE` 是 AGPL 全文。也就是说，**ultralytics 的源码与许可文本事实上已经随包分发**了。
  来源：本机 `dist\yolo-annotator\_internal` 实际文件清单（2026-12-07）
- 但"已经带了 ultralytics 源码"≠合规：§5(c) 要求的是**整个作品**以 AGPL 授权、§4 要求随附许可副本、§5(a) 要求修改说明，这三项都还没做（仓库里没有第三方声明文件，根 `LICENSE` 是 MIT，`Copyright (c) 2026 5883zzx`）。
- §5(c) 的措辞是"打包即整体"最直接的文本依据："the whole of the work, and all its parts, **regardless of how they are packaged**"。
- 反向论据也存在：§5 的 aggregate 段允许"独立作品 + 覆盖作品"同盘分发而不传染；且 AGPL **没有定义**"衍生作品"的边界，那是版权法问题，各国判例对 GPL 的 derivative work 范围并不一致（此点属法律判断，本文不作结论）。
- FSF 对 linking 的立场（GPL FAQ 的 linking 条目）：本次 **TODO** —— gnu.org 与 FSF 的 FAQ 镜像在本网络下均超时/403，未能读到原文。可读到的相邻一手依据是 §1 对"specifically designed to require ... intimate data communication or control flow"的表述，以及 §5(c) 的"as a whole ... regardless of how packaged"。
- Ultralytics 自己的口径把"Proprietary / closed-source software"的打包分发直接归入需要 Enterprise 的情形。
  来源：<https://www.ultralytics.com/license>

**对本项目的结论（保守）**

- 在无法律意见的前提下，应把"自有代码 + ultralytics + 权重打进同一个 setup.exe 分发"按 **整体是一个 covered work** 处理：要么整体以 AGPL-3.0 提供源码，要么买 Enterprise。
- "exe 只是 import 它、ultralytics 目录原样放着，所以是聚合"这种抗辩，在单进程 PyInstaller 包里非常脆弱：同一进程、直接调用其 API、随包一起安装。**不要把这条写进任何对外声明**。
- 保守做法（公开源码 + 随包附许可 + 提供 Corresponding Source + 写明修改）在"整体 AGPL"的解释下满足义务；但它**不解决"不想开源"**——那个诉求只有商业许可能满足。

## 4. 只在本地运行 vs 作为网络服务提供

**事实**

- §2："You may make, run and propagate covered works that **you do not convey**, without conditions so long as your license otherwise remains in force."
- §0：纯网络交互、不转移副本，不构成 convey。
- §13：仅在"**修改了**程序"且该版本支持"用户通过网络远程与它交互"时，才要求向这些远程用户提供 Corresponding Source。
- FSF：AGPL 相对 GPL 的增加项就是这一条；"Using a program over a network is not 'conveying.'"，且"这仅适用于服务器上运行的代码，不包括浏览器下载并在本地运行的 JavaScript（那些是被 convey 的）"。
  来源：<https://www.fsf.org/bulletin/2021/fall/the-fundamentals-of-the-agplv3>

**对本项目的结论**

- 只在自己机器上跑、不把副本交给别人：**不触发** §4–§6，也不触发 §13。开发自用、内部演示（同一台机器）都属此列。
- "同事各装一份"只要副本是你交付的，就回到 convey，触发全套义务；免费、内部、少量都不豁免。
- 若将来做成网络服务给人用：**未修改**时 §13 字面上不触发（它写的是 "if you modify the Program"），但用户拿不到源码；**修改过**（改代码、换模型、加壳）就触发，必须向远程用户免费提供该版本的 Corresponding Source。另外"把软件交给对方部署"仍可能是 convey。
- 当前形态是 convey、不是 §13 场景；不要用"我们只是本地工具"来给自己豁免。

## 5. Ultralytics 是否提供商业许可（Enterprise License）

**事实**

- 提供。licensing 页有 Enterprise License 介绍、适用情形清单与询价表单（"Request an Ultralytics Enterprise License"），覆盖 "SaaS, embedded, and customer-facing products"；页面还给出对比表（source code 访问、commercial use、private deployment、enterprise models、HIPAA BAA 等）。
  来源：<https://www.ultralytics.com/license>
- pricing 页明确把平台订阅与软件许可分开："**Software licensing is separate.**"；平台侧有 "Free AGPL 3.0 License" 档与付费档。
  来源：<https://www.ultralytics.com/pricing>
- 商业许可没有公开价目，走询价流程（表单/报价）。
  来源：同上

**对本项目的结论**

- 存在替代路径，但它是**按年、按场景报价的合同**，不是能自助购买的商品；首版"不买代码签名"的预算假设下，若不买 Enterprise，就只能走 AGPL 全开源路线，没有第三条路。
- 若以后要闭源分发，正确顺序是：先拿到 Enterprise License 书面授权 → 再决定是否还随包附 AGPL 文本（届时按商业合同条款走）。

## 6. 对本项目的结论（最低合规动作清单）

场景锁定：仓库代码 MIT（`LICENSE`，Copyright (c) 2026 5883zzx）、依赖 AGPL 的 ultralytics 8.4.228 + 三个 AGPL 权重、以网盘/私发的 setup.exe 小范围分发、不买商业授权、首版不签名。

**最低合规动作（按顺序做，缺一项就不算完成）**

1. **声明组合产物的整体许可**：README 与安装目录里写清"本仓库自有代码为 MIT；由于分发产物包含 Ultralytics YOLO（AGPL-3.0），**本分发产物整体按 AGPL-3.0 提供**"。§5(c) 要求"整体授权"，因此对外发布的那个整体是 AGPL，不能宣称"本软件 MIT"。
2. **随包附 AGPL-3.0 全文**：放到安装目录（如 `licenses\AGPL-3.0.txt`），并在"关于"对话框或开始菜单可点到；不要依赖 `_internal\ultralytics-8.4.228.dist-info\licenses\LICENSE` 这种实现细节（它现在恰好存在，但 PyInstaller 升级就可能消失）。
3. **写 THIRD-PARTY-NOTICES**：Ultralytics（AGPL-3.0，版权行 + 链接）、PySide6/Qt（**TODO**：LGPLv3/GPLv3/商业三选一，分发义务需单独核实）、PyTorch（BSD）、OpenCV、NumPy、matplotlib 等。当前仓库没有这个文件。
4. **给出 Corresponding Source 获取方式**（§6(d)）：在"关于"、README、安装器完成页三处写同一个 URL + tag，例如 "Corresponding Source for this build: https://github.com/5883zzx/yolo-annotator (tag v0.1.0)"，并保证分发期间长期可访问。源码范围须覆盖"生成、安装、运行、修改"所需：`src/`、`app.py`、`yolo-annotator.spec`、`requirements.txt`、`requirements.lock`、`download_weights.ps1`、构建说明。
5. **修改说明**：若对 ultralytics 有任何 patch、替换或自训练权重，在 NOTICE 里写 "modified on <date>" 并说明改了什么；保留原版权头（每个 `.py` 顶部的 AGPL 行）。
6. **权重处理**：三个 `.pt` 原样分发并附 Ultralytics 版权 + AGPL 声明；若换成自己微调的权重，属 modified version，须一并说明并提供可复现的获得方式。
7. **界面合规**（§5(d)）：如果做"关于"对话框，放版权声明 + 无担保声明 + 许可链接；成本很低，建议一并做。
8. **不分发的开发自用**不触发任何义务；一旦把 setup.exe 发出去（网盘链接、微信私发、群里），义务立即生效，与人数无关。

**"不买商业授权"路线下，不能写 / 不能说的说法**

- ❌ "本软件是 MIT 许可，可自由用于闭源商业项目。"（组合产物含 AGPL，整体是 AGPL）
- ❌ "我们只是调用 ultralytics 的 API / 动态链接，所以 AGPL 不传染。"（同一进程、同包分发，抗辩极弱）
- ❌ "权重是模型不是代码，不受 AGPL 约束。"（官方把模型列入同一双轨）
- ❌ "我们没改 ultralytics，所以不用提供源码。"（§6 与是否修改无关；修改只影响 §5(a) 与 §13）
- ❌ "源码在 GitHub 上就算合规。"（还须随附许可文本、版权/无担保声明、在对象码旁给出清晰指引并保证长期可用）
- ❌ "内部使用 / 免费分发 / 小范围不受限制。"（convey 就是 convey）
- ❌ "已购买 Ultralytics 授权"或任何暗示有商业许可的措辞（未购买时）。

## 附：核查边界 / TODO

- **gnu.org 不可达**：本次 `www.gnu.org`、`ftp.gnu.org`、`gnu.org` 全部 403/超时，FSF 的 GPL FAQ 原文（尤其 "linking / aggregate / AGPL §13" 几条问答）**未能逐字核实**。§2 的引文取自 OSI 镜像的 AGPL-3.0 全文，并与 Ultralytics legal 页面转载的同一文本互校；§3 关于 FSF linking 立场只写到"TODO"，请勿在正式文档里引用未核实的 FAQ 表述。
- **权重许可**已由文件内 `license` 字段直接证实（非推断）；但官方网页上仍没有一句"权重以 AGPL-3.0 发布"的散文表述，引用时建议引 checkpoint 字段或 licensing 页，不要编造网页原话。
- **PySide6 / Qt 分发义务**未核实（LGPLv3 的动态链接与随包分发要求、以及 PyInstaller 打包是否满足"可替换"），属另一张票的范围。
- **"衍生作品"边界**属版权法判断，本文只给保守工程结论，不构成法律意见；真要闭源商业化，应取律师意见或直接买 Enterprise。
- **Enterprise License 的价格、条款、是否含再分发权**：官方无公开价目，本次未询价，未核实。
- 未核实：setup.exe 用 Inno Setup / NSIS 打包是否改变 convey 分析（按 §0 定义不改变，仍是"使他人能获得副本"，但未找到直接判例）。
- 已核实：三个 `.pt` 的 checkpoint 内嵌 `license` 字段为 "AGPL-3.0 License (https://ultralytics.com/license)"（见 §1）；未核实这些字段是否在 Ultralytics 官方文档中被明文说明。

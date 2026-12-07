# 第三方许可与随包声明事实核查（Qt/PySide6、OpenCV/FFmpeg、Python、Inno LicenseFile、AGPL §6）

> 本仓库相关笔记：[agpl-3.0-distribution-facts.md](agpl-3.0-distribution-facts.md)（AGPL 义务与 convey 判定）、[windows-installer-facts.md](windows-installer-facts.md)（Inno/NSIS/PyInstaller 选型）、[yolo11-pyside6-facts.md](yolo11-pyside6-facts.md)（YOLO/PySide6 用法）。本文只补“第三方许可与随包声明”这一层，不重复上面三篇已核实的结论。

> 核查日期：2026-12-07。基线：PySide6 **6.12.1**（运行时 Qt **6.12.1**）、opencv-python **5.1.0.95**、ultralytics **8.4.228**、CPython **3.12**、PyInstaller onedir 产物 `dist\yolo-annotator`、Inno Setup 6.x/7.x 官方帮助。
> 原则：只记录能从官方文档、官方帮助页或许可证原文直接读到的事实，并到本机安装包/产物里逐条实测；读不到的一律标 TODO。本文不是法律意见。

## 0. 现状：当前产物里一份第三方声明都没有

**事实（本机实测）**

- `dist\yolo-annotator\_internal` 下的 `cv2\`、`PySide6\`、`shiboken6\` 三个目录里**没有任何** LICENSE/COPYING/NOTICE 文件（按文件名通配递归查找，三个目录均无命中）。
- 被 PyInstaller 收进去的许可文件只有各 wheel 自带的 `*.dist-info\licenses\`：torch、torchvision、numpy、ultralytics、pytest 等；也就是说“有没有许可文本”完全取决于 PyInstaller 是否恰好收了 dist-info，**不是设计，是巧合**。
- `dist\...\_internal` 根下随包分发的运行库：`python312.dll`、`python3.dll`、`vcruntime140.dll`、`vcruntime140_1.dll`、`msvcp140.dll`、`MSVCP140_ATOMIC_WAIT.dll`。
- 仓库根 `LICENSE` 是 MIT（`Copyright (c) 2026 5883zzx`，1,064 B），只覆盖本项目自身代码。
- 结论：**现状是 LGPL-3.0（Qt/PySide6）、Apache-2.0（OpenCV）、LGPL-2.1（FFmpeg）、AGPL-3.0（ultralytics + 权重）、PSF（Python）五种许可全部零声明**。这不是“再补一句”级别的缺口，需要新增随包文件（清单见第 7 节）。

## 1. PySide6 6.12.1 / Qt 6.12.1（LGPL-3.0）打进 onedir 时的义务

### 事实

- PySide6 6.12.1 的 wheel 元数据：`License-Expression: LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`，`License-File: LicenseRef-Qt-Commercial.txt`。
  来源：本机 `.venv\Lib\site-packages\pyside6-6.12.1.dist-info\METADATA`
- **wheel 里没有 LGPL/GPL 全文**：`pyside6`、`pyside6_essentials`、`pyside6_addons`、`shiboken6` 四个 dist-info 的 `licenses\` 目录各只有一个 **470 字节**的 `LicenseRef-Qt-Commercial.txt`（内容是“持有效商业 Qt 许可者按书面协议使用；否则见 qt.io/terms-conditions”），递归查找 `*LICEN* / *COPYING* / *LGPL* / *GPL*` 在 `PySide6\` 树内只命中一个无关的 `qml\QtQuick\tooling\quicktoolingplugin.dll`。
  来源：本机 `.venv\Lib\site-packages\{pyside6,pyside6_essentials,pyside6_addons,shiboken6}-6.12.1.dist-info\` 实测
- 随包的 Qt 版本确为 6.12.1：`PySide6.QtCore.qVersion() == '6.12.1'`，`PySide6.__version__ == '6.12.1'`（本机实测）。
- LGPL-3.0 §4 原文（Combined Work，逐条）：
  - 前提：“You may convey a Combined Work under terms of your choice that, taken together, **effectively do not restrict modification** of the portions of the Library contained in the Combined Work and **reverse engineering for debugging such modifications**”;
  - (a) “**Give prominent notice with each copy of the Combined Work that the Library is used in it** and that the Library and its use are covered by this License.”;
  - (b) “**Accompany the Combined Work with a copy of the GNU GPL and this license document.**”;
  - (c) 若程序运行时会显示版权声明，须把库的版权声明并排列出，并给出指向 GPL/LGPL 副本的指引；
  - (d) 二选一：0) 交 Minimal Corresponding Source + 可重组合/重链接的应用代码；**1) “Use a suitable shared library mechanism for linking with the Library. A suitable mechanism is one that (a) uses at run time a copy of the Library already present on the user's computer system, and (b) will operate properly with a modified version of the Library that is interface-compatible with the Linked Version.”**；
  - (e) “Provide Installation Information, **but only if you would otherwise be required to provide such information under section 6 of the GNU GPL**, and only to the extent that such information is necessary to install and execute a modified version ...”。
  来源：<https://opensource.org/license/lgpl-3-0>（GNU 原文镜像；gnu.org 本次不可达，见第 8 节）
- Qt 官方《Obligations of the GPL and LGPL》页面原文：
  - “**Complete corresponding source code of the library** used with the application or the device built using LGPL, including all modifications to the library, **should be delivered with the application** (or alternatively provide a written offer with instructions on how to get the source code). It should be noted that the complete corresponding source code has to be delivered **even if the library has not been modified at all**.”
  - “In case of **dynamic linking**, it is possible, but not mandatory, to keep application source code proprietary as long as it is 'work that uses the library'.”
  - “**The user is allowed to change and re-link the library** used in the application or device – **including reverse engineering**. With LGPLv3 it is explicitly stated that the user also needs to be able to run the re-linked binary, and that sufficient installation information must be provided. In practice, this forbids the creation of closed devices, also known as tivoization.”
  - “The user of an application or device created with LGPL library **has to be notified of their rights by providing a copy of the LGPL license text to the user and displaying a prominent notice about using the LGPL library** – i.e. it is not allowed to hide the fact the LGPL library is used.”
  - “Please be advised that **some parts of Qt are only provided under GPL** for open source users, not under LGPL.”
  - “If the application or device is not fully following all requirements of the LGPL, **it is not allowed to be distributed at all**.”；“it is not possible to make such terms ... that would in any way **restrict the rights provided by the LGPL**”（含应用商店规则冲突的情形）。
  来源：<https://www.qt.io/licensing/open-source-lgpl-obligations>
- 源码可得性（一手下载页，实测存在）：
  - Qt 6.12.1：`qt-everywhere-src-6.12.1.tar.xz`（424 MB）/ `.zip`（579 MB），<https://download.qt.io/official_releases/qt/6.12/6.12.1/single/>
  - PySide6 6.12.1：`pyside-setup-everywhere-src-6.12.1.tar.xz`（17 MB）/ `.zip`（22 MB），<https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/>
- GPL-3.0 §6 的 Installation Information 只对 **User Product** 触发（定义见第 6 节）。
  来源：<https://opensource.org/license/gpl-3-0>

### 对本项目的结论

- **必须随包提供四样东西**，缺一不可：
  1. **LGPL-3.0 全文**，且按 §4(b) 还要**同时给 GPL-3.0 全文**（只给 LGPL 一份不够）；
  2. **显著声明**：本产品使用了 Qt 6.12.1 / PySide6 6.12.1，且它们受 LGPL-3.0 覆盖；
  3. **版权声明**：若“关于”对话框会显示版权信息，就要把 Qt 的版权声明并排列进去并指向许可副本（§4(c)）；不显示版权信息的程序不触发 (c)，但仍建议写；
  4. **相应源码的获取方式**（Qt + PySide6 源码；**未修改也必须给**）。可以给下载地址或书面要约，但要“紧邻说明 + 长期可用”。
- **wheel 里拿不到 LGPL 全文**——这是本次最实际的发现。四个 PySide6 包只带了一个 470 B 的商业许可指向文件，所以“从 site-packages 拷一份”这条路走不通；LGPL-3.0 与 GPL-3.0 文本要用 Qt 源码树 `LICENSES\` 里的原文，或 GNU/OSI 的原文，作为独立文件随包。
- **只以动态 DLL 分发 + 允许用户替换：允许**。onedir 形态天然满足 §4(d)(1)：运行时用的是用户机器上应用程序目录里的 `Qt6*.dll`（“a copy ... already present on the user's computer system”），接口兼容的修改版替换后 PySide6 仍可加载。因此**不需要交应用源码，也不需要“重链接声明”**（§4(d)(1) 没有任何声明义务，(d)(0) 才涉及交付应用代码）。
- **安装信息（Installation Information）：不需要**。§4(e) 明确“仅在 GPL §6 本来就会要求时才要求”，而 GPL §6 只对 User Product（有形消费品/装入住宅的东西）触发；装在通用 PC 上的桌面软件不是 User Product。**但**如果将来出“整机预装/一体机”版本，这条立刻翻转成硬要求（要能装修改版并能运行）。
- **EULA 不能加限制**：不能禁止反向工程（LGPL §4 前提 + 第 2 节 FFmpeg 要求同向），不能写“禁止替换/禁止再分发随附 DLL”，也不能用“文件完整性校验/签名自检”把 Qt DLL 锁死——那会破坏 §4(d)(1)(b) 的“可运行修改版”。
- 待办：Qt 6 里 **Qt Charts / Qt Data Visualization / Qt Virtual Keyboard** 等 Addons 模块是否仍只有 GPL 选项（doc.qt.io 本次 403，见第 8 节）。若最终只用到 Core/Gui/Widgets/Svg/Network，可按“整包 LGPL”叙述；若确实打进 GPL-only 模块，那些模块只能按 GPL-3.0 走，不能笼统宣称“Qt 部分全是 LGPL”。

## 2. opencv-python 5.1.0.95 里的 FFmpeg 与第三方

### 事实

- 元数据：`License: Apache 2.0`，`Classifier: License :: OSI Approved :: Apache Software License`，`License-File: LICENSE-3RD-PARTY.txt` + `License-File: LICENSE.txt`。
  来源：本机 `.venv\Lib\site-packages\opencv_python-5.1.0.95.dist-info\METADATA`
- `LICENSE.txt`（1,090 B）内容是 **MIT**，署名 `Copyright (c) Olli-Pekka Heinisuo`——这是 opencv-python **打包仓库**的许可，不是 OpenCV 库本身的许可；与元数据里的 Apache-2.0 并存，属于上游自身的不一致。
  来源：本机 `.venv\Lib\site-packages\opencv_python-5.1.0.95.dist-info\LICENSE.txt`
- `LICENSE-3RD-PARTY.txt`（184,750 B）结构（实测）：
  - 开头：“OpenCV library is redistributed within opencv-python package. This license applies to OpenCV binary in the directory cv2/.” → 紧接 **Apache-2.0 全文**；
  - 第 243 行：“**FFmpeg is redistributed within all opencv-python packages.**” → 紧接 **GNU LGPL 2.1 全文**（第 250 行 “Version 2.1, February 1999”），后文另含 LGPL-3.0 全文；
  - 同段注明 libbluray / libgnutls / libmp3lame / librtmp 等只随 **macOS** 包分发（Windows 不涉及）。
- wheel 里确实捆了一个 FFmpeg 动态库：`cv2\opencv_videoio_ffmpeg510_64.dll`（**41,171,968 B**）；`cv2\` 下没有别的 FFmpeg DLL。
  来源：本机 `.venv\Lib\site-packages\cv2\` 实测
- PyPI 描述（同一 METADATA 的 Description 字段）原文：“All wheels ship with [FFmpeg](http://ffmpeg.org) licensed under the [LGPLv2.1](http://www.gnu.org/licenses/old-licenses/lgpl-2.1.html).”
- FFmpeg 官方 legal 页原文要点：FFmpeg 是 **LGPL-2.1-or-later**，但“several optional parts and optimizations ... covered by the GPL version 2 or later. **If those parts get used the GPL applies to all of FFmpeg**”；官方 LGPL 合规 checklist 包括：编译时不要 `--enable-gpl` / `--enable-nonfree`；**用动态链接（Windows 即指向 DLL）**；**分发 FFmpeg 源码（改没改都要给）且与二进制精确对应**；用 `git diff` 附改动、附 configure 行；源码用 tar/zip 放**与二进制同一台 web 服务器**；下载页加“This software uses code of FFmpeg licensed under the LGPLv2.1 and its source can be downloaded here”；程序 **about box** 写“This software uses libraries from the FFmpeg project under the LGPLv2.1”；**EULA 里写明用了 FFmpeg**，若 EULA 声称拥有代码所有权须声明不拥有 FFmpeg；**删掉 EULA 里任何禁止反向工程的条款**（所有翻译版本同改）；不要拼错 FFmpeg；**不要给 FFmpeg DLL 改混淆名**（加前后缀可以）；确认没有链 GPL 库（如 libx264）。
  来源：<https://ffmpeg.org/legal.html>
- 额外发现：**PySide6 自己也带了一套 FFmpeg DLL**——`avcodec-63.dll`（14.1 MB）、`avformat-63.dll`、`avutil-61.dll`、`swresample-7.dll`、`swscale-10.dll`（Qt Multimedia 的 FFmpeg 后端）；它们在 `PySide6\` 目录下，会被 PyInstaller 一起收进 dist。
  来源：本机 `.venv\Lib\site-packages\PySide6\` 实测

### 对本项目的结论

- 随包必须原样带上 `cv2\LICENSE.txt` 与 `cv2\LICENSE-3RD-PARTY.txt`（别改名、别删），第三方声明里点明 **OpenCV = Apache-2.0、FFmpeg = LGPL-2.1**。
- OpenCV 以 Apache-2.0 分发 → 给 Apache-2.0 全文并保留版权/专利/归属声明；opencv-python 没随包独立 NOTICE 文件，所以“是否还漏 NOTICE”标 TODO（Apache-2.0 §4(d) 只在作品本身带 NOTICE 时才要求）。许可字段（Apache-2.0）与 `LICENSE.txt`（MIT）不一致时，以 **Apache-2.0** 为 OpenCV 库的许可，同时把那份 MIT 文本一起附上（覆盖打包脚本部分的归属）。
- OpenCV 侧的 FFmpeg 已经满足“动态链接”这一条，但 FFmpeg 官方 checklist 还要求**与二进制精确对应的 FFmpeg 源码 + 构建配置**，并放到与二进制相同的地点。opencv-python 只声明“LGPLv2.1”，没有公布该 DLL 对应的 FFmpeg 版本和 configure 行 → **这条现在无法从一手来源闭合，标 TODO**；不要在合规文档里假装已满足。可选做法：在声明中给出可核对的 FFmpeg 版本信息（待查）与源码下载位置，或后续改用不带 videoio-ffmpeg 的 opencv 构建。
- Qt/PySide6 那套 `avcodec-63` 等也是一份独立分发 → 声明要覆盖**两份 FFmpeg**，并且这两份的构建来源不同（Qt 的 FFmpeg 构建配置同样待查，TODO）。
- EULA 硬约束（Qt 与 FFmpeg 双向要求）：不禁止反向工程；about box 写 FFmpeg 声明；不改 FFmpeg DLL 名。

## 3. Inno Setup 的 LicenseFile 与 InfoBeforeFile

### 事实（官方帮助原文）

- `LicenseFile`：指定一个**可选的 license agreement 文件，.txt 或 .rtf（rich text）格式**，在“用户选择目标目录之前”显示；文件须位于编译时的源目录，或用全路径、或加 `compiler:` 前缀；**若用户选择的语言为该语言设置了 LicenseFile 参数，则本条指令失效**（即按语言覆盖）；编码：“**If a Unicode .txt file is used, it must be UTF-8 (with or without a BOM) or UTF-16LE encoded.**”；RTF 若自定义颜色要注意明暗风格下的对比度（至少 AA）。
  来源：<https://jrsoftware.org/ishelp/topic_setup_licensefile.htm>
- `InfoBeforeFile`：指定一个**可选的 “readme” 文件，.txt 或 .rtf**，同样“在用户选择目标目录之前”显示；同样的 `compiler:` 前缀与按语言覆盖规则；同样的编码要求（“must be UTF-8 (with or without a BOM) or UTF-16LE encoded”）；RTF 自定义颜色的注意事项“see LicenseFile”。
  来源：<https://jrsoftware.org/ishelp/topic_setup_infobeforefile.htm>
- 两页互为 See also，**都位于 SelectDir 之前**；帮助页本身没有写“必须勾选 I accept 才能继续”的交互细节（该页无此句），也没有写 ANSI/GBK 的行为。

### 对本项目的结论

- **第三方许可汇总用 `InfoBeforeFile`，不要用 `LicenseFile`**。这两个指令的语义差别就是：`LicenseFile` 是“许可协议页”（业界默认需接受才能继续），`InfoBeforeFile` 是“只读信息页”。把 LGPL/Apache/AGPL 文本塞进“必须接受”的协议页，等于让用户对第三方许可做接受表示——既不必要，也和“不得对 LGPL 追加限制”相冲突。
- 自家 EULA 若确实要用户接受，再用 `LicenseFile`，并在同一页给出第三方声明入口（“第三方组件许可见安装目录 THIRD-PARTY-NOTICES.txt，或程序 帮助 → 关于”）。
- **编码做法**：文件存 **UTF-8 with BOM** 的 `.txt`。官方明确允许 UTF-8（有无 BOM 均可）与 UTF-16LE；中文**不要**依赖 ANSI/GBK（官方条文只承诺 Unicode 情形，ANSI 行为未文档化）。BOM 还能兼容记事本/旧编辑器的自动识别。
- 两个指令都只能给一个全局文件（按语言可覆盖），所以把 Qt / OpenCV / FFmpeg / Python / AGPL 全部合成**一个** `THIRD-PARTY-NOTICES.txt`（纯文本就够；RTF 只在需要加粗/分节时才用，且要过对比度）。
- TODO（需实测）：①`LicenseFile` 页“不选 I accept 就 Next 禁用”的行为，官方帮助未明写，需在 6.7.4/7.1.1 各跑一次确认；②UTF-8 BOM 中文长文本在安装器里的实际渲染（换行、滚动、字体）也需实测；③`InfoBeforeFile` 是否同样强制“下一步”才能过（预期不强制，未验证）。

## 4. ultralytics 8.4.228 与 yolo11*.pt 权重

### 事实

- wheel 内的许可文件：`.venv\Lib\site-packages\ultralytics-8.4.228.dist-info\licenses\LICENSE`，**34,523 B**，首行 “GNU AFFERO GENERAL PUBLIC LICENSE / Version 3, 19 November 2007”，即 AGPL-3.0 全文。
  来源：本机实测
- 元数据：`License: AGPL-3.0`、`Classifier: License :: OSI Approved :: GNU Affero General Public License v3 or later (AGPLv3+)`、`License-File: LICENSE`。
  来源：本机 `ultralytics-8.4.228.dist-info\METADATA`
- `site-packages\ultralytics\` 包目录里**没有** LICENSE 副本（递归按 `*LICEN*` 查找无结果）——只有 dist-info 里那一份。
- 权重自带许可字段：本机 `yolo11n.pt` 的 checkpoint 顶层键含 `license`，值为 `AGPL-3.0 License (https://ultralytics.com/license)`（`torch.load(..., weights_only=False)` 实测；同批权重同源）。附带事实：该 checkpoint 的 `version` 字段是 `8.2.100`（产出权重的 ultralytics 版本），与当前安装的 8.4.228 不是同一版本号。
- 官方文档页原文：“**YOLO11 models are provided under AGPL-3.0 and Enterprise licenses.**”
  来源：<https://docs.ultralytics.com/models/yolo11/>
- 上游 licensing / README 的口径已在另一篇笔记核实，见 [agpl-3.0-distribution-facts.md](agpl-3.0-distribution-facts.md) 第 1 节。

### 对本项目的结论

- 随包声明必须**同时覆盖代码与三份 `.pt` 权重**：AGPL-3.0 全文 + 权重来源（`ultralytics/assets` GitHub Releases）+ “权重内含 AGPL-3.0 许可字段”的说明。不要只写“ultralytics 是 AGPL”而漏掉权重。
- 不要依赖 PyInstaller 自动带许可：dist 里出现 `ultralytics-8.4.228.dist-info\licenses\LICENSE` 只是巧合，构建步骤里应显式拷贝。
- 写声明时注明“随附代码 8.4.228、权重由 8.2.100 产出”，避免版本对不上被质疑；权重来源 URL 与下载日期一并写明。

## 5. Python 3.12 运行时（PSF）与 MSVC 运行库

### 事实

- PSF License v2 §2：授予复制、修改、分发等权利，“**provided, however, that PSF's License Agreement and PSF's notice of copyright, i.e., 'Copyright © 2001 Python Software Foundation; All Rights Reserved' are retained** in Python alone or in any derivative version prepared by Licensee.”；§3：若准备衍生作品并对外提供，“Licensee hereby agrees to **include in any such work a brief summary of the changes made to Python**.”
  来源：<https://docs.python.org/3.12/license.html>
- CPython 安装目录里的 `LICENSE.txt`（本机 `C:\Users\zzx\AppData\Local\Programs\Python\Python312\LICENSE.txt`，**36,874 B**）不止 PSF 许可：还含 BeOpen / CNRI / CWI 历史许可、以及 “Licenses and Acknowledgements for Incorporated Software”（OpenSSL、expat、libffi、zlib、libmpdec、mimalloc 等）。**这一份就是该随包的完整文本**。
  来源：本机实测
- 本机 Python 3.12 安装目录里带 `vcruntime140.dll`、`vcruntime140_1.dll`（实测，随 Python 官方 Windows 安装包分发）。
- MS 官方再分发条款（两页口径一致）：
  - “**Redistribution is permitted only for licensed Visual Studio users**, as described in the Visual Studio license terms.”（该页同时给出“Distributable Code”指向）
    来源：<https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist>
  - “Distribution of the Visual C++ Runtime Redistributable package, merge modules, and **individual binaries is limited to licensed Visual Studio users and is subject to Microsoft Software License Terms**.”；“To view the '**REDIST list**' that's referenced in the 'Distributable Code' section ... see Distributable code files for Microsoft Visual Studio 2022.”
    来源：<https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files>
  - REDIST 清单页（<https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution>）本次抓取时页面顶部为“Access to this page requires authorization”，**没能读到 vcruntime140.dll 的具体条目** → TODO。
- 本机 dist 里实际存在的运行库：`python312.dll`、`python3.dll`、`vcruntime140.dll`、`vcruntime140_1.dll`、`msvcp140.dll`、`MSVCP140_ATOMIC_WAIT.dll`（实测，见第 0 节）。

### 对本项目的结论

- **Python 运行时**：随包放 CPython 的 `LICENSE.txt`（可改名如 `PYTHON-3.12-LICENSE.txt`），并确保 “Copyright © 2001 Python Software Foundation; All Rights Reserved” 这句在文件里（它本来就在）。不需要额外交 Python 源码（PSF 不要求）；若将来打了补丁或改动了标准库源码，要按 §3 附一份“改动摘要”。
- **MSVC 运行库**：微软**不要求**随包放许可文本，但**再分发权绑定在“持牌 Visual Studio 用户”这个身份上**——打包机上必须有合法的 VS 许可（Community 也可）或 Build Tools 许可，并遵守 VS 许可条款。不能因为“Python 安装目录里本来就有 `vcruntime140.dll`”就认为可自由再分发。
- 因此需要明确记录一条工程事实：**谁持牌**（开发者侧），以及打包链上 `vcruntime140*.dll` 来自本机 Python/MSVC 安装目录；这属于流程要求，不是随包文件。
- 建议仍在 THIRD-PARTY-NOTICES 里列一行 “Microsoft Visual C++ Runtime (vcruntime140.dll, msvcp140.dll) — Microsoft Corporation, redistributed under the Visual Studio license terms”，便于日后审计；这不是法定义务。
- TODO：到可访问的环境核对 VS 2022 REDIST 清单里 `vcruntime140.dll` / `msvcp140.dll` 条目（本次被授权墙挡住）。

## 6. AGPL-3.0 §6：目标码分发与 Corresponding Source

### 事实

- §6 开头与五种方式（原文节选）：
  - 前提：“You may convey a covered work in object code form under the terms of sections 4 and 5, provided that you also convey the **machine-readable Corresponding Source** under the terms of this License, **in one of these ways**”；
  - (a) 目标码在实体产品/介质里，附**同介质**的 Corresponding Source；
  - (b) 目标码在实体产品里，附**至少三年有效**的书面要约，以便任何人取得源码（可为介质成本价，或免费从网络服务器取）；
  - (c) 偶发、非商业地随单份目标码附该书面要约的副本（且你当初就是这样收到的）；
  - (d) “**Convey the object code by offering access from a designated place (gratis or for a charge), and offer equivalent access to the Corresponding Source in the same way through the same place at no further charge.** You need not require recipients to copy the Corresponding Source along with the object code. If the place to copy the object code is a network server, the Corresponding Source may be on a different server ... provided you **maintain clear directions next to the object code saying where to find the Corresponding Source**. Regardless of what server hosts the Corresponding Source, you remain obligated to ensure that it is available **for as long as needed**.”；
  - (e) P2P 传输时须告知其他节点目标码与源码的公开位置。
- §6 末段：Corresponding Source 与 Installation Information “must be in a format that is **publicly documented** (and with an implementation available to the public in source code form), and must **require no special password or key** for unpacking, reading or copying.”
- §0 Corresponding Source 定义：“all the source code needed to **generate, install, and (for an executable work) run** the object code and to modify the work, **including scripts to control those activities**”。
- §6 的 Installation Information 触发条件：“If you convey an object code work ... **in, or with, or specifically for use in, a User Product**, and the conveying occurs as part of a transaction in which the right of possession and use of the User Product is transferred ... the Corresponding Source ... **must be accompanied by the Installation Information**.”；“User Product” = 有形个人财产（消费品）或“designed or sold for incorporation into a dwelling”。
  来源：上述 AGPL-3.0 与 GPL-3.0 原文均读自 OSI 镜像 <https://opensource.org/license/agpl-3-0>、<https://opensource.org/license/gpl-3-0>（gnu.org 本次不可达，见第 8 节）
- FSF 官方文章（本次可读）关于 §6 与 convey 的关系：§4–§6 只在该程序被 conveyed 时适用，“Using a program over a network is not 'conveying'”。
  来源：<https://www.fsf.org/bulletin/2021/fall/the-fundamentals-of-the-agplv3>

### 对本项目的结论

- **“公开仓库链接 + 固定 tag”足够，但必须落在 §6(d) 的形式要件上**，不是“贴个链接就完事”：
  1. 目标码与源码**在同一指定地点、以同等方式**提供（网盘发 `setup.exe`，就在同一网盘放源码包或源码页链接；也可以源码在 GitHub，但**目标码页面要写清在哪**）；
  2. **免费**，且不得要求额外注册/密码（§6 末段：不得需要特殊口令或密钥）；
  3. **紧邻目标码**给出清晰指路（发布页说明 + 安装器信息页 + 安装目录 README 三处都写），这是原文 “clear directions next to the object code” 的直接要求；
  4. **长期可用**（原文 “for as long as needed”），别用会过期的临时分享链接；
  5. **固定 tag/commit** 且与构建产物一一对应（tag 不可变，别只给 `main` 分支；同时记录构建日期与产物哈希）。
- **不需要三年书面要约**：那只在 §6(b)（实体产品随附）时使用；也不要误用 §6(c)（仅限偶发、非商业、且你当初就是这样收到目标码的情形）。
- **Corresponding Source 要包含**（依据 §0 “generate, install, and run ... including scripts to control those activities”）：
  - 本项目全部源码（AGPL 传染范围，另见 agpl 笔记）；
  - ultralytics **8.4.228** 的完整对应源码（未修改就给精确版本的上游 tag/压缩包，并写明“未修改”）；
  - 构建脚本：`yolo-annotator.spec`（含 hooks）、`requirements.lock`、打包/拷资源脚本、`download_weights.ps1`、后续的 Inno `.iss`；
  - 运行所需资源与生成方式（图标 `app.ico`、权重放置位置等）。
- **不需要包含**：Qt/PySide6、OpenCV、Python 的源码（它们是独立作品，各自的声明见第 1/2/5 节）；除非你对它们做了修改——修改后的版本要按各自许可提供源码。
- 桌面软件不是 User Product → **不需要 Installation Information**；若将来出“整机预装”，§6 的 Installation Information 变成硬要求（与第 1 节 LGPL §4(e) 联动）。
- TODO（保守处理）：三份 `.pt` 权重属于“模型参数/数据”，AGPL 文本没有直接对应条款，Ultralytics 官方把它列为 AGPL 覆盖对象（第 4 节）。稳妥做法是把“权重来源 + 再生成方式（训练脚本/来源 URL）”也写进源码说明；这条没有一手条款可直接引，标 TODO。

## 7. 随包文件清单（照此落地即可）

> 以下只是“满足文本要求”的最小集合，不构成法律意见；文件名可调整，内容不能删。

| 随包文件 | 内容 | 依据 |
| --- | --- | --- |
| `THIRD-PARTY-NOTICES.txt`（UTF-8 BOM） | 汇总声明：Qt/PySide6、OpenCV、FFmpeg、ultralytics、Python、MSVC 运行库，各含版本、许可、源码/构建信息获取方式 | LGPL §4(a)(b)(c)；FFmpeg 官方 checklist；AGPL §6(d) |
| `licenses\LGPL-3.0.txt` + `licenses\GPL-3.0.txt` | 两份全文（§4(b) 要求同时给 GPL 与 LGPL） | LGPL-3.0 §4(b) |
| `licenses\Apache-2.0.txt` + `licenses\MIT-opencv-python.txt` | OpenCV 库许可 + 打包仓库许可 | OpenCV Apache-2.0；wheel 内 LICENSE.txt |
| `licenses\LGPL-2.1.txt` + 两份 FFmpeg 声明 | OpenCV 的 `opencv_videoio_ffmpeg510_64.dll` 与 Qt 的 `avcodec-63` 等；含“source can be downloaded here”与 about box 文案 | <https://ffmpeg.org/legal.html> |
| `licenses\AGPL-3.0.txt` | AGPL 全文（代码 + 权重共用） | ultralytics METADATA / 权重 license 字段 |
| `licenses\PYTHON-3.12-LICENSE.txt` | CPython `LICENSE.txt` 原样（含 PSF 与所有内嵌组件许可） | PSF License v2 §2 |
| 安装器：`InfoBeforeFile=THIRD-PARTY-NOTICES.txt` | 只读信息页展示第三方声明（不要用 LicenseFile） | Inno 帮助原文 |
| 程序“关于”对话框 | 版本、Qt/PySide6 使用声明、FFmpeg 声明、AGPL 源码获取入口 | LGPL §4(a)(c)；FFmpeg checklist |
| 发布页/网盘说明 | AGPL Corresponding Source 的 tag + 链接，紧邻 `setup.exe` | AGPL §6(d) |

## 8. 核查边界与 TODO

**能一手核实的**：LGPL-3.0/GPL-3.0/AGPL-3.0 全文条款（OSI 镜像，与 GNU 原文同文）；Qt 官方 LGPL 义务页；PySide6/opencv/ultralytics 的 wheel 元数据与随包文件（本机实测）；Qt/PySide6 源码发布页存在性；FFmpeg 官方 legal 页与合规 checklist；Python 3.12 许可页与 PSF 条款；MS 的 VC++ 再分发表述（“仅限持牌 VS 用户”）；Inno 的 LicenseFile/InfoBeforeFile 帮助原文（含编码要求）。

**访问受限、未核实**：

- **TODO gnu.org 不可达**：`https://www.gnu.org/licenses/agpl-3.0.txt`、`gpl-faq.html` 均 30 s 超时（http/https 都一样）。本文许可证条款改读 OSI 镜像（逐字副本），但 **GNU GPL FAQ 的问答口径本次完全没读到**，涉及“公有仓库链接是否算 §6(d)”的 FAQ 佐证缺失，只按条文推断。
- **TODO doc.qt.io 403**：`https://doc.qt.io/qt-6/lgpl.html` 及 “Licenses Used in Qt” 页面直连返回 403，浏览器回退超时。因此 **Qt 6.12 各模块的 LGPL/GPL 归属清单（尤其 Addons：Charts / Data Visualization / Virtual Keyboard / WebEngine）未能逐条核实**，第 1 节的“待办”保持开放。
- **TODO Qt 的第三方许可清单**：Qt 内置的 FFmpeg（`avcodec-63` 等）的版本与构建配置、以及 Qt 官方 third-party 列表，同样因 doc.qt.io 不可达而未核实。
- **TODO opencv-python 的 FFmpeg 构建信息**：该轮子对应的 FFmpeg 精确版本、configure 行、源码获取点，官方未在 wheel/PyPI 描述中说明；FFmpeg checklist 要求的“源码与二进制精确对应”目前无法闭合。
- **TODO VS 2022 REDIST 清单**：页面需授权（“Access to this page requires authorization”），`vcruntime140.dll`/`msvcp140.dll` 的具体条目未读到；只能确认“仅限持牌 VS 用户”的总原则。
- **TODO 实测项**（无官方文档可依，必须跑安装器验证）：`LicenseFile` 页是否强制接受才能下一步；`InfoBeforeFile` 是否同样阻塞；UTF-8 BOM 中文在 6.7.4 / 7.1.1 下的换行、滚动与字体渲染。
- **TODO 未覆盖范围**：PyInstaller 自身的 GPL-2.0-with-exception（另篇已核）、torch/torchvision 及其 third_party 树（本次只确认 dist 里带了它们的 licences 目录，未逐条审阅）、numpy/matplotlib 等其余依赖的声明合并策略——若要做“完整 SBOM”，需要单独一轮扫描。
- 本文所有“结论”是工程合规动作建议，不构成法律意见；正式发布前建议做一次法务复核。

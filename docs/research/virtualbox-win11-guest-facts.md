# VirtualBox 7.x 跑干净 Win11 客户机的事实核查

> 配套阅读：安装器本体的事实见同目录 [windows-installer-facts.md](windows-installer-facts.md)；本文只回答“用什么 VirtualBox、怎么把一台干净 Win11 跑起来、官方到底写了什么”。

> 核查日期：2026-12-08。软件基线：VirtualBox **7.2.22**（2026-10-20 发布，下载页当前稳定版；**7.1.x 已停止支持**，末版 7.1.18/2026-04-21）、VirtualBox 7.2 用户手册（virtualbox.org/manual，2026-12 版）、Microsoft Learn（Win11 要求页 2026-07-14 更新、Win11 发行信息页 2026-11-19、25H2 Intel 处理器表 2025-10-30）。
> 原则：只记录能从官方文档页、官方 changelog、官方下载目录直接读到的事实；未能核实的条目显式标 TODO。本文只做事实核查：未安装软件、未下载 ISO、未运行 git、未改其它文件。

## 0. 核查对象（宿主与目标形态）

- 宿主：Windows 10 家庭中文版 22H2（build 19045），UEFI 引导，Intel i5-8265U（4C/8T），15.9 GB RAM，VT-x 目前在 BIOS 关闭、稍后打开；无 Hyper-V，未装任何虚拟机软件。
- 目标：用 VirtualBox 7.x 建一台干净 Windows 11 24H2/25H2 客户机，在客户机内双击本项目 `setup.exe` 并跑模型推理验收。
- 本文结论只针对这个形态；换宿主版本、换客户机版本、改 Hyper-V 状态都要重新核对。

## 1. 版本、下载与校验

**事实**
- 当前稳定版是 **VirtualBox 7.2.22**：下载页 “VirtualBox 7.2.22 platform packages”，Windows 宿主安装包直链 `https://download.virtualbox.org/virtualbox/7.2.22/VirtualBox-7.2.22-175245-Win.exe`；同页给出 SHA256/MD5 校验清单、User Manual（PDF/HTML）与 SDK 链接。
  来源：<https://www.virtualbox.org/wiki/Downloads>
- Changelog 记 “VirtualBox 7.2.22 (released October 20 2026)，This is a maintenance release with security-related fixes.”——即 7.2.x 是安全维护线，7.2 于 2025-08-14 成为 major update。
  来源：<https://www.virtualbox.org/wiki/Changelog>
- **7.1.x 已 EOL**：7.1 changelog 页首行即 “VirtualBox 7.1.x is no longer supported!”，末版为 **7.1.18（2026-04-21）**。
  来源：<https://www.virtualbox.org/wiki/Changelog-7.1>
- Windows 安装包大小：官方下载目录列 `VirtualBox-7.2.22-175245-Win.exe` 为 **170M**（该目录的 Size 列只给到 2–3 位有效数字）；同目录另有 `VBoxGuestAdditions_7.2.22.iso` 51M、`Oracle_VirtualBox_Extension_Pack-7.2.22.vbox-extpack` 20M。
  来源：<https://download.virtualbox.org/virtualbox/7.2.22/>
- 官方 SHA256（逐字抄自 SHA256SUMS，`\*` 前缀为官方格式）：
  - `afd0ff1656cbe04ed88ce619594ae021419d97cce89fa9bdc443e9a963f1713f *VirtualBox-7.2.22-175245-Win.exe`
  - `cd5fb32cac59157dc361c90be68ccef1404831aac48ec8377569620afbc9d207 *Oracle_VirtualBox_Extension_Pack-7.2.22.vbox-extpack`
  - `fc41354d8b974051fa33ca5a4f9c999a58c6e0dfc595b02a924a544392234b3d *VBoxGuestAdditions_7.2.22.iso`
  来源：<https://download.virtualbox.org/virtualbox/7.2.22/SHA256SUMS>
- 许可：Platform Package（含 Windows 安装包）是 **GPLv3**；Extension Pack 是 **PUEL**（Personal Use and Educational License，version 12，2024-07-22），仅限个人/教育用途，商业或企业用途需另购 Oracle 商业条款；7.1.0 changelog 明确 ExtPack 的许可改为“去除 evaluation 选项”，评估用途要去 Oracle Software Delivery Cloud 取。
  来源：<https://www.virtualbox.org/wiki/Downloads>、<https://www.virtualbox.org/wiki/Changelog-7.1>
- **TODO：Windows 安装包是否有 Oracle 的 Authenticode 数字签名**——下载页只提供 SHA256/MD5，没有“已签名”字样；手册的 Windows 安装章节只说“Depending on your Windows configuration, you may see warnings about unsigned drivers... Click Continue”（那是驱动，不是 exe 本身）。落地时用安装包属性页的“数字签名”页人工确认。
  来源（手册该段）：<https://www.virtualbox.org/manual/topics/installation.html>

**对本项目的结论**
- 用 **7.2.22**，不要用 7.1.x：7.1 已官方停止支持，且 7.2.8 / 7.2.14 / 7.1.18 才修掉与 Win11 secure boot 证书链（DBX）相关的 UEFI 问题。
- 下载后先比对 SHA256（上面三个哈希），再看 exe 属性里的数字签名（TODO 项）。
- 只装平台包即可满足“建 VM + 快照 + 共享文件夹 + NAT 端口转发”；Extension Pack 只在需要 VRDP/摄像头/USB-over-RDP 等附加功能时才需要，且其 PUEL 对商业用途不友好。

## 2. 对 Windows 10 家庭版宿主的官方要求

**事实**
- 受支持的 Windows 宿主是 “Windows 11 with x86_64 processors / Windows 10 with x86_64 processors / Windows Server 2025 / Windows Server 2022”——**Windows 10 x86_64 在列**，但官方没有逐 build 声明（没有写 22H2 或 19045）。
  来源：<https://www.virtualbox.org/manual/topics/installation.html>
- Intel 宿主 CPU 的硬性条件只有一条：“Intel host CPUs must have SSE2 (Streaming SIMD Extensions 2)。”
  来源：<https://www.virtualbox.org/manual/topics/installation.html>
- 前置组件：“Windows Installer must be present on your system. This should be the case for all supported Windows platforms.”——Win10 家庭版自带 MSI，不需要额外装。
  来源：<https://www.virtualbox.org/manual/topics/installation.html>
- 安装目录有 DACL 安全要求：若装到自定义路径（如 `X:\Data\MyPrograms\Oracle VirtualBox`），**所有父目录**必须满足给定的 Users/Authenticated Users 权限串且关闭继承，否则安装器拒装；手册给了 `icacls ... /reset /inheritance:d /grant /deny` 的完整命令。
  来源：<https://www.virtualbox.org/manual/topics/installation.html>
- 安装方式：双击 exe，或 `VirtualBox-<version>-<revision>-Win.exe -extract` 后再 `msiexec /i VirtualBox-<version>-<revision>-Win.msi`；默认“为所有用户安装”，若只想给当前用户装，用 `ALLUSERS=2`（`VirtualBox.exe -msiparams ALLUSERS=2`）；可选组件用 `ADDLOCAL=VBoxApplication,VBoxUSB,VBoxNetwork,VBoxNetworkFlt,VBoxNetworkAdp,VBoxPython`，且 `VBoxApplication` 不能缺。
  来源：<https://www.virtualbox.org/manual/topics/installation.html>
- 安装时可能出现未签名驱动警告，官方要求点 **Continue**，“otherwise Oracle VirtualBox might not function correctly after installation”。
  来源：<https://www.virtualbox.org/manual/topics/installation.html>
- **不要和其他 hypervisor 同时跑**：手册 CAUTION 原文 “Do not run other hypervisors together with Oracle VirtualBox... especially if several products attempt to use hardware virtualization features such as VT-x, this can crash the entire host.”
  来源：<https://www.virtualbox.org/manual/topics/Introduction.html>
- 宿主上跑着 Hyper-V 时，VM 状态栏会出现“绿色乌龟”图标（“A green turtle icon indicates that a native hypervisor, such as Hyper-V, is running on the host.”）——即性能降级的外部可见信号。
  来源：<https://www.virtualbox.org/manual/topics/working-with-vms.html>

**对本项目的结论**
- Win10 家庭版 22H2 属于官方“Windows 10 x86_64”支持面，不需要 Pro/企业版；但**官方没有逐 build 承诺**，19045 只是落在该支持面内。
- 装在默认目录（`C:\Program Files\Oracle\VirtualBox`）可以完全绕开 DACL 那一堆 icacls 要求；装自定义目录就必须按手册改 ACL。
- VT-x 打开后要确认 VBox 没有退化：如果状态栏出现绿龟，说明宿主仍有别的 hypervisor 在抢 VT-x（本机当前无 Hyper-V，理论上不会）。
- 安装过程中的驱动签名警告属正常，点“继续”。

## 3. Windows 11 客户机的官方支持现状（EFI / vTPM 2.0 / Secure Boot）

**事实**
- 客户机支持等级：Windows 11 (64-bit) 在 **Premier** 支持表内，注明 “Released versions only”（只支持已正式发布的版本；7.1 时代的同表写法是 “Insider preview builds are not supported”）。
  来源：<https://www.virtualbox.org/manual/topics/Introduction.html>、<https://www.virtualbox.org/manual/ch03.html>
- 固件：`VBoxManage modifyvm "VM name" --firmware efi`（可选值 `bios | efi | efi32 | efi64`），切回用 `--firmware bios`；手册明确 “Most modern macOS and Windows releases require UEFI.”
  来源：<https://www.virtualbox.org/manual/topics/working-with-vms.html>、<https://www.virtualbox.org/manual/topics/vboxmanage.html>
- vTPM：`--tpm-type= none | 1.2 | 2.0 | host | swtpm`（另有 `--tpm-location`）。GUI 侧写作 “**TPM Version**: Enables support for a Trusted Platform Module (TPM) security processor. Choose from the available TPM versions. This can't be changed on VMs with an Arm architecture.”
  来源：<https://www.virtualbox.org/manual/topics/vboxmanage.html>、<https://www.virtualbox.org/manual/topics/working-with-vms.html>
- Secure Boot：GUI 有 “**Secure Boot**: Enables Secure Boot, to provide a secure environment for starting the guest OS.”；命令行侧不是 modifyvm 的布尔开关，而是 NVRAM 子命令：`VBoxManage modifynvram <uuid|vmname> secureboot --enable|--disable`。
  来源：<https://www.virtualbox.org/manual/topics/working-with-vms.html>、<https://www.virtualbox.org/manual/topics/vboxmanage.html>
- Secure Boot 的证书面：`VBoxManage modifynvram <uuid|vmname>` 还提供 `inituefivarstore`、`enrollmssignatures`、`enrollorclpk`、`enrollpk [--platform-key=...] [--owner-uuid=...]`、`enrollmok [--mok=...]`、`listvars`、`queryvar`、`deletevar`、`changevar`。7.1.0 changelog 记 “EFI: Ability to add new Microsoft DB/KEX certificates to newly created VMs”。
  来源：<https://www.virtualbox.org/manual/topics/vboxmanage.html>、<https://www.virtualbox.org/wiki/Changelog-7.1>
- 该组合在 7.2 线仍在被修：7.2.2 “EFI: Fixed TPM device not working with certain guests”；7.2.8 “UEFI: Fixed errors with secure boot certificate updates and Windows 11 guests”“Windows Guest: Fixed issue when Windows 11 guest experienced BSOD - DRIVER_OVERRAN_STACK_BUFFER”；7.2.14 “UEFI: Fixed possible bug check and reboot of Windows 11 when updating Secure Boot DBX entries”；7.1.6 曾 “Fixed issue when Windows 11 24H2 guest was experiencing BSOD in rare conditions”。
  来源：<https://www.virtualbox.org/wiki/Changelog>、<https://www.virtualbox.org/wiki/Changelog-7.1>
- 其他与 Win11 客户机直接相关的 7.2 变化：7.2.0 增加 Windows 11/Arm 客户机与 Arm 宿主；7.2.12 “Windows Guest: Added DX11 performance improvements and fixes”；Guest Additions 的 Windows 支持列表逐项含 “Microsoft Windows 11”。
  来源：<https://www.virtualbox.org/wiki/Changelog>、<https://www.virtualbox.org/manual/topics/guestadditions.html>

**官方文档“没说”的部分（同样是事实）**
- 手册**没有** Windows 11 客户机的分步配置章节，也**没有**任何一句“Windows 11 需要 vTPM 2.0 / Secure Boot / EFI”的表述；TPM 与 Secure Boot 在手册里只是两个通用硬件选项，各自一句话。
- 手册**没有**列出“Windows 11 24H2 支持 / 25H2 支持”这样的版本矩阵，只有 “Released versions only” 这层笼统承诺；具体 build 是否可用只能实测。
- 手册**没有**给出 Windows 客户机的 TPM/Secure Boot 排错流程（只有 Linux 侧的内核模块签名说明）。
  来源（同上下文检索，无对应小节）：<https://www.virtualbox.org/manual/topics/working-with-vms.html>、<https://www.virtualbox.org/manual/topics/installation.html>

**对本项目的结论**
- “必须配 EFI + vTPM 2.0 + Secure Boot”这条不是 Oracle 文档说的，而是**微软对 VM 的要求**（见第 4 节）；VirtualBox 只是提供了对应的三个开关。文档层面要把两家的说法分开写，别把推断写成 Oracle 的承诺。
- 配置组合（按两家文档拼出来的最小集）：`--firmware efi64`（或 `efi`）+ `--tpm-type 2.0` + `modifynvram <vm> secureboot --enable` + `--ioapic on` + Intel 网卡（见第 6 节命令表）。
- 因为 7.2.8+ 才修掉 DBX/secure boot 证书更新引发的 Win11 重启/BSOD，**不要用 7.2.6 及更早**做 Win11 验收机。

## 4. 微软的官方要求，与 4 vCPU / 8 GB / 64 GB 的对照

**事实（Win11 硬件最低要求）**
- 处理器：1 GHz 或更快、**两个或更多核心**的兼容 64 位处理器；内存：**4 GB 或更大**；存储：**64 GB 或更大可用磁盘空间**（并注明“后续更新与部分功能可能需要更多”）；显卡：支持 DirectX 12 及以上且带 WDDM 2.0 驱动；固件：**UEFI、Secure Boot capable**；TPM：**2.0**；显示：720p、9 英寸以上、8 bit/通道；需要联网做更新与部分功能。
  来源：<https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements>
- 家庭版首启限制：“Windows 11 Home edition requires an internet connection and a Microsoft Account to complete device setup on first use.”
  来源：<https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements>
- VM 专项要求（同页 “Virtual machine support”）：Generation **2**（Hyper-V 语境，且“In-place upgrade of existing generation 1 VMs to Windows 11 isn't possible”）；存储 **64 GB 或更大**；安全：Azure 用 trusted launch + vTPM，Hyper-V 用 **Secure Boot + TPM**（“General settings: Secure boot capable, virtual TPM enabled”）；内存 **4 GB 或更大**；处理器 **2 个或更多虚拟处理器**，且“The VM host processor must also meet Windows 11 processor requirements”；并说明“Procedures to configure required VM settings depend on the VM host type”。
  来源：<https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements>
- 处理器白名单按“系列”列：Windows 11 25H2 受支持的 Intel 列表里包含 **8th Generation Core i5 Processors**（i5-8265U 属第 8 代 i5）。
  来源：<https://learn.microsoft.com/en-us/windows-hardware/design/minimum/supported/windows-11-25h2-supported-intel-processors>

**事实（Win11 版本服务状态，2026-12 时点）**
- 25H2（build 26200）GA 2025-09-30，家庭/专业版更新支持到 **2027-10-12**；**24H2（26100）家庭/专业版已 “End of updates”**（企业/教育到 2027-10-12）；26H2（26300）已于 2026-09-29 GA；26H1（28000）只面向新设备、不作为 24H2/25H2 的原地升级。
  来源：<https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information>

**事实（VirtualBox 侧的容量/CPU 建议）**
- “For Processors... **Do not assign more than half of the total processor threads from the host machine.**”
  来源：<https://www.virtualbox.org/manual/topics/create-vm.html>
- 64 位 Windows 客户机必须开 I/O APIC，并且必须用 Intel 网卡（AMD PCNet 没有 64 位驱动）：“Be sure to enable I/O APIC... especially true for 64-bit Windows VMs... ensure that the VM uses the Intel networking device because there is no 64-bit driver support for the AMD PCNet card.”
  来源：<https://www.virtualbox.org/manual/topics/Introduction.html>
- 内存是“从宿主实际拿走”的：“The specified amount of memory will be requested from the host OS... will not be available to the host while the VM is running.”；并警告宿主内存不足会大量换页、拖垮宿主。
  来源：<https://www.virtualbox.org/manual/topics/create-vm.html>
- **官方没有**针对 Windows 11 客户机的内存/CPU 推荐值（手册只有上一条“≤ 宿主线程半数”的通用规则与向导按 OS 类型的默认值）。
  来源（同页无 Win11 专项建议）：<https://www.virtualbox.org/manual/topics/create-vm.html>

**对照表：4 vCPU / 8 GB / 64 GB 是否够**

| 项 | 微软最低 | 计划值 | 判定 |
| --- | --- | --- | --- |
| 虚拟 CPU | 2 个以上 | 4 | 满足（且正好等于“宿主 8 线程的一半”，是 VBox 允许的上限边界） |
| 内存 | 4 GB 以上 | 8 GB | 满足；宿主 15.9 GB，跑 VM 期间剩约 8 GB 可用 |
| 磁盘 | 64 GB 以上可用 | 64 GB 动态盘 | **贴着最低线**：动态盘标称 64 GB，格式化后可用空间略小于标称，微软原文是“available disk space”。建议直接给 **100 GB 动态盘**，不要卡 64 GB |
| 固件 | UEFI + Secure Boot capable | EFI + Secure Boot | 需显式开（默认是 BIOS 固件） |
| TPM | 2.0 | vTPM 2.0 | 需显式开（默认无 TPM） |
| 显卡 | DX12 / WDDM 2.0 | VBoxSVGA/VMSVGA + Guest Additions WDDM 驱动 | 装 GA 后满足；不装 GA 时无 WDDM 驱动 |
| 显示 | 720p / 9 英寸 | 默认 1024×768 | 满足 |

**对本项目的结论**
- 三个数字本身都满足微软最低要求，**唯一需要改的是磁盘**：64 GB 是“大于等于”的最低线而不是安全值，动态盘 + Win11 24H2/25H2 的系统占用（含预留存储）容易压线。给 100 GB 动态盘，代价只是宿主多占实际写入量，不预分配。
- 4 vCPU 在 8 线程宿主上是“刚好一半”，符合 VBox 的写法，但没有余量：客户机满载时宿主会明显卡；验收期建议 4 vCPU 固定，不要开 CPU 热插拔。
- 版本选择要按微软的服务状态定：24H2 家庭/专业版已停止更新，**验收机建议用 25H2**（支持到 2027-10-12）；若一定要 24H2，只能用企业/教育版口径或接受“已停止更新”的事实。
- 家庭版客户机在 OOBE 必须联网 + 微软账户；这是“无人值守创建本地账户”这条路的官方障碍（见第 5 节）。
- 处理器的“宿主也要满足 Win11 要求”这条：i5-8265U 属第 8 代 i5，落在微软 25H2 支持列表的系列范围内。

## 5. `VBoxManage unattended install`

**事实（命令与参数，逐字抄自 7.2 手册命令清单）**
```
VBoxManage unattended detect --iso=install-iso [--machine-readable]

VBoxManage unattended install <uuid|vmname> --iso=install-iso [--user=login]
  [--password=password] [--password-file=file] [--full-user-name=name]
  [--key=product-key] [--install-additions] [--no-install-additions]
  [--additions-iso=add-iso] [--install-txs] [--no-install-txs]
  [--validation-kit-iso=testing-iso] [--locale=ll_CC] [--country=CC]
  [--time-zone=tz] [--hostname=fqdn] [--package-selection-adjustment=keyword]
  [--dry-run] [--auxiliary-base-path=path] [--image-index=number]
  [--script-template=file] [--post-install-template=file]
  [--post-install-command=command] [--extra-install-kernel-parameters=params]
  [--language=lang] [--start-vm=session-type]
```
  来源：<https://www.virtualbox.org/manual/topics/vboxmanage.html>（Commands Overview）
- Windows 客户机的无人值守语义（来自 GUI 章节说明）：填的“User Name and Password”在 Windows 上**就是管理员账户**；Windows 客户机还要填 **Product Key**；可填 **Host Name** 与 **Domain Name**；可勾 **Install in Background**（无 GUI 建 VM）；“Unattended Guest Additions installation is available for some guests”，勾选后会在装完 OS 后装 GA。
  来源：<https://www.virtualbox.org/manual/topics/create-vm.html>
- 无人值守安装会在首次启动时自动执行，并**改写启动顺序为“先硬盘、再 DVD”**：硬盘为空则从 DVD 启动装系统；若硬盘已有可引导 OS，则安装动作直接退出，需要开机时按 F12 手动改启动顺序。
  来源：<https://www.virtualbox.org/manual/topics/working-with-vms.html>
- 手册给的命令行完整示例**只有 Oracle Linux 一种**（`createvm --ostype Oracle_64` → 建盘 → 挂 ISO → `modifyvm --ioapic on --boot1 dvd --memory 8192 --vram 128` → `unattended install --iso=... --user=... --full-user-name=... --password ... --install-additions --time-zone=CET` → `startvm --type headless`），**没有 Windows 示例**。
  来源：<https://www.virtualbox.org/manual/topics/create-vm.html>
- 7.1.0 起无人值守的能力增补：“Added support for subiquity- / cloud-init-based installers”（面向新 Linux）、“Added support for specifying separate passwords for the user and admin / root accounts”；7.2.0 只加了 “explicit unattended installation support for Oracle Linux 10”；7.2.8 有一条笼统的 “Unattended: General improvements”。
  来源：<https://www.virtualbox.org/wiki/Changelog-7.1>、<https://www.virtualbox.org/wiki/Changelog>
- Windows 侧的硬约束来自微软而不是 Oracle：家庭版 OOBE 必须联网 + 微软账户（见第 4 节），意味着“无人值守 + 本地账户 + 家庭版”这三者本身冲突；微软未提供官方旁路。
  来源：<https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements>

**已知限制 / 未确认**
- **TODO**：`--start-vm`、`--password-file`、`--image-index`、`--script-template`、`--auxiliary-base-path` 等参数的逐项语义，本次抓取的手册页在到达 “VBoxManage unattended” 详解段之前被截断（命令清单拿到了，逐参数描述没拿到）。落地时以本机 `VBoxManage unattended install --help` 与 7.2.22 的 UserManual.pdf 第 8 章为准。
- **TODO**：**官方没有任何一句说明 unattended install 对 Windows 11 24H2/25H2 的支持状态**，也没有 Windows 的 Autounattend 模板说明。是否能一次跑通必须实测。
- 官方没有承诺无人值守装完会自动登录（“自动登录”在手册里是另一件事：Guest Additions 的 “Automated logins / credentials passing”，见 <https://www.virtualbox.org/manual/topics/AdvancedTopics.html>，本次未展开核实 → TODO）。

**对本项目的结论**
- 把 unattended 当“可选加速器”而不是验收路径：先用 GUI 手动装一台干净 Win11（EFI + vTPM + Secure Boot），装上 GA，打快照；再在快照上双击 installer 做产品验收。这样即使 unattended 在 24H2/25H2 上不通，验收也不被阻塞。
- 如果确实要脚本化：用 `--key`（产品密钥）、`--user/--password`（管理员账户）、`--hostname`、`--install-additions`、`--start-vm headless` 这一组；家庭版客户机因 OOBE 强制联网 + MSA，无人值守大概率走不通（微软侧约束，不是 VBox 的 bug）。

## 6. 7.x 官方命令写法速查（快照 / 共享文件夹 / NAT / 引导 / TPM / Secure Boot）

**事实**
- 快照：`VBoxManage snapshot <uuid|vmname> take <snapshot-name> [--description=...] [--live] [--uniquename Number,Timestamp,Space,Force]`、`... delete <name>`、`... restore <name>`、`... restorecurrent`、`... edit <name|--current> [--description=] [--name=]`、`... list [[--details]|[--machinereadable]]`、`... showvminfo <name>`。手册说明“Oracle VirtualBox imposes no limits on the number of snapshots you can take. The only practical limitation is disk space”，且快照/恢复很快、**删除快照可能很慢**（要在多个盘镜像间拷数据，需要额外临时空间）。
  来源：<https://www.virtualbox.org/manual/topics/vboxmanage.html>、<https://www.virtualbox.org/manual/topics/working-with-vms.html>
- 共享文件夹：`VBoxManage sharedfolder add "VM name" --name "sharename" --hostpath "C:\test"`；另有 `--transient`（运行时临时共享，关机即消失）、`--readonly`、`global` 选项（全局共享，对所有 VM 生效）；**必须装 Guest Additions**，Windows 客户机上实现为“伪网络重定向器”；迁移/客户机内可用 `VBoxControl sharedfolder use D: MyShareName` / `unuse` / `list`。
  来源：<https://www.virtualbox.org/manual/topics/guestadditions.html>
- NAT 端口转发：`VBoxManage modifyvm "VM name" --nat-pf1 "guestssh,tcp,,2222,,22"`（任意宿主接口 2222 → 客户机 22）；删除 `VBoxManage modifyvm "VM name" --natpf1 delete "guestssh"`；客户机用静态 IP 时要写 guest-IP（`"guestssh,tcp,,2222,10.0.2.19,22"`）；只绑本地 `"guestssh,tcp,127.0.0.1,2222,,22"`；运行中也能加（`controlvm ... natpf1`）。NAT 默认网段 10.0.2.0/24，客户机 10.0.2.15、网关 10.0.2.2、DNS 10.0.2.3。
  来源：<https://www.virtualbox.org/manual/topics/networkingdetails.html>、<https://www.virtualbox.org/manual/topics/vboxmanage.html>
- NAT 的限制（官方列举）：ICMP 支持有限（ping 可用、其他工具可能不稳）；不可靠接收 UDP 广播；只支持 TCP/UDP（GRE 不支持，PPTP 之类不能用）；UNIX 宿主上非 root 不能转发 1024 以下端口。
  来源：<https://www.virtualbox.org/manual/topics/networkingdetails.html>
- 建 VM 与存储：`createvm --name --ostype ... --register`；`storagectl <vm> --name "SATA Controller" --add sata --controller IntelAHCI`；`storageattach <vm> --storagectl "SATA Controller" --port 0 --device 0 --type hdd --medium <vdipath>`；DVD 用 `--type dvddrive --medium <iso>`；建盘在手册示例里写的是 `VBoxManage createhd --filename <path> --size <MB>`，而命令总表里对应的是 `createmedium [disk] --filename=... [--size=<MB>|--sizebyte=<bytes>]`。
  来源：<https://www.virtualbox.org/manual/topics/create-vm.html>、<https://www.virtualbox.org/manual/topics/vboxmanage.html>
- 起停：`startvm <vm> --type=gui|headless|sdl|separate`；`controlvm <vm> acpipowerbutton`（优雅关机）/`poweroff`/`savestate`/`reset`/`pause`/`resume`。
  来源：<https://www.virtualbox.org/manual/topics/vboxmanage.html>
- 固件/TPM/Secure Boot 三条：`modifyvm <vm> --firmware efi64`、`modifyvm <vm> --tpm-type 2.0`、`modifynvram <vm> secureboot --enable`（另有 `inituefivarstore`、`enrollmssignatures`、`enrollpk`、`enrollmok`、`enrollorclpk`）。
  来源：<https://www.virtualbox.org/manual/topics/vboxmanage.html>
- `modifyvm` 里与 64 位 Windows 直接相关的还有：`--ioapic on`（必须）、`--cpus`、`--memory`、`--vram`（Aero 需 ≥128 MB）、`--nic1 nat --nic-type1 82540EM`（Intel PRO/1000 MT Desktop）、`--chipset ich9|piix3`（ICH9 官方标注 experimental）。
  来源：<https://www.virtualbox.org/manual/topics/vboxmanage.html>、<https://www.virtualbox.org/manual/topics/guestadditions.html>

**对本项目的结论**
- 验收流程用快照而不是复制磁盘：装完干净系统 → `snapshot take clean-win11`，双击改坏/装坏了 → `snapshot restore clean-win11`，装完产品 → `snapshot take after-install`。删除快照慢且有临时空间需求，验收机上不要攒一堆快照再一起删。
- 把 installer 送进客户机，最省事的是共享文件夹（要 GA）；NAT 端口转发只在“客户机要跑服务给宿主访问”时才需要（本项目的验收不需要）。
- 动态盘用 `createmedium`（7.2 命令表写法）；`createhd` 只出现在手册的 Linux 示例里，不要在脚本里混用两套名字。

## 7. 对本项目的结论（汇总）

- **版本**：VirtualBox **7.2.22**，Windows 安装包官方 SHA256 `afd0ff16...f1713f`；不要用 7.1.x（已 EOL）或 7.2.6 及更早（Win11 secure boot DBX 相关修复在其后）。
- **宿主侧**：Win10 家庭中文版 22H2 落在官方“Windows 10 x86_64”支持面内；装默认目录可绕开 DACL 要求；驱动签名警告点“继续”；VT-x 打开后确认状态栏没有绿龟（无 Hyper-V 应无）。
- **客户机侧最小配置**：`--firmware efi64` + `--tpm-type 2.0` + `modifynvram secureboot --enable` + `--ioapic on` + Intel 网卡 + 4 vCPU + 8 GB + **100 GB 动态盘**（不要卡 64 GB）+ 装 Guest Additions（WDDM 驱动、共享文件夹、鼠标集成都靠它）。
- **版本选择**：验收机用 **25H2**（支持到 2027-10-12）；24H2 家庭/专业版已停止更新。注意 26H2 已 GA，若客户机要长期用应直接上 26H2。
- **验收路径**：手动装干净系统 → `snapshot take clean-win11` → 双击 installer → 跑推理 → `snapshot take after-install`；`unattended install` 作为可选加速器，暂不作为验收前提。
- **文档口径**：“Win11 要 EFI + vTPM2.0 + Secure Boot”是**微软**对 VM 的要求（VirtualBox 只提供开关）；Oracle 手册没有 Win11 客户机配置章节，也没有 24H2/25H2 的支持矩阵。对外表述要分开引用，别把推断写成厂商承诺。

## 附：核查边界 / TODO

- **TODO：Windows 安装包是否 Oracle Authenticode 签名**——下载页只给 SHA256/MD5；手册只说可能有“未签名驱动”警告。需在真机看 exe 属性 → 数字签名。
- **TODO：`VBoxManage unattended install` 的逐参数语义**——命令清单已逐字取得，但详解段在抓取时被截断（手册单页过长）。以本机 `--help` 或 7.2.22 UserManual.pdf 第 8 章为准。
- **TODO：unattended install 在 Win11 24H2/25H2 上能否一次跑通**——官方无任何说明；且家庭版 OOBE 强制联网 + 微软账户，与“无人值守建本地账户”直接冲突。
- **TODO：无人值守装完后的自动登录**——手册的 “Automated Guest Logins” 属 Guest Additions 章节，本次未展开核实其与 unattended install 的配合方式。
- **TODO：64 GB 动态盘是否会被 Win11 24H2/25H2 安装器判定空间不足**——微软原文是“64 GB or greater available disk space”，动态盘格式化后可用略低于标称；需实测。本文因此建议 100 GB。
- **TODO：4 vCPU 在 8 线程宿主上的实际性能与宿主卡顿程度**——官方只有“不超过宿主线程半数”的规则，没有 Win11 客户机的性能建议。
- **TODO：Windows 10 22H2 build 19045 是否被逐 build 支持**——官方只到“Windows 10 with x86_64 processors”这一粒度。
- **TODO：i5-8265U 是否逐型号在微软处理器表**——微软按“8th Generation Core i5”系列列，未逐型号列 i5-8265U。
- **TODO：VirtualBox 对 Win11 客户机的内存/CPU 官方推荐值**——手册无此内容（只有向导按 OS 类型的默认值）。
- **精度说明**：Windows 安装包 170M 取自官方目录的 Size 列（2–3 位有效数字），不是精确字节数；精确大小以实际下载文件为准。
- **版本口径**：本文引用的用户手册是 7.2 结构（`/manual/topics/*.html`）；旧结构页 `/manual/ch03.html` 仍在服务但内容与 7.2 topics 页有措辞差异（例如 TPM 段），引用时以 topics 页为准。

（本文只新建了这一个文件；未安装软件、未下载 ISO、未运行 git、未改其它文件。）

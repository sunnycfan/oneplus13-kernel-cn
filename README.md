# 一加 13 国行内核构建线

![公告](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fsunnycfan%2Foneplus13-kernel-cn%2Fmain%2Fnotice.json&query=%24.notice&label=公告&color=blue) ![License](https://img.shields.io/badge/License-GPL%20v2-orange.svg?logo=gnu)

一加 13（PJZ110，骁龙 8 Elite / SM8750）**ColorOS 17 国行**内核构建控制仓。目标内核为 **6.6.118（GKI android15-8）**，产物为只替换 `boot` 分区的 AnyKernel3 刷机包。

本仓维护三条管理器线：**BakaSU 主线**（内核侧 susfs + KPatch-Next 修补，真机验证路线）、**SukiSU-Nova 备用线**、**FinaSU 备用线**。三条线共用同一官方内核源码、工具链、基础功能补丁与门禁体系，仅在 KernelSU 系集成方式、SUSFS 形态、KPM 形态和版本策略上不同。

本仓维护一套可追溯、可复现、可验证的构建控制面：固定上游输入、组织补丁与配置、执行硬门禁、回读产物并绑定发布信息。内核源码、工具链、KernelSU 各管理器及 KPatch-Next 等均来自各自上游；所有内核产物均由本仓工作流从锁定输入构建，并保留完整构建记录。任何写入内核的功能声明，都必须能在同一次构建中通过配置或产物证明；任何发布物，都必须能回溯到源码提交、补丁输入、工具链和配置。

## 设计原则与可信边界

### 1. 以官方源码与原厂 KMI 为基线

- 内核源码使用 OnePlusOSS 官方 `android_kernel_common_oneplus_sm8750` 的国行分支 `oneplus/sm8750_b_16.0.0_oneplus_13`（同步 `PJZ110_16.0.9.401 CN01` 基线）。
- 只做明确、有边界的增量改动；原厂配置与 KMI（Kernel Module Interface）是硬约束，不以“编译能过”代替“模块能加载”。
- 关键配置按原厂语义固定，例如 `CONFIG_MODVERSIONS=y` 用于导出符号 CRC 校验，`CONFIG_BPF_STREAM_PARSER` 保持与当前原厂 KMI 一致的关闭状态。原因见下文 ABI/KMI 门禁。

### 2. 声明、断言与失败即中止

- 宣称启用的功能必须对应实际写入 `out/.config` 的配置项，并由“配置断言门禁”回读确认。
- Kconfig 对源码树中不存在的符号会静默丢弃；`echo CONFIG_X=y` 可能让构建成功但实际没有编入任何代码。因此配置断言不是形式检查，而是防止“宣称有、实际没有”。
- 所有门禁采用**失败即中止**：补丁失败、配置缺失、ABI 缺失、CRC 漂移、资产不一致都不会被“跳过”或“视为通过”。

### 3. 构建级验证与真机验证分开表述

- **构建级验证**：源码锁定、补丁应用、配置断言、ABI/KMI 门禁、KPM 修补、AK3 回读、发布绑定全部通过。
- **真机验证**：维护者在目标设备实际刷入并检查启动、root、模块加载、运行时特性的结果。
- 只有明确标注“真机验证”的线才代表实际刷机通过；备用线只声称“构建验证通过，未经真机验证”，不把构建成功冒充运行验证。

### 4. 验证边界

本仓的门禁能拦截已经定义的可验证问题：补丁静默失败、配置漂移、官方 KMI 导出缺失、导出符号 CRC 回归、错误分区/机型包、资产与发布信息不一致等。但它不构成对所有运行时行为的数学证明：

- 官方 KMI 符号清单只提供符号名，不提供 CRC；CRC 基线由本仓维护，来源与更新规则见 [`other_allowlist/abi_ref/README.md`](other_allowlist/abi_ref/README.md)。
- ABI/KMI 门禁通过，不等于所有 vendor/system_dlkm 模块在所有固件版本上必然加载成功；源码基线更新时仍需按流程做完整模块核对。
- 真机兼容性还受固件版本、已装模块、用户空间管理器版本、SELinux 策略等影响。仓库通过“明确标注验证级别 + 可回读证据”来降低不确定性，而不是做无法兑现的绝对保证。

## 三线架构

| 环节 | 仓库 | 作用 |
|---|---|---|
| 控制仓 | 本仓 `sunnycfan/oneplus13-kernel-cn` | 工作流、补丁编排、配置片段、门禁脚本、打包规则 |
| 内核源码 | `sunnycfan/android_kernel_common_oneplus_sm8750` | OnePlusOSS 官方源码 fork，构建前同步并锁定提交 |
| 工具链 | `sunnycfan/sm8750-toolchain` | Android 官方 clang r510928 + build-tools，校验 SHA-256 |
| BakaSU 主线 | `Baka-SU/BakaSU` | 跟随 main，构建时锁定提交；susfs + KPatch-Next |
| SukiSU-Nova 备用线 | 官方 Forgejo `git.nya.shirkneko.top:20003/shirkneko/SukiSU` | 跟随 main，构建时锁定提交；管理器运行时 LKM 提供 SUSFS |
| FinaSU 备用线 | `LyraVoid/FinaSU` | 固定 tag（当前 `v2.0.6`）；内核侧 susfs4oki + 内嵌接口 |
| susfs 补丁 | `sunnycfan/susfs4oki` | `oki-android15-6.6` 分支；用于 BakaSU 与 FinaSU |
| 打包 | `sunnycfan/AnyKernel3` | 只替换 boot、带机型/Android 版本保护的 AK3 模板 |
| 基带保护 | `sunnycfan/Baseband-guard` | LSM 级写入保护 |
| KPatch-Next 模块包 | `sunnycfan/KPatch-Next` | `kpn.zip` 模块包（BakaSU 主线） |
| KPatch-Next 工具 | `KernelSU-Next/KPatch-Next` | 固定版本 `kptools` / `kpimg`，用于修补镜像 |

### 三线独立工作流的设计

GitHub Actions 的 `workflow_dispatch` 表单是扁平参数列表，无法根据某个参数动态隐藏不适用输入。本仓按管理器拆成三个工作流，每个工作流只暴露该线有效参数，避免互斥选项出现在同一表单中：

三个工作流都提供 `publish` 发布开关（默认 `true`）：只控制是否创建/更新 Release 与上传发布资产，不属于内核配置基线；关闭时只构建并上传工作流 artifact，不发布。发布仅允许从 `main` 分支进行；非 `main` 分支上 `publish=true` 会在构建前直接失败。主线工作流文件固定为 BakaSU，不再保留单值且无实际选择作用的 `ksu_type` 表单输入（`workflow_dispatch` 最多 10 个输入）。

- `fastbuild_6.6.118_cn.yml`：BakaSU 主线。工作流固定为 BakaSU，仅暴露主线参数。
- `fastbuild_6.6.118_nova.yml`：SukiSU-Nova 备用线。不存在 `susfs_enable`、`susfs_type` 等主线专属输入。
- `fastbuild_6.6.118_finasu.yml`：FinaSU 备用线。不存在 `kpm_enable` 等 Nova 专属输入。

每个工作流只包含自身有效的参数组合，避免“表单显示成功、实际参数被另一条线忽略”的歧义。

## 锁定基线（BakaSU 主线）

未经在当前任务中逐项明确授权，不得修改以下 10 项：

```text
ksu_type=bakasu          susfs_enable=true
kpm_enable=true          bbr_enable=default
droidspaces_enable=extend
better_net=true          baseband_guard=true
ccache_update=false      ccache_debug=false
kernel_suffix=（空，使用默认内核版本号）
```

参数含义与设计理由：

- `ksu_type=bakasu`：主线唯一支持的管理器。BakaSU 的 KSU 侧与 KP-N 工具链在此线配对验证。
- `susfs_enable=true`：应用 susfs4oki 补丁链，提供内核侧挂载隐藏能力。
- `kpm_enable=true`：使用 KPatch-Next 修补 `Image` 并附带 `kpn.zip`；不是启用 BakaSU 内置 KPM。二者实现不同，不能互相替代。
- `bbr_enable=default`：启用 BBR 并设为默认拥塞控制。仅写 `CONFIG_DEFAULT_TCP_CONG=bbr` 会被 `Kconfig` choice 默认值覆盖，因此同时断言 `CONFIG_DEFAULT_BBR=y` 且 `CONFIG_DEFAULT_CUBIC` 未启用，并由真机 `tcp_congestion_control` 核验。
- `droidspaces_enable=extend`：启用容器所需配置与扩展支持，包含独立审查过的内核补丁。
- `better_net=true`：启用 IPset、addrtype 等网络过滤扩展；不包含未声明的 tarpit 等选项。`CONFIG_BPF_STREAM_PARSER` 按原厂 KMI 固定为 `n`。
- `baseband_guard=true`：启用基带保护，阻止对非用户分区的写入，降低误写底层分区的风险。
- `ccache_update=false`、`ccache_debug=false`：默认不更新共享缓存、不上传调试日志，避免构建结果依赖旧缓存或泄露调试信息。
- `kernel_suffix=（空）`：不覆盖默认内核版本串，确保与厂商模块 vermagic 一致；非空值经过不可见字符与控制字符校验。

三条线的表单默认值已与推荐基线对齐；默认值只影响网页直接触发，不改变本文件记录的基线值。

## 构建流水线

### 1. 触发、锁定与输入校验

1. 构建前同步官方内核源码 fork，并按分支解析实际 commit；工作流后续固定该提交，不使用浮动分支内容。
2. 控制仓自身按固定提交检出；工作流内使用的 Actions 固定到完整提交 SHA，不依赖可变 tag。
3. 工具链校验预置 SHA-256；上游脚本先下载并校验摘要再使用，禁止把远程脚本经管道直接交给 shell。
4. `kernel_suffix` 先通过格式校验，拒绝控制字符、不可见 Unicode 和保留字符，防止版本串注入。
5. 构建前运行仓库自检与门禁负向测试，确保工作流、常量、脚本与受控文件摘要一致。
6. `publish=true` 时要求当前 ref 为 `refs/heads/main`，否则在构建前失败；`publish=false` 时跳过 Release 创建与资产发布，仅保留工作流 artifact。

### 2. 补丁整合

按线应用 KernelSU/SUSFS、zstd、CVE 等补丁和配置片段。补丁阶段的原则是：

- 每一步补丁都必须返回成功；不再用 `|| true` 掩盖失败。
- 补丁完成后扫描 `.rej` 文件：存在拒绝补丁即硬失败；只有 `.rej` 算失败，`.orig` 是正常偏移应用的备份，不误杀。
- 已知上游漂移会输出诊断信息；不会自动改写补丁或静默吞掉冲突。
- 补丁、配置与源码提交均在工作流中可见，构建产物注释与 Release 信息记录对应提交，便于从产物反向追溯。

### 3. 功能配置

在官方 defconfig 基础上追加本线配置，包括但不限于 KernelSU 集成、susfs、zstd 1.5.7、Droidspaces、基带保护、BBR 默认值、网络扩展等。

配置不是“写进文件就算数”，而是构建后由配置断言门禁逐项回读 `out/.config`。Kconfig 对未知符号会静默忽略，所以门禁直接验证最终配置，不依赖步骤标题或日志中的 `echo`。

配置断言同时覆盖启用态与关闭态：`bbr_enable=false` 不额外添加算法，并回读确认默认仍为 CUBIC、`CONFIG_DEFAULT_BBR` 未启用（官方 defconfig 原生 BBR 保留，不在本开关移除范围）；`true` 确认 BBR 存在且默认仍为 CUBIC，`default` 确认 BBR 为默认拥塞控制；`better_net`、`susfs_enable`、`baseband_guard`、`droidspaces_enable` 的关闭分支也回读确认对应符号未启用。`CONFIG_BPF_STREAM_PARSER=n` 作为原厂 KMI 固定要求无条件断言，不随 `better_net` 开关而跳过。

### 4. ABI/KMI 门禁的技术依据

Android GKI 内核通过 `CONFIG_MODVERSIONS` 为导出符号生成 CRC。厂商预编译模块（`system_dlkm`、vendor 模块）在 `.ko` 中记录它期望的符号 CRC；如果新内核的符号签名 CRC 不同，模块加载会报 `disagrees about version of symbol` 或 `Unknown symbol`，严重时导致蓝牙、网络、基带相关模块不可用。

本仓把 ABI 检查分为两层：

**Tier 1：官方 KMI 符号清单存在性**

- 读取源码自带的 `android/abi_gki_aarch64` 与 `android/abi_gki_aarch64_oplus` 两份官方符号清单。
- 两份清单必须存在且非空；逐项在本次构建的 `out/vmlinux.symvers` 导出表中查找，缺失即硬失败。
- 这两份清单是符号名白名单，不是 CRC 表；它们能证明“该导出的符号仍然导出”，但不能证明二进制布局未变化。

**Tier 2：导出符号 CRC 回归**

- 从同一次构建的 `vmlinux.symvers` 解析所有有效导出符号及其 CRC，与 `other_allowlist/abi_ref/baseline_crcs.txt` 基线快照逐项比对。
- 基线缺失、为空、下载失败、无效 CRC、`CONFIG_MODVERSIONS` 未启用，均硬失败；不允许用“跳过”冒充通过。
- CRC 变化通常意味着类型布局、结构体字段或编译配置发生变化。典型例子是 `CONFIG_BPF_STREAM_PARSER` 会改变 `struct sk_psock` 布局及相关 `sk_msg_*` 导出符号 CRC，导致原厂 `system_dlkm` 中的部分模块拒绝加载。此类变化必须作为明确的 KMI 决策审查，而不是无意间的配置漂移。
- 确需更新基线时，必须查明原因、完成构建与对应验证，再整文件替换并记录来源；不能为了让构建变绿而随手刷新。

**边界说明**：Tier 1 基于官方符号名清单，Tier 2 基于本仓基线快照，两者都不是对所有 vendor 模块的完整二进制兼容性证明。官方内核源码大版本或配置基线更新时，必须额外执行完整厂商模块符号核对，确认无隐藏 CRC 差异后再发布。

### 5. KPatch-Next 修补与打包

- BakaSU 主线在 `Image` 完成后用固定版本的 `kptools`/`kpimg` 进行 KP-N 修补，并在 AK3 包顶层附带可解压的 `kpn.zip`；缺少修补或缺少模块包即视为失败。
- SukiSU-Nova 的内置 KPM 与 KPatch-Next 是两套机制：Nova 线使用 `CONFIG_KPM=y` 内核内置扩展，不附带 `kpn.zip`。
- FinaSU 线不提供 KPM；其 SUSFS 使用内核侧 susfs4oki 补丁与内嵌接口层。
- AK3 模板强制 `BLOCK=boot`，只允许当前槽位 boot；写入前校验机型 `PJZ110` / `OP5D0DL1` 与 Android 17，未命中即中止。
- AK3 成品在 build 阶段打包后和 release 阶段下载后各做一次回读：ZIP 完整性、成员、`Image` 架构头与内核版本串、`BLOCK=boot`、设备/版本保护、`kpn.zip`（按线要求）、ZIP 注释中的 Run/Commit/内核/KSU 信息等。

### 6. 发布与版本对齐

- Release 标签由构建时间派生并绑定到实际构建提交，不指向游离提交；同一 Run 重跑时更新既有发布而非另造标签。
- 发布前再次回读 ZIP 与文件名校验，要求恰好一个 zip 且文件名与构建输出一致。
- SUSFS 版本在构建阶段提取并写入 ZIP 注释与 Release 信息；启用 SUSFS 但版本为空时，构建和发布阶段均硬失败。
- 管理器版本对齐门禁在发布前核验：
  - BakaSU：同一提交的管理器构建工件可用，且版本码一致；
  - SukiSU-Nova：官方 `manager-ci` 渠道的版本码与提交匹配；
  - FinaSU：固定 tag 对应管理器 APK 可用且版本码一致。
- 版本码是 KernelSU 家族内核驱动与管理器之间的配对标识。发布包文件名嵌入数字版本码，Release 信息标注对应管理器版本码；不匹配时应重建内核或使用匹配的管理器，不能用改名或混合旧包掩盖。
- 备用线使用预发布通道并固定标注“构建验证通过，未经真机验证”，不抢占主线的 Latest 发布位，也不冒充真机验证结果。

## 三条管理器线的差异

### BakaSU 主线（真机验证路线）

- KSU 侧：BakaSU 官方 `main`，构建时锁定提交；集成方式跟随其官方 setup 与补丁链。
- SUSFS：内核侧 susfs4oki 补丁链，包含完整挂载相关 patch 与隐藏配置。
- KPM：通过 KPatch-Next 独立修补 `Image` 并附带 `kpn.zip`；不适配内置 KPM 的开关语义。
- 发布：正式 Release，主线作为真机验证路线；版本码需与 BakaSU Manager 对齐。
- 适用：需要 BakaSU 管理器、susfs 内核侧隐藏与 KPatch-Next 模块能力的用户。

### SukiSU-Nova 备用线（构建验证通过，未经真机验证）

> 本线维护者未在一加 13 真机刷入测试。需要 SukiSU-Nova 的使用者请自行评估并承担风险。

- KSU 侧：官方 Forgejo 主仓 `shirkneko/SukiSU`，跟随 `main` 并在构建时锁定提交。
- 版本码：按锁定提交的完整 Git 历史计数，使用该提交的 `kernel/Kbuild` 基数和偏移量计算。打包前核对 `Image` 中的实值，发布前再核对官方 `manager-ci` 的版本码和提交；任一不符即停止。
- SUSFS：由 SukiSU-Nova 管理器在运行时加载 LKM 提供；构建阶段不应用 susfs4oki 内核补丁。
- KPM：内核内置 `CONFIG_KPM=y`，无需随包附带 `kpn.zip`，也没有 KPatch-Next 修补步骤。
- 发布：预发布，ZIP 注释与 Release 信息标注“构建验证通过，未经真机验证”。
- 适用：使用 SukiSU-Nova 管理器、接受自行测试风险的用户。

### FinaSU 备用线（构建验证通过，未经真机验证）

> 本线维护者未在一加 13 真机刷入测试。需要 FinaSU 的使用者请自行评估并承担风险。

- KSU 侧：`LyraVoid/FinaSU`，固定 tag（当前 `v2.0.6`），不自动跟随上游滚动版本；升级需先审查内核侧变更。
- SUSFS：内核侧 susfs4oki 补丁链 + FinaSU 内嵌 SUSFS 接口层，启用内联后端（`CONFIG_KSU_HOOK_SUSFS_INLINE`）。
- KPM：FinaSU 自身不含 KPM，本线不提供。
- 发布：预发布，ZIP 注释与 Release 信息标注“构建验证通过，未经真机验证”。
- 适用：使用 FinaSU 管理器、需要其内置功能集、接受自行测试风险的用户。

## 构建门禁体系

三条线共用以下门禁，任何一项未通过即不发布：

1. **补丁完整性门禁**：补丁命令非零退出或出现 `.rej` 即失败，并输出漂移诊断；补丁不允许静默跳过。
2. **配置断言门禁**：回读 `out/.config` 验证所有宣称的功能配置（启用、关闭与 BBR 三态均有对应断言），并强制 `CONFIG_MODVERSIONS=y`；关键 KMI 配置（如 `CONFIG_BPF_STREAM_PARSER`）无条件按原厂基线断言。
3. **ABI/KMI 门禁**：
   - Tier 1：官方 `abi_gki_aarch64` + `abi_gki_aarch64_oplus` 符号清单全部导出；
   - Tier 2：全量导出符号 CRC 与基线快照一致；缺失、无效、MODVERSIONS 关闭均失败。
4. **SUSFS 版本硬闸**：启用 SUSFS 的线必须提取到非空版本号，否则构建阶段和发布阶段双重失败。
5. **输入安全校验**：`kernel_suffix` 检查不可见字符、控制字符与保留字符。
6. **成品回读**：build 后和 release 下载后各回读一次 ZIP；检查 Image 版本串、ARM64 头、成员结构、`BLOCK=boot`、机型/Android 17 保护、`kpn.zip` 要求、ZIP 注释和摘要。
7. **发布绑定与资产校验**：Release tag 绑定构建提交；发布资产恰好一个 zip 且名字与构建输出一致；管理器版本码匹配后才允许发布。
8. **供应链与仓库自检**：固定提交检出、Actions 固定 SHA、工具链 SHA-256、外部脚本先校验后执行、构建前跑仓库审计和门禁回归测试。

这些门禁的共同目标是：让“成功”表示**实际产物满足可验证约束**，而不是“某个步骤显示绿色”。每一条门禁都对应一个真实失效模式：补丁可被 `|| true` 吞掉、Kconfig 可丢弃未知符号、类型布局变化可使原厂模块拒载、错误资产可被发布到错误 tag、管理器版本不匹配会导致内核拒绝服务。

## 产物核验与发布信息

每个构建产物在发布前应能回答以下问题：

1. **它来自哪里**：内核源码分支与锁定提交、控制仓提交、KSU 提交、补丁/工具链版本。
2. **它包含什么**：本线 10 项基线与附加功能配置、SUSFS 版本（适用时）、KPM 形态（KP-N 或内置或无）。
3. **它如何被验证**：补丁门禁、配置断言、ABI/KMI Tier 1/2 结果、AK3 回读结果。
4. **它配套哪个管理器**：版本码与对应管理器发行渠道；备用线的“未经真机验证”标注是否齐全。
5. **它写到哪里**：AK3 `BLOCK=boot`，机型/Android 版本保护有效，校验失败时不写入分区。

上述信息由工作流在构建和发布时生成，并写入 ZIP 注释与对应 Release 的构建信息；具体单次构建的 Run ID、提交、时间和校验结果只在该构建的 Release 构建信息中展示，不写入本 README。

## 触发构建

三个工作流均默认 `publish=true`；只构建不发布时在命令中加 `-f publish=false`。`publish=true` 仅允许从 `main` 分支运行。

### BakaSU 主线

```bash
gh workflow run fastbuild_6.6.118_cn.yml -R sunnycfan/oneplus13-kernel-cn \
  -f susfs_enable=true \
  -f kpm_enable=true \
  -f bbr_enable=default \
  -f droidspaces_enable=extend \
  -f better_net=true \
  -f baseband_guard=true \
  -f ccache_update=false \
  -f ccache_debug=false \
  -f kernel_suffix=
```

### SukiSU-Nova 备用线

```bash
gh workflow run fastbuild_6.6.118_nova.yml -R sunnycfan/oneplus13-kernel-cn \
  -f kpm_enable=true \
  -f bbr_enable=default \
  -f droidspaces_enable=extend \
  -f better_net=true \
  -f baseband_guard=true \
  -f ccache_update=false \
  -f ccache_debug=false \
  -f kernel_suffix=
```

### FinaSU 备用线

```bash
gh workflow run fastbuild_6.6.118_finasu.yml -R sunnycfan/oneplus13-kernel-cn \
  -f susfs_enable=true \
  -f bbr_enable=default \
  -f droidspaces_enable=extend \
  -f better_net=true \
  -f baseband_guard=true \
  -f ccache_update=false \
  -f ccache_debug=false \
  -f kernel_suffix=
```

## 刷写固定流程

1. **刷前必备份**：备份当前活动槽位的 `boot` 镜像并异地保存；确认备份文件可读、校验值正确、确实属于当前槽位。没有可用备份不要刷写。
2. **只刷当前槽位 boot**：使用匹配机型与 Android 版本的 AK3 包；不要刷 `vendor_boot`、`dtbo`、`recovery`、对侧槽位或任何自定义分区。
3. **不要在 ColorOS 17 / 6.6.118 设备上使用旧 6.6.89 工作流产物或任何 MTK/天玑包**；旧基线与新固件 sepolicy、vermagic 不匹配，可能导致无法启动或系统异常。
4. **管理器刷写**：在 BakaSU 管理器中选择「安装 → 刷写 AnyKernel3」，选中 ZIP 后直接「下一步」；高级选项保持默认（不要勾选“不要安装 ksud”）。KPM 已随 BakaSU 主线包内置，无“KPM 跟随内核”选项。
5. **刷后不自动重启**：AK3 安装器与刷写脚本不自动重启；确认安装日志、退出码和校验结果正常后再手动重启。
6. **刷后核验**：确认正常开机、root 可用、管理器版本码与内核侧一致；检查持久内核日志与模块列表，重点确认无模块加载失败记录；按需检查 BBR、baseband_guard、SUSFS 等运行时特性。
7. **版本配对**：每版 Release 信息会标注对应管理器版本码；请使用版本码一致的 BakaSU、SukiSU-Nova 或 FinaSU 管理器。管理器与内核侧是独立发布，单独更新 APK 不等于更新内核，反之亦然。

## 仓库验证资产

- `scripts/repo_audit.py`：检查三线工作流、受控文件摘要与固定契约一致性。
- `scripts/rejects_gate.py`：补丁 `.rej` 硬门禁与漂移诊断。
- `scripts/abi_kmi_check.py`：ABI/KMI Tier 1 符号清单检查与 Tier 2 CRC 基线回归，支持候选快照生成但不会把缺失基线记为通过。
- `scripts/check_unicode_format.py`：`kernel_suffix` 输入安全校验。
- `scripts/verify_ak3.py`：AK3 成品结构、Image 头与版本串、设备/版本保护、KPM/SUSFS 约定回读。
- `scripts/verify_manager_release.py`：发布前核验配套管理器版本码与可用性。
- `tests/`：门禁负向回归测试，覆盖补丁失败、配置缺失、ABI 缺失、CRC 变化、重复导出等场景。
- `other_allowlist/abi_ref/`：ABI CRC 基线快照及通用维护规则。

这些脚本是自动化的守门员，不是替代人工审查的证明。复核一个发布是否可信时，应同时查看工作流定义、对应 Release 的构建信息、门禁日志和产物摘要；README 只说明通用规则，不替代任何单次构建的记录。

## 维护与变更规则

- 10 项锁定基线未经逐项明确授权不得修改；任何影响共用基线的变更必须重建三线，并以真实构建、门禁与必要时的真机验证结果为准。
- 官方源码、KSU 上游或工具链更新后，先审查差异，再决定是否重建；涉及 KMI 的更新必须完整核对官方符号清单、CRC 基线与厂商模块，不能只看编译成功。
- 补丁升级先在干净源码树做 dry-run 与差异审查，避免模糊匹配、静默失败或无关改动。
- README 与 `other_allowlist/abi_ref/README.md` 只保留通用技术文案，不记录单次构建的 Run ID、日期、SHA、构建时间、模块计数或实测流水账；单次构建与验证结果见对应 Release 的构建信息与仓库提交历史。
- 任何改动以实际工作流定义、门禁日志、产物回读和 Release 记录为准；发现文案与实现不一致时，先修正实现或明确标注边界，不允许让文档宣称超过代码事实。

## 许可证

本仓使用 GPL-2.0。内核源码及派生补丁遵循其上游许可证；工具链仓遵循 Apache-2.0；各 fork 仓继承上游许可证。

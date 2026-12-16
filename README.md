# 一加 13 国行内核构建线

![公告](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fsunnycfan%2Foneplus13-kernel-cn%2Fmain%2Fnotice.json&query=%24.notice&label=公告&color=blue) ![License](https://img.shields.io/badge/License-GPL%20v2-orange.svg?logo=gnu)

一加 13（PJZ110，骁龙 8 Elite / SM8750）**ColorOS 17 国行**自建内核构建控制仓。
产物为 AnyKernel3 刷机包（仅替换 boot 分区）：内核 6.6.118，三条管理器线——BakaSU 主线（含 susfs + KPatch-Next 修补）、SukiSU-Nova 备用线、FinaSU 备用线。

除 KSU 管理器（BakaSU / SukiSU-Nova / FinaSU）、内核源码、工具链上游发行物与 KP-N 工具取自各自官方上游外，本仓维护构建流程、补丁整合、配置与门禁，不引入第三方成品内核或刷机包。

## 构建线架构

| 环节 | 仓库 | 说明 |
|---|---|---|
| 控制仓 | 本仓 `sunnycfan/oneplus13-kernel-cn` | 工作流 + 补丁 + 工具，唯一的构建入口 |
| 内核源码 | `sunnycfan/android_kernel_common_oneplus_sm8750` | OnePlusOSS 官方 fork，国行分支 `oneplus/sm8750_b_16.0.0_oneplus_13`（PJZ110_16.0.9.401 CN01 同步） |
| 工具链 | `sunnycfan/sm8750-toolchain` | Android 官方 clang r510928 + build-tools（Release `LLVM-Clang18-r510928`） |
| KSU 主线 | `Baka-SU/BakaSU` | 构建时拉取 main |
| KSU（Nova 线） | `git.zako.shirkneko.top/shirkneko/SukiSU` | 官方 Forgejo 主仓，构建时拉取 main |
| KSU（FinaSU 线） | `LyraVoid/FinaSU` | 官方 GitHub 主仓，固定 tag `v2.0.4` |
| susfs | `sunnycfan/susfs4oki` | 自建 fork，分支 `oki-android15-6.6`（主线与 FinaSU 线；Nova 线走管理器运行时 LKM） |
| 打包 | `sunnycfan/AnyKernel3` | 自建 fork |
| 基带保护 | `sunnycfan/Baseband-guard` | 自建 fork |
| KP-N 模块包 | `sunnycfan/KPatch-Next` | 自建 fork，Release `build-141`（kpn.zip，主线） |
| KP-N 工具 | `KernelSU-Next/KPatch-Next` | 官方 releases，固定 tag `0.13.5-2`（kptools / kpimg，主线） |

Actions 页三个工作流对应三种管理器（BakaSU 主线 / SukiSU-Nova 备用 / FinaSU 备用）；各表单只暴露该线可调参数，主线保留单值 `ksu_type` 锁定以防误选其它管理器。

## BakaSU 主线（真机验证）

### 构建参数（10 项锁定基线，未经逐项授权不得变更）

```
ksu_type=bakasu          susfs_enable=true
kpm_enable=true          bbr_enable=default
droidspaces_enable=extend
better_net=true          baseband_guard=true
ccache_update=false      ccache_debug=false
kernel_suffix=（空，使用默认内核版本号）
```

触发构建：

```bash
gh workflow run fastbuild_6.6.118_cn.yml -R sunnycfan/oneplus13-kernel-cn \
 -f ksu_type=bakasu -f susfs_enable=true -f kpm_enable=true \
 -f bbr_enable=default -f droidspaces_enable=extend \
 -f better_net=true \
 -f baseband_guard=true -f ccache_update=false -f ccache_debug=false -f kernel_suffix=
```

### 产物核验清单

每次构建产物发布前逐项核验：

1. ZIP 注释：Author/Repo/Run ID/Commit 与构建一致，10 项参数与锁定基线一致
2. Image 内核版本串 = `6.6.118-android15-8-g29d86c5fc9dd-abogki428889875-4k`（与国行 vendor 模块 vermagic 一致）
3. BakaSU 版本串（`v4.2.0-rc3-<commit>@BakaSU`，以构建日志为准）
4. `anykernel.sh` 中 `BLOCK=boot`（只刷 boot 分区），并启用机型与版本校验（PJZ110 / OP5D0DL1、Android 17）
5. KPM=true 时顶层 `kpn.zip` 存在且可解压

### 构建门禁（三线同步，发布前强制）

1. **补丁完整性门禁**：任何补丁步骤非零退出或产生拒绝文件（`.rej`）即硬失败，并输出已知漂移模式诊断——杜绝补丁静默失效
2. **配置断言门禁**：构建后回读 `out/.config`，断言宣称的功能配置确实生效，并强制 `CONFIG_MODVERSIONS=y`（关闭即硬失败，不允许跳过 Tier 2）
3. **ABI/KMI 门禁**：在本次构建的 `out/vmlinux.symvers` 导出表中逐一对官方 OPLUS KMI 符号清单（源码自带 `android/abi_gki_aarch64` + `_oplus`，两份均须存在且非空），缺失即可能 vendor 模块加载失败（无基带/无 WiFi），硬失败；导出 CRC 基线快照已入库（`other_allowlist/abi_ref/baseline_crcs.txt`，2026-12-16 关闭 `CONFIG_BPF_STREAM_PARSER` 对齐原厂 KMI 后刷新为 16,450 个符号，SHA `71e7d0d5…`，并经主线真机 8 个原厂 system_dlkm 模块加载验证）；后续构建在 `CONFIG_MODVERSIONS=y` 下执行 CRC 回归，MODVERSIONS 关闭、基线缺失/为空/下载失败、出现无效 CRC 均硬失败（不允许“跳过”视为通过）
   - **原厂 KMI 对齐**：`better_net=true` 启用 IPset 与 addrtype 网络增强；`CONFIG_BPF_STREAM_PARSER` 按原厂配置固定为 `n`（配置断言强制），避免 `sk_psock`/`sk_msg` 相关导出符号 CRC 变化导致原厂 system_dlkm 的 `bluetooth`/`tls` 等模块拒载
4. 发布侧硬闸：SUSFS 版本提取为空时构建阶段即失败，发布侧仍二次拦截；`kernel_suffix` 防不可见字符注入；发布资产恰好 1 个 zip 且文件名与构建输出一致；Release 标签绑定本次构建提交；内核源码提交/日期由构建前锁定并写入 Release notes
5. **成品回读**：打包后与发布前分别校验 ZIP 完整性、Image 版本串与 ARM64 头、`BLOCK=boot`、机型/版本校验、`kpn.zip`、ZIP 注释字段（含内核源码与 KSU 提交）
6. **供应链与仓库自检**：控制仓由固定提交检出；Actions 全部固定完整提交 SHA；clang/build-tools 校验 SHA-256；KSU、AnyKernel3、Baseband-guard 与 FinaSU 标签锁定提交并回读；外部脚本校验摘要且不再管道执行；每次构建先运行 `scripts/repo_audit.py` 与门禁负向测试
7. **管理器版本对齐门禁**：发布前核验 BakaSU 同一提交的 `Manager-release` 工件、SukiSU-Nova Codeberg `manager-ci` 的版本码与提交、FinaSU 固定 tag 的对应版本 APK；任一未就绪或版本不符即禁止发布

### 刷写固定流程

1. **刷前必备份**：备份当前槽位 boot 并异地保存
2. 刷写：BakaSU 管理器「安装 → 刷写 AnyKernel3」选择 zip，或 HorizonKernelFlasher；只刷当前槽位，刷后不自动重启
3. 刷写界面选择 zip 后直接「下一步」；高级选项保持默认（勿开启「不要安装 ksud」）。KPM 已随包内置（顶层 kpn.zip），无任何额外选择
4. 刷后：确认开机、root/zygisk/KP-N 正常（AK3 安装前会校验机型 PJZ110 / OP5D0DL1 与 Android 17，不匹配即中止、不写入）
5. 配套管理器：每版 release notes 会标注本次构建的 BakaSU 版本码；请使用**版本码一致**的 BakaSU Manager APK。官方 Releases 中只有版本码匹配时才可直接取用；若 Releases 尚未包含该版本，请取 BakaSU 官方最近一次成功的管理器 CI 构建产物，勿混用旧版本。上游 Releases：https://github.com/Baka-SU/BakaSU/releases

### 本机实测记录（仅保留最新）

**2026-12-16 · BakaSU 35309（控制仓 edb31d9e）**

- **刷写**：boot_a（当前槽位 _a）使用已修复 PATH 的 `hermes_flash_ak3.sh` 直刷，实际调用 AK3 内置 `tools/magiskboot`；ZIP SHA `f567fa73…`；HEADER_VER 4、无 ramdisk；刷写日志无 `unexpected ASN.1 DER tag`，重打包与当前 boot 的 `KERNEL_SZ` 均为 `37928880`（历史 DTB 累积已清除）；KP-N 模块 2.27 MB 安装成功；`anykernel_exit_code=0`；刷前旧 boot（2026-12-16 10:41:26 构建）已备份 123 云盘并回读校验通过（`zip_sha256 3fd69d2e…`，`boot_sha256 cac6bc2f…`）
- **开机与配对**：一次开机成功；内核构建时间 `Wed Dec 16 12:12:02 CST 2026`；BakaSU 内核驱动 `v4.2.0-rc3-963810b7@BakaSU (35309/6)`；boot_a 回读 Image 与 AK3 内 Image 逐字节一致（SHA `310bdaf7…`）
- **模块加载**：`/proc/modules` 702（较上一启动 694 增加 8）；此前失败的 `bluetooth`、`btqca`、`btbcm`、`btsdio`、`hci_uart`、`hidp`、`rfcomm`、`tls` 全部 Live；持久 `dmesg.log` 中 `disagrees about version` / `Failed to load module` / `Unknown symbol` / vermagic / invalid module format 共 0 条（上一启动旧日志为 42 条）；KPatch-Next 状态 active（`kpmodule: 0`，`rehook: enabled`）
- **功能验证**：重启后默认拥塞控制实测 `bbr`；`baseband_guard` 在 LSM 初始化日志中生效；SUSFS `v2.4.0` 初始化成功；zram 压缩算法支持列表含 `zstd`；运行内核版本串 `6.6.118-android15-8-g29d86c5fc9dd-abogki428889875-4k` 与产物一致
- **构建溯源**：Release `oneplus13-cn-build-261216121247` / Run `49715327023`；配置断言 `CONFIG_BPF_STREAM_PARSER=n` 通过；ABI Tier 1 官方 KMI 605 符号全导出、Tier 2 与刷新后基线 16,450 符号 CRC 全一致（基线 SHA `71e7d0d5…`，关闭 BPF_STREAM_PARSER 后 45 个 CRC 更新、0 缺失）；`.rej`=0；SUSFS `v2.4.0`（`c0968db1`）硬闸通过；成品回读通过；BakaSU 上游 `963810b7`；官方源码 `e1b346b`

## SukiSU-Nova 备用线（构建验证通过，未经真机验证）

> ⚠️ 本线为备用线，维护者**未在一加 13 真机刷入测试**。fork 使用者如需 SukiSU-Nova 请自行测试并承担风险。

- 工作流：`fastbuild_6.6.118_nova.yml`
- KSU 侧：SukiSU-Nova **官方 Forgejo 主仓**（`git.zako.shirkneko.top:20004`，跟随 main 最新提交并在构建时锁定提交）——版本码与官方最新管理器同步
- SUSFS：由 SukiSU-Nova 管理器**运行时加载 LKM** 提供，构建时无内核侧 susfs 补丁/开关
- KPM：内核**内置**扩展（`CONFIG_KPM=y`），无需随包附带 KPatch-Next 模块
- 与主线共用：官方内核源码、clang r510928 工具链、zstd 1.5.7、BBR、Droidspaces、网络增强（IPset + addrtype；`CONFIG_BPF_STREAM_PARSER` 按原厂 KMI 保持关闭）、CVE-2026-43499、基带保护、补丁完整性 + 配置断言 + ABI/KMI 三重门禁
- 发布：预发布（`oneplus13-cn-build-nova-*`），release notes 与 ZIP 注释均固定标注「构建验证通过，未经真机验证」
- 配套管理器：SukiSU-Nova Manager（官方下载：<https://codeberg.org/zako_nya/SukiSU/releases/tag/manager-ci>；GitHub 镜像：<https://github.com/SukiSU-Nova/SukiSU-Nova/releases>）

触发构建：

```bash
gh workflow run fastbuild_6.6.118_nova.yml -R sunnycfan/oneplus13-kernel-cn \
 -f kpm_enable=true -f bbr_enable=default -f droidspaces_enable=extend \
 -f better_net=true \
 -f baseband_guard=true -f ccache_update=false -f ccache_debug=false -f kernel_suffix=
```

## FinaSU 备用线（构建验证通过，未经真机验证）

> ⚠️ 本线为备用线，维护者**未在一加 13 真机刷入测试**。fork 使用者如需 FinaSU 请自行测试并承担风险。

- 工作流：`fastbuild_6.6.118_finasu.yml`
- KSU 侧：FinaSU **官方 GitHub 主仓**（`LyraVoid/FinaSU`，固定版本 `v2.0.4`）——版本码与官方同版本管理器同步
- SUSFS：内核侧 susfs4oki 补丁链 + FinaSU 内嵌 SUSFS 接口层（`CONFIG_KSU_SUSFS*`）+ 内联后端（`CONFIG_KSU_HOOK_SUSFS_INLINE`）
- KPM：FinaSU 自身不含 KPM，本线不提供
- 与主线共用：官方内核源码、clang r510928 工具链、zstd 1.5.7、BBR、Droidspaces、网络增强（IPset + addrtype；`CONFIG_BPF_STREAM_PARSER` 按原厂 KMI 保持关闭）、CVE-2026-43499、基带保护、补丁完整性 + 配置断言 + ABI/KMI 三重门禁
- 发布：预发布（`oneplus13-cn-build-finasu-*`），release notes 与 ZIP 注释均固定标注「构建验证通过，未经真机验证」
- 配套管理器：FinaSU Manager（<https://github.com/LyraVoid/FinaSU/releases>）

触发构建：

```bash
gh workflow run fastbuild_6.6.118_finasu.yml -R sunnycfan/oneplus13-kernel-cn \
 -f susfs_enable=true -f bbr_enable=default -f droidspaces_enable=extend \
 -f better_net=true \
 -f baseband_guard=true -f ccache_update=false -f ccache_debug=false -f kernel_suffix=
```

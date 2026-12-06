# 一加 13 国行内核构建线

一加 13（PJZ110，骁龙 8 Elite / SM8750）**ColorOS 17 国行**自建内核构建控制仓。
产物为 AnyKernel3 刷机包（仅替换 boot 分区）：内核 6.6.118 + BakaSU（含 susfs）+ KPatch-Next 修补。

除 KSU（BakaSU）与内核源码取自官方上游外，工具链与配套仓库全部自建，不依赖任何第三方构建项目。

## 构建线架构

| 环节 | 仓库 | 说明 |
|---|---|---|
| 控制仓 | 本仓 `sunnycfan/oneplus13-kernel-cn` | 工作流 + 补丁 + 工具，唯一的构建入口 |
| 内核源码 | `sunnycfan/android_kernel_common_oneplus_sm8750` | OnePlusOSS 官方 fork，国行分支 `oneplus/sm8750_b_16.0.0_oneplus_13`（PJZ110_16.0.9.401 CN01 同步） |
| 工具链 | `sunnycfan/sm8750-toolchain` | Android 官方 clang r510928 + build-tools（Release `LLVM-Clang18-r510928`） |
| KSU | `Baka-SU/BakaSU` | 构建时拉取 main（BakaSU 35304 线） |
| susfs | `sunnycfan/susfs4oki` | 自建 fork，分支 `oki-android15-6.6` |
| 打包 | `sunnycfan/AnyKernel3` | 自建 fork |
| 基带保护 | `sunnycfan/Baseband-guard` | 自建 fork |
| KP-N 模块包 | `sunnycfan/KPatch-Next` | 自建 fork，Release `build-141`（kpn.zip） |
| KP-N 工具 | `KernelSU-Next/KPatch-Next` | 官方 releases（kptools / kpimg） |

## 构建参数（14 项锁定基线，未经逐项授权不得变更）

```
ksu_type=bakasu          susfs_enable=true
kpm_enable=true          lz4_enable=true
lz4kd_enable=false       bbr_enable=false
droidspaces_enable=extend
better_net=true          adios_enable=true
rekernel_enable=true     baseband_guard=true
ccache_update=false      ccache_debug=false
kernel_suffix=（空，使用默认内核版本号）
```

触发构建：

```bash
gh workflow run fastbuild_6.6.118_cn.yml -R sunnycfan/oneplus13-kernel-cn \
 -f ksu_type=bakasu -f susfs_enable=true -f kpm_enable=true -f lz4_enable=true \
 -f lz4kd_enable=false -f bbr_enable=false -f droidspaces_enable=extend \
 -f better_net=true -f adios_enable=true -f rekernel_enable=true \
 -f baseband_guard=true -f ccache_update=false -f ccache_debug=false -f kernel_suffix=
```

## 产物核验清单

每次构建产物发布前逐项核验：

1. ZIP 注释：Author/Repo/Run ID/Commit 与构建一致，14 项参数与锁定基线一致
2. Image 内核版本串 = `6.6.118-android15-8-g29d86c5fc9dd-abogki428889875-4k`（与国行 vendor 模块 vermagic 一致）
3. BakaSU 版本串（如 `v4.2.0-rc3-8b98ae91@BakaSU`）
4. `anykernel.sh` 中 `BLOCK=boot`（只刷 boot 分区）
5. KPM=true 时顶层 `kpn.zip` 存在且可解压

## 刷写固定流程

1. **刷前必备份**：备份当前槽位 boot 并上传异地校验（本线强制要求，云端标记 ≤6h）
2. 刷写：管理器内置「刷入 AnyKernel 包」或 HorizonKernelFlasher；只刷当前槽位，刷后不自动重启
3. 刷写界面选择 zip 后直接「下一步」；高级选项保持默认（勿开启「不要安装 ksud」）。KPM 已随包内置（顶层 kpn.zip），无任何额外选择
4. 刷后：确认开机、root/zygisk/KP-N 正常后，模块**逐个分批重新启用**

## 本机实测记录

- 2026-12-05：ColorOS 17（PJZ110_17.0.0.103 F.07）刷入本线构建（BakaSU 35304），开机正常，root / zygisk 注入 / KPatch-Next / 模块挂载全部正常。

## 重要教训（勿踩）

- **ColorOS 17 必须用 6.6.118 线**：16 时代的 6.6.89 内核包与 17 的 vendor 模块 vermagic 不匹配，刷后启动异常、模块被批量禁用。
- **必须用国行源码**：国际版 SKU 内核包在国行 PJZ110 上会出现 zygote SELinux 拒绝、反复重启。
- **系统 OTA 前先确认官方源码已公布**：OTA 换内核版本后旧包必然不匹配，等官方源码同步、重建后再刷。

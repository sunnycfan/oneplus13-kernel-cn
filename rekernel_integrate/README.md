# ReKernel-X 内核集成补丁（本构建线自维护）

## 来源

- 上游：`myflavor/ReKernel-X` 仓库 `upstream/v9.2` 分支的 `Integrate/` 目录
- 锁定提交：`6f9f96dfc725ce12410c8258464a6edd7ec8ca36`（2026-06-01）
- 上游项目基于 Sakion-Team Re-Kernel v9.2 二次开发；本目录文件依 GPL-2.0 继承

## 本构建线适配（仅三处，其余与上游逐字一致）

1. `patches.sh` 中 defconfig 路径：`arch/arm64/configs/defconfig` → `arch/arm64/configs/gki_defconfig`
2. `patches.sh` 中 binder.c 冻结判定行：上游模式 `if ((t->flags & TF_UPDATE_TXN) && proc->is_frozen) {` → 本线 6.6.118 实际为 `if ((t->flags & TF_UPDATE_TXN) && frozen) {`（局部变量 frozen，语义等价）
3. 网络解冻默认开启（CONFIG_REKERNEL_NETWORK=y，与现用 ReKernel-X 1.6 模块功能对齐；上游 Integrate 默认 n，本线改为 y——旧 6.6.89 构建线曾集成 v8.0 且含网络钩子，保持功能不退化）

## 效果

- `drivers/rekernel/`：netlink 服务器（unit 22–25 自寻）+ /proc/rekernel/ 暴露 unit
- `drivers/android/binder.c`：binder 事务回调（reply/transaction/overflow）+ 冻结进程过期异步事务取代
- `kernel/signal.c`：SIGKILL/SIGTERM/SIGABRT/SIGQUIT 上报
- 上游 v9.2 集成接口下 NoActive 附加模块 + LSPosed 模块（NoActive APK）配合使用；集成后手机端不再需要 ReKernel 模块 zip（避免双加载）

## 使用

工作流 `fastbuild_6.6.118_cn.yml` 的「启用Re-Kernel支持」步骤在 `rekernel_enable=true` 时，
将本目录补丁应用到内核源码树（`bash .rekernel_patch/patches.sh`，脚本须以带路径方式调用，
因 `${0%/*}` 对裸文件名解析不正确）。

## 更新纪律

- 上游 `Integrate/` 更新时：对照本目录 diff，重新逐字核对其余部分，只保留上述三处适配；
- 应用前必须 dry-run：对官方 `oneplus/sm8750_b_16.0.0_oneplus_13` 的
  gki_defconfig / binder.c / signal.c / drivers/Kconfig / drivers/Makefile 预演，
  校验插入计数（binder.c 应 #ifdef/#endif 平衡、frozen_task_group=1）；
- 官方源码更新后 binder.c 结构若变化，先重跑 dry-run 再构建。

# ABI CRC 基线快照

本目录保存三线共用的导出符号 CRC 基线，用于 ABI Tier 2 回归门禁；它不是某一次构建的说明页，也不记录单次 Run、提交或验证流水账。

## 快照格式

- `baseline_crcs.txt`：每行一个导出符号及其 8 位 CRC，供 `scripts/abi_kmi_check.py` 与每次构建的 `out/vmlinux.symvers` 逐项比对。
- 基线覆盖内核在 `CONFIG_MODVERSIONS=y` 下对外导出的符号集合；检查只读取构建生成的 `vmlinux.symvers`，不从 `nm` 地址或 `.ko` 反推 CRC。

## 为什么需要 CRC 基线

`CONFIG_MODVERSIONS` 会根据导出函数的原型与相关类型生成 CRC，厂商预编译模块在自己的 `.versions` 段中记录所依赖符号的期望 CRC。内核配置或结构体布局变化即使让编译成功，也可能改变 CRC，使原厂 `system_dlkm` 或 vendor 模块加载时报 `disagrees about version of symbol` / `Unknown symbol`。

官方 KMI 符号清单（`abi_gki_aarch64`、`abi_gki_aarch64_oplus`）是符号名白名单，可以约束 Tier 1 的符号存在性，但不提供 CRC。Tier 2 基线的作用是检测导出符号契约的跨构建漂移，把无意的配置变化变成可见的硬失败。

一个典型例子是 `CONFIG_BPF_STREAM_PARSER`：启用它会改变 `struct sk_psock` 的布局，并影响相关 `sk_msg_*` 等导出符号的 CRC；即使内核能编译启动，也可能使依赖原厂布局的模块拒载。因此关键 KMI 配置必须在配置断言中固定，不能仅凭编译通过判断兼容。

## 门禁规则

- 基线文件缺失、为空、无法下载，或 `CONFIG_MODVERSIONS` 未启用时，ABI 门禁硬失败。
- 出现无效 CRC、符号缺失或 CRC 与基线不一致时硬失败，不允许以“跳过”作为通过。
- 候选快照仅用于离线分析和基线更新审查；门禁日志不会把候选模式记为通过。
- 每次构建的输出与基线差异应可诊断；若出现变化，必须先查明配置、源码或类型定义原因，再决定是否更新基线。

## 更新规则

基线只能在以下条件满足后整文件替换：

1. 变化原因明确，并确认不是意外配置漂移或补丁引入的布局变化；
2. 对应构建通过 Tier 1 官方 KMI 符号检查与 Tier 2 差异核对；
3. 若涉及官方源码或关键配置变化，完成必要的厂商模块兼容性核对与真机验证；
4. 更新提交说明变更原因；具体来源 Run、提交、验证记录保留在提交历史与对应 Release 构建信息中，不写入本目录 README。

基线是共享契约：BakaSU、SukiSU-Nova、FinaSU 三条线使用同一份基线；若某线因自身 KSU 集成多出自身导出符号，应只接受与共用契约一致的部分，并在门禁输出中可解释，不得静默忽略差异。

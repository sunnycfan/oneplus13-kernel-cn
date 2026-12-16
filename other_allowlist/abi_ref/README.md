# ABI CRC 基线快照

- 来源：BakaSU 主线 Run `49715327023`，控制仓 commit `edb31d9e08b57b5dffe33b1ff63b685d525e577d`，构建日期 2026-12-16。
- 刷新原因：关闭 `CONFIG_BPF_STREAM_PARSER`（原厂 KMI 为未启用）以恢复原厂 system_dlkm 的 bluetooth/tls 等模块兼容；本次 45 个导出符号 CRC 更新、0 个缺失。
- 真机验证：2026-12-16 12:18（Asia/Shanghai）以方案 B 刷入 `boot_a`，重启后检查 `bluetooth`、`btqca`、`btbcm`、`btsdio`、`hci_uart`、`hidp`、`rfcomm`、`tls` 全部 Live，持久 `dmesg.log` 相关错误 0 条（上一启动旧日志为 42 条）。
- 内容：`baseline_crcs.txt` 为 16,450 个导出符号的 8 位 CRC，SHA-256 为 `71e7d0d5bb55b98c5673ef0d982fdaa6fa69a1f093f3c288386b3551834dcc94`。
- 兼容性：同日三线构建共用此基线并通过；Nova 多出 4 个 `sukisu_*` 导出符号，但共有符号的 CRC 全部一致。
- 更新规则：后续若出现 CRC 变化或符号缺失，ABI/KMI 门禁硬失败；只有查明原因、完成构建与真机验证后，才以新的候选整文件替换，并记录对应 Run/commit。`CONFIG_MODVERSIONS` 未启用、基线缺失/为空/下载失败或 `--require-baseline` 下基线缺失均硬失败，跳过不算通过。

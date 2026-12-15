# ABI CRC 基线快照

- 来源：BakaSU 主线 Run `49254295297`，控制仓 commit `3d15692e91e8cac664e7b9bf0ddb2b0445e353c6`，构建日期 2026-12-14。
- 真机验证：2026-12-14 17:55（Asia/Shanghai）以方案 B 刷入 `boot_a`，重启后完成启动、BakaSU 版本码、模块加载、BBR、baseband_guard 等检查。
- 内容：`baseline_crcs.txt` 为 16,450 个导出符号的 8 位 CRC，SHA-256 为 `bc8655666960450d3eeccf1a1284114403afebcd4c8483afd94314c582369aad`。
- 兼容性：同日 FinaSU 候选与该文件逐字节一致；Nova 候选多出 4 个 `sukisu_*` 导出符号，但共有符号的 CRC 全部一致，因此三条线共用此基线。
- 更新规则：后续若出现 CRC 变化或符号缺失，ABI/KMI 门禁硬失败；只有查明原因、完成构建与真机验证后，才以新的候选整文件替换，并记录对应 Run/commit。`CONFIG_MODVERSIONS` 未启用、基线缺失/为空/下载失败或 `--require-baseline` 下基线缺失均硬失败，跳过不算通过。

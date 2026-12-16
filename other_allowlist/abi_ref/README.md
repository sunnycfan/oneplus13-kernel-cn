# ABI CRC 基线快照

- 用途：`baseline_crcs.txt` 为 16,450 个导出符号的 8 位 CRC 快照，供 ABI Tier 2 回归比对；三条线共用。
- 兼容性：Nova 多出 4 个 `sukisu_*` 导出符号，但共有符号的 CRC 与基线一致。
- 更新规则：出现 CRC 变化或符号缺失时 ABI/KMI 门禁硬失败；只有查明原因、完成构建与真机验证后，才以新的候选整文件替换。具体基线的来源 Run/commit、校验摘要与验证记录以仓库提交历史及对应 Release 的构建信息为准。`CONFIG_MODVERSIONS` 未启用、基线缺失/为空/下载失败或 `--require-baseline` 下基线缺失均硬失败，跳过不算通过。

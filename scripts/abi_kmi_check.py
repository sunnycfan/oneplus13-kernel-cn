#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ABI/KMI 门禁（第三道闸）。
Tier 1 · 官方符号清单存在性：
  OnePlusOSS 源码自带的 android/abi_gki_aarch64 与 android/abi_gki_aarch64_oplus
  是 OPLUS KMI 符号清单（[abi_symbol_list] 格式，仅名单）。两份清单必须分别存在且非空；
  用本次构建生成的 common/out/vmlinux.symvers 导出表逐一核对，缺失即失败
  （除非在 allowlist 中并注明理由）。
Tier 2 · 导出 CRC 回归：
  必须启用 CONFIG_MODVERSIONS=y，从同一份 common/out/vmlinux.symvers 读取每个导出
  符号的 CRC，与 other_allowlist/abi_ref/baseline_crcs.txt（「符号名 8位CRC」）比对，
  防止补丁/配置漂移导致符号签名悄悄变化。CONFIG_MODVERSIONS 关闭、基线为空、下载失败
  或传入 --require-baseline 但基线缺失，一律硬失败；候选快照始终写出便于维护基线，
  未传 --require-baseline 且未提供基线时只生成候选、不宣称 Tier 2 通过。
说明：官方源未提供带 CRC 的 XML 或 extract_symbols 工具，不宣称「官方 CRC 全量比对」。
用法: python3 abi_kmi_check.py [-h] [--require-baseline] <kernel_workspace> [allowlist] [baseline]
"""
import argparse
import os
import re
import sys

OFFICIAL_FILES = ("abi_gki_aarch64", "abi_gki_aarch64_oplus")
CRC8 = re.compile(r"^[0-9a-fA-F]{8}$")


class GateError(Exception):
    pass


def read_symbol_list(path):
    """[abi_symbol_list] 格式：跳过注释/空行/段头，取行首符号名。"""
    syms = set()
    with open(path, "r", errors="replace") as fp:
        for raw in fp:
            line = raw.split("#", 1)[0].strip()
            if not line or line.startswith("["):
                continue
            syms.add(line.split()[0])
    return syms


def read_symvers(path):
    """解析 out/vmlinux.symvers（modpost 生成的最终导出表）：
    每行 0x<CRC>\\t<符号名>\\t<模块名>\\t<EXPORT 类型>。返回 {符号名: 8位CRC小写}。"""
    exports = {}
    with open(path, "r", errors="replace") as fp:
        for lineno, raw in enumerate(fp, 1):
            line = raw.strip()
            if not line:
                continue
            toks = line.split()
            if len(toks) < 3 or not toks[0].startswith("0x") or not CRC8.match(toks[0][2:]):
                raise GateError(f"vmlinux.symvers 第 {lineno} 行格式异常: {line[:120]}")
            name = toks[1]
            if name in exports:
                raise GateError(f"vmlinux.symvers 第 {lineno} 行导出符号重复: {name}")
            exports[name] = toks[0][2:].lower()
    return exports


def load_allowlist(path):
    allow = set()
    if path and os.path.exists(path):
        with open(path, "r", errors="replace") as fp:
            for raw in fp:
                line = raw.split("#", 1)[0].strip()
                if line:
                    allow.add(line.split()[0])
    return allow


def read_config(path):
    values = {}
    if not os.path.exists(path):
        return values
    with open(path, "r", errors="replace") as fp:
        for raw in fp:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            values[key] = val.strip()
    return values


def load_baseline(path):
    base = {}
    with open(path, "r", errors="replace") as fp:
        for lineno, raw in enumerate(fp, 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            toks = line.split()
            if len(toks) != 2 or not CRC8.match(toks[1]):
                raise GateError(f"基线快照第 {lineno} 行格式异常（应为「符号名 8位CRC」）: {line[:120]}")
            name, crc = toks[0], toks[1].lower()
            if name in base:
                raise GateError(f"基线快照存在重复符号: {name}")
            base[name] = crc
    if not base:
        raise GateError("基线快照为空（应为「符号名 8位CRC」列表）")
    return base


def main(ws, allowlist_path, baseline_path, require_baseline=False):
    common = os.path.join(ws, "common")
    out_dir = os.path.join(common, "out")
    vmlinux = os.path.join(out_dir, "vmlinux")
    symvers = os.path.join(out_dir, "vmlinux.symvers")
    config = os.path.join(out_dir, ".config")
    if not os.path.exists(vmlinux):
        print(f"❌ ABI 门禁前置文件缺失: {vmlinux}")
        return 1
    if not os.path.exists(symvers):
        print(f"❌ ABI 门禁前置文件缺失: {symvers}")
        return 1
    if not os.path.isfile(config):
        print(f"❌ ABI 门禁前置文件缺失: {config}")
        return 1
    if require_baseline and not os.path.isfile(baseline_path):
        print(f"❌ ABI 门禁：要求基线快照但文件缺失: {baseline_path}")
        return 1

    official = set()
    for fname in OFFICIAL_FILES:
        path = os.path.join(common, "android", fname)
        if not os.path.exists(path):
            print(f"❌ ABI 门禁：官方符号清单缺失: {path}")
            return 1
        syms = read_symbol_list(path)
        if not syms:
            print(f"❌ ABI 门禁：官方符号清单为空: {path}")
            return 1
        print(f"官方符号清单 {fname}: {len(syms)} 个符号")
        official |= syms
    if not official:
        print("❌ ABI 门禁：官方符号清单为空（源码分支异常？）")
        return 1

    try:
        exports = read_symvers(symvers)
    except (GateError, OSError) as exc:
        print(f"❌ ABI 门禁：无法读取导出表 {symvers}: {exc}")
        return 1
    if not exports:
        print(f"❌ ABI 门禁：导出表为空: {symvers}")
        return 1
    print(f"ABI 门禁 Tier 1：官方 KMI 符号清单 {len(official)} 个符号；本次导出表 {len(exports)} 个符号")

    allow = load_allowlist(allowlist_path)
    exported = set(exports)
    missing = sorted(s for s in official - exported if s not in allow)
    benign = sorted(s for s in official - exported if s in allow)
    if benign:
        print(f"allowlist 豁免缺失 {len(benign)} 个：{', '.join(benign[:10])}")
    if missing:
        print(f"❌ Tier 1 失败：官方清单中 {len(missing)} 个符号未出现在本次导出表")
        for s in missing[:30]:
            print(f"  缺失: {s}")
        print("处理原则：查明根因（配置关闭/补丁移除），确属无害才可入 allowlist。")
        return 1
    print(f"✅ Tier 1 通过：官方 {len(official)} 个符号全部在本次导出表中")

    cfg = read_config(config)
    modversions = cfg.get("CONFIG_MODVERSIONS", "未设置")
    if modversions != "y":
        print(f"❌ Tier 2 失败：CONFIG_MODVERSIONS 必须为 y，实际={modversions}；"
              "缺少 __crc_ 符号时禁止跳过或放行")
        return 1
    crcs = {name: crc for name, crc in exports.items() if crc != "00000000"}
    if not crcs:
        print("❌ Tier 2 失败：CONFIG_MODVERSIONS=y 但导出表未解析到有效 CRC")
        return 1

    # 始终保留本次构建的完整候选快照，失败时也能据此审查并更新基线。
    cand = os.path.join(ws, "baseline_crcs_candidate.txt")
    with open(cand, "w", encoding="utf-8") as fp:
        for name in sorted(crcs):
            fp.write(f"{name} {crcs[name]}\n")

    if baseline_path and os.path.exists(baseline_path):
        try:
            base = load_baseline(baseline_path)
        except (GateError, OSError) as exc:
            print(f"❌ Tier 2 基线快照无效: {exc}")
            return 1
        changed = sorted(s for s in base if s not in allow and s in crcs and crcs[s] != base[s])
        gone = sorted(s for s in base if s not in allow and s not in crcs)
        if changed or gone:
            print(f"❌ Tier 2 失败：与基线快照 {len(base)} 个符号比对，"
                  f"CRC 变化 {len(changed)} 个、缺失 {len(gone)} 个")
            for s in changed[:20]:
                print(f"  CRC 变化: {s} 基线 {base[s]} vs 本构建 {crcs[s]}")
            for s in gone[:20]:
                print(f"  缺失: {s}（基线 {base[s]}）")
            print("处理原则：CRC 变化=符号签名变化，可能导致 vendor 模块拒绝加载；"
                  "必须查明根因（新补丁改结构体/头文件），确属无害才可入 allowlist。")
            return 1
        print(f"✅ Tier 2 通过：与基线 {len(base)} 个符号 CRC 全部一致")
        return 0

    print(f"⚠️ Tier 2 未比对：未提供基线快照，已生成候选 {cand}（{len(crcs)} 个符号）。"
          "真机验证本版本通过后，将候选提交为 other_allowlist/abi_ref/baseline_crcs.txt 即启用回归比对。")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ABI/KMI 门禁（Tier 1 名单 + Tier 2 导出 CRC 基线）")
    parser.add_argument("--require-baseline", action="store_true", help="基线缺失即硬失败（CI 必须启用）")
    parser.add_argument("ws")
    parser.add_argument("allowlist", nargs="?")
    parser.add_argument("baseline", nargs="?")
    args = parser.parse_args()
    ws = args.ws
    allowlist = args.allowlist or os.path.join(ws, "..", "other_allowlist", "kmi_benign.txt")
    baseline = args.baseline or os.path.join(ws, "..", "other_allowlist", "abi_ref", "baseline_crcs.txt")
    sys.exit(main(ws, allowlist, baseline, args.require_baseline))

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ABI/KMI 门禁（第三道闸）。
Tier 1 · 官方符号清单存在性：OnePlusOSS 源码自带的 android/abi_gki_aarch64 与
  abi_gki_aarch64_oplus 是 OPLUS KMI 符号清单（[abi_symbol_list] 格式，仅名字）。
  逐一核对我们构建的 out/vmlinux 是否仍导出全部符号——vendor 模块 import 的符号
  缺失即无法加载（可能不开机/无基带/无 WiFi）。缺失项须 allowlist 且附理由，否则失败。
Tier 2 · 基线 CRC 回归：若仓库提供基线快照（other_allowlist/abi_ref/baseline_crcs.txt，
  格式「符号名 8位CRC」，取自上次真机验证通过的内核），用 nm 提取本构建 __crc_* 与
  基线比对，防补丁/配置漂移导致符号签名悄悄变化（GKI 结构体布局改动即 CRC 变化）。
  基线缺失时跳过 Tier 2 并在产物目录生成候选快照（真机验证后人工入库）。
说明：官方源未提供带 CRC 的 XML 与 extract_symbols 工具，故不宣称「官方 CRC 全量比对」。
用法: python3 abi_kmi_check.py <kernel_workspace> [allowlist] [baseline]
"""
import sys
import os
import subprocess


def read_symbol_list(path: str):
    """[abi_symbol_list] 格式：跳过注释/空行/段头，取行首符号名。"""
    syms = set()
    if not os.path.exists(path):
        return syms
    with open(path, "r", errors="replace") as fp:
        for line in fp:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("["):
                continue
            toks = line.split()
            if toks:
                syms.add(toks[0])
    return syms


def nm_defined(vmlinux: str):
    out = subprocess.run(["nm", "--defined-only", vmlinux],
                         capture_output=True, text=True, timeout=1800)
    if out.returncode != 0:
        raise RuntimeError(f"nm 失败 rc={out.returncode}")
    return out.stdout.splitlines()


def exported_names(vmlinux: str):
    names = set()
    for line in nm_defined(vmlinux):
        toks = line.split()
        if len(toks) < 3:
            continue
        typ = toks[1]
        if typ in ("T", "t", "D", "d", "R", "r", "B", "b", "W", "w",
                   "A", "a", "V", "v", "G", "g", "S", "s"):
            names.add(toks[2])
    return names


def crc_map(vmlinux: str):
    """从 __crc_* 绝对符号提取导出符号 CRC。"""
    crcs = {}
    for line in nm_defined(vmlinux):
        toks = line.split()
        if len(toks) >= 3 and toks[1] in ("A", "a") and toks[2].startswith("__crc_"):
            name = toks[2][len("__crc_"):]
            crcs[name] = toks[0][-8:].lower()
    return crcs


def load_allowlist(path: str):
    allow = set()
    if path and os.path.exists(path):
        with open(path, "r", errors="replace") as fp:
            for line in fp:
                line = line.split("#", 1)[0].strip()
                if line:
                    allow.add(line)
    return allow


def main(ws: str, allowlist_path: str, baseline_path: str) -> int:
    base = os.path.join(ws, "common", "android")
    vmlinux = os.path.join(ws, "common", "out", "vmlinux")
    if not os.path.exists(vmlinux):
        print(f"❌ ABI 门禁前置文件缺失: {vmlinux}")
        return 1

    official = set()
    for f in ("abi_gki_aarch64", "abi_gki_aarch64_oplus"):
        official |= read_symbol_list(os.path.join(base, f))
    if not official:
        print("❌ ABI 门禁：官方符号清单为空（源码分支异常？）")
        return 1
    print(f"ABI 门禁 Tier 1：官方 KMI 符号清单 {len(official)} 个符号")

    allow = load_allowlist(allowlist_path)
    built = exported_names(vmlinux)
    missing = sorted(s for s in official - built if s not in allow)
    benign = sorted(s for s in official - built if s in allow)
    if benign:
        print(f"allowlist 豁免缺失 {len(benign)} 个：{', '.join(benign[:10])}")
    if missing:
        print(f"❌ Tier 1 失败：官方清单中 {len(missing)} 个符号本构建未导出")
        for s in missing[:30]:
            print(f"  缺失: {s}")
        print("处理原则：查明根因（配置关闭/补丁移除），确属无害才可入 allowlist。")
        return 1
    print(f"✅ Tier 1 通过：官方 {len(official)} 个符号全部导出")

    crcs = crc_map(vmlinux)
    if not crcs:
        print("⚠️ Tier 2 跳过：本构建无 __crc_ 符号（CONFIG_MODVERSIONS 未生效？）")
        return 0
    if baseline_path and os.path.exists(baseline_path):
        base_crcs = {}
        with open(baseline_path, "r", errors="replace") as fp:
            for line in fp:
                line = line.split("#", 1)[0].strip()
                if line:
                    toks = line.split()
                    if len(toks) == 2:
                        base_crcs[toks[0]] = toks[1].lower()
        changed = sorted(s for s in base_crcs if s not in allow and crcs.get(s) != base_crcs[s])
        gone = sorted(s for s in base_crcs if s not in crcs and s not in allow)
        if changed or gone:
            print(f"❌ Tier 2 失败：与基线快照 {len(base_crcs)} 个符号比对，"
                  f"CRC 变化 {len(changed)} 个、缺失 {len(gone)} 个")
            for s in changed[:20]:
                print(f"  CRC 变化: {s} 基线 {base_crcs[s]} vs 本构建 {crcs[s]}")
            for s in gone[:20]:
                print(f"  消失: {s}（基线 {base_crcs[s]}）")
            print("处理原则：CRC 变化=符号签名变化，可能导致 vendor 模块拒绝加载；"
                  "必须查明根因（新补丁改结构体/头文件），确属无害才可入 allowlist。")
            return 1
        print(f"✅ Tier 2 通过：与基线 {len(base_crcs)} 个符号 CRC 全部一致")
    else:
        cand = os.path.join(ws, "baseline_crcs_candidate.txt")
        with open(cand, "w") as fp:
            for name in sorted(crcs):
                fp.write(f"{name} {crcs[name]}\n")
        print(f"⚠️ Tier 2 无基线快照，已生成候选 {cand}（{len(crcs)} 个符号）。"
              "真机验证本版本通过后，将候选提交为 other_allowlist/abi_ref/baseline_crcs.txt 即启用回归比对。")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    ws = sys.argv[1]
    allowlist = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ws, "..", "other_allowlist", "kmi_benign.txt")
    baseline = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ws, "..", "other_allowlist", "abi_ref", "baseline_crcs.txt")
    sys.exit(main(ws, allowlist, baseline))

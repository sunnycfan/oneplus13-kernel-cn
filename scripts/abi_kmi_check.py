#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ABI/KMI 符号 CRC 门禁（第三道闸）。
用官方 android/abi/extract_symbols 从构建产物 out/vmlinux 提取导出符号 CRC，
与官方 android/abi_gki_aarch64.xml 逐一比对：缺失或 CRC 不一致即失败（allowlist 豁免）。
背景：GKI 2.0 设备 vendor 模块按官方 CRC 加载，我们的配置/补丁若改动符号签名会导致
vendor 模块加载失败或无法开机——本门禁在发布前机器化拦截。
参照 Bouteillepleine kmi_check.py（abi XML vs Module.symvers）与三星仓 ABI 金丝雀思路自研实现。
用法: python3 abi_kmi_check.py <kernel_workspace> [allowlist]
"""
import sys
import os
import re
import subprocess

XML_RE = re.compile(r'<elf-symbol name="([^"]+)"[^>]*?crc="([^"]+)"')
ABI_RE = re.compile(r"^0x[0-9a-fA-F]+\s+(\S+)\s+(\S+)")  # extract_symbols 输出行


def load_abi(xml_path: str):
    syms = {}
    with open(xml_path, "r", errors="replace") as fp:
        for line in fp:
            m = XML_RE.search(line)
            if m:
                syms[m.group(1)] = m.group(2).lower()
    return syms


def extract(vmlinux: str, xml: str, extract_tool: str):
    out = subprocess.run(
        ["bash", extract_tool, "--symbol-list", xml, vmlinux],
        capture_output=True, text=True, timeout=1800,
    )
    if out.returncode != 0:
        raise RuntimeError(f"extract_symbols 失败 rc={out.returncode}: {out.stderr[-800:]}")
    syms = {}
    for line in out.stdout.splitlines():
        toks = line.strip().split()
        if not toks or not toks[0].lower().startswith("0x"):
            continue
        crc = toks[0].lower()
        # 输出格式兼容：crc [vmlinux] name [type]；名字取 vmlinux 之后的 token，否则取第二个 token
        if len(toks) >= 3 and "vmlinux" in toks[1].lower():
            name = toks[2]
        elif len(toks) >= 2:
            name = toks[1]
        else:
            continue
        syms[name] = crc
    return syms


def main(ws: str, allowlist_path: str) -> int:
    xml = os.path.join(ws, "common/android/abi_gki_aarch64.xml")
    tool = os.path.join(ws, "common/android/abi/extract_symbols")
    vmlinux = os.path.join(ws, "common/out/vmlinux")
    for p in (xml, tool, vmlinux):
        if not os.path.exists(p):
            print(f"❌ ABI 门禁前置文件缺失: {p}")
            return 1
    allow = set()
    if allowlist_path and os.path.exists(allowlist_path):
        with open(allowlist_path, "r", errors="replace") as fp:
            for line in fp:
                line = line.split("#", 1)[0].strip()
                if line:
                    allow.add(line)

    official = load_abi(xml)
    print(f"ABI 门禁：官方 XML 导出符号 {len(official)} 个，正在提取构建产物符号...")
    try:
        built = extract(vmlinux, xml, tool)
    except RuntimeError as e:
        print(f"❌ {e}")
        return 1
    print(f"构建产物提取到 {len(built)} 个导出符号。")

    missing = sorted(set(official) - set(built))
    mismatch = sorted(
        s for s in set(official) & set(built) if official[s] != built[s]
    )
    missing = [s for s in missing if s not in allow]
    mismatch = [s for s in mismatch if s not in allow]
    benign_missing = sorted(set(official) - set(built) - set(missing))
    benign_mis = sorted(s for s in (set(official) & set(built)) if official[s] != built[s] and s in allow)

    if benign_missing or benign_mis:
        print(f"allowlist 豁免: 缺失 {len(benign_missing)} 个、CRC 差异 {len(benign_mis)} 个")

    if missing or mismatch:
        print(f"❌ ABI/KMI 门禁失败：缺失 {len(missing)} 个符号、CRC 不一致 {len(mismatch)} 个")
        for s in missing[:20]:
            print(f"  缺失: {s} (官方 CRC {official[s]})")
        for s in mismatch[:20]:
            print(f"  CRC 不一致: {s} 官方 {official[s]} vs 构建 {built[s]}")
        print("处理原则：缺失/不一致符号必须查明根因——是否新补丁改动符号签名、"
              "或配置关闭了该符号；确属无害差异须写入 allowlist 并附理由。")
        return 1
    print(f"✅ ABI/KMI 门禁通过：{len(set(official) & set(built))} 个符号 CRC 与官方一致")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    ws = sys.argv[1]
    allowlist = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ws, "..", "other_allowlist", "kmi_benign.txt")
    sys.exit(main(ws, allowlist))

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 kernel_suffix 等字符串输入：拒绝控制字符（含 C1）、不可见 Unicode、组合/变体字符、
路径与 shell 保留字符、前导连字符和超长值。
用法: python3 check_unicode_format.py "<输入串>" [字段名]
"""
import sys
import unicodedata

RESERVED = '`~!@#$%^&*()[]{}|;:\'",<>?/\\ '  # shell/路径危险字符
MAX_LEN = 64


def check(text: str, field: str) -> int:
    problems = []
    if len(text) > MAX_LEN:
        problems.append(f"长度 {len(text)} 超过上限 {MAX_LEN}")
    if text.startswith("-"):
        problems.append("不能以 '-' 开头（调用处会再加 '-'）")
    for ch in text:
        cp = ord(ch)
        if cp < 32 or cp == 127 or 0x80 <= cp <= 0x9F:
            problems.append(f"U+{cp:04X}(控制字符)")
        elif unicodedata.category(ch) in ("Cf", "Co", "Cn", "Zs", "Zl", "Zp"):
            if unicodedata.category(ch) == "Zs":
                problems.append(f"U+{cp:04X}(不可见空格)")
            else:
                problems.append(f"U+{cp:04X}(类别 {unicodedata.category(ch)}，不可见/未分配)")
        elif unicodedata.category(ch).startswith("M"):
            problems.append(f"U+{cp:04X}(组合/变体字符，类别 {unicodedata.category(ch)})")
        elif ch in RESERVED:
            problems.append(f"'{ch}'(保留字符)")
    if problems:
        print(f"❌ {field} 含非法字符: {', '.join(dict.fromkeys(problems))}")
        print(f"   输入: {text!r}")
        return 1
    print(f"✅ {field} 校验通过: {text!r}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: check_unicode_format.py <输入串> [字段名]", file=sys.stderr)
        sys.exit(2)
    text = sys.argv[1]
    field = sys.argv[2] if len(sys.argv) > 2 else "kernel_suffix"
    if not text:
        print(f"✅ {field} 为空（允许）")
        sys.exit(0)
    sys.exit(check(text, field))

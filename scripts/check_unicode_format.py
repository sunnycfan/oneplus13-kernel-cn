#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 kernel_suffix 等字符串输入：拒绝控制字符、不可见 Unicode、路径保留字符。
参照 Numbersf/Action-Build 的 check_unicode_format.py 思路自研实现。
用法: python3 check_unicode_format.py "<输入串>" [字段名]
"""
import sys
import unicodedata

RESERVED = '`~!@#$%^&*()[]{}|;:\'",<>?/\\ '  # shell/路径危险字符

def check(text: str, field: str) -> int:
    problems = []
    for ch in text:
        cp = ord(ch)
        if cp < 32 or cp == 127:
            problems.append(f"U+{cp:04X}(控制字符)")
        elif unicodedata.category(ch) in ("Cf", "Co", "Cn", "Zs", "Zl", "Zp"):
            if unicodedata.category(ch) == "Zs":
                problems.append(f"U+{cp:04X}(不可见空格)")
            else:
                problems.append(f"U+{cp:04X}(类别 {unicodedata.category(ch)}，不可见/未分配)")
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

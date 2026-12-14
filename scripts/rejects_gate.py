#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补丁完整性门禁（升级版：硬失败 + 已知漂移诊断）。
铁律：任何 .rej 一律 exit 1；扫描目录不存在或遍历出错也 exit 1。
升级点：逐 .rej 指纹匹配「已知漂移模式表」，输出可操作的修复建议；
未命中已知模式 → 标记未知冲突并 dump 内容，仍硬失败。
参照 huangdihd 白名单指纹思路，但我们不做自动注入——静默等价修复必须人工审查。
用法: python3 rejects_gate.py <工作目录>
"""
import sys
import os

# 已知漂移模式表：文件名关键词 + 内容特征串 → 建议
KNOWN = [
    ("task_mmu.c.rej", "bypass_orig_flow", "SUSFS task_mmu 已知漂移：SUSFS 上游已更新对应 hunk，重新取上游同版本补丁或手工核对 3 个 hunk"),
    ("memory.c.rej", "CONFIG_KSU_SUSFS_SUS_MAP", "SUSFS memory 已知漂移：SUS_MAP 上下文变化，重新取上游同版本补丁"),
    ("namespace.c.rej", "CL_COPY_MNT_NS", "SUSFS namespace 已知漂移：CL_COPY_MNT_NS 上下文变化，重新取上游同版本补丁"),
    ("exec.c.rej", "susfs_def.h", "SUSFS exec 已知漂移：单 hunk 头文件路径变化"),
    ("portability_macros.h.rej", "zstd", "zstd portability_macros.h 已知漂移（cctv18 #38 曾永久失败）：需人工重新适配 hunk 3"),
]


def main(root: str) -> int:
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        print(f"❌ 补丁完整性门禁：扫描目录不存在: {root}")
        return 1

    rejs = []
    walk_errors = []

    def onerror(err):
        walk_errors.append(err)

    for dirpath, dirnames, files in os.walk(root, onerror=onerror):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for f in files:
            if f.endswith(".rej"):
                rejs.append(os.path.join(dirpath, f))

    if walk_errors:
        print(f"❌ 补丁完整性门禁：遍历工作目录出错 {len(walk_errors)} 次，拒绝放行")
        for err in walk_errors[:10]:
            print(f"   {err}")
        return 1

    if not rejs:
        print("✅ 补丁完整性检查通过：无 .rej 残留")
        return 0

    print(f"❌ 发现 {len(rejs)} 个补丁拒绝文件（静默失败，硬性拦截）：")
    for path in sorted(rejs):
        name = os.path.basename(path)
        try:
            with open(path, "r", errors="replace") as fp:
                content = fp.read(2000)
        except OSError:
            content = ""
        matched = None
        for fname_kw, feat, advice in KNOWN:
            if fname_kw.lower() in name.lower() and feat in content:
                matched = advice
                break
        if matched:
            print(f"  ⚠️ 已知漂移模式: {name}\n     修复建议: {matched}")
        else:
            print(f"  ❗ 未知冲突: {name}\n     内容预览:\n{content[:600]}")
        print(f"    路径: {path}")
    print("处理原则：任何 .rej 都阻断发布（杜绝静默失败），修复后重跑构建。")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "kernel_workspace"))

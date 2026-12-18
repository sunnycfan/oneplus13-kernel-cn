#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""控制仓一致性自检（每次构建前运行，零第三方依赖）。

只验证本仓的固定契约，不替代 GitHub Actions 的 YAML 解析：
- Actions 全部固定到完整提交 SHA；禁止分支级 raw 下载/管道执行第三方脚本。
- 三条工作流共享的安全常量、超时/并发、内核源码锁定、ABI 强制基线必须一致。
- 本地二进制与 ABI 基线的内容摘要必须匹配记录值。
- README/说明不得保留已废弃的日期、地址或配置名称。
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF_DIR = ROOT / ".github" / "workflows"
WORKFLOWS = sorted(WF_DIR.glob("fastbuild_6.6.118_*.yml"))
EXPECTED_WORKFLOWS = {
    "fastbuild_6.6.118_cn.yml",
    "fastbuild_6.6.118_finasu.yml",
    "fastbuild_6.6.118_nova.yml",
}
NOVA_REPO = "git.nya.shirkneko.top:20003/shirkneko/SukiSU"
SHARED_CONSTANTS = (
    "CLANG_SHA256",
    "BUILD_TOOLS_SHA256",
    "ANYKERNEL3_COMMIT",
    "BBG_COMMIT",
    "BBG_SETUP_SHA256",
    "KERNEL_SRC_REPO",
    "KERNEL_SRC_BRANCH",
)
FILE_HASHES = {
    "lib/ccache-x86-64": "40ecaea37903393fde418ad46fb8668546a04d6ed3b949059cbd4f1a1c148939",
    "lib/libfakestat.so": "48453b71186dcd4b596905b990a37453b4b428bf2ab7f4f9e809a405a8be567b",
    "lib/libfaketimeMT.so": "edc6c5afefdaf1404c1df91d8cc6b8193b738bcb1f1678752ddfb93b29d7cc95",
    "other_allowlist/abi_ref/baseline_crcs.txt": "71e7d0d5bb55b98c5673ef0d982fdaa6fa69a1f093f3c288386b3551834dcc94",
}


def const_value(text, key):
    m = re.search(rf"^\s*{re.escape(key)}:\s*['\"]?([^'\"\s#]+)['\"]?\s*$", text, re.M)
    return m.group(1) if m else None


def main():
    errors = []

    def need(cond, msg):
        if not cond:
            errors.append(msg)

    need({p.name for p in WORKFLOWS} == EXPECTED_WORKFLOWS,
         f"工作流集合不符: {[p.name for p in WORKFLOWS]}")
    shared_values = {k: {} for k in SHARED_CONSTANTS}

    for path in WORKFLOWS:
        name = path.name
        text = path.read_text(encoding="utf-8")
        # 所有 action 必须固定到 40 位提交 SHA
        for m in re.finditer(r"^\s*(?:-\s*)?uses:\s*(\S+)", text, re.M):
            ref = m.group(1)
            need(re.match(r"^[^\s@]+@[0-9a-f]{40}$", ref) is not None,
                 f"{name}: action 未固定完整 SHA: {ref}")
        need("concurrency:\n  group:" in text and "cancel-in-progress: false" in text,
             f"{name}: 缺少顶栏 concurrency")
        need("timeout-minutes: 180" in text and "timeout-minutes: 20" in text,
             f"{name}: 缺少 build/release 超时")
        need("publish:" in text and "inputs.publish" in text and
             "github.ref == 'refs/heads/main'" in text,
             f"{name}: 缺少 publish 发布开关或 main 分支发布限制")
        need("check_not_enabled()" in text and
             "check CONFIG_BPF_STREAM_PARSER n" in text and
             text.count("check_not_enabled CONFIG_") >= 4,
             f"{name}: 配置断言缺少关闭分支覆盖或未无条件断言 BPF_STREAM_PARSER")
        if name.endswith("_cn.yml"):
            need("BUILD_LINE: bakasu" in text and "ksu_type:" not in text,
                 f"{name}: 主线必须固定为 bakasu，且不得保留多余的 ksu_type 表单输入")
        need("python3 scripts/repo_audit.py" in text and
             "python3 -m unittest discover -s tests -v" in text,
             f"{name}: 缺少CI自检步骤")
        need(text.count("actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09") >= 2,
             f"{name}: build/release 必须检出锁定提交")
        need("id: source_ref" in text and "kernel_src_sha:" in text and "kernel_src_date:" in text,
             f"{name}: 缺少内核源码提交锁定输出")
        need('https://github.com/${KERNEL_SRC_REPO}/archive/${KERNEL_SRC_SHA}.zip' in text,
             f"{name}: 内核源码未按锁定 SHA 下载")
        need('echo "${CLANG_SHA256}  clang.zip" | sha256sum -c -' in text,
             f"{name}: clang 下载缺少 SHA-256 校验")
        need('echo "${BUILD_TOOLS_SHA256}  build-tools.zip" | sha256sum -c -' in text,
             f"{name}: build-tools 下载缺少 SHA-256 校验")
        need("check CONFIG_MODVERSIONS y" in text,
             f"{name}: 配置断言缺少 CONFIG_MODVERSIONS=y")
        need('abi_kmi_check.py" --require-baseline' in text,
             f"{name}: ABI 门禁未强制基线")
        need("actions/checkout@" in text and "persist-credentials: false" in text,
             f"{name}: checkout 未禁用凭据持久化")
        need("chmod 777" not in text, f"{name}: 残留 chmod 777")
        need("raw/refs/heads/$GITHUB_REF_NAME" not in text,
             f"{name}: 残留按分支拉取控制仓文件的 raw 链接")
        need("curl -fsSL" not in text or "| bash" not in text,
             f"{name}: 残留 curl 管道执行")
        need(not re.search(r"\bcurl\b[^\n]*\|\s*(?:bash|sh)\b", text),
             f"{name}: 残留 curl | shell")
        need(not re.search(r"\bwget\b[^\n]*\|\s*(?:bash|sh)\b", text),
             f"{name}: 残留 wget | shell")
        need("git clone --depth=1 https://github.com/$GITHUB_REPOSITORY" not in text,
             f"{name}: 仍按分支克隆控制仓")
        need('git -C AnyKernel3 checkout -q "${ANYKERNEL3_COMMIT}"' in text,
             f"{name}: AnyKernel3 未固定提交")
        need('git -C Baseband-guard checkout -q "${BBG_COMMIT}"' in text and
             'echo "${BBG_SETUP_SHA256}  /tmp/bbg-setup.sh" | sha256sum -c -' in text,
             f"{name}: Baseband-guard 未锁定提交/校验安装脚本")
        need('test "$(git -C Baseband-guard rev-parse HEAD)" = "${BBG_COMMIT}"' in text,
             f"{name}: Baseband-guard 未回读提交")
        need("ccache.conf" in text and
             "sed -i '/^[[:space:]]*sloppiness[[:space:]]*=/d'" in text,
             f"{name}: ccache.conf 仍可能重复追加")
        need('"2025-05-25 13:00:00"' in text and '"2025-05-25 12:00:00"*' in text,
             f"{name}: wrapper 时间劫持断言缺失")
        need("2026-07-22" not in text,
             f"{name}: Release notes 仍硬编码源码日期")
        need("needs.build.outputs.kernel_src_sha" in text and
             "needs.build.outputs.kernel_src_date" in text,
             f"{name}: Release notes 未引用锁定的源码提交/日期")
        need("needs.build.outputs.ksucommit" in text,
             f"{name}: Release notes/校验未引用 KSU 提交")
        need("scripts/verify_manager_release.py" in text and "管理器版本对齐门禁" in text,
             f"{name}: 缺少发布前管理器版本对齐门禁")
        need("GH_TOKEN: ${{ github.token }}" in text,
             f"{name}: 管理器门禁未注入 GitHub API 凭据（会触发匿名限流）")
        for key in SHARED_CONSTANTS:
            val = const_value(text, key)
            need(val is not None, f"{name}: 缺少常量 {key}")
            if val:
                shared_values[key][name] = val
        if name.endswith("_cn.yml"):
            need(const_value(text, "BAKASU_SETUP_SHA256") is not None,
                 f"{name}: 缺少 BakaSU setup.sh 校验值")
            need('https://raw.githubusercontent.com/Baka-SU/BakaSU/${BAKASU_COMMIT}/kernel/setup.sh' in text,
                 f"{name}: BakaSU setup.sh 未按锁定提交获取")
            need('test "$(git -C KernelSU rev-parse HEAD)" = "$BAKASU_COMMIT"' not in text or
                 'ACTUAL_COMMIT="$(git rev-parse HEAD)"' in text,
                 f"{name}: BakaSU 检出未回读校验")
            need('[[ "$ACTUAL_COMMIT" != "$BAKASU_COMMIT" ]]' in text,
                 f"{name}: BakaSU 检出提交比较缺失")
        if name.endswith("_finasu.yml"):
            need(const_value(text, "FINASU_COMMIT") is not None,
                 f"{name}: 缺少 FinaSU tag 锁定提交")
            need('[[ "$ACTUAL_COMMIT" != "$FINASU_COMMIT" ]]' in text,
                 f"{name}: FinaSU tag 提交回读校验缺失")
        if name.endswith("_nova.yml"):
            urls = re.findall(r'^\s*SUKISU_URL=(.*)$', text, re.M)
            need(urls == [f'"https://{NOVA_REPO}.git"'],
                 f"{name}: Nova Forgejo 主仓地址不符或重复")
            need('git ls-remote "$SUKISU_URL" refs/heads/main' in text and
                 'git clone -q "$SUKISU_URL" KernelSU' in text and
                 '[[ "$ACTUAL_COMMIT" != "$SUKISU_COMMIT" ]]' in text,
                 f"{name}: Nova 主仓 main 解析、完整克隆或提交回读缺失")
            need((ROOT / "scripts/pin_nova_version.py").is_file() and
                 'scripts/pin_nova_version.py" "$ACTUAL_COMMIT"' in text and
                 '[[ "$KSUVER" != "$NOVA_EXPECTED_VER" ]]' in text,
                 f"{name}: Nova 版本码未绑定锁定提交或缺少 Image 对照")
            need('grep -a -m1 -oE' in text and 'KSUVER="${KSUVER##* }"' in text,
                 f"{name}: Nova 版本码提取仍不安全")
        for ln, line in enumerate(text.splitlines(), 1):
            if re.match(r"^\s*(?:sudo\s+)?(?:curl|wget)\b", line):
                # 允许的外部下载必须要么是变量锁定 URL（自带后续 SHA/提交回读），
                # 要么是固定版本且紧跟 sha256sum -c 的工具/模块包。
                if "aria2c" in line:
                    continue
                allowed = (
                    "/releases/download/0.13.5-2/" in line
                    or "/releases/download/build-141/" in line
                    or "/releases/download/LLVM-Clang18-r510928/" in line
                    or ("${BAKASU_COMMIT}" in line or "${BBG_COMMIT}" in line)
                    or "sunnycfan/sm8750-toolchain/releases/download" in line
                )
                need(allowed, f"{name}:{ln}: 未纳入锁定规则的下载: {line.strip()[:160]}")
                if "raw.githubusercontent.com" in line and not ("${" in line):
                    need(False, f"{name}:{ln}: 第三方脚本 URL 未固定提交")

    for key, vals in shared_values.items():
        need(len(set(vals.values())) == 1,
             f"三条工作流常量 {key} 不一致: {vals}")

    for rel, expected in FILE_HASHES.items():
        p = ROOT / rel
        need(p.is_file(), f"缺少受控文件: {rel}")
        if p.is_file():
            got = hashlib.sha256(p.read_bytes()).hexdigest()
            need(got == expected, f"{rel} 摘要变化（需人工复核后更新 repo_audit）: {got}")

    # 脚本/说明契约
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    need("2026-07-22" not in readme, "README 仍含旧的内核源码硬编码日期")
    need(f"官方 Forgejo `{NOVA_REPO}`" in readme, "README 的 Nova Forgejo 主仓地址或端口不符")
    need("CONFIG_KSU_HOOK_SUSFS_INLINE" in readme, "README 缺少带 CONFIG_ 前缀的内联后端配置名")
    need("各表单只含适配参数" not in readme, "README 仍有不准确的表单描述")
    need("不依赖任何第三方构建项目" not in readme, "README 仍有绝对化第三方依赖表述")
    need("MODVERSIONS 关闭" in readme, "README 未说明 MODVERSIONS 关闭时硬失败")
    need("与官方 CRC 完全一致" not in (ROOT / "other_allowlist/kmi_benign.txt").read_text(encoding="utf-8"),
         "kmi_benign.txt 仍错误宣称官方 CRC")

    if errors:
        print("❌ 仓库一致性自检失败:")
        for err in errors:
            print("  - " + err)
        return 1
    print(f"✅ 仓库一致性自检通过：{len(WORKFLOWS)} 条工作流、{len(FILE_HASHES)} 个受控文件摘要一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())

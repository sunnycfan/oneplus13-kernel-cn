#!/usr/bin/env python3
"""在已检出的 Nova 仓库根目录运行，固定 Kbuild 输入并输出预期版本码。"""
import re
import subprocess
import sys
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def pin(commit):
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or git("rev-parse", "HEAD") != commit:
        raise ValueError("检出提交与锁定提交不符")
    if git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("版本码要求完整 Git 历史")
    count = int(git("rev-list", "--count", commit))
    if count < 1:
        raise ValueError("提交计数无效")

    path = Path("kernel/Kbuild")
    if path.resolve() != Path.cwd() / path:
        raise ValueError("Kbuild 路径不允许符号链接")
    text = path.read_text(encoding="utf-8")

    def assignment(key):
        lines = re.findall(rf"^[ \t]*{key}[ \t]*[:+?]?=.*$", text, re.M)
        if len(lines) != 1 or ":=" not in lines[0]:
            raise ValueError(f"Kbuild 的 {key} 定义缺失、重复或格式改变")
        return lines[0]

    def number(key):
        value = assignment(key).split(":=", 1)[1].strip()
        if not re.fullmatch(r"-?[0-9]+", value):
            raise ValueError(f"Kbuild 的 {key} 不是整数")
        return int(value)

    expected = number("VERSION_BASE") + count + number("VERSION_OFFSET")
    if expected < 30000 or "$(VERSION_BASE) + $(LOCAL_COUNT) + $(VERSION_OFFSET)" not in assignment("KSU_VERSION"):
        raise ValueError("Nova 版本码或公式异常，请复核上游 Kbuild")
    if "$(RELEASE_COMMITS)" not in assignment("LOCAL_COUNT"):
        raise ValueError("Nova 提交计数来源已改变")
    # 固定计数，不读滚动分支；清空在线版本标签，让官方逻辑选取本地可达的版本标签。
    for key, value in (("RELEASE_COMMITS", str(count)), ("KSU_RELEASE_VER", "")):
        line = assignment(key)
        if "$(CURL_BIN)" not in line or line.rstrip().endswith("\\"):
            raise ValueError(f"Kbuild 的 {key} 网络查询格式改变")
        text = re.sub(rf"^{re.escape(line)}$", f"{key} := {value}".rstrip(), text, flags=re.M)
    path.write_text(text, encoding="utf-8")
    return expected


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法：pin_nova_version.py <锁定提交 SHA>")
    try:
        print(pin(sys.argv[1]))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Nova 版本码锁定失败：{exc}")

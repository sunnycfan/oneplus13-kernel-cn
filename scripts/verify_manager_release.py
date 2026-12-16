#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布前核验：上游已存在与本次 KSU 版本码/提交一致的管理器产物。

- BakaSU：查找同一提交的成功 Build Manager 运行及未过期的 Manager-release 工件。
  版本码由上游同一提交的构建公式决定，同一提交的 Manager-release 即对应本次版本码。
- SukiSU-Nova：读取 Codeberg 的 manager-ci 发布，核对标题版本码与正文提交。
- FinaSU：读取固定 tag 的 Release，核对存在 `<tag>` 且含版本码的 manager APK 资产。

任何一项查不到或不一致即 exit 1，禁止发布“管理器尚未对齐”的内核包。
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

BAKASU_REPO = "Baka-SU/BakaSU"
BAKASU_WORKFLOW = "build-manager.yml"
NOVA_RELEASE_URL = "https://codeberg.org/api/v1/repos/zako_nya/SukiSU/releases/tags/manager-ci"
FINASU_REPO = "LyraVoid/FinaSU"


class CheckError(Exception):
    pass


def http_json(url, token=None):
    headers = {"Accept": "application/json", "User-Agent": "oneplus13-kernel-cn-manager-check"}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as resp:
            return json.load(resp)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise CheckError(f"请求失败 {url}: {exc}")


def check_bakasu(ksu_ver, ksu_commit, token=None):
    base = f"https://api.github.com/repos/{BAKASU_REPO}"
    data = http_json(f"{base}/actions/workflows/{BAKASU_WORKFLOW}/runs"
                     f"?head_sha={ksu_commit}&status=success&per_page=20", token)
    runs = [r for r in data.get("workflow_runs", [])
            if r.get("head_sha") == ksu_commit and r.get("conclusion") == "success"]
    if not runs:
        raise CheckError(f"BakaSU 提交 {ksu_commit[:12]} 尚无成功的 Build Manager 运行")
    art = None
    for run in runs:
        arts = http_json(f"{base}/actions/runs/{run['id']}/artifacts", token)
        for candidate in arts.get("artifacts", []):
            if candidate.get("name") == "Manager-release" and not candidate.get("expired"):
                art = candidate
                break
        if art:
            break
    if not art:
        raise CheckError(f"BakaSU 提交 {ksu_commit[:12]} 没有未过期的 Manager-release 工件")
    # 版本码由上游 build-manager.yml 按同一提交计算；工件存在即证明该提交已有可下载管理器。
    print(f"✅ BakaSU 管理器构建对齐：提交 {ksu_commit[:12]}，"
          f"同一提交 Manager-release 工件存在（对应版本码 {ksu_ver}）")


def check_nova(ksu_ver, ksu_commit):
    data = http_json(NOVA_RELEASE_URL)
    name = data.get("name", "")
    body = data.get("body", "")
    if f"({ksu_ver})" not in name:
        raise CheckError(f"Codeberg manager-ci 版本未对齐：期望 {ksu_ver}，实际标题 {name!r}")
    if ksu_commit not in body:
        raise CheckError(f"Codeberg manager-ci 提交未对齐：期望 {ksu_commit}，正文未包含该提交")
    print(f"✅ SukiSU-Nova 管理器对齐：{name}，提交 {ksu_commit[:12]}")


def check_finasu(ksu_ver, tag, token=None):
    url = f"https://api.github.com/repos/{FINASU_REPO}/releases/tags/{tag}"
    data = http_json(url, token)
    assets = [a.get("name", "") for a in data.get("assets", [])]
    matched = [n for n in assets if f"_{ksu_ver}-" in n and n.endswith("-release.apk")]
    if not matched:
        raise CheckError(f"FinaSU {tag} Release 未找到版本码 {ksu_ver} 的 release APK；现有资产: {assets[:8]}")
    print(f"✅ FinaSU 管理器对齐：tag {tag}，资产 {matched[0]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--line", choices=("bakasu", "nova", "finasu"), required=True)
    ap.add_argument("--ksu-ver", required=True)
    ap.add_argument("--ksu-commit", required=True)
    ap.add_argument("--finasu-tag")
    args = ap.parse_args()
    if not re.fullmatch(r"[0-9]+", args.ksu_ver):
        print(f"❌ 管理器对齐门禁：KSU 版本码非数字: {args.ksu_ver!r}")
        return 1
    if not re.fullmatch(r"[0-9a-f]{40}", args.ksu_commit):
        print(f"❌ 管理器对齐门禁：KSU 提交非 40 位 SHA: {args.ksu_commit!r}")
        return 1
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    try:
        if args.line == "bakasu":
            check_bakasu(args.ksu_ver, args.ksu_commit, token)
        elif args.line == "nova":
            check_nova(args.ksu_ver, args.ksu_commit)
        else:
            if not args.finasu_tag:
                raise CheckError("需要 --finasu-tag")
            check_finasu(args.ksu_ver, args.finasu_tag, token)
    except CheckError as exc:
        print(f"❌ 管理器对齐门禁失败: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

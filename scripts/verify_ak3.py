#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AK3 成品回读校验（打包后、发布前）。
检查 ZIP 完整性、必需成员、anykernel.sh 的分区/机型/版本保护、
Image 的 ARM64 头与内核版本串、ZIP 注释的 Run/Commit/Kernel/KSU 字段，
以及 KPN 模块包与 SUSFS 版本声明。任何不一致即 exit 1。
用法示例:
  python3 verify_ak3.py AnyKernel3.zip --kernel-ver 6.6.118-... \
    --branch BakaSU --ksu-ver 35308 --run-id 123 --commit <sha> \
    --ksu-commit <ksu-sha> --kernel-src-sha <kernel-src-sha> --kpn required --require-susfs \
    --device PJZ110 --device OP5D0DL1 --android 17
"""
import argparse
import hashlib
import io
import re
import sys
import zipfile

REQUIRED_MEMBERS = (
    "anykernel.sh",
    "Image",
    "tools/ak3-core.sh",
    "tools/magiskboot",
    "META-INF/com/google/android/update-binary",
)


def fail(msg):
    print(f"❌ AK3 成品校验失败: {msg}")
    return 1


def parse_anykernel(text):
    props = {}
    for line in text.splitlines():
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            key, val = line.split("=", 1)
            props[key.strip()] = val.strip()
    return props


def parse_comment(comment):
    fields = {}
    for line in re.split(r"[\r\n]+", comment):
        if ":" in line:
            key, val = line.split(":", 1)
            fields[key.strip()] = val.strip()
    return fields


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("--kernel-ver", required=True)
    ap.add_argument("--branch", required=True)
    ap.add_argument("--ksu-ver", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--ksu-commit", required=True)
    ap.add_argument("--kernel-src-sha", required=True)
    ap.add_argument("--kpn", choices=("required", "forbidden"), default="forbidden")
    ap.add_argument("--require-susfs", action="store_true")
    ap.add_argument("--device", action="append", default=[])
    ap.add_argument("--android")
    args = ap.parse_args(argv)

    try:
        with open(args.zip, "rb") as fp:
            data = fp.read()
    except OSError as exc:
        return fail(f"无法读取 {args.zip}: {exc}")
    sha = hashlib.sha256(data).hexdigest()
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return fail("不是有效 ZIP")
    names = zf.namelist()
    if len(names) != len(set(names)):
        return fail("ZIP 存在重复成员名")
    bad = zf.testzip()
    if bad is not None:
        return fail(f"ZIP 成员 CRC 校验失败: {bad}")
    for member in REQUIRED_MEMBERS:
        if member not in names:
            return fail(f"缺少必需成员: {member}")

    try:
        anykernel = zf.read("anykernel.sh").decode("utf-8", errors="replace")
        image = zf.read("Image")
    except KeyError as exc:
        return fail(f"读取成员失败: {exc}")
    if len(image) < 0x40:
        return fail("Image 过短")
    if image[0x38:0x3c] != b"ARM\x64":
        return fail("Image 缺少 ARM64 头标识 (ARM\\x64)")
    ver_marker = ("Linux version " + args.kernel_ver).encode()
    if ver_marker not in image:
        return fail(f"Image 内未找到内核版本串: Linux version {args.kernel_ver}")
    if len(image) > 128 * 1024 * 1024:
        return fail("Image 尺寸异常（超过 128 MiB）")

    props = parse_anykernel(anykernel)
    if props.get("BLOCK") != "boot":
        return fail(f"anykernel.sh BLOCK 非 boot: {props.get('BLOCK')!r}")
    if props.get("IS_SLOT_DEVICE") not in ("auto", "1"):
        return fail(f"anykernel.sh IS_SLOT_DEVICE 异常: {props.get('IS_SLOT_DEVICE')!r}")
    if props.get("do.devicecheck") != "1":
        return fail(f"anykernel.sh do.devicecheck 未开启: {props.get('do.devicecheck')!r}")
    device_names = []
    for i in range(1, 6):
        v = props.get(f"device.name{i}", "")
        if v:
            device_names.append(v)
    for dev in args.device:
        if dev not in device_names:
            return fail(f"anykernel.sh 未包含设备名 {dev}（当前 {device_names}）")
    if args.android:
        supported = props.get("supported.versions", "")
        versions = [x.strip() for x in re.split(r"[;, ]+", supported) if x.strip()]
        if args.android not in versions:
            return fail(f"anykernel.sh supported.versions 未包含 {args.android}: {supported!r}")

    comment = zf.comment.decode("utf-8", errors="replace")
    fields = parse_comment(comment)
    checks = {
        "Run ID": args.run_id,
        "Commit": args.commit,
        "Kernel Ver": args.kernel_ver,
        "KSU Branch": args.branch,
        "KSU Commit": args.ksu_commit,
        "Kernel Src": args.kernel_src_sha,
    }
    for key, expected in checks.items():
        if fields.get(key) != expected:
            return fail(f"ZIP 注释 {key} 不符: 期望 {expected!r} 实际 {fields.get(key)!r}")
    ksu_field = fields.get("KSU Ver", "")
    if not re.search(r"(?<!\d)" + re.escape(args.ksu_ver) + r"(?!\d)", ksu_field):
        return fail(f"ZIP 注释 KSU Ver 未含版本码 {args.ksu_ver}: {ksu_field!r}")

    if args.require_susfs:
        susfs = fields.get("SUSFS Ver", "")
        if not susfs or susfs.startswith("N/A") or not re.search(r"v?\d+(?:\.\d+)+", susfs):
            return fail(f"开启 SUSFS 但 ZIP 注释缺少有效 SUSFS 版本: {susfs!r}")

    if args.kpn == "required":
        if "kpn.zip" not in names:
            return fail("KPM 开启但 ZIP 顶层缺少 kpn.zip")
        try:
            kz = zipfile.ZipFile(io.BytesIO(zf.read("kpn.zip")))
        except zipfile.BadZipFile:
            return fail("kpn.zip 无法解压")
        if kz.testzip() is not None or not kz.namelist():
            return fail("kpn.zip 校验失败或为空")
    else:
        if "kpn.zip" in names:
            return fail("本线不应包含顶层 kpn.zip")

    print(f"✅ AK3 成品校验通过: {args.zip}")
    print(f"   SHA256: {sha}")
    print(f"   大小: {len(data)} bytes；Image: {len(image)} bytes")
    print(f"   Kernel: {args.kernel_ver}；KSU: {args.branch} {args.ksu_ver}")
    print(f"   机型保护: {device_names}；Android: {props.get('supported.versions', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

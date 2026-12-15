#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ABI/KMI、Unicode 输入、.rej 与 AK3 成品门禁的负向/正向回归测试。"""
import io
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def run_script(name, args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )


class AbiGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name) / "ws"
        common = self.ws / "common"
        (common / "out").mkdir(parents=True)
        (common / "android").mkdir()
        (common / "out" / "vmlinux").write_bytes(b"ELF")
        (common / "out" / ".config").write_text("CONFIG_MODVERSIONS=y\n")
        (common / "android" / "abi_gki_aarch64").write_text("[abi_symbol_list]\nfoo\n")
        (common / "android" / "abi_gki_aarch64_oplus").write_text("[abi_symbol_list]\nbar\n")
        (common / "out" / "vmlinux.symvers").write_text(
            "0x11111111\tfoo\tvmlinux\tEXPORT_SYMBOL\n"
            "0x22222222\tbar\tvmlinux\tEXPORT_SYMBOL_GPL\n"
        )
        self.allow = Path(self.tmp.name) / "allow.txt"
        self.allow.write_text("# empty\n")
        self.base = Path(self.tmp.name) / "base.txt"
        self.base.write_text("foo 11111111\nbar 22222222\n")

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, *extra):
        return run_script("abi_kmi_check.py",
                          ["--require-baseline", str(self.ws), str(self.allow), str(self.base), *extra])

    def test_exact_baseline_passes(self):
        r = self.call()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Tier 2 通过", r.stdout)

    def test_modversions_disabled_hard_fails(self):
        (self.ws / "common" / "out" / ".config").write_text("CONFIG_MODVERSIONS=n\n")
        r = self.call()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("CONFIG_MODVERSIONS 必须为 y", r.stdout)

    def test_require_baseline_missing_hard_fails(self):
        self.base.unlink()
        r = self.call()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("基线快照但文件缺失", r.stdout)

    def test_crc_change_fails(self):
        self.base.write_text("foo 33333333\nbar 22222222\n")
        r = self.call()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("CRC 变化 1", r.stdout)

    def test_missing_official_symbol_fails(self):
        (self.ws / "common" / "android" / "abi_gki_aarch64").write_text("foo\nbaz\n")
        r = self.call()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("baz", r.stdout)

    def test_duplicate_symvers_fails(self):
        (self.ws / "common" / "out" / "vmlinux.symvers").write_text(
            "0x11111111\tfoo\tvmlinux\tEXPORT_SYMBOL\n"
            "0x11111111\tfoo\tvmlinux\tEXPORT_SYMBOL\n"
        )
        r = self.call()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("导出符号重复", r.stdout)


class SmallGateTests(unittest.TestCase):
    def test_unicode_rejects_controls_and_allows_plain(self):
        ok = run_script("check_unicode_format.py", ["android15-8_good"])
        self.assertEqual(ok.returncode, 0, ok.stdout)
        bad = run_script("check_unicode_format.py", ["bad\u0085suffix"])
        self.assertNotEqual(bad.returncode, 0, bad.stdout)

    def test_rejects_gate(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertEqual(run_script("rejects_gate.py", [str(root)]).returncode, 0)
            (root / "x.rej").write_text("conflict")
            r = run_script("rejects_gate.py", [str(root)])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("x.rej", r.stdout)
        self.assertNotEqual(run_script("rejects_gate.py", ["/no/such/dir"]).returncode, 0)


class VerifyAk3Tests(unittest.TestCase):
    def make_zip(self, path, commit="a" * 40, ksu_commit="b" * 40, src_commit="c" * 40):
        anykernel = """BLOCK=boot
IS_SLOT_DEVICE=auto
do.devicecheck=1
device.name1=PJZ110
device.name2=OP5D0DL1
supported.versions=17
"""
        image = bytearray(0x40)
        image[0x38:0x3c] = b"ARM\x64"
        image += b"Linux version 6.6.118-test (builder@host) #1 SMP PREEMPT"
        comment = (f"Run ID: 42\nCommit: {commit}\nKernel Ver: 6.6.118-test\n"
                   f"KSU Branch: BakaSU\nKSU Ver: 35308\nKSU Commit: {ksu_commit}\n"
                   f"Kernel Src: {src_commit}\n")
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("anykernel.sh", anykernel)
            zf.writestr("Image", bytes(image))
            zf.writestr("tools/ak3-core.sh", "#!/bin/sh\n")
            zf.writestr("tools/magiskboot", "bin")
            zf.writestr("META-INF/com/google/android/update-binary", "bin")
            zf.comment = comment.encode()

    def args(self, path, commit="a" * 40, ksu_commit="b" * 40, src_commit="c" * 40):
        return [str(path), "--kernel-ver", "6.6.118-test", "--branch", "BakaSU",
                "--ksu-ver", "35308", "--run-id", "42", "--commit", commit,
                "--ksu-commit", ksu_commit, "--kernel-src-sha", src_commit,
                "--kpn", "forbidden",
                "--device", "PJZ110", "--device", "OP5D0DL1", "--android", "17"]

    def test_valid_zip_passes_and_wrong_commit_fails(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ak3.zip"
            self.make_zip(p)
            ok = run_script("verify_ak3.py", self.args(p))
            self.assertEqual(ok.returncode, 0, ok.stdout)
            bad = run_script("verify_ak3.py", self.args(p, ksu_commit="d" * 40))
            self.assertNotEqual(bad.returncode, 0, bad.stdout)
            self.assertIn("KSU Commit", bad.stdout)
            bad_src = run_script("verify_ak3.py", self.args(p, src_commit="e" * 40))
            self.assertNotEqual(bad_src.returncode, 0, bad_src.stdout)
            self.assertIn("Kernel Src", bad_src.stdout)


class ManagerGateTests(unittest.TestCase):
    def test_rejects_malformed_inputs(self):
        r = run_script("verify_manager_release.py", [
            "--line", "finasu", "--ksu-ver", "not-a-number",
            "--ksu-commit", "b" * 40, "--finasu-tag", "v2.0.4"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("版本码非数字", r.stdout)


class RepoAuditTest(unittest.TestCase):
    def test_repo_audit(self):
        r = run_script("repo_audit.py", [])
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()

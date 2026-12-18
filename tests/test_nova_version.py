"""Nova：锁定提交而非移动的 main，拒绝上游版本规则静默失效。"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/pin_nova_version.py"
KBUILD = """VERSION_BASE := 30000
VERSION_OFFSET := 996
KSU_RELEASE_VER := $(shell $(CURL_BIN) -s "$(RELEASE_API_BASE)/releases/latest")
RELEASE_COMMITS := $(shell $(CURL_BIN) -s "$(RELEASE_API_BASE)/commits?sha=$(REPO_BRANCH)&limit=1")
LOCAL_COUNT := $(if $(RELEASE_COMMITS),$(RELEASE_COMMITS),$(git_commit_count))
KSU_VERSION := $(if $(LOCAL_COUNT),$(shell expr $(VERSION_BASE) + $(LOCAL_COUNT) + $(VERSION_OFFSET)),$(VERSION_BASE))
"""


class NovaVersionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "kernel/Kbuild"
        self.file.parent.mkdir()
        self.file.write_text(KBUILD)
        self.git("init", "-q", "-b", "main")
        self.git("add", "kernel/Kbuild")
        for msg in ("locked", "newer"):
            self.git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                     "commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", msg)
        self.git("checkout", "-q", "--detach", "HEAD^")
        self.sha = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def pin(self, commit):
        self.assertTrue(SCRIPT.is_file(), "Nova 提交锁定工具缺失")
        return subprocess.run([sys.executable, str(SCRIPT), commit], cwd=self.root,
                              capture_output=True, text=True)

    def test_locked_count_not_branch_tip(self):
        for offset in (996, 1001):
            self.file.write_text(KBUILD.replace("996", str(offset)))
            result = self.pin(self.sha)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(30000 + 1 + offset))
            self.assertNotIn("$(CURL_BIN)", self.file.read_text())
            version = subprocess.check_output(
                ["make", "-s", "-f", "kernel/Kbuild", "-f", "-", "version"],
                cwd=self.root, input='version:\n\t@echo "$(KSU_VERSION)"\n', text=True)
            self.assertEqual(version.strip(), result.stdout.strip())

    def test_unexpected_kbuild_rejected_without_writing(self):
        for bad in (KBUILD.replace("KSU_RELEASE_VER", "OTHER"),
                    KBUILD.replace("RELEASE_COMMITS", "OTHER"),
                    KBUILD + "RELEASE_COMMITS := 9\n",
                    KBUILD.replace("996", "unknown"),
                    KBUILD.replace("+ $(VERSION_OFFSET)", "- $(VERSION_OFFSET)")):
            with self.subTest(bad=bad):
                self.file.write_text(bad)
                self.assertNotEqual(self.pin(self.sha).returncode, 0)
                self.assertEqual(self.file.read_text(), bad)

    def test_wrong_commit_and_incomplete_history(self):
        self.assertNotEqual(self.pin(self.git("rev-parse", "main")).returncode, 0)
        self.git("checkout", "-q", "main")
        tip = self.git("rev-parse", "HEAD")
        (self.root / ".git/shallow").write_text(tip + "\n")
        self.assertNotEqual(self.pin(tip).returncode, 0)
        self.assertEqual(self.file.read_text(), KBUILD)

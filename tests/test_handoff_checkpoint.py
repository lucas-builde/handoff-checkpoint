import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "handoff_checkpoint.py"

GOOD = """# 交接检查点

## 目标

修复部分退款金额差一分钱的问题。

## 当前进度

已定位到总额取整，改回按行取整，改动还没提交。

## 已做决定

按行取整后再求和，因为按总额取整会让部分退款差一分。

## 试过但放弃的做法

试过对发票总额取整，部分退款少一分钱，已撤回。

## 改动的文件

- `src/billing.py`：改回按行取整。

## 验证

未验证：还没补两件商品分别退款的测试。

## 下一步

补一个两件商品分别退款的测试，再跑测试。
"""


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "proj"
        (self.repo / "src").mkdir(parents=True)
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")
        (self.repo / "src" / "billing.py").write_text("def total(items):\n    return sum(i.price for i in items)\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "init")
        self.cp = self.repo / ".handoff" / "CHECKPOINT.md"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cmd(self, *args):
        p = subprocess.run([sys.executable, str(SCRIPT), *args, "--repo", str(self.repo)],
                           capture_output=True, text=True, cwd=self.repo)
        return p.returncode, p.stdout + p.stderr

    def write_good(self, text=GOOD, stamp=True):
        self.cp.parent.mkdir(exist_ok=True)
        self.cp.write_text(text, encoding="utf-8")
        if stamp:
            code, out = self.run_cmd("stamp")
            self.assertEqual(code, 0, out)


class TestInit(Base):
    def test_init_creates_template_with_stamp(self):
        code, out = self.run_cmd("init")
        self.assertEqual(code, 0, out)
        text = self.cp.read_text(encoding="utf-8")
        self.assertIn("handoff-checkpoint:git", text)
        self.assertIn("## 试过但放弃的做法", text)

    def test_init_does_not_overwrite(self):
        self.run_cmd("init")
        self.cp.write_text("keep me", encoding="utf-8")
        code, out = self.run_cmd("init")
        self.assertEqual(code, 2)
        self.assertEqual(self.cp.read_text(encoding="utf-8"), "keep me")

    def test_template_fails_check(self):
        self.run_cmd("init")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 2, out)
        self.assertEqual(out.count("PLACEHOLDER"), 7)


class TestCheck(Base):
    def test_good_checkpoint_ok(self):
        self.write_good()
        code, out = self.run_cmd("check")
        self.assertEqual(code, 0, out)
        self.assertIn("结论：OK", out)

    def test_missing_failed_attempts_fails(self):
        text = GOOD.replace("## 试过但放弃的做法\n\n试过对发票总额取整，部分退款少一分钱，已撤回。\n\n", "")
        self.assertNotEqual(text, GOOD)
        self.write_good(text)
        code, out = self.run_cmd("check")
        self.assertEqual(code, 2, out)
        self.assertIn("缺少必备小节「试过但放弃的做法」", out)

    def test_empty_section_fails(self):
        text = GOOD.replace("补一个两件商品分别退款的测试，再跑测试。\n", "")
        self.write_good(text)
        code, out = self.run_cmd("check")
        self.assertEqual(code, 2, out)
        self.assertIn("小节「下一步」是空的", out)

    def test_english_headings_accepted(self):
        text = (GOOD.replace("## 目标", "## Goal").replace("## 当前进度", "## Progress")
                .replace("## 已做决定", "## Decisions").replace("## 试过但放弃的做法", "## Failed attempts")
                .replace("## 改动的文件", "## Changed files").replace("## 验证", "## Verification")
                .replace("## 下一步", "## Next steps"))
        self.write_good(text)
        code, out = self.run_cmd("check")
        self.assertEqual(code, 0, out)

    def test_no_stamp_warns(self):
        self.write_good(stamp=False)
        code, out = self.run_cmd("check")
        self.assertEqual(code, 1, out)
        self.assertIn("NO_STAMP", out)

    def test_transcript_fails(self):
        chat = "\n".join([
            "用户：退款金额不对", "助手：我看一下", "用户：差一分",
            "助手：可能是取整", "用户：那就改", "助手：好的", "用户：继续",
        ])
        self.write_good(GOOD + "\n" + chat + "\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 2, out)
        self.assertIn("TRANSCRIPT", out)

    def test_secret_fails_and_is_not_printed(self):
        self.write_good(GOOD + "\napi_key = \"abcd1234efgh5678\"\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 2, out)
        self.assertIn("SECRET", out)
        self.assertNotIn("abcd1234efgh5678", out)

    def test_placeholder_secret_not_flagged(self):
        self.write_good(GOOD.replace("再跑测试。", "再跑测试。配置里写 api_key = <你的密钥>。"))
        code, out = self.run_cmd("check")
        self.assertNotIn("SECRET", out)

    def test_too_long_warns(self):
        extra = "\n".join(f"- 记录 {i}" for i in range(130))
        self.write_good(GOOD.replace("已定位到总额取整，改回按行取整，改动还没提交。", extra))
        code, out = self.run_cmd("check")
        self.assertEqual(code, 1, out)
        self.assertIn("TOO_LONG", out)

    def test_missing_mentioned_file_warns(self):
        self.write_good(GOOD.replace("`src/billing.py`", "`src/refund.py`"))
        code, out = self.run_cmd("check")
        self.assertEqual(code, 1, out)
        self.assertIn("src/refund.py", out)

    def test_missing_file_command(self):
        code, out = self.run_cmd("check")
        self.assertEqual(code, 2)
        self.assertIn("NO_FILE", out)

    def test_json_output(self):
        self.write_good()
        code, out = self.run_cmd("check", "--json")
        self.assertEqual(code, 0, out)
        data = json.loads(out)
        self.assertEqual(data["result"], "OK")


class TestStale(Base):
    def test_edit_after_stamp_is_stale(self):
        self.write_good()
        with open(self.repo / "src" / "billing.py", "a") as f:
            f.write("x = 1\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 3, out)
        self.assertIn("src/billing.py", out)

    def test_new_untracked_file_is_stale(self):
        self.write_good()
        (self.repo / "notes.txt").write_text("new\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 3, out)
        self.assertIn("notes.txt", out)

    def test_second_edit_of_dirty_file_is_stale(self):
        (self.repo / "src" / "billing.py").write_text("a = 1\n")
        self.write_good()
        (self.repo / "src" / "billing.py").write_text("a = 2\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 3, out)
        self.assertIn("内容又变了", out)

    def test_commit_after_stamp_is_stale(self):
        (self.repo / "src" / "billing.py").write_text("a = 1\n")
        self.write_good()
        git(self.repo, "commit", "-qam", "change")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 3, out)
        self.assertIn("HEAD", out)

    def test_branch_switch_is_stale(self):
        self.write_good()
        git(self.repo, "checkout", "-qb", "other")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 3, out)
        self.assertIn("分支", out)

    def test_editing_checkpoint_itself_not_stale(self):
        self.write_good()
        with open(self.cp, "a") as f:
            f.write("\n补充一句说明。\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 0, out)

    def test_tracked_checkpoint_stamp_then_check_ok(self):
        self.write_good()
        git(self.repo, "add", ".handoff/CHECKPOINT.md")
        git(self.repo, "commit", "-qm", "track checkpoint")
        with open(self.cp, "a", encoding="utf-8") as f:
            f.write("\n补充一条交接说明。\n")
        self.assertEqual(self.run_cmd("stamp")[0], 0)
        code, out = self.run_cmd("check")
        self.assertEqual(code, 0, out)

    def test_tracked_custom_checkpoint_path_ok(self):
        custom = self.repo / "docs" / "HANDOFF.md"
        custom.parent.mkdir(parents=True, exist_ok=True)
        custom.write_text(GOOD, encoding="utf-8")
        git(self.repo, "add", "docs/HANDOFF.md")
        git(self.repo, "commit", "-qm", "track custom checkpoint")
        with open(custom, "a", encoding="utf-8") as f:
            f.write("\n补充说明。\n")
        self.assertEqual(self.run_cmd("stamp", str(custom))[0], 0)
        code, out = self.run_cmd("check", str(custom))
        self.assertEqual(code, 0, out)

    def test_revert_returns_to_ok(self):
        self.write_good()
        with open(self.repo / "src" / "billing.py", "a") as f:
            f.write("x = 1\n")
        self.assertEqual(self.run_cmd("check")[0], 3)
        git(self.repo, "checkout", "-q", "--", "src/billing.py")
        self.assertEqual(self.run_cmd("check")[0], 0)

    def test_restamp_after_update_ok(self):
        self.write_good()
        with open(self.repo / "src" / "billing.py", "a") as f:
            f.write("x = 1\n")
        self.run_cmd("stamp")
        self.assertEqual(self.run_cmd("check")[0], 0)

    def test_fail_beats_stale(self):
        text = GOOD.replace("## 下一步\n\n补一个两件商品分别退款的测试，再跑测试。\n", "")
        self.write_good(text)
        (self.repo / "notes.txt").write_text("n\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 2, out)
        self.assertIn("STALE", out)


class TestOther(Base):
    def test_resume_prints_instructions(self):
        self.write_good()
        code, out = self.run_cmd("resume")
        self.assertEqual(code, 0, out)
        self.assertIn("check", out)
        self.assertIn("STALE", out)

    def test_stamp_missing_file(self):
        code, out = self.run_cmd("stamp")
        self.assertEqual(code, 2)

    def test_not_git_repo_warns(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        subprocess.run([sys.executable, str(SCRIPT), "init", "--repo", str(plain)], capture_output=True, text=True)
        cp = plain / ".handoff" / "CHECKPOINT.md"
        cp.write_text(GOOD, encoding="utf-8")
        subprocess.run([sys.executable, str(SCRIPT), "stamp", "--repo", str(plain)], capture_output=True, text=True)
        p = subprocess.run([sys.executable, str(SCRIPT), "check", "--repo", str(plain)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("NO_GIT", p.stdout)

    def test_repo_without_commits(self):
        fresh = self.tmp / "fresh"
        fresh.mkdir()
        git(fresh, "init", "-q")
        (fresh / "a.py").write_text("print(1)\n")
        subprocess.run([sys.executable, str(SCRIPT), "init", "--repo", str(fresh)], capture_output=True, text=True)
        cp = fresh / ".handoff" / "CHECKPOINT.md"
        cp.write_text(GOOD.replace("`src/billing.py`", "`a.py`"), encoding="utf-8")
        subprocess.run([sys.executable, str(SCRIPT), "stamp", "--repo", str(fresh)], capture_output=True, text=True)
        p = subprocess.run([sys.executable, str(SCRIPT), "check", "--repo", str(fresh)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout)
        (fresh / "a.py").write_text("print(2)\n")
        p = subprocess.run([sys.executable, str(SCRIPT), "check", "--repo", str(fresh)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 3, p.stdout)

    def test_staged_checkpoint_in_repo_without_commits(self):
        fresh = self.tmp / "fresh_staged"
        fresh.mkdir()
        git(fresh, "init", "-q")
        (fresh / "a.py").write_text("print(1)\n")
        git(fresh, "add", "a.py")
        subprocess.run([sys.executable, str(SCRIPT), "init", "--repo", str(fresh)], capture_output=True, text=True)
        cp = fresh / ".handoff" / "CHECKPOINT.md"
        cp.write_text(GOOD.replace("`src/billing.py`", "`a.py`"), encoding="utf-8")
        git(fresh, "add", ".handoff/CHECKPOINT.md")
        subprocess.run([sys.executable, str(SCRIPT), "stamp", "--repo", str(fresh)], capture_output=True, text=True)
        p = subprocess.run([sys.executable, str(SCRIPT), "check", "--repo", str(fresh)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout)


if __name__ == "__main__":
    unittest.main()


class TestNoise(Base):
    def test_pycache_does_not_make_stale(self):
        self.write_good()
        cache = self.repo / "src" / "__pycache__"
        cache.mkdir()
        (cache / "billing.cpython-313.pyc").write_bytes(b"\x00\x01")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 0, out)

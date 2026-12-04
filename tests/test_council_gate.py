"""The council's small-fix gate and its tool guard (ADR 0039)."""

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tools import council_gate, council_guard

REPO_RULES = Path(__file__).resolve().parents[1] / "docs" / "council-rules.md"


def git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.email=t@example.invalid",
         "-c", "user.name=t", "-c", "commit.gpgsign=false", *args],
        check=True, capture_output=True,
    )


class GateRepo(unittest.TestCase):
    """A throwaway repo with the real rules file on main."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        git(self.repo, "init", "-q", "-b", "main")
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "council-rules.md").write_text(
            REPO_RULES.read_text(encoding="utf-8"), encoding="utf-8")
        (self.repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "base")

    def tearDown(self):
        self._tmp.cleanup()

    def branch(self, name, files):
        git(self.repo, "checkout", "-q", "-b", name, "main")
        for path, text in files.items():
            p = self.repo / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", name)
        git(self.repo, "checkout", "-q", "main")

    def gate(self, branch):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = council_gate.main(
                ["--repo", str(self.repo), "--base", "main",
                 "--branch", branch, "--json"])
        return code, json.loads(out.getvalue())


class TestGate(GateRepo):
    def test_small_fix_passes(self):
        self.branch("fix/one-line", {"app.py": "x = 2\n"})
        code, res = self.gate("fix/one-line")
        self.assertEqual((code, res["small"]), (0, True), res)

    def test_plan_branch_is_never_small(self):
        self.branch("plan/one-line", {"app.py": "x = 2\n"})
        code, res = self.gate("plan/one-line")
        self.assertEqual(code, 1)
        self.assertIn("doesn't start with", res["reasons"][0])

    def test_too_many_lines(self):
        self.branch("fix/big", {"app.py": "".join(f"y{i} = {i}\n" for i in range(60))})
        code, res = self.gate("fix/big")
        self.assertEqual(code, 1)
        self.assertTrue(any("lines changed" in r for r in res["reasons"]))

    def test_too_many_files(self):
        self.branch("fix/wide", {f"m{i}.py": "z = 1\n" for i in range(4)})
        code, res = self.gate("fix/wide")
        self.assertEqual(code, 1)
        self.assertTrue(any("files changed" in r for r in res["reasons"]))

    def test_protected_path(self):
        self.branch("fix/agent", {".claude/agents/x.md": "hi\n"})
        code, res = self.gate("fix/agent")
        self.assertEqual(code, 1)
        self.assertTrue(any("protected" in r for r in res["reasons"]))

    def test_branch_cannot_loosen_its_own_gate(self):
        # The rules are read from main, so raising the limit on the branch
        # doesn't help, and the rules file itself is protected.
        rules = (self.repo / "docs" / "council-rules.md").read_text(encoding="utf-8")
        self.branch("fix/loosen", {
            "docs/council-rules.md": rules.replace("Max lines changed: 50",
                                                   "Max lines changed: 9999"),
            "app.py": "".join(f"y{i} = {i}\n" for i in range(60)),
        })
        code, res = self.gate("fix/loosen")
        self.assertEqual(code, 1)
        self.assertTrue(any("lines changed" in r for r in res["reasons"]))
        self.assertTrue(any("protected" in r for r in res["reasons"]))

    def test_deletion_is_never_small(self):
        git(self.repo, "checkout", "-q", "-b", "fix/delete", "main")
        git(self.repo, "rm", "-q", "app.py")
        git(self.repo, "commit", "-q", "-m", "delete")
        git(self.repo, "checkout", "-q", "main")
        code, res = self.gate("fix/delete")
        self.assertEqual(code, 1)
        self.assertTrue(any("deletes" in r for r in res["reasons"]))

    def test_empty_branch(self):
        git(self.repo, "branch", "fix/nothing", "main")
        code, res = self.gate("fix/nothing")
        self.assertEqual(code, 1)

    def test_stop_file_refuses(self):
        self.branch("fix/one-line", {"app.py": "x = 2\n"})
        (self.repo / "COUNCIL-STOP").write_text("", encoding="utf-8")
        code, res = self.gate("fix/one-line")
        self.assertEqual(code, 2)
        self.assertIn("COUNCIL-STOP", res["error"])


class TestRules(unittest.TestCase):
    def test_repo_rules_parse(self):
        rules = council_gate.read_rules(REPO_RULES.read_text(encoding="utf-8"))
        self.assertEqual(rules["max_lines"], 50)
        self.assertEqual(rules["max_files"], 3)
        self.assertIn("fix/", rules["prefixes"])
        self.assertIn(".claude/", rules["protected"])
        self.assertIn("docs/council-rules.md", rules["protected"])

    def test_switches_ship_off(self):
        text = REPO_RULES.read_text(encoding="utf-8")
        for key in ("Council approves plans", "Push review branches",
                    "Auto-merge small fixes"):
            self.assertRegex(text, rf"(?m)^{key}: (on|off)$")

    def test_missing_line_is_an_error(self):
        with self.assertRaises(council_gate.GateError):
            council_gate.read_rules("Max files changed: 3\n")


class TestQaGuard(unittest.TestCase):
    def run_guard(self, mode, call):
        with mock.patch("sys.stdin", io.StringIO(json.dumps(call))), \
                redirect_stderr(io.StringIO()):
            return council_guard.main(["council_guard.py", mode])

    def test_commands(self):
        allowed = [
            "python -m unittest discover -s tests -t .",
            '"/c/some dir/.venv/Scripts/python" -m unittest tests.test_x',
            ".venv/Scripts/python tools/scan_secrets.py",
            "node --test extension/test/a.test.mjs",
            "git diff main...fix/x",
            "git -C /tmp/wt log --oneline -5",
            "git --no-pager show HEAD",
        ]
        refused = [
            "git commit -m x",
            "git push origin main",
            "git -c core.fsmonitor=evil status",
            "python -m unittest && git push",
            "python tools/scan_secrets.py > out.txt",
            "python -c 'import os'",
            "rm -rf tests",
            "cd /tmp; python -m unittest",
            "echo $(git push)",
        ]
        for c in allowed:
            self.assertEqual(council_guard.qa_command_ok(c)[0], True, c)
        for c in refused:
            self.assertEqual(council_guard.qa_command_ok(c)[0], False, c)

    def test_writes_only_under_tests(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".git").mkdir()
            (root / "tests").mkdir()
            ok = {"tool_name": "Write", "cwd": d,
                  "tool_input": {"file_path": str(root / "tests" / "test_a.py")}}
            bad = {"tool_name": "Edit", "cwd": d,
                   "tool_input": {"file_path": str(root / "jsa" / "db.py")}}
            sneaky = {"tool_name": "Write", "cwd": d,
                      "tool_input": {"file_path": "tests/../jsa/db.py"}}
            self.assertEqual(self.run_guard("qa", ok), 0)
            self.assertEqual(self.run_guard("qa", bad), 2)
            self.assertEqual(self.run_guard("qa", sneaky), 2)

    def test_stop_blocks_merge_and_push_only_while_the_file_exists(self):
        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-q")
            push = {"tool_name": "Bash", "cwd": d,
                    "tool_input": {"command": "git push origin main"}}
            status = {"tool_name": "Bash", "cwd": d,
                      "tool_input": {"command": "git status"}}
            env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(self.run_guard("stop", push), 0)
                Path(d, "COUNCIL-STOP").write_text("", encoding="utf-8")
                self.assertEqual(self.run_guard("stop", push), 2)
                self.assertEqual(self.run_guard("stop", status), 0)


if __name__ == "__main__":
    unittest.main()

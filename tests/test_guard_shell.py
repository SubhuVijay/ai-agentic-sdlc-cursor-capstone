import json
import subprocess
import sys
import unittest

from hook_loader import ROOT, load_hook

guard_shell = load_hook("guard_shell")


class GuardShellTests(unittest.TestCase):
    def test_ordinary_git_commands_are_allowed(self):
        for command in (
            "git status",
            "git push -u origin HEAD",
            "git push origin feature-flag",
            "git push origin HEAD:feature/kan-3-long-waiting-holds",
            "git clean -n",
            "git reset HEAD",
        ):
            with self.subTest(command=command):
                decision = guard_shell.decide(command, branch_lookup=lambda: "feature/kan-3")
                self.assertEqual(decision["permission"], "allow")

    def test_push_to_main_is_denied(self):
        for command in (
            "git push origin main",
            "git push -u origin main",
            "git push origin HEAD:main",
            "git push origin HEAD:refs/heads/main",
            "git push origin master",
        ):
            with self.subTest(command=command):
                decision = guard_shell.decide(command, branch_lookup=lambda: "feature/kan-3")
                self.assertEqual(decision["permission"], "deny")

    def test_push_of_current_branch_is_denied_only_on_main(self):
        for command in ("git push", "git push -u origin HEAD", "git push origin"):
            with self.subTest(command=command):
                on_main = guard_shell.decide(command, branch_lookup=lambda: "main")
                on_feature = guard_shell.decide(command, branch_lookup=lambda: "feature/kan-3")
                self.assertEqual(on_main["permission"], "deny")
                self.assertEqual(on_feature["permission"], "allow")

    def test_secret_reads_are_denied(self):
        for command in (
            "cat .env",
            "Get-Content .env.local",
            "type .env",
            "printenv",
            "Get-ChildItem Env:",
            "cat config/jira.local.json",
            "Get-Content config\\jira.local.json",
        ):
            with self.subTest(command=command):
                self.assertEqual(guard_shell.decide(command)["permission"], "deny")

    def test_env_example_read_is_allowed(self):
        self.assertEqual(guard_shell.decide("cat .env.example")["permission"], "allow")
        self.assertEqual(guard_shell.decide("Get-Content .env.sample")["permission"], "allow")
        self.assertEqual(guard_shell.decide("cat config/jira.example.json")["permission"], "allow")
        self.assertEqual(guard_shell.decide("python scripts/load_user_story.py")["permission"], "allow")

    def test_destructive_git_asks_for_confirmation(self):
        for command in (
            "git push --force",
            "git push --force-with-lease",
            "git push origin main -f",
            "git reset --hard",
            "git clean -fd",
            "git clean --force",
        ):
            with self.subTest(command=command):
                self.assertEqual(guard_shell.decide(command)["permission"], "ask")

    def test_cli_allows_git_status(self):
        script = ROOT / ".cursor" / "hooks" / "guard_shell.py"
        completed = subprocess.run(
            [sys.executable, str(script)],
            input=json.dumps({"command": "git status", "cwd": ".", "sandbox": False}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout)["permission"], "allow")


if __name__ == "__main__":
    unittest.main()

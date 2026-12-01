#!/usr/bin/env python3
"""beforeShellExecution hook: gate destructive git and secret dumps."""

import json
import re
import subprocess
import sys

READ_VERBS = re.compile(
    r"\b(type|cat|more|less|head|tail|gc|Get-Content|Select-String)\b",
    re.IGNORECASE,
)
DUMP_ENV = re.compile(
    r"\bprintenv\b|Get-ChildItem\s+Env:|gci\s+Env:|ls\s+Env:",
    re.IGNORECASE,
)
GIT_PUSH = re.compile(r"\bgit(\.exe)?\s+(-C\s+\S+\s+)?push\b", re.IGNORECASE)
GIT_RESET_HARD = re.compile(
    r"\bgit(\.exe)?\s+(-C\s+\S+\s+)?reset\s+--hard\b",
    re.IGNORECASE,
)
GIT_CLEAN_FORCE = re.compile(
    r"\bgit(\.exe)?\s+(-C\s+\S+\s+)?clean\b[^\n]*(\s-\w*f\w*|\s--force\b)",
    re.IGNORECASE,
)
FORCE_FLAG = re.compile(
    r"(?<![\w-])(--force-with-lease|--force)(?![\w-])|\s-\w*f\w*"
)

PROTECTED_BRANCHES = {"main", "master"}

ALLOW = {"permission": "allow"}


def current_branch() -> str:
    try:
        completed = subprocess.run(
            ["git", "branch", "--show-current"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return completed.stdout.strip()


def pushes_to_protected_branch(command: str, branch_lookup=current_branch) -> bool:
    """True when a git push would update main or master, by name or as the current branch."""
    match = GIT_PUSH.search(command)
    if match is None:
        return False
    args = re.split(r"[;&|]", command[match.end() :], maxsplit=1)[0].split()
    positional = [arg for arg in args if not arg.startswith("-")]
    refspecs = positional[1:]
    for refspec in refspecs:
        destination = refspec.lstrip("+").split(":")[-1]
        destination = destination.removeprefix("refs/heads/")
        if destination in PROTECTED_BRANCHES:
            return True
    implicit_current = not refspecs or all(
        refspec.lstrip("+") in ("HEAD", "@") for refspec in refspecs
    )
    return implicit_current and branch_lookup() in PROTECTED_BRANCHES


def reads_dotenv(command: str) -> bool:
    if READ_VERBS.search(command) is None:
        return False
    scrubbed = re.sub(r"\.env\.(example|sample)\b", "", command, flags=re.IGNORECASE)
    return re.search(r"\.env\b", scrubbed, re.IGNORECASE) is not None


def reads_jira_local_config(command: str) -> bool:
    if READ_VERBS.search(command) is None:
        return False
    return re.search(r"jira\.local\.json\b", command, re.IGNORECASE) is not None


def is_force_push(command: str) -> bool:
    match = GIT_PUSH.search(command)
    if match is None:
        return False
    return FORCE_FLAG.search(command[match.end() :]) is not None


def decide(command: str, branch_lookup=current_branch) -> dict:
    if reads_dotenv(command) or reads_jira_local_config(command) or DUMP_ENV.search(command) is not None:
        return {
            "permission": "deny",
            "user_message": "Blocked a command that would print secrets or environment values.",
            "agent_message": (
                "Do not read .env files, config/jira.local.json, or dump the environment. "
                ".env.example and config/jira.example.json are safe to read."
            ),
        }
    if is_force_push(command) or GIT_RESET_HARD.search(command) or GIT_CLEAN_FORCE.search(command):
        return {
            "permission": "ask",
            "user_message": "This command can rewrite history or delete files. Confirm before continuing.",
            "agent_message": "A hook asked for confirmation before a destructive git command.",
        }
    if pushes_to_protected_branch(command, branch_lookup):
        return {
            "permission": "deny",
            "user_message": "Blocked a push to main. Push a feature branch and open a pull request against main.",
            "agent_message": (
                "Do not push to main or master. Create a feature branch with "
                "`git switch -c <branch>`, push it, then run `gh pr create --base main --head <branch>`."
            ),
        }
    return dict(ALLOW)


def main() -> None:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    command = payload.get("command", "")
    if not isinstance(command, str):
        command = ""
    json.dump(decide(command), sys.stdout)
    sys.stdout.write("\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        json.dump(ALLOW, sys.stdout)
        sys.stdout.write("\n")

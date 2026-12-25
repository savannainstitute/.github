"""What the plugin's hooks print, from what Claude Code gives them.

session_start() says when the person's own Claude Code settings leave its
credit on. before_push() refuses a git push that is certain to go to a
repository whose rules on GitHub ask for the check's mark. It lets every
other command go: a push to another remote or from the branch of a fork's
pull request, one of a repository whose rules it cannot ask for, and one
shell_pushes does not find. The mark is the gate, and the hook is a help.
"""

import json
import os
from pathlib import Path
from urllib.parse import quote

from standards import checkout, github, mark
from standards.machine import CannotRunError
from standards.shell_pushes import pushes

# The values Claude Code's settings page gives to turn each credit off.
CREDIT_OFF = {"commit": "", "pr": "", "sessionUrl": False}
SKILL = "standards:set-up"


def settings_path():
    """Return the person's own Claude Code settings file."""
    folder = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(folder or Path.home() / ".claude") / "settings.json"


def is_credit_off(path):
    """Whether the settings file turns off all of Claude Code's credit."""
    if not path.is_file():
        return False
    try:
        settings = json.loads(path.read_text("utf-8-sig"))
    except ValueError:
        return False
    set_to = settings.get("attribution")
    if set_to is False:
        return True
    return isinstance(set_to, dict) and CREDIT_OFF.items() <= set_to.items()


def session_start():
    """Print what the setup has left to do, or nothing; return 0."""
    path = settings_path()
    if not is_credit_off(path):
        print(
            f"The settings file {path} does not turn off the credit Claude "
            "Code adds to commits and pull requests, and the check fails on "
            f"it. The skill {SKILL} sets it, before the first commit."
        )
    return 0


def pushed_to(folder, remote):
    """Return the owner/name a push certainly goes to, or None.

    remote is the one the command names, or None where it names none.
    """
    if remote not in (None, "origin"):
        return None
    branch = checkout.git(folder, "branch", "--show-current").strip()
    if mark.is_from_a_fork(folder, branch):
        return None

    def setting(name):
        """Return the repository's setting of this name, or an empty text."""
        return checkout.git(
            folder, "config", "--default", "", "--get", name
        ).strip()

    # git reads these two ahead of origin for a push that names no remote.
    others = (f"branch.{branch}.pushRemote", "remote.pushDefault")
    if remote is None and {setting(name) for name in others} - {"", "origin"}:
        return None
    name = checkout.remote(folder)[0]
    pushed = setting("remote.origin.pushurl")
    if pushed and checkout.repository_name(pushed) != name:
        return None
    return name


def asks_for_the_mark(gh, name):
    """Whether GitHub's rules for the default branch ask for the mark."""
    default = gh("GET", f"repos/{name}")["default_branch"]
    path = f"repos/{name}/rules/branches/{quote(default, safe='')}"
    return any(
        check["context"] == mark.CONTEXT
        for rule in github.pages(gh, path)
        if rule["type"] == "required_status_checks"
        for check in rule["parameters"]["required_status_checks"]
    )


def refused_repository(call, gh):
    """Return the repository a push in this tool call is refused for."""
    powershell = call["tool_name"] == "PowerShell"
    command = call["tool_input"]["command"]
    for folder, remote in pushes(command, powershell, call["cwd"]):
        name = pushed_to(folder, remote)
        if name and asks_for_the_mark(gh, name):
            return name
    return None


def before_push(call, gh):
    """Print a refusal where the tool call pushes under the rule; return 0."""
    try:
        name = refused_repository(call, gh)
    except (CannotRunError, OSError, ValueError):
        return 0
    if name:
        reason = (
            f"GitHub takes a change to {name} only with the standards mark, "
            "and a git push leaves none. Commit the work, write what the "
            "change is and why to a file outside the repository, and run: "
            "standards send --pr-text FILE. It checks the commit, pushes it, "
            "opens or updates the pull request and posts the mark. The skill "
            "standards:send-change has the steps, a release's tag among them."
        )
        answer = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
        print(json.dumps({"hookSpecificOutput": answer}))
    return 0

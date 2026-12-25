"""What the plugin's hooks print, from what Claude Code gives them.

session_start() says when the person's own Claude Code settings leave its
credit on. before_push() refuses a git push where GitHub's rules ask for the
check's mark, and lets every other command go: one that pushes nothing, one it
cannot read, and one whose repository's rules it cannot ask for. A push in a
script, an alias or another program is not seen. The mark is the gate.
"""

import json
import os
import re
import shlex
from pathlib import Path
from urllib.parse import quote

from standards import checkout, github, mark
from standards.machine import CannotRunError

# The values Claude Code's settings page gives to turn each credit off.
CREDIT_OFF = {"commit": "", "pr": "", "sessionUrl": False}
SKILL = "standards:set-up"
# The body of a Bash heredoc or a PowerShell here-string is no command.
HEREDOC = re.compile(
    r"<<-?\s*(['\"]?)(\w+)\1(?P<rest>[^\n]*)\n(.*?\n)?\s*\2(?=\W|$)", re.S
)
HERE_STRING = re.compile(r"@(['\"])[ \t]*\n.*?\n\1@", re.S)
SEPARATORS = ";&|()\n"
ASSIGNMENT = re.compile(r"\w+=")
# What can stand ahead of a command's name in either shell.
LEADING = {"{", "!", "then", "do", "else", "time", "env", "exec", "command"}
CHANGE_FOLDER = {"cd", "pushd", "set-location", "sl"}
# git's own usage line gives these with a value in the next word.
WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
GIT_BASH_DRIVE = re.compile(r"/([A-Za-z])(?=/|$)")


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


def words(command, powershell):
    """Return a shell command's words, each separator run a word of its own.

    Raises ValueError for a quote that never closes.
    """
    escape = "`" if powershell else "\\"
    text = HERE_STRING.sub("''", command) if powershell else command
    text = HEREDOC.sub(r"\g<rest>\n", text).replace(f"{escape}\n", " ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=SEPARATORS)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    lexer.escape = escape
    return list(lexer)


def commands(found):
    """Yield the words of each simple command among a shell command's words."""
    current = []
    for word in [*found, ";"]:
        if set(word) <= set(SEPARATORS):
            if current:
                yield current
            current = []
        elif current or not (word in LEADING or ASSIGNMENT.match(word)):
            current.append(word)


def moved(folder, path):
    """Return the folder a path leads to, or None where it cannot be told."""
    path = os.path.expandvars(os.path.expanduser(path))
    if folder is None or "$" in path:
        return None
    if os.name == "nt":
        path = GIT_BASH_DRIVE.sub(r"\1:", path, count=1)
    return folder / path


def git_call(arguments, folder):
    """Return (git's subcommand, the folder it runs in) of git's arguments."""
    left = iter(arguments)
    for word in left:
        if not word.startswith("-"):
            return word, folder
        if word in WITH_VALUE:
            value = next(left, "")
            folder = moved(folder, value) if word == "-C" else folder
    return None, folder


def pushed_folders(command, powershell, folder):
    """Return the folder of each git push in a shell command."""
    found = []
    for name, *arguments in commands(words(command, powershell)):
        program = re.split(r"[/\\]", name)[-1].lower().removesuffix(".exe")
        if program in CHANGE_FOLDER:
            named = [word for word in arguments if not word.startswith("-")]
            folder = moved(folder, named[0] if named else "~")
        elif program == "git":
            subcommand, there = git_call(arguments, folder)
            if subcommand == "push" and there is not None:
                found.append(there)
    return found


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
    for folder in pushed_folders(command, powershell, Path(call["cwd"])):
        name = checkout.remote(folder)[0]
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

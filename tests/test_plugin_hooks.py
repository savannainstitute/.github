"""What each hook of the plugin prints, from the input Claude Code gives it."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import Repository

TESTS = Path(__file__).parent
NAME = "savannainstitute/planted"
# The values Claude Code's settings page gives for a credit turned off.
OFF = {"commit": "", "pr": "", "sessionUrl": False}


class Hook:
    """The command as Claude Code starts it, beside a planted GitHub."""

    def __init__(self, repository, path):
        """Start with a repository whose default branch asks for the mark."""
        self.repository = repository
        self.path = path
        self.settings = path.with_name("claude")
        self.settings.mkdir()
        self.change(
            answers_to=NAME,
            full_name=NAME,
            default_branch="main",
            push=True,
            origin=str(repository.origin),
            asked=["standards"],
            pulls=[],
            statuses=[],
            refuses=[],
            calls=[],
        )

    @property
    def state(self):
        """Return what GitHub holds."""
        return json.loads(self.path.read_text("utf-8"))

    def change(self, **values):
        """Change what GitHub holds."""
        state = self.state if self.path.exists() else {}
        self.path.write_text(json.dumps(state | values), encoding="utf-8")

    def run(self, event, text=""):
        """Run one hook with this standard input and return what it did."""
        script = str(TESTS / "github_stand_in.py")
        return subprocess.run(
            [sys.executable, script, str(self.path), "5" * 40, "hook", event],
            cwd=self.settings,
            env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.settings)},
            input=text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def refusal(self, command, tool="Bash", folder=None):
        """Return why a shell command is refused, or None when it may run."""
        call = {
            "cwd": str(folder or self.repository.folder),
            "tool_name": tool,
            "tool_input": {"command": command},
        }
        result = self.run("before-push", json.dumps(call))
        assert result.returncode == 0, result.stderr
        if not result.stdout:
            return None
        answer = json.loads(result.stdout)["hookSpecificOutput"]
        assert answer["hookEventName"] == "PreToolUse"
        assert answer["permissionDecision"] == "deny"
        return answer["permissionDecisionReason"]


@pytest.fixture
def hook(repository, tmp_path):
    """Return the plugin's hooks for a repository under the rule."""
    return Hook(repository, tmp_path / "github.json")


def test_a_push_under_the_rule_is_refused_and_send_is_named(hook):
    reason = hook.refusal("git push -u origin work")
    assert NAME in reason
    assert "standards send --pr-text" in reason


@pytest.mark.parametrize("asked", [[], ["checks / lint"]])
def test_a_push_goes_where_no_rule_asks_for_the_mark(hook, asked):
    hook.change(asked=asked)
    assert hook.refusal("git push") is None
    assert hook.state["calls"] != []


@pytest.mark.parametrize("call", ["GET repos/", f"GET repos/{NAME}/rules"])
def test_a_push_goes_when_github_cannot_be_asked(hook, call):
    hook.change(refuses=[call])
    assert hook.refusal("git push") is None


def test_a_push_goes_where_no_remote_is_named_origin(hook):
    hook.repository.git("remote", "remove", "origin")
    assert hook.refusal("git push") is None


def test_a_push_goes_where_the_folder_is_no_repository(hook, tmp_path):
    assert hook.refusal("git push", folder=tmp_path) is None


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'x' && git push",
        "git add a\ngit push origin work",
        "FOO=1 git -c push.default=current push",
        "(git push)",
        "git commit -m \"$(cat <<'END'\nIt doesn't fail.\nEND\n)\"; git push",
        "git push --tags | cat",
        "if ! git push; then echo failed; fi",
        "while ! git push; do sleep 1; done",
    ],
)
def test_a_push_is_found_among_other_commands(hook, command):
    assert hook.refusal(command) is not None


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git stash push",
        "git commit -m 'git push comes later'",
        "echo git push",
        "standards send --pr-text text.md",
        "git commit -F - <<'END'\ngit push\nEND\n",
        "git log --grep 'unbalanced",
        'git -C "$THERE" push',
    ],
)
def test_what_is_no_push_or_cannot_be_read_goes_without_asking(hook, command):
    assert hook.refusal(command) is None
    assert hook.state["calls"] == []


def test_a_push_is_read_in_the_folder_it_runs_in(hook, tmp_path):
    """The session's own folder is no repository, so only the path tells."""
    there = hook.repository.folder.as_posix()
    above, name = there.rsplit("/", 1)
    for command in (
        f'git -C "{there}" push',
        f'cd "{there}" && git push',
        f'cd "{above}"; git -C {name} push',
    ):
        assert hook.refusal(command, folder=tmp_path) is not None, command


def test_a_folder_named_by_one_letter_is_no_drive(tmp_path):
    hook = Hook(Repository(tmp_path / "r"), tmp_path / "github.json")
    there = hook.repository.folder.as_posix()
    for command in (
        f'cd "{there}" && git push',
        f'git -C "{there}" push',
        "cd ./r/work/planted && git push",
    ):
        assert hook.refusal(command, folder=tmp_path) is not None, command


@pytest.mark.parametrize(
    ("command", "tool"),
    [
        ("(cd work/planted && git status); git push", "Bash"),
        ("pushd work/planted && git status && popd && git push", "Bash"),
        ("pushd work/planted; git status; popd; git push", "PowerShell"),
        ("cd work/planted && git status && cd - && git push", "Bash"),
        ('cd work/planted; cd "$BACK"; git push', "Bash"),
        ("cd work/planted; cd $back; git push", "PowerShell"),
    ],
)
def test_a_push_from_a_folder_left_again_goes(hook, tmp_path, command, tool):
    """The session starts outside the repository the rule covers."""
    assert hook.refusal(command, tool, tmp_path) is None


@pytest.mark.parametrize(
    "command",
    [
        "git log --oneline  # then; git push later",
        "cat <<'END-OF'\ngit push\nEND-OF\n",
        "cat <<\\EOF\ngit push\nEOF\n",
    ],
)
def test_a_comment_and_a_heredocs_body_are_no_push(hook, command):
    assert hook.refusal(command) is None
    assert hook.state["calls"] == []


@pytest.mark.parametrize(
    "command",
    [
        "git push fork work",
        "git push -u fork",
        "git push https://example.org/ann/planted.git HEAD:work",
    ],
)
def test_a_push_that_names_another_remote_goes(hook, command):
    assert hook.refusal(command) is None
    assert hook.state["calls"] == []


@pytest.mark.parametrize(
    "command",
    [
        "git branch -u fork/work && git push",
        "git branch --set-upstream-to=fork/work; git push",
        "git push -u fork work && git push",
    ],
)
def test_a_push_goes_after_the_line_sets_the_branchs_upstream(hook, command):
    assert hook.refusal(command) is None
    assert hook.state["calls"] == []


def test_a_correction_to_a_forks_pull_request_goes(hook):
    """The branch follows the fork's address, as gh pr checkout sets it."""
    hook.repository.commit({"a.txt": "one\n"})
    hook.repository.git("switch", "-q", "-c", "work")
    assert hook.refusal("git push") is not None
    fork = "https://example.org/ann/planted.git"
    hook.repository.git("config", "branch.work.remote", fork)
    assert hook.refusal("git push") is None


@pytest.mark.parametrize(
    "setting",
    ["branch.main.pushRemote", "remote.pushDefault", "remote.origin.pushurl"],
)
def test_a_push_that_git_is_set_to_send_elsewhere_goes(hook, setting):
    fork = "https://example.org/ann/planted.git"
    hook.repository.git("config", setting, fork)
    assert hook.refusal("git push") is None


def test_a_git_bash_path_is_read_with_its_drive(hook, tmp_path):
    """Git Bash writes C:/a as /c/a; elsewhere the path has no drive."""
    there = hook.repository.folder.as_posix()
    if there[1] == ":":
        there = f"/{there[0].lower()}{there[2:]}"
    assert hook.refusal(f"cd {there} && git push", folder=tmp_path) is not None


def test_a_powershell_command_keeps_its_backslashes(hook, tmp_path):
    there = str(hook.repository.folder)
    for command in (
        f'Set-Location "{there}"; git push',
        f"git -C {there} push",
        f"cd '{there}'; if ($?) {{ git push }}",
        f"git -C {there} `\n  push",
        f"git -C {there} commit -m @'\nIt doesn't.\n'@; git -C {there} push",
    ):
        reason = hook.refusal(command, "PowerShell", tmp_path)
        assert reason is not None, command


@pytest.mark.parametrize("attribution", [OFF, False])
def test_a_session_with_the_credit_off_starts_with_no_word(hook, attribution):
    settings = json.dumps({"attribution": attribution})
    (hook.settings / "settings.json").write_text(settings, encoding="utf-8")
    result = hook.run("session-start")
    assert (result.returncode, result.stdout) == (0, ""), result.stderr


@pytest.mark.parametrize(
    "settings",
    [
        None,
        "{}",
        json.dumps({"attribution": {"commit": "", "pr": ""}}),
        json.dumps({"attribution": OFF | {"pr": "A credit"}}),
        json.dumps({"attribution": True}),
        "{ not JSON",
    ],
)
def test_a_session_without_the_values_is_sent_to_the_setup(hook, settings):
    path = hook.settings / "settings.json"
    if settings is not None:
        path.write_text(settings, encoding="utf-8")
    result = hook.run("session-start")
    assert result.returncode == 0, result.stderr
    assert str(path) in result.stdout
    assert "standards:set-up" in result.stdout

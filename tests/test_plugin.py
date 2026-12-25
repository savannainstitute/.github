"""The plugin's files: what a session is given, and what the skills name."""

import json
import os
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import stand_in

from standards import machine, mark, rules, rules_check

ROOT = Path(__file__).parents[1]
PLUGIN = ROOT / "plugins" / "standards"
SKILLS = PLUGIN / "skills"
KINDS = {
    "python-package",
    "python-pipeline",
    "r-analysis",
    "r-package",
    "shiny-app",
    "web-or-mobile-app",
    "documentation-and-configuration",
}
# Claude Code's hooks page: plain stdout is "capped at 10,000 characters".
CAP = 10_000


def read(path):
    """Return a file of the plugin as text."""
    return (PLUGIN / path).read_text(encoding="utf-8")


def handlers(event):
    """Return every handler the plugin declares for an event."""
    declared = json.loads(read("hooks/hooks.json"))["hooks"][event]
    return [handler for group in declared for handler in group["hooks"]]


def shell():
    """Return the shell Claude Code runs a hook in: Git Bash, or sh."""
    if os.name != "nt":
        return "sh"
    core = subprocess.run(
        ["git", "--exec-path"], capture_output=True, text=True, check=True
    ).stdout.strip()
    return str(Path(core).parents[2] / "bin" / "bash.exe")


def printed(handler, tmp_path, name="standards", code="", text=""):
    """Run one handler beside a planted standards and return what it prints.

    code is the planted command's Python; name can leave it out of the PATH.
    """
    path = stand_in(tmp_path / "bin", name, code)
    kept = [part for part in path.split(os.pathsep) if not has_command(part)]
    result = subprocess.run(
        [shell(), "-c", handler["command"]],
        env={
            **os.environ,
            "PATH": os.pathsep.join([str(tmp_path / "bin"), *kept]),
            "CLAUDE_PLUGIN_ROOT": PLUGIN.as_posix(),
        },
        input=text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def has_command(folder):
    """Whether this computer's own standards command is in the folder."""
    return any(
        (Path(folder) / f"standards{suffix}").is_file()
        for suffix in ("", ".exe")
    )


def test_the_marketplace_lists_the_plugin_where_it_is():
    path = ROOT / ".claude-plugin" / "marketplace.json"
    market = json.loads(path.read_text(encoding="utf-8"))
    assert market["name"] == "savannainstitute"
    [entry] = market["plugins"]
    assert entry["name"] == "standards"
    assert (ROOT / entry["source"]).resolve() == PLUGIN.resolve()
    manifest = json.loads(read(".claude-plugin/plugin.json"))
    assert manifest["name"] == "standards"
    # A version would hold each person at it until it changed.
    assert "version" not in entry.keys() | manifest.keys()


def test_a_session_is_given_the_rules_and_the_instructions(tmp_path):
    given, _ = handlers("SessionStart")
    text = printed(given, tmp_path)
    assert text == read("rules.md") + read("instructions.md")


def test_all_a_session_can_be_given_is_under_the_cap(tmp_path):
    given, checked = handlers("SessionStart")
    absent = printed(checked, tmp_path, name="other")
    assert len(printed(given, tmp_path / "given") + absent) < CAP


def test_a_session_without_the_command_is_sent_to_the_setup(tmp_path):
    _, checked = handlers("SessionStart")
    assert "standards:set-up" in printed(checked, tmp_path, name="other")


def test_a_session_with_an_older_command_is_told_so(tmp_path):
    """A command that does not know a subcommand ends with 2."""
    _, checked = handlers("SessionStart")
    text = printed(checked, tmp_path, code="raise SystemExit(2)")
    assert "standards:set-up" in text


def test_the_command_answers_for_a_session_that_has_it(tmp_path):
    _, checked = handlers("SessionStart")
    code = "import sys\nprint(sys.argv[1:])"
    text = printed(checked, tmp_path, code=code)
    assert text.strip() == "['hook', 'session-start']"


def test_the_push_hook_reads_both_shells():
    [group] = json.loads(read("hooks/hooks.json"))["hooks"]["PreToolUse"]
    assert group["matcher"] == "Bash|PowerShell"
    asked = {handler["if"] for handler in group["hooks"]}
    assert asked == {"Bash(git *push*)", "PowerShell(git *push*)"}


@pytest.mark.parametrize("exit_code", [0, 1, 2])
def test_no_exit_code_of_the_command_blocks_a_push(tmp_path, exit_code):
    """Claude Code reads exit code 2 of this hook as a refusal."""
    code = f"import sys\nprint(sys.argv[1:])\nsys.exit({exit_code})"
    for handler in handlers("PreToolUse"):
        text = printed(handler, tmp_path, code=code)
        assert text.strip() == "['hook', 'before-push']"


def test_a_push_goes_where_the_command_is_absent(tmp_path):
    for handler in handlers("PreToolUse"):
        assert printed(handler, tmp_path, name="other") == ""


def test_the_plugin_has_one_item_for_each_rule_that_stays():
    text = read("rules.md")
    blocking, warning = text.split("\n## Rules that warn\n")
    for blocks, section in ((True, blocking), (False, warning)):
        listed = re.findall(r"^- `([a-z-]+)`: ", section, re.M)
        assert listed == [r.id for r in rules.RULES if r.blocks == blocks]


def test_each_kind_has_one_page_and_the_skill_links_it():
    folder = SKILLS / "start-project"
    linked = re.findall(r"\]\(kinds/([a-z-]+)\.md\)", read_skill(folder.name))
    assert sorted(linked) == sorted(KINDS)
    assert {path.stem for path in (folder / "kinds").iterdir()} == KINDS


def read_skill(name):
    """Return the text of a skill's SKILL.md."""
    return read(f"skills/{name}/SKILL.md")


@pytest.mark.parametrize("name", ["set-up", "start-project", "send-change"])
def test_a_skill_says_when_claude_uses_it(name):
    _, head, _ = read_skill(name).split("---\n", 2)
    [described] = re.findall(r"^description: (.+)$", head, re.M)
    # Claude Code's skills page cuts the text at this length.
    assert "Use when" in described
    assert len(described) <= 1536


def test_the_setup_installs_each_program_as_the_check_names_it():
    text = read_skill("set-up")
    source = re.compile(r"(?<=--id )[\w.-]+|https://[^\s,]+")
    for program, line in machine.INSTALL.items():
        assert source.search(line)[0] in text, program


def test_a_new_repository_sends_every_binary_kind_to_git_lfs():
    text = read_skill("start-project")
    patterns = set(re.findall(r'"\*(\.\w+)"', text))
    assert {p.lower() for p in patterns} == rules_check.BINARY_SUFFIXES


def test_the_first_change_starts_from_a_first_commit_just_sent(repository):
    """The command's push of a first commit sets no upstream to pull from."""
    commit = repository.commit({"README.md": "# A\n"})
    made = SimpleNamespace(commit=commit, address=repository.origin.as_posix())
    mark.push(repository.folder, made, "main")
    [line] = re.findall(r"^git (pull .+)$", read_skill("send-change"), re.M)
    repository.git(*line.replace("DEFAULT", "main").split())
    assert repository.git("rev-parse", "HEAD") == commit


def test_a_new_repository_ignores_every_machine_file():
    lines = {line.strip("/") for line in read_skill("start-project").split()}
    assert rules_check.MACHINE_COMPONENTS <= lines


def test_the_markers_of_the_pages_are_the_ones_the_check_counts():
    """The check sets the variable and counts what each marker prints."""
    text = read("skills/start-project/needs-marker.md")
    r, web = text.split("## Web or mobile app")
    for part, printed_as in ((r, 'paste0("needs: "'), (web, "[needs ${")):
        assert "STANDARDS_NO_NEEDS" in part
        assert printed_as in part


def below_its_doc_comment(text):
    """Return an R file's lines less those of its roxygen comment."""
    return [line for line in text.splitlines() if not line.startswith("#'")]


def test_the_r_fixtures_needs_helper_is_the_one_the_page_gives():
    """The R tests run the fixture's copy of the page's helper."""
    page = read("skills/start-project/needs-marker.md")
    given = page.split("```r\n")[1].split("```")[0]
    copy = ROOT / "tests/fixtures/r-analysis/tests/testthat/helper-needs.R"
    held = copy.read_text(encoding="utf-8")
    assert below_its_doc_comment(held) == below_its_doc_comment(given)

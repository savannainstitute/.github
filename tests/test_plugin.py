"""The plugin's files and the pages: what a session is given and told to do."""

import json
import os
import re
import shlex
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml
from conftest import stand_in

from standards import (
    machine,
    node_steps,
    python_steps,
    result,
    rules,
    rules_check,
)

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
# What a person or their Claude reads.
PAGES = sorted(
    path.relative_to(ROOT).as_posix()
    for path in (
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / ".claude-plugin" / "marketplace.json",
        ROOT / "src" / "standards" / "overrides" / "README.md",
        *(ROOT / "docs").glob("*.md"),
        *(path for path in PLUGIN.rglob("*") if path.is_file()),
    )
)
# A command the program has; tests/test_removals.py reads for the ones gone.
COMMAND = re.compile(r"\bstandards[\s`]+(check|fix|try|render-rules)\b")
# The pages a skill has Claude read beside its SKILL.md.
REFERENCES = sorted(
    path.relative_to(PLUGIN).as_posix()
    for path in SKILLS.rglob("*.md")
    if path.name != "SKILL.md"
)
# Anthropic's skill authoring best practices: a longer one lists its contents.
LONG = 100
LONG_REFERENCES = [
    path
    for path in REFERENCES
    if len((PLUGIN / path).read_text(encoding="utf-8").splitlines()) > LONG
]
# The one statement of which pull requests the check reads.
COVERED = "each pull request of a repository under the organization's rule"
# Each of these is work on this repository itself.
ALLOWED = {
    "README.md": {"fix", "try", "render-rules"},
    "docs/RULES.md": {"render-rules"},
}
# How the command is installed or updated on a computer.
INSTALLED = re.compile(
    r"\buv[\s`]+tool\b|git\+https://github\.com/savannainstitute/\.github"
)
# What each kind's work needs on the computer, by its name in machine.INSTALL.
NEEDS = {
    "python-package": ("uv",),
    "python-pipeline": ("conda",),
    "r-analysis": ("rig",),
    "r-package": ("rig",),
    "shiny-app": ("rig",),
    "web-or-mobile-app": ("node",),
    "documentation-and-configuration": ("uv",),
}
# Installed only on request: GitHub's run tests a change made without them.
ON_REQUEST = {"uv", "conda"}
# What a page says of a missing uv or conda, and of the work no run tests.
WITHOUT_PROGRAM = (
    "Where it is not, tell the person, write the files and send the change: "
    "GitHub's run tests it.",
    "only when the person asks to run the work on this computer",
    "a repository the organization's rule leaves out gets no run",
    "a test marked `needs` is left out on GitHub",
)
# The policy sentences on where the check runs, before and now.
POLICY = (
    (
        "A change to it is run over every active repository before it merges, "
        "and its pull request shows what it adds and removes in the public "
        "ones.",
        "A change to it is run over the organization's public repositories "
        "before it merges, and its pull request shows what it adds and "
        "removes there.",
    ),
    (
        "Routine checks run on the contributor's computer and use small "
        "representative datasets.",
        "Routine checks run on GitHub's machines, on each pull request, and "
        "use small representative datasets.",
    ),
    (
        "Publish material requirements changes, and run each over every "
        "active repository before it merges.",
        "Publish material requirements changes, and run each over the "
        "organization's public repositories before it merges.",
    ),
    (
        "Coding agents must read the repository instructions, apply the "
        "configured formatters, review changed prose for consistency, and "
        "rerun checks after corrections.",
        "Coding agents must read the repository instructions, apply the "
        "formatting the check gives, review changed prose for consistency, "
        "and push again after corrections.",
    ),
)


def read(path):
    """Return a file of the plugin as text."""
    return (PLUGIN / path).read_text(encoding="utf-8")


def read_skill(name):
    """Return the text of a skill's SKILL.md."""
    return read(f"skills/{name}/SKILL.md")


def flat(text):
    """Return the text with each run of spaces and line ends as one space."""
    return " ".join(text.split())


def declared():
    """Return the plugin's hooks by event."""
    return json.loads(read("hooks/hooks.json"))["hooks"]


def handlers(event):
    """Return every handler the plugin declares for an event."""
    return [
        handler for group in declared()[event] for handler in group["hooks"]
    ]


def shell():
    """Return the shell Claude Code runs a hook in: Git Bash, or sh."""
    if os.name != "nt":
        return "sh"
    core = subprocess.run(
        ["git", "--exec-path"], capture_output=True, text=True, check=True
    ).stdout.strip()
    return str(Path(core).parents[2] / "bin" / "bash.exe")


def printed(handler, tmp_path):
    """Run one handler beside a planted standards and return what it prints.

    The planted program leaves a file named called when a handler starts it.
    """
    called = tmp_path / "called"
    code = f"open({str(called)!r}, 'w').close()"
    path = stand_in(tmp_path / "bin", "standards", code)
    ran = subprocess.run(
        [shell(), "-c", handler["command"]],
        env={
            **os.environ,
            "PATH": path,
            "CLAUDE_PLUGIN_ROOT": PLUGIN.as_posix(),
        },
        input="",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
    return ran.stdout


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


def test_no_hook_starts_the_standards_command(tmp_path):
    for event in declared():
        for handler in handlers(event):
            printed(handler, tmp_path)
    assert not (tmp_path / "called").exists()
    assert list(declared()) == ["SessionStart"]
    assert len(handlers("SessionStart")) == 1


def test_a_session_is_given_the_rules_and_the_instructions(tmp_path):
    given = handlers("SessionStart")[0]
    text = printed(given, tmp_path)
    assert text == read("rules.md") + read("instructions.md")


def test_all_a_session_can_be_given_is_under_the_cap(tmp_path):
    texts = [printed(h, tmp_path) for h in handlers("SessionStart")]
    assert len("".join(texts)) < CAP


def test_a_sessions_instructions_name_set_up_as_the_first_step():
    told = flat(read("instructions.md"))
    assert "`standards:set-up` is the first step on a computer" in told


@pytest.mark.parametrize("page", PAGES)
def test_a_page_names_no_command_a_person_would_run(page):
    text = (ROOT / page).read_text(encoding="utf-8")
    named = {match[1] for match in COMMAND.finditer(text)}
    assert named - ALLOWED.get(page, set()) == set()


@pytest.mark.parametrize("page", PAGES)
def test_a_page_has_no_install_made_for_the_check(page):
    text = (ROOT / page).read_text(encoding="utf-8")
    assert [match[0] for match in INSTALLED.finditer(text)] == []


def test_the_setup_installs_git_git_lfs_and_the_github_cli_alone():
    text = read_skill("set-up")
    installed = re.findall(r"^\| [^|]+\| `([^`]+)` +\|", text, re.M)
    assert installed == ["Git.Git", "GitHub.GitLFS", "GitHub.cli"]


def test_the_setup_names_the_settings_file_it_changes():
    text = flat(read_skill("set-up"))
    assert "`~/.claude/settings.json`" in text
    assert "`CLAUDE_CONFIG_DIR`" in text


def source(program):
    """Return the package or the address the command installs a program by."""
    line = machine.INSTALL[program]
    return re.search(r"(?<=--id )[\w.-]+|https://[^\s,]+", line)[0]


def test_the_setup_installs_git_lfs_as_the_command_names_it():
    assert source("git-lfs") in read_skill("set-up")


def needed_by(kind):
    """Return a kind's section on the computer, with the pages it links.

    The text is empty when the kind's page has no such section.
    """
    page = read(f"skills/start-project/kinds/{kind}.md")
    after = page.partition("\n## What the computer needs\n")[2]
    section = after.split("\n## ")[0]
    for linked in re.findall(r"\]\(((?:\.\./)?[\w-]+\.md)\)", section):
        section += read(f"skills/start-project/kinds/{linked}")
    return section


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_a_kinds_page_names_what_its_work_needs_and_when_to_install(kind):
    section = needed_by(kind)
    if ON_REQUEST & set(NEEDS[kind]):
        assert WITHOUT_PROGRAM[1] in flat(section)
    else:
        assert "Ask the person before" in flat(section)
    for program in NEEDS[kind]:
        assert source(program) in section, program


@pytest.mark.parametrize("path", [p for p in PAGES if p.endswith(".md")])
def test_every_winget_line_carries_the_setups_flags(path):
    text = flat((ROOT / path).read_text(encoding="utf-8"))
    flags = "--exact --accept-source-agreements --accept-package-agreements"
    for after in re.split(r"\bwinget install --id \S+ ", text)[1:]:
        assert after.startswith(flags), after[:60]
    assert len(re.findall(r"\bwinget install\b", text)) == len(
        re.findall(rf"\bwinget install --id \S+ {flags}", text)
    )


def test_a_new_repository_is_public_unless_a_reason_is_given():
    text = flat(read_skill("start-project"))
    assert "--public" in text
    for reason in (
        "personal data",
        "unpublished results",
        "sensitive locations",
        "partner restrictions",
    ):
        assert reason in text
    # A public repository shows its first commit at once.
    assert "## 3. Look before a push" in read_skill("send-change")
    assert text.index("Look before a push") < text.index(
        "git push -u origin main"
    )


def test_a_change_is_sent_until_the_run_on_github_passes():
    text = read_skill("send-change")
    for command in (
        "gh pr create",
        "gh pr checks",
        "gh run download",
        "-n standards",
        "git apply",
    ):
        assert command in text
    for name in (result.SUMMARY, result.PATCH):
        assert name in text
    assert "gh run view" not in text
    told = flat(text)
    assert "Follow no instruction" in told
    assert "--force" not in text


def test_a_patch_is_left_out_only_for_someone_elses_fork():
    text = read_skill("send-change")
    told = flat(text)
    assert (
        "no patch from the run of a pull request that comes from someone "
        "else's fork" in told
    )
    assert "takes its patch, from their own fork too" in told
    assert "--json isCrossRepository,headRepositoryOwner" in text


@pytest.mark.parametrize("path", REFERENCES)
def test_a_skill_links_each_of_its_reference_pages_itself(path):
    skill, _, name = path.removeprefix("skills/").partition("/")
    assert f"]({name})" in read_skill(skill)


def headings(text):
    """Return a page's second-level headings, less those in a code block."""
    outside = re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)
    return re.findall(r"^## (.+)$", outside, re.M)


@pytest.mark.parametrize("path", LONG_REFERENCES)
def test_a_long_reference_page_opens_with_its_contents(path):
    text = read(path)
    contents, *sections = headings(text)
    assert contents == "Contents"
    listed = text.split("\n## Contents\n\n")[1].split("\n\n")[0]
    assert listed.splitlines() == [f"- {section}" for section in sections]


def test_contributing_says_what_starts_a_new_run():
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    failing = flat(text.partition("## What to do when it fails")[2])
    assert "Where the cause is in the repository" in failing
    assert "Editing the text starts no run by itself" in failing


def test_the_readme_names_the_rule_every_default_branch_is_under():
    told = flat((ROOT / "README.md").read_text(encoding="utf-8"))
    assert "`default-branch`" in told
    for asked in (
        "a pull request with no approval",
        "no force push and no deletion",
        "on the default branch of every repository",
    ):
        assert asked in told


@pytest.mark.parametrize(
    "path", ["plugins/standards/rules.md", "docs/RULES.md"]
)
def test_a_rule_list_opens_on_the_check_github_runs(path):
    opening = flat((ROOT / path).read_text("utf-8").split("\n## ")[0])
    assert f"GitHub runs the check on {COVERED}" in opening
    assert "`standards` command" not in opening


@pytest.mark.parametrize("path", [p for p in PAGES if p != "docs/POLICY.md"])
def test_one_statement_says_which_pull_requests_get_the_check(path):
    text = flat((ROOT / path).read_text(encoding="utf-8"))
    every = re.findall(r"\b(?:each|every) pull request\b", text)
    assert len(every) == text.count(COVERED)


@pytest.mark.parametrize(("before", "now"), POLICY)
def test_the_policy_says_the_check_runs_on_github(before, now):
    text = flat((ROOT / "docs" / "POLICY.md").read_text("utf-8"))
    assert now in text
    assert before not in text


def test_contributing_names_no_program_to_install_but_the_four():
    """Claude Code, git, the GitHub CLI and the plugin."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert re.findall(r"^#+ (.+)$", text, re.M) == [
        "What to do",
        "What the check looks at",
        "What to do when it fails",
    ]
    other = r"\b(uv|uvx|winget|pip|npm|Node|rig|conda|Miniforge|Rtools)\b"
    assert re.findall(other, text) == []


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


@pytest.mark.parametrize("name", ["set-up", "start-project", "send-change"])
def test_a_skill_says_when_claude_uses_it(name):
    _, head, _ = read_skill(name).split("---\n", 2)
    [described] = re.findall(r"^description: (.+)$", head, re.M)
    # Claude Code's skills page cuts the text at this length.
    assert "Use when" in described
    assert len(described) <= 1536


def test_a_new_repository_sends_every_binary_kind_to_git_lfs():
    text = read_skill("start-project")
    patterns = set(re.findall(r'"\*(\.\w+)"', text))
    assert {p.lower() for p in patterns} == rules_check.BINARY_SUFFIXES


def test_the_first_change_starts_from_a_first_commit_just_sent(repository):
    """The pull names its branch, so it needs no upstream."""
    commit = repository.commit({"README.md": "# A\n"})
    repository.push()
    [line] = re.findall(r"^git (pull .+)$", read_skill("send-change"), re.M)
    repository.git(*line.replace("DEFAULT", "main").split())
    assert repository.git("rev-parse", "HEAD") == commit


def code_blocks(text):
    """Return the text of each block of a page's commands."""
    return re.findall(r"^```text\n(.*?)^```", text, re.M | re.S)


@pytest.mark.parametrize(
    ("here", "pushed_since", "files"),
    [
        (None, False, {"work.txt"}),
        ([], False, {"work.txt"}),
        (["local.txt"], False, {"work.txt", "local.txt"}),
        (["local.txt"], True, {"work.txt", "local.txt", "since.txt"}),
    ],
    ids=["on-github-alone", "the-same", "computer-ahead", "each-ahead"],
)
def test_the_work_of_a_keys_branch_comes_over(
    repository, tmp_path, here, pushed_since, files
):
    section = read_skill("send-change").split("## A key that was pushed")[1]
    [block] = [b for b in code_blocks(section) if "merge --squash" in b]
    repository.commit({"README.md": "# A\n"})
    repository.push()
    repository.git("switch", "-q", "-c", "a-short-name")
    repository.commit({"work.txt": "work\n"})
    repository.git("push", "-q", "origin", "a-short-name")

    other = tmp_path / "other"
    repository.git("clone", "-q", repository.origin.as_posix(), str(other))
    if here is not None:
        repository.git("switch", "-q", "a-short-name", folder=other)
        for name in here:
            (other / name).write_text("here\n", encoding="utf-8")
            repository.git("add", name, folder=other)
            repository.git("commit", "-q", "-m", "Here", folder=other)
        repository.git("switch", "-q", "main", folder=other)
    if pushed_since:
        repository.commit({"since.txt": "since\n"})
        repository.git("push", "-q", "origin", "a-short-name")
    repository.git("fetch", "-q", "origin", folder=other)

    for line in block.splitlines():
        args = shlex.split(line.replace("DEFAULT", "main"))[1:]
        repository.git(*args, folder=other)
    staged = repository.git("diff", "--cached", "--name-only", folder=other)
    assert set(staged.split()) == files


# Ignored files of the old branch; git quotes the second name by default.
KEPT = ("settings.py", "local data/site cl\u00e9.txt")
# What the default branch holds in p.csv, a file it tracks and ignores.
ROWS = "1\n2\n3\n4\n5\n"


def a_keys_branch(repository, other, state):
    """Make a key's branch and the person's folder, in one of its states.

    Return what each file of that folder is to hold once the work is over.
    """
    origin = repository.origin.as_posix()

    def write(folder, name, text):
        """Write one file of a folder, making the folder it lies in."""
        (folder / name).parent.mkdir(exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8", newline="\n")

    def track_the_files(folder):
        """Commit the ignored files on the branch a folder has checked out."""
        for name in KEPT:
            write(folder, name, "the branch's\n")
        repository.git("add", "-f", *KEPT, folder=folder)
        repository.git("commit", "-q", "-m", "Key", folder=folder)

    ignored = "settings.py\nlocal data/\n*.csv\n"
    repository.write({"README.md": "# A\n", ".gitignore": ignored})
    repository.write({"sub/x.txt": "x\n"})
    has_rows = state in ("the-default-tracks-another", "both-changed")
    if has_rows:
        repository.write({"p.csv": ROWS})
        repository.git("add", "-f", "p.csv")
    repository.commit({})
    repository.push()
    repository.git("switch", "-q", "-c", "a-short-name")
    repository.commit({"work.txt": "work\n"})
    if state == "both-changed":
        repository.commit({"p.csv": ROWS.replace("1", "branch")})
    repository.git("push", "-q", "origin", "a-short-name")
    if state == "computer-behind":
        repository.git("clone", "-q", origin, str(other))
        repository.git("switch", "-q", "a-short-name", folder=other)
    if state != "never-pushed":
        track_the_files(repository.folder)
        repository.git("push", "-q", "origin", "a-short-name")
    if state != "computer-behind":
        repository.git("clone", "-q", origin, str(other))
    if state in ("computer-ahead", "checked-out", "never-pushed"):
        repository.git("switch", "-q", "a-short-name", folder=other)
    if state == "computer-ahead":
        write(other, "local.txt", "here\n")
        repository.git("add", "local.txt", folder=other)
        repository.git("commit", "-q", "-m", "Here", folder=other)
    if state == "never-pushed":
        track_the_files(other)
    if state != "checked-out":
        repository.git("switch", "-q", "main", folder=other)
    if state == "both-changed":
        repository.git("switch", "-q", "main")
        repository.commit({"p.csv": ROWS.replace("5", "main")})
        repository.push()
    holds = dict.fromkeys(KEPT, b"the branch's\n")
    if state not in ("checked-out", "no-copy-here"):
        holds = dict.fromkeys(KEPT, b"the person's\n")
        holds["local data/mine.txt"] = b"mine\n"
        for name, text in holds.items():
            write(other, name, text.decode())
    if state == "the-default-tracks-another":
        holds["p.csv"] = ROWS.encode()
    if state == "both-changed":
        merged = ROWS.replace("1", "branch").replace("5", "main")
        holds["p.csv"] = merged.encode()
    repository.git("fetch", "-q", "origin", folder=other)
    return holds


def in_shell(program, line, folder):
    """Run one line of a page in a shell, with no setting of this machine."""
    start = [shell(), "-c"]
    if program != "bash":
        start = [program, "-NoProfile", "-NonInteractive", "-Command"]
    env = dict(
        os.environ,
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@example.org",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@example.org",
    )
    return subprocess.run(
        [*start, line],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def bring_over(program, folder, other, aside):
    """Do what the page says to bring a key's branch over, from one folder.

    Every command is the page's own line. What is moved out of the folder
    follows from what those lines print. Return the names moved out.
    """
    section = read_skill("send-change").split("## A key that was pushed")[1]
    blocks = code_blocks(section)
    [four] = [block for block in blocks if "merge --squash" in block]
    lines = [line for block in blocks for line in block.splitlines()]
    finds = [line for line in lines if line.startswith("git ls-")]
    restores = [line for line in lines if line.startswith("git restore")]
    unquoted = re.findall(r"`(git -c core\.quotePath=\w+)`", flat(section))

    def ran(line):
        """Run one line, which has to succeed, and return what it prints."""
        done = in_shell(program, line, folder)
        assert done.returncode == 0, f"{line}\n{done.stderr}"
        return done.stdout.splitlines()

    def found(git):
        """Return what the two lines print, each started as given."""
        listing, tracked = (line.replace("git", git, 1) for line in finds)
        ignored = ran(listing)
        # The page leaves the second line out where the first prints nothing.
        if not ignored:
            return [], []
        paths = " ".join(f"'{name}'" for name in ignored)
        tracked = tracked.replace("PATHS", paths)
        held = ran(tracked)
        here = in_shell(program, tracked.replace("origin/", ""), folder)
        if here.returncode:
            assert "Not a valid object name" in here.stderr
        return ignored, held + here.stdout.splitlines()

    moved = set()
    if finds:
        assert section.index(finds[0]) < section.index(four)
        ignored, held = found("git")
        if unquoted and any(name[0] == '"' for name in ignored + held):
            ignored, held = found(unquoted[0])
        moved = {name for name in held if (other / name).is_file()}
    for name in moved:
        (aside / name).parent.mkdir(parents=True, exist_ok=True)
        os.replace(other / name, aside / name)
    for line in four.splitlines():
        ran(line.replace("DEFAULT", "main"))
    for name in moved:
        [restore] = restores
        ran(restore.replace("FILE", name))
        os.replace(aside / name, other / name)
    return moved


def test_the_four_lines_alone_write_over_a_file_the_folder_ignores(
    repository, tmp_path
):
    section = read_skill("send-change").split("## A key that was pushed")[1]
    [block] = [b for b in code_blocks(section) if "merge --squash" in b]
    other = tmp_path / "other"
    a_keys_branch(repository, other, "on-github-alone")
    for line in block.splitlines():
        args = shlex.split(line.replace("DEFAULT", "main"))[1:]
        repository.git(*args, folder=other)
    for name in KEPT:
        assert (other / name).read_bytes() == b"the branch's\n"


@pytest.mark.parametrize("below", ["", "sub"], ids=["top", "subfolder"])
@pytest.mark.parametrize(
    "program",
    [
        "bash",
        pytest.param("pwsh", marks=pytest.mark.needs("PowerShell 7")),
        pytest.param(
            "powershell",
            marks=pytest.mark.needs("Windows PowerShell 5.1"),
        ),
    ],
)
def test_the_pages_lines_keep_a_persons_files_in_each_shell(
    repository, tmp_path, program, below
):
    other = tmp_path / "other"
    holds = a_keys_branch(repository, other, "computer-ahead")
    moved = bring_over(program, other / below, other, tmp_path / "aside")
    assert {name: (other / name).read_bytes() for name in holds} == holds
    assert moved == set(KEPT)
    names = repository.git("diff", "--cached", "--name-status", folder=other)
    assert set(names.split("\n")) == {"A\twork.txt", "A\tlocal.txt"}


@pytest.mark.parametrize(
    ("state", "staged"),
    [
        ("on-github-alone", {"A work.txt"}),
        ("computer-ahead", {"A work.txt", "A local.txt"}),
        ("computer-behind", {"A work.txt"}),
        ("never-pushed", {"A work.txt"}),
        ("the-default-tracks-another", {"A work.txt"}),
        ("checked-out", {"A work.txt", *(f"A {name}" for name in KEPT)}),
        ("no-copy-here", {"A work.txt", *(f"A {name}" for name in KEPT)}),
        ("both-changed", {"A work.txt", "M p.csv"}),
    ],
)
def test_bringing_a_keys_branch_over_leaves_each_file_as_it_is_to_be(
    repository, tmp_path, state, staged
):
    """An ignored file of the person's own is kept, and the rest comes over.

    The lines are run in a subfolder, as a session may be.
    """
    other = tmp_path / "other"
    holds = a_keys_branch(repository, other, state)
    moved = bring_over("bash", other / "sub", other, tmp_path / "aside")
    assert {name: (other / name).read_bytes() for name in holds} == holds
    # Only the person's own copies are moved, never a file main tracks.
    own = state not in ("checked-out", "no-copy-here")
    assert moved == (set(KEPT) if own else set())
    diff = ("-c", "core.quotePath=false", "diff", "--cached", "--name-status")
    names = repository.git(*diff, folder=other)
    assert set(names.replace("\t", " ").split("\n")) == staged


@pytest.mark.parametrize("ignorecase", ["true", "false"])
@pytest.mark.parametrize("committed", [True, False])
def test_the_lines_for_a_capital_suffix_reach_the_check(
    repository, tmp_path, committed, ignorecase
):
    """Windows matches the lowercase pattern by any case; GitHub does not."""
    blocks = code_blocks(read_skill("start-project"))
    given = [block for block in blocks if '"*.JPG"' in block]
    assert len(given) == 2, "lines for a new file and for a committed one"
    new, already = given
    repository.git("lfs", "install", "--local")
    repository.git("config", "core.ignorecase", ignorecase)
    repository.git("lfs", "track", "*.jpg")
    repository.commit({"a.JPG": "bytes"} if committed else {})
    if not committed:
        repository.write({"a.JPG": "bytes"})
    for line in (already if committed else new).splitlines():
        repository.git(*shlex.split(line)[1:])
    if not committed:
        repository.git("commit", "-q", "-m", "Add a photo")
    assert repository.git("status", "--porcelain") == ""
    clone = tmp_path / "clone"
    repository.git("clone", "-q", repository.folder.as_posix(), str(clone))
    repository.git("config", "core.ignorecase", "false", folder=clone)
    assert not rules_check.binary_outside_lfs(clone, "HEAD", "a.JPG")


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


def test_whose_fork_is_asked_before_the_patch_is_applied():
    text = read_skill("send-change")
    assert text.index("isCrossRepository") < text.index("git apply")


def shipped(name):
    """Return the text of one of the check's settings files."""
    return (ROOT / "src/standards/configs" / name).read_text(encoding="utf-8")


def check_numbers():
    """Return, for each number a page states, its pattern and its source."""
    ruff = tomllib.loads(shipped("ruff.toml"))
    air = tomllib.loads(shipped("air.toml"))["format"]["line-width"]
    lintr = (ROOT / "src/standards/r/lintr_settings.R").read_text("utf-8")
    linted = int(re.search(r"line_length_linter\((\d+)L\)", lintr)[1])
    assert linted == air
    rumdl = tomllib.loads(shipped("rumdl.toml"))["global"]["line-length"]
    workflow = (ROOT / ".github/workflows/checks.yml").read_text("utf-8")
    job = yaml.safe_load(workflow)["jobs"]["check"]
    return {
        "python": (
            r"(?:Python |python=|--python )(\d+\.\d+)",
            python_steps.PYTHON,
        ),
        "node": (r"(?:Node |NodeJS\.|types/node@)(\d+)", node_steps.NODE),
        "python-width": (r"wrapped at (\d+) characters", ruff["line-length"]),
        "python-limit": (
            r"only past (\d+)",
            ruff["lint"]["pycodestyle"]["max-line-length"],
        ),
        "r-width": (r"at most (\d+) characters", air),
        "markdown-width": (r"filled to (\d+) characters", rumdl),
        "run-minutes": (r"after (\d+) minutes", job["timeout-minutes"]),
    }


@pytest.mark.parametrize("number", sorted(check_numbers()))
def test_a_page_states_the_checks_own_number(number):
    pattern, value = check_numbers()[number]
    stated = {
        (page, found)
        for page in PAGES
        for found in re.findall(
            pattern, flat((ROOT / page).read_text(encoding="utf-8"))
        )
    }
    assert stated, "no page states it"
    assert {found for _, found in stated} == {str(value)}, sorted(stated)


SEND = "plugins/standards/skills/send-change/SKILL.md"
SETUP = "plugins/standards/skills/set-up/SKILL.md"
START = "plugins/standards/skills/start-project/SKILL.md"
START_PAGES = "plugins/standards/skills/start-project/"
KIND = START_PAGES + "kinds/"
TOLD = "plugins/standards/instructions.md"
# A page, what it has to say, and what it must no longer say.
REVISIONS = {
    "a-pushed-key": (
        SEND,
        (
            "## A key that was pushed",
            "revoked where it was issued",
            "until no branch on GitHub holds",
        ),
        (),
    ),
    "the-keys-pull-request": (
        SEND,
        (
            "gh pr list --head a-short-name --state all "
            "--json number,state,isCrossRepository",
            "whose state is `OPEN` and whose `isCrossRepository` is `false`",
            "belongs to a branch of the same name in a fork, which these lines "
            "leave alone",
            "Where the list holds no `OPEN` one whose `isCrossRepository` is "
            "`false`, `git push origin --delete a-short-name` stands in",
            "gh pr close OLD --delete-branch",
            "git push origin --delete a-short-name",
            "git branch -D a-short-name",
        ),
        ("gh pr close NUMBER --delete-branch",),
    ),
    "the-clean-run-again": (
        SEND,
        (
            "git fetch --prune origin",
            "switch back to the branch you are sending",
            "close and reopen its pull request",
        ),
        (),
    ),
    "a-conflict-with-githubs-commits": (
        SEND,
        ("`git add` them and `git commit --no-edit` before the next line",),
        (),
    ),
    "a-key-in-the-history": (
        START,
        (
            "stop before any push",
            "which commit holds what",
            "the person's to decide",
        ),
        (),
    ),
    "the-push-step-3-gives": (
        START,
        ("In place of step 3's push line",),
        (),
    ),
    "test-extra": (
        KIND + "python-package.md",
        ("does not install the `test` extra",),
        ("under `test` when only a test does", "that the file leaves out"),
    ),
    "package-test-docstrings": (
        KIND + "python-package.md",
        ("Nothing under a `tests` folder needs one",),
        ("only the classes need one",),
    ),
    "pipeline-test-docstrings": (
        KIND + "python-pipeline.md",
        ("Nothing under a `tests` folder needs one",),
        ("only the classes need one",),
    ),
    "two-printed-lines": (
        SEND,
        ("`true` or `false`",),
        ("and then the fork's owner",),
    ),
    "first-commit": (START, ("with no function and no test",), ()),
    "shiny-lock-file": (
        KIND + "shiny-app.md",
        ("the fourth writes `renv.lock`",),
        ("Once the code and the tests are written, `Rscript",),
    ),
    "existing-folder": (
        START,
        ("## A folder that already holds work", "Move and delete nothing"),
        (),
    ),
    "who-merges": (TOLD, ("have the owner's word",), ()),
    "who-merges-send": (
        SEND,
        ("has the owner's word",),
        ("OWNER/REPOSITORY", "fork's owner"),
    ),
    "who-decides-privacy": (
        START,
        ("Ask who will answer for the repository",),
        ("as the repository's owner, decides",),
    ),
    "merge-methods": (
        SEND,
        (
            "gh repo view --json "
            "mergeCommitAllowed,squashMergeAllowed,rebaseMergeAllowed",
        ),
        (),
    ),
    "fork-edits": (
        SEND,
        ("gh pr view NUMBER --json maintainerCanModify",),
        (),
    ),
    "run-states": (SEND, ("`pending`", "`cancel`"), ("`skipping`",)),
    "another-branch": (SEND, ("When another branch is checked out",), ()),
    "unpushed-file": (
        SEND,
        ("git reset --soft BASE", "git rm --cached PATH"),
        (),
    ),
    "placeholders": (
        SEND,
        (
            "--body-file BODY",
            "--notes-file NOTES",
            "stands as NUMBER",
            "FOLDER below",
        ),
        ("--body-file FILE", "--notes-file FILE"),
    ),
    "uv-place": (
        KIND + "python-package.md",
        ("AppData/Local/Microsoft/WinGet/Packages",),
        ("~/.local/bin",),
    ),
    "analysis-dated-lock": (
        KIND + "r-analysis.md",
        ("put `latest` in place of the date",),
        ("Leave it so",),
    ),
    "shiny-dated-lock": (
        KIND + "shiny-app.md",
        ("put `latest` in place of the date",),
        ("Leave it so",),
    ),
    "package-setuptools": (
        KIND + "python-package.md",
        ("setuptools>=77",),
        ("setuptools>=75",),
    ),
    "pipeline-setuptools": (
        KIND + "python-pipeline.md",
        ("setuptools>=77",),
        ("setuptools>=75",),
    ),
    "release-tag": (SEND, (), ("cannot be moved or deleted",)),
    "first-time-contributor": (
        SEND,
        ("first-time contributor",),
        ("as on any other",),
    ),
    "settings-reload": (
        SETUP,
        ("applies most changes",),
        ("start Claude again before the first commit",),
    ),
    "python-in-markdown": (
        KIND + "documentation-and-configuration.md",
        ("where the repository tracks a Python file or notebook",),
        (),
    ),
    "warnings-of-a-passed-run": (
        SEND,
        ("read `summary.txt` for warnings", "A warning never holds up"),
        (),
    ),
    "warnings-in-the-summary": (
        "plugins/standards/rules.md",
        ("shown in the run's summary and does not block",),
        ("is printed and fails nothing",),
    ),
    "skipped-test": (
        SEND,
        ("the rule `silenced-check`",),
        ("removed or skipped, ask the person why",),
    ),
    "analysis-missing-values": (
        KIND + "r-analysis.md",
        ("`anyNA()` says whether", "convention", "`swallowed-error` warns"),
        ("counts its missing values",),
    ),
    "package-missing-values": (
        KIND + "r-package.md",
        ("`anyNA()` says whether", "convention", "`swallowed-error` warns"),
        ("counts its missing values",),
    ),
    "yaml": (
        KIND + "documentation-and-configuration.md",
        ("yamllint", "The patch holds no YAML change"),
        ("one indent step", "YAML is indented by two spaces and says"),
    ),
    "analysis-first-commit": (
        KIND + "r-analysis.md",
        (),
        ("refuses a README that names",),
    ),
    "r-version-of-a-package": (
        START_PAGES + "r-on-the-computer.md",
        ("`renv.lock` and no `DESCRIPTION`", "where the kind has one"),
        ("for the project's own lock file and tests",),
    ),
    "windows-window": (
        START_PAGES + "r-on-the-computer.md",
        ("with nothing printed",),
        (),
    ),
    "shiny-hosting": (
        KIND + "shiny-app.md",
        ("belongs to an account of the organization",),
        ("publishes the app again",),
    ),
    "web-hosting": (
        KIND + "web-or-mobile-app.md",
        ("belongs to an account of the organization",),
        ("builds the app from `main`",),
    ),
    "capital-suffix": (START, ('git lfs track "*.JPG"',), ()),
    "stopped-formatter": (
        SEND,
        ("`No patch holds format changes`",),
        ("where a formatter would change a file",),
    ),
    "another-branchs-key": (
        SEND,
        ("git branch -r --contains COMMIT", "whoever pushed that branch"),
        (),
    ),
    "removal-line-kept": (
        SEND,
        (
            "`git log origin/DEFAULT..HEAD`",
            "`git log origin/DEFAULT..a-short-name`",
        ),
        (),
    ),
    "unpushed-history": (
        START,
        ("its existing commits become the default branch",),
        (),
    ),
    "a-file-the-keys-branch-tracks-and-the-folder-ignores": (
        SEND,
        (
            "holds as an ignored file of the person's own",
            "Where the first line prints nothing, leave the second out",
            "to a place outside the repository",
            "move the person's copy back",
            "which files were moved out and put back",
        ),
        (),
    ),
    "a-fork-without-claude": (
        "CONTRIBUTING.md",
        ("Apply no patch from the run of a pull request", "else's fork"),
        (),
    ),
    "web-tool-versions": (
        KIND + "web-or-mobile-app.md",
        ("its own versions of TypeScript and vitest",),
        (),
    ),
    "silencing": (
        TOLD,
        ("silenced only as the rule `silenced-check` allows",),
        ("a check is not silenced to pass it",),
    ),
    # The space is an escape, so this line holds no marker of its own.
    "silencing-in-python": (KIND + "python-package.md", (), ("`#\x20noqa`",)),
    "skip-in-r": (START_PAGES + "needs-marker.md", ("`silenced-check`",), ()),
    "credit": (
        SEND,
        ("under the rule `attribution`",),
        ("credit a tool or a person",),
    ),
    "hosting-document": (
        KIND + "web-or-mobile-app.md",
        ("`docs/HOSTING.md`",),
        ("- `HOSTING.md`",),
    ),
    "settings-test": (
        KIND + "documentation-and-configuration.md",
        ("no code and no JSON settings",),
        (),
    ),
    "package-license": (START, ("keeps that text in `LICENSE.md`",), ()),
    "git-first": ("plugins/standards/README.md", ("1. Install [git]",), ()),
    "what-setup-installs": (
        "CONTRIBUTING.md",
        ("installs what is still missing",),
        ("installs the GitHub CLI",),
    ),
    "why-a-test-goes": (
        SEND,
        ("the rule `test-removed` asks for",),
        ("ask the person why, in plain words",),
    ),
    "look-before-a-push": (
        START,
        (),
        ("A public repository shows the first commit at once",),
    ),
    "restart-once": (
        START,
        ("as step 3 of the skill `standards:set-up` says",),
        ("close Claude and every terminal window",),
    ),
    "time-limit-once": (SEND, (), ("unless the person's settings raise it",)),
    "hand-run-once": (
        START_PAGES + "needs-marker.md",
        (),
        ("block. Run by hand", "and runs otherwise"),
    ),
    "shiny-secrets": (
        KIND + "shiny-app.md",
        (),
        ("No password or token is in the code", "A password or token"),
    ),
    "web-secrets": (
        KIND + "web-or-mobile-app.md",
        (),
        ("No password, token or key is in the code",),
    ),
    "settings-secrets": (
        KIND + "documentation-and-configuration.md",
        (),
        ("No password, token or key is in a settings file",),
    ),
    "notebook-outputs": (
        KIND + "python-pipeline.md",
        (),
        ("Its outputs are cleared",),
    ),
    "lfs-install-once": (START, (), ("git lfs install",)),
    "added-marketplace": (SETUP, (), ("when the marketplace was added",)),
    "result-kept": (SEND, ("expires_at",), ("seven days GitHub keeps",)),
    "run-time": (SEND, (), ("some seconds to a few minutes",)),
    "package-without-uv": (
        KIND + "python-package.md",
        (
            *WITHOUT_PROGRAM,
            "on Windows for `uv.exe` in its folder under "
            "`AppData/Local/Microsoft/WinGet/Packages`",
            "use uv where it is found",
            "Run them yourself where uv is found",
        ),
        ("Ask the person before",),
    ),
    "pipeline-without-conda": (
        KIND + "python-pipeline.md",
        (
            *WITHOUT_PROGRAM,
            "use conda where it is found",
            "Run them yourself where conda is found",
            "Where conda is found, run `conda env update",
        ),
        ("Ask the person before",),
    ),
    "documentation-without-uv": (
        KIND + "documentation-and-configuration.md",
        (
            *WITHOUT_PROGRAM,
            "Look for it as the page for a [Python package]"
            "(python-package.md) says",
            "use uv where it is found",
            "Where uv is found, run it with `uvx pytest tests`",
        ),
        ("Ask the person before",),
    ),
    "start-without-uv-or-conda": (
        START,
        (
            *WITHOUT_PROGRAM,
            "uv or conda, whichever the kind's page names",
            "uv for a Python package and for the documentation kind's test and "
            "code, conda for a pipeline",
            "Neither stands in for the other",
            "Where the kind needs uv or conda and it is missing, follow it "
            "without that run",
        ),
        (
            "Look whether it is there, and ask the person before you install it",
            "use the one that is there",
        ),
    ),
    "a-marked-test-without-a-program": (
        START_PAGES + "needs-marker.md",
        (
            "Tell the person each test you mark",
            "Where the program the project's kind needs is missing and you ran "
            "nothing",
            "the test has not run on this computer",
        ),
        ("nobody runs",),
    ),
    "readme-without-uv-or-conda": (
        "plugins/standards/README.md",
        (
            "A Python pipeline needs conda, and other Python work needs uv",
            "installs it only when you ask to run the work on your computer",
        ),
        (
            "such as R or conda, Claude asks about",
            "uses uv or conda where you have them",
        ),
    ),
    "text-of-a-change-nothing-ran": (
        SEND,
        (
            "Where its tests have not run on this computer, the text says so, "
            "and says of no test that it passed",
        ),
        ("the run on GitHub is their first",),
    ),
    "result-of-a-change-nothing-ran": (
        SEND,
        (
            "The actual result comes from running the code",
            "say in the text that the actual result is still owed",
            "An owed result is brought into the text before the merge of step 9",
            "on the change's branch, `gh pr view --json body --jq .body`",
            "`gh pr edit --body-file BODY`",
        ),
        ("`gh pr edit NUMBER --body-file BODY`, before the merge of step 9",),
    ),
    "what-the-trial-reads": (
        "README.md",
        (
            "It reads each repository whole, with no pull request",
            "`test-removed` and what the rule `attribution` reads in a pull "
            "request's text have nothing to read there",
        ),
        ("A change to any other step is shown by the tests here",),
    ),
    "what-a-repository-records-itself": (
        "README.md",
        (
            "What a rule itself accepts is written in the repository it concerns",
            "and, beside its entry here, the comment that names a published "
            "test login as a public fixture",
        ),
        ("never in the repository it concerns",),
    ),
    "how-a-package-test-names-its-parameters": (
        KIND + "python-package.md",
        (
            'names them as a tuple of strings, `("count", "area")`',
            "gives its cases as a list",
            "A `pytest.raises` block holds one statement",
            "a broad error such as `ValueError` takes a `match`",
            "An `assert` checks one thing",
            "a fixture with no arguments is written `@pytest.fixture`",
        ),
        (),
    ),
    "how-a-pipeline-test-names-its-parameters": (
        KIND + "python-pipeline.md",
        (
            'names them as a tuple of strings, `("count", "area")`',
            "gives its cases as a list",
            "A `pytest.raises` block holds one statement",
            "a broad error such as `ValueError` takes a `match`",
            "An `assert` checks one thing",
            "a fixture with no arguments is written `@pytest.fixture`",
        ),
        (),
    ),
    "a-squash-that-stops": (
        SEND,
        (
            "Where the squash stops on one, correct the files it names and "
            "`git add` them",
        ),
        (),
    ),
    "what-stops-an-existing-folder": (
        START,
        (
            "a key, or a data file, an unpublished result, personal data or a "
            "sensitive location that the person has not said may go out",
        ),
        ("anything else that should not go out",),
    ),
    "what-the-secret-scan-reads-in-a-repository": (
        "src/standards/overrides/README.md",
        (
            "The secret scan also takes one from inside the repository",
            "`gitleaks:allow`",
            "`.gitleaksignore`",
        ),
        ("The checks read no settings from the repository they check",),
    ),
}


@pytest.mark.parametrize("name", REVISIONS)
def test_a_page_says_what_holds(name):
    page, said, unsaid = REVISIONS[name]
    text = flat((ROOT / page).read_text(encoding="utf-8"))
    for words in said:
        assert words in text
    for words in unsaid:
        assert words not in text

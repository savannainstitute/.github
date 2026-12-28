"""`standards try` compares two installed versions of the check over clones."""

import re
import shutil
from pathlib import Path

import pytest
from conftest import Repository, stand_in

import standards as package

README = "# Planted\n\nA planted repository.\n"
SOURCE = Path(package.__file__).parent
START = (
    "import sys\n\nsys.path.insert(0, {folder!r})\n\n"
    "from standards import cli\n\nraise SystemExit(cli.main())\n"
)


def installed(folder, source=SOURCE):
    """Return the path of a program that runs the package in a folder."""
    stand_in(folder, "standards", START.format(folder=str(source.parent)))
    return str(folder / "standards")


@pytest.fixture
def clones(tmp_path):
    """Return a function that plants a folder of clones, {name: files}."""

    def plant(repositories):
        folder = tmp_path / "clones"
        folder.mkdir()
        for name, files in repositories.items():
            made = Repository(tmp_path / "made", name)
            if files:
                made.commit({"README.md": README, **files})
                made.push()
            origin = made.origin.as_posix()
            made.git("clone", "-q", origin, str(folder / name))
        return folder

    return plant


@pytest.fixture
def tried(repository, standards):
    """Return a function that runs `standards try`."""

    def run(old, new, folder, **variables):
        named = ("--old", old, "--new", new, str(folder))
        return standards(repository, "try", *named, **variables)

    return run


def part(output, name):
    """Return what the report says of one repository."""
    return output.split(f"### {name}\n")[1].split("### ")[0]


CODE = '"""Hold one value."""\n\nimport os\n\nVALUE = 1\n'


def test_an_added_and_a_removed_finding_are_reported(clones, tried, tmp_path):
    """The old version has no F401 and asks for a document start in YAML."""
    old = tmp_path / "old" / "standards"
    shutil.copytree(SOURCE, old, ignore=shutil.ignore_patterns("__pycache__"))
    for name, today, other in (
        ("ruff.toml", "[lint]\n", '[lint]\nignore = ["F401"]\n'),
        ("yamllint.yaml", "start: disable", "start: {level: error}"),
    ):
        config = old / "configs" / name
        text = config.read_text("utf-8")
        assert text.count(today) == 1
        config.write_text(text.replace(today, other), encoding="utf-8")
    test = "def test_sum():\n    assert 1 + 1 == 2\n"
    folder = clones(
        {
            "one": {"src/a.py": CODE, "tests/test_a.py": test},
            "two": {"a.yml": "a: 1\n"},
        }
    )
    page = tmp_path / "page.md"
    result = tried(
        installed(tmp_path / "before", old),
        installed(tmp_path / "after"),
        folder,
        GITHUB_STEP_SUMMARY=str(page),
        GITHUB_ACTIONS="true",
    )
    assert result.returncode == 0, result.stdout
    one, two = part(result.stdout, "one"), part(result.stdout, "two")
    assert "Before the change: passed. With it: failed." in one
    assert re.search(r"^\+ .*F401", one, re.M), one
    dropped = re.findall(r"^- .*", one, re.M)
    assert dropped == ["- All checks passed!", "- passed"], one
    assert "Before the change: failed. With it: passed." in two
    assert re.search(r"^- .*document start", two, re.M), two
    assert re.findall(r"^\+ .*", two, re.M) == ["+ passed"], two
    written = page.read_text("utf-8")
    assert written.startswith("## What the change to the check adds")
    assert written.rstrip() in result.stdout
    assert "::error" not in result.stdout


# Every kind of file a step that is left out would start a program for.
EACH_KIND = {
    "pyproject.toml": "[project]\nname = 'a'\nversion = '1'\n",
    "environment.yml": "name: a\ndependencies:\n  - python\n",
    "package.json": '{ "name": "a" }\n',
    "package-lock.json": '{ "name": "a", "lockfileVersion": 3 }\n',
    "src/a.ts": "export const a = 1;\n",
    "src/a.py": '"""A."""\n\nVALUE = 1\n',
    "tests/test_a.py": "def test_a():\n    raise SystemExit\n",
    "tests/testthat/test-a.R": "stop()\n",
    "R/a.R": "a <- 1\n",
    ".gitattributes": "*.png filter=lfs diff=lfs merge=lfs -text\n",
}
LEFT_OUT = ("uv", "conda", "npm", "node", "rig", "Rscript", "git-lfs")


def test_no_step_left_out_starts_and_a_version_has_no_difference_with_itself(
    clones, tried, tmp_path
):
    """Each program a step left out needs leaves a file when it is started."""
    folder = clones({"one": EACH_KIND})
    programs, started = tmp_path / "programs", tmp_path / "started.txt"
    code = f"open({str(started)!r}, 'a').write(__file__ + '\\n')\n"
    for name in LEFT_OUT:
        path = stand_in(programs, name, code)
    command = installed(tmp_path / "check")
    result = tried(command, command, folder, PATH=path)
    assert result.returncode == 0, result.stdout
    assert "No difference." in part(result.stdout, "one"), result.stdout
    assert not started.exists(), started.read_text()


EIGHT = [
    *("Secrets", "Dockerfiles", "Python lint", "Python format"),
    *("YAML", "Rules", "Markdown", "R format"),
]


def test_the_steps_started_are_the_eight_that_read_files(
    repository, standards
):
    repository.commit({"README.md": README, "a.yml": "a: 1\n"})
    result = standards(repository, "check", "--whole", "--files-only")
    assert result.returncode == 0, result.stdout
    headings = re.findall(r"^== (.*)$", result.stdout, re.M)
    assert headings == [*EIGHT, "Summary"]
    assert "Only the steps that read files ran" in result.stdout


def test_every_finding_is_added_where_there_is_no_old_program(
    clones, tried, tmp_path
):
    folder = clones({"one": {"src/a.py": CODE}})
    absent = str(tmp_path / "none" / "standards")
    result = tried(absent, installed(tmp_path / "check"), folder)
    assert result.returncode == 0, result.stdout
    assert f"There is no program {absent}, so every line" in result.stdout
    one = part(result.stdout, "one")
    assert "Before the change: no check. With it: failed." in one
    diff = one.split("```diff\n")[1].split("```")[0].splitlines()
    assert {line[:2] for line in diff} == {"==", "+ "}, one
    assert re.search(r"^\+ .*F401", one, re.M), one


def test_a_repository_with_no_commit_is_said_to_be_one(
    clones, tried, tmp_path
):
    command = installed(tmp_path / "check")
    result = tried(command, command, clones({"empty": {}}))
    assert result.returncode == 0, result.stdout
    assert "It has no commit" in part(result.stdout, "empty")


def test_a_version_that_does_not_finish_is_an_error(clones, tried, tmp_path):
    """The other repositories are still read."""
    folder = clones({"one": {"a.txt": "a\n"}, "two": {"a.txt": "a\n"}})
    code = (
        "import os\n\nif os.getcwd().endswith('one'):\n"
        "    raise SystemExit('it broke')\n"
        "print('== Rules\\npassed\\n\\n== Summary')\n"
    )
    stand_in(tmp_path / "check", "standards", code)
    command = str(tmp_path / "check" / "standards")
    result = tried(command, command, folder)
    assert result.returncode == 2
    assert "With it: could not finish." in part(result.stdout, "one")
    assert "With it: passed." in part(result.stdout, "two")


def printing(folder, *lines):
    """Return a program whose check prints these lines under Rules."""
    text = "\n".join(["== Rules", *lines, "", "== Summary"])
    stand_in(folder, "standards", f"print({text!r})\n")
    return str(folder / "standards")


def test_the_same_lines_in_another_order_are_no_difference(
    clones, tried, tmp_path
):
    folder = clones({"one": {"a.txt": "a\n"}})
    old = printing(tmp_path / "old", "a.md: one", "b.md: two in 5ms")
    new = printing(tmp_path / "new", "b.md: two in 7ms", "a.md: one")
    result = tried(old, new, folder)
    assert result.returncode == 0, result.stdout
    assert "No difference." in part(result.stdout, "one"), result.stdout


@pytest.mark.parametrize(
    ("before", "after", "changed"),
    [
        (["a", "b"], ["b", "c", "a"], ["+ c"]),
        (["a", "a", "b"], ["b", "a"], ["- a"]),
    ],
    ids=["one added beside a moved one", "one of two gone"],
)
def test_only_the_line_added_or_gone_is_shown_beside_a_moved_one(
    clones, tried, tmp_path, before, after, changed
):
    folder = clones({"one": {"a.txt": "a\n"}})
    old = printing(tmp_path / "old", *before)
    result = tried(old, printing(tmp_path / "new", *after), folder)
    assert result.returncode == 0, result.stdout
    one = part(result.stdout, "one")
    diff = one.split("```diff\n")[1].split("```")[0].splitlines()
    assert [line for line in diff if line[:2] in ("+ ", "- ")] == changed, one


# yamllint names a file on its own line, above what it found there.
FEWER = ["a.yml", "  1:5 spaces", "b.yml", "  1:5 spaces"]
MORE = ["a.yml", "  1:1 start", "  1:5 spaces"]
MORE += ["b.yml", "  1:1 start", "  1:5 spaces"]


def under_each_file(mark):
    """Return the report's lines where each file has one finding marked."""
    lines = []
    for name in ("a.yml", "b.yml"):
        lines += [f"  {name}", f"{mark}   1:1 start", "    1:5 spaces"]
    return lines


@pytest.mark.parametrize(
    ("before", "after", "shown"),
    [
        (FEWER, MORE, under_each_file("+")),
        (MORE, FEWER, under_each_file("-")),
        (
            ["x", "y", *"12345678"],
            ["y", "x", *"12345678", "new"],
            ["  6", "  7", "  8", "+ new"],
        ),
    ],
    ids=["added", "gone", "a move far from the added line"],
)
def test_a_marked_line_is_shown_with_the_lines_around_it(
    clones, tried, tmp_path, before, after, shown
):
    folder = clones({"one": {"a.txt": "a\n"}})
    old = printing(tmp_path / "old", *before)
    result = tried(old, printing(tmp_path / "new", *after), folder)
    assert result.returncode == 0, result.stdout
    one = part(result.stdout, "one")
    diff = one.split("```diff\n")[1].split("```")[0].splitlines()
    assert diff == ["== Rules", *shown], one


@pytest.mark.parametrize(
    ("files", "named"),
    [
        ({}, "holds no clone"),
        ({"apart/a.txt": "a\n"}, "is not a clone of a repository"),
    ],
    ids=["an empty folder", "no clone in it"],
)
def test_a_folder_that_holds_no_clones_ends_as_not_run(
    repository, tried, tmp_path, files, named
):
    repository.write(files)
    command = installed(tmp_path / "check")
    folder = repository.folder
    shutil.rmtree(folder / ".git", onexc=writable)
    result = tried(command, command, folder)
    assert result.returncode == 2
    assert named in result.stdout


def writable(function, path, _error):
    """Let shutil.rmtree remove a file git made read-only."""
    Path(path).chmod(0o700)
    function(path)


def test_a_new_program_that_is_absent_ends_as_not_run(clones, tried, tmp_path):
    folder = clones({"one": {"a.txt": "a\n"}})
    absent = str(tmp_path / "none")
    result = tried(absent, absent, folder)
    assert result.returncode == 2
    assert f"{absent} is not a program that can be started" in result.stdout

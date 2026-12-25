"""`standards check` and `standards fix`, run as a person runs them."""

import json
import re
from pathlib import Path

import pytest
from conftest import stand_in
from test_python_steps import CONDA
from test_python_steps import PACKAGE as PYTHON_PACKAGE

from standards import check, checkout, machine, rules_check
from standards.run import Outcome, Run

FIXTURES = Path(__file__).parent / "fixtures"
# One finding of the rule check, as `path:line: level: rule: ...`.
FINDING = re.compile(r"^(\S+):(\d+): (?:error|warning): ([a-z-]+): ", re.M)
README = "# Planted\n\nA planted repository.\n"
# Each language's file as its formatter writes it, and the same file missed.
FORMATTED = {
    "Python": ("src/a.py", '"""Hold one value."""\n\nVALUE = [1, 2]\n'),
    "R": ("R/a.R", "values <- c(1, 2)\n"),
    "Markdown": ("docs/a.md", "# A\n\n- one\n- two\n"),
    "TypeScript": ("src/a.ts", "export const values = [1, 2];\n"),
}
MISSED = {
    "Python": '"""Hold one value."""\n\nVALUE = [1,2]\n',
    "R": "values <- c(1,2)\n",
    "Markdown": "# A\n\n* one\n* two\n",
    "TypeScript": "export const values = [1,2]\n",
}
STEP = {
    "Python": "Python format",
    "R": "R format",
    "Markdown": "Markdown",
    "TypeScript": "JavaScript and TypeScript format",
}
PACKAGE = {
    "package.json": '{\n  "name": "planted",\n  "private": true\n}\n',
    "package-lock.json": '{\n  "name": "planted",\n  "lockfileVersion": 3,\n'
    '  "requires": true,\n  "packages": { "": { "name": "planted" } }\n}\n',
}
NODE = pytest.mark.needs("Node 24 and the npm registry")
LANGUAGES = [
    "Python",
    "R",
    "Markdown",
    pytest.param("TypeScript", marks=NODE),
]


def states(output):
    """Return {step: state} from the summary a run prints last."""
    rows = re.findall(
        r"^  (passed|failed|not needed|could not run) +([^:\n]+)", output, re.M
    )
    return {step.strip(): state for state, step in rows}


def test_planted_findings_are_the_rule_checks_own(repository, standards):
    scenario = json.loads((FIXTURES / "planted_a.json").read_text("ascii"))
    base = repository.commit(scenario["base"], "Base")
    repository.push()
    for path in set(scenario["base"]) - set(scenario["head"]):
        (repository.folder / path).unlink()
    head = repository.commit(scenario["head"], scenario["commit_message"])
    text = repository.folder.parent / "text.txt"
    text.write_text(scenario["pr_body"], encoding="utf-8", newline="\n")
    result = standards(repository, "check", "--pr-text", str(text))
    printed = {
        (rule, path, int(line))
        for path, line, rule in FINDING.findall(result.stdout)
    }
    own = {
        (f.rule, f.path, f.line)
        for f in rules_check.run(
            repository.folder, base, head, scenario["pr_body"]
        )
    }
    expected = json.loads((FIXTURES / "expected_a.json").read_text("ascii"))
    assert printed == {tuple(row) for row in expected}, result.stdout
    assert printed == own
    assert states(result.stdout)["Rules"] == "failed"
    assert result.returncode == 1


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_formatting_miss_is_reported_and_gone_after_fix(
    repository, standards, language
):
    path, formatted = FORMATTED[language]
    files = {"README.md": README, path: MISSED[language]}
    if language == "TypeScript":
        files |= PACKAGE
    repository.commit(files)
    missed = standards(repository, "check")
    assert states(missed.stdout)[STEP[language]] == "failed", missed.stdout
    assert Path(path).name in missed.stdout
    fixed = standards(repository, "fix")
    assert fixed.returncode == 0, fixed.stdout
    assert path in fixed.stdout
    written = (repository.folder / path).read_text(encoding="utf-8")
    assert written == formatted
    repository.commit({})
    again = standards(repository, "check")
    assert states(again.stdout)[STEP[language]] == "passed", again.stdout


def notebook(source):
    """Return the text of a Python notebook whose one code cell holds source."""
    cell = {
        "cell_type": "code",
        "execution_count": None,
        "id": "only",
        "metadata": {},
        "outputs": [],
        "source": source.splitlines(keepends=True),
    }
    document = {
        "cells": [cell],
        "metadata": {"language_info": {"name": "python"}},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    return json.dumps(document, indent=1) + "\n"


# An unused import, which is ruff's F401 and it can fix, and a format miss.
NOTEBOOK = {
    "README.md": README,
    "nb.ipynb": notebook("import os\n\nVALUE = [1,2]\n"),
}


def test_a_notebook_with_no_py_file_is_linted_and_format_checked(
    repository, standards
):
    repository.commit(NOTEBOOK)
    result = standards(repository, "check")
    found = states(result.stdout)
    assert found["Python lint"] == "failed", result.stdout
    assert found["Python format"] == "failed", result.stdout
    assert "F401" in result.stdout
    assert result.returncode == 1


def test_fix_formats_and_fixes_a_notebook(repository, standards):
    repository.commit(NOTEBOOK)
    fixed = standards(repository, "fix")
    assert fixed.returncode == 0, fixed.stdout
    written = (repository.folder / "nb.ipynb").read_text(encoding="utf-8")
    source = "".join(json.loads(written)["cells"][0]["source"])
    assert source == "VALUE = [1, 2]", fixed.stdout
    repository.commit({})
    checked = standards(repository, "check")
    found = states(checked.stdout)
    assert found["Python lint"] == "passed", checked.stdout
    assert found["Python format"] == "passed", checked.stdout


def test_fix_formats_a_stub(repository, standards):
    repository.commit({"README.md": README, "src/a.pyi": "VALUE = [1,2]\n"})
    fixed = standards(repository, "fix")
    assert fixed.returncode == 0, fixed.stdout
    written = (repository.folder / "src/a.pyi").read_text(encoding="utf-8")
    assert written == "VALUE = [1, 2]\n", fixed.stdout


PAGE = "# A\n\n```python\nVALUE = [1,2]\n```\n"


def test_a_python_block_in_markdown_is_a_finding_that_fix_clears(
    repository, standards
):
    path, code = FORMATTED["Python"]
    repository.commit({"README.md": README, path: code, "docs/a.md": PAGE})
    missed = standards(repository, "check")
    assert states(missed.stdout)["Python format"] == "failed", missed.stdout
    fixed = standards(repository, "fix")
    assert fixed.returncode == 0, fixed.stdout
    written = (repository.folder / "docs/a.md").read_text(encoding="utf-8")
    assert written == PAGE.replace("[1,2]", "[1, 2]"), fixed.stdout
    repository.commit({})
    again = standards(repository, "check")
    found = states(again.stdout)
    assert found["Python format"] == "passed", again.stdout
    assert found["Markdown"] == "passed", again.stdout


def test_fix_formats_a_new_file_and_leaves_an_ignored_one(
    repository, standards
):
    repository.commit({"README.md": README, ".gitignore": "scratch/\n"})
    miss = MISSED["Python"]
    repository.write({"src/new.py": miss, "scratch/mine.py": miss})
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    folder = repository.folder
    assert (folder / "src/new.py").read_text() == FORMATTED["Python"][1]
    assert (folder / "scratch/mine.py").read_text() == miss


def test_a_repositorys_own_settings_do_not_decide(repository, standards):
    """Each file is formatted at the shared width, 80 in R and 79 in Python."""
    repository.commit(
        {
            "README.md": README,
            "air.toml": "[format]\nline-width = 20\n",
            "ruff.toml": "line-length = 20\n",
            ".rumdl.toml": "[MD013]\nreflow = false\nline-length = 20\n",
            "R/a.R": "values <- c(100000, 200000, 300000)\n",
            "src/a.py": '"""Hold values."""\n\nVALUES = [100000, 200000]\n',
        }
    )
    checked = standards(repository, "check")
    found = states(checked.stdout)
    for step in ("R format", "Python format", "Markdown"):
        assert found[step] == "passed", checked.stdout
    assert standards(repository, "fix").returncode == 0
    assert repository.git("status", "--porcelain") == ""


def test_only_the_commit_is_read(repository, standards):
    """The test in it passes with ignored.txt, which no other clone has."""
    repository.commit(
        {
            "README.md": README,
            ".gitignore": "ignored.txt\n",
            "src/a.py": MISSED["Python"],
            "tests/test_a.py": "from pathlib import Path\n\n\n"
            "def test_reads_a_file():\n"
            '    assert Path("ignored.txt").read_text() == "here"\n',
        }
    )
    clean = standards(repository, "check")
    repository.write(
        {
            "ignored.txt": "here",
            "src/a.py": FORMATTED["Python"][1],
            "docs/untracked.md": "* not a commit's\n",
        }
    )
    changed = standards(repository, "check")
    assert states(changed.stdout) == states(clean.stdout)
    assert states(clean.stdout)["Python format"] == "failed"
    assert changed.returncode == clean.returncode == 1
    status = repository.git("status", "--porcelain").splitlines()
    assert status == ["M src/a.py", "?? docs/"]


def test_an_ignored_file_a_test_reads_is_absent(repository, standards):
    repository.commit(
        {
            "README.md": README,
            ".gitignore": "ignored.txt\n",
            "tests/test_a.py": "from pathlib import Path\n\n\n"
            "def test_reads_a_file():\n"
            '    assert Path("ignored.txt").read_text() == "here"\n',
        }
    )
    repository.write({"ignored.txt": "here"})
    result = standards(repository, "check")
    assert states(result.stdout)["Python tests"] == "failed", result.stdout
    assert "FileNotFoundError" in result.stdout


def test_a_missing_r_fails_the_run_and_names_its_install(
    repository, standards, data
):
    """No machine holds R 1.0.0 through rig, which installs from 3.0 on."""
    commit = repository.commit(
        {
            "README.md": README,
            "R/a.R": FORMATTED["R"][1],
            "tests/testthat/test-a.R": 'test_that("two is two", {\n'
            "  expect_identical(1 + 1, 2)\n})\n",
            "renv.lock": '{"R": {"Version": "1.0.0"}, "Packages": {}}\n',
        }
    )
    result = standards(repository, "check")
    found = states(result.stdout)
    assert found["R and its packages"] == "could not run", result.stdout
    assert found["R lint"] == "could not run"
    assert re.search(r"R and its packages: .*Run: .*rig", result.stdout)
    assert "failed" not in found.values(), result.stdout
    assert result.returncode == 2
    kept = data / "repos" / "savannainstitute--planted" / "results"
    assert not (kept / f"{commit}.json").exists()


@pytest.mark.parametrize(
    ("path", "text", "step"),
    [
        ("pyproject.toml", '[project\nname = "a"\n', "Python environment"),
        ("pyproject.toml", 'project = "a"\n', "Python environment"),
        ("renv.lock", '{"R": {"Version": "4.6', "R and its packages"),
        ("renv.lock", '{"Packages": {}}\n', "R and its packages"),
    ],
)
def test_a_file_that_does_not_parse_fails_its_step_and_no_other_stops(
    repository, standards, path, text, step
):
    repository.commit(
        {
            "README.md": README,
            path: text,
            "R/a.R": FORMATTED["R"][1],
            "tests/test_a.py": "def test_sum():\n    assert 1 + 1 == 2\n",
        }
    )
    result = standards(repository, "check")
    found = states(result.stdout)
    assert found[step] == "failed", result.stdout
    assert re.search(f"failed +{step}: .*{path}", result.stdout)
    assert list(found)[-1] == "Coverage"
    assert result.returncode == 1


def test_git_variables_of_the_caller_do_not_choose_what_is_read(
    repository, standards
):
    """An alias of git sets GIT_DIR, and that folder has no empty base."""
    repository.commit({"README.md": README})
    result = standards(
        repository, "check", GIT_DIR=str(repository.folder / ".git")
    )
    assert states(result.stdout)["Rules"] == "passed", result.stdout
    assert result.returncode == 0


def test_a_clean_repository_passes_and_its_result_is_kept(
    repository, standards, data
):
    repository.commit({"README.md": README}, "Start")
    repository.push()
    commit = repository.commit({"docs/a.md": FORMATTED["Markdown"][1]})
    result = standards(repository, "check")
    assert result.returncode == 0, result.stdout
    kept = data / "repos" / "savannainstitute--planted" / "results"
    assert json.loads((kept / f"{commit}.json").read_text()) == {
        "repository": "savannainstitute/planted",
        "commit": commit,
        "base": repository.git("rev-parse", "origin/main"),
        "version": None,
        "pr_text": machine.digest(""),
        "outcome": "passed",
    }


def test_a_test_marked_with_a_need_is_counted_in_the_summary(
    repository, standards
):
    repository.commit(
        {
            "README.md": README,
            "tests/test_a.py": "import pytest\n\n\n"
            "def test_sum():\n    assert 1 + 1 == 2\n\n\n"
            '@pytest.mark.needs("a GPU")\n'
            "def test_gpu():\n    assert 1 + 1 == 3\n",
        }
    )
    result = standards(repository, "check")
    assert states(result.stdout)["Python tests"] == "passed", result.stdout
    summary = result.stdout[result.stdout.rindex("== Summary") :]
    assert "1 test(s) left out because they need: a GPU" in summary


def test_a_run_that_leaves_the_tests_out_keeps_no_result(
    repository, standards, data
):
    """A kept pass would let mark post one for tests that never ran."""
    commit = repository.commit(
        {
            "README.md": README,
            "tests/test_a.py": "def test_sum():\n    assert 1 + 1 == 3\n",
        }
    )
    result = standards(repository, "check", "--no-tests")
    assert result.returncode == 0, result.stdout
    for step in ("Python environment", "Python tests", "Coverage"):
        assert states(result.stdout)[step] == "not needed"
    kept = data / "repos" / "savannainstitute--planted" / "results"
    assert not (kept / f"{commit}.json").exists()


def lose(repository):
    """Point origin where nothing is, as a remote git cannot read."""
    gone = repository.folder.parent / "gone" / "savannainstitute"
    address = (gone / repository.origin.name).as_posix()
    repository.git("remote", "set-url", "origin", address)


def test_a_run_whose_remote_was_not_read_keeps_no_result(
    repository, standards, data
):
    repository.commit({"README.md": README})
    repository.push()
    standards(repository, "check")
    lose(repository)
    commit = repository.commit({"a.txt": "one\n"})
    result = standards(repository, "check")
    assert result.returncode == 0, result.stdout
    kept = data / "repos" / "savannainstitute--planted" / "results"
    assert not (kept / f"{commit}.json").exists()


UNREAD = (
    "could not run  Python environment: git could not read the remote, so "
    "the network may be down. "
)
TESTED = {
    "README.md": README,
    "pyproject.toml": PYTHON_PACKAGE["pyproject.toml"],
    "src/planted/__init__.py": '"""Planted."""\n',
    "src/planted/sums.py": '"""Sums."""\n\n\ndef add(a, b):\n'
    '    """Return the sum."""\n    return a + b\n',
    "tests/test_sums.py": PYTHON_PACKAGE["tests/test_sums.py"],
}


def test_packages_uv_does_not_hold_are_no_failure_with_the_remote_unread(
    repository, standards, tmp_path
):
    """An empty uv cache holds nothing, and offline uv fetches nothing."""
    data = str(tmp_path / "data")
    repository.commit(TESTED)
    repository.push()
    first = standards(repository, "check", STANDARDS_DATA=data)
    assert first.returncode == 0, first.stdout
    lose(repository)
    repository.commit({"a.txt": "one\n"})
    cache = str(tmp_path / "cache")
    result = standards(
        repository, "check", STANDARDS_DATA=data, UV_CACHE_DIR=cache
    )
    assert UNREAD in result.stdout, result.stdout
    assert "Correct what it names" not in result.stdout
    assert result.returncode == 2


def test_a_conda_environment_is_no_failure_with_the_remote_unread(
    repository, standards, tmp_path
):
    """The stand-in for conda makes nothing, read or unread."""
    repository.commit(
        {
            "README.md": README,
            "environment.yml": CONDA,
            "tests/test_a.py": "def test_sum():\n    assert 1 + 1 == 2\n",
        }
    )
    repository.push()
    path = stand_in(tmp_path / "programs", "conda", "raise SystemExit(1)\n")
    read = standards(repository, "check", PATH=path)
    assert states(read.stdout)["Python environment"] == "failed", read.stdout
    lose(repository)
    result = standards(repository, "check", PATH=path)
    named = f"{UNREAD}environment.yml did not make an environment."
    assert named in result.stdout, result.stdout
    assert "Correct what it names" not in result.stdout
    assert result.returncode == 2


@pytest.mark.parametrize(
    ("unreached", "state"),
    [("git failed", "could not run"), (None, "failed")],
    ids=["remote unread", "remote read"],
)
def test_a_fetch_that_fails_is_a_finding_only_with_the_remote_read(
    tmp_path, unreached, state
):
    """Large files and the Node packages fetch and do nothing else."""

    def refused(_run):
        """Fail as the Node step does where npm ci ends with an error."""
        raise machine.StepFailedError("npm ci failed")

    steps = (
        ("Large files", lambda _: Outcome("failed", "no content"), ()),
        (check.NODE, refused, ()),
        ("Rules", lambda _: Outcome("failed"), ()),
    )
    made = checkout.Checkout(
        *(tmp_path, tmp_path, "0" * 40, "0" * 40, tmp_path, None, None),
        unreached,
    )
    run = Run(made, tmp_path)
    check.run_steps(run, steps)
    ended = [outcome.state for outcome in run.outcomes.values()]
    assert ended == [state, state, "failed"]


def test_code_with_tests_and_no_manifest_is_told_what_to_add(
    repository, standards
):
    repository.commit(
        {
            "README.md": README,
            "a.py": FORMATTED["Python"][1],
            "tests/test_a.py": "def test_sum():\n    assert 1 + 1 == 2\n",
        }
    )
    result = standards(repository, "check")
    assert states(result.stdout)["Python environment"] == "failed"
    assert "Add a pyproject.toml or an environment.yml" in result.stdout
    assert result.returncode == 1


@pytest.mark.needs("R 4.6.1 through rig, and Posit's package server")
def test_an_r_analysis_is_restored_linted_and_tested(repository, standards):
    template = Path(__file__).parents[1] / "templates" / "r-analysis"
    kept = ("R/", "tests/", "renv", ".Rprofile", "run.R", "scripts/")
    files = {
        path.relative_to(template).as_posix(): path.read_text(encoding="utf-8")
        for path in template.rglob("*")
        if path.is_file()
        and path.relative_to(template).as_posix().startswith(kept)
    }
    repository.commit({"README.md": README, **files})
    result = standards(repository, "check")
    found = states(result.stdout)
    for step in ("R and its packages", "R format", "R lint", "R tests"):
        assert found[step] == "passed", result.stdout
    assert found["R coverage"] == found["Coverage"] == "passed"

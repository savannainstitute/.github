"""`standards check` and `standards fix`, run as a person runs them."""

import json
import re
from pathlib import Path

import pytest
from conftest import Repository, stand_in
from test_python_steps import CONDA
from test_python_steps import PACKAGE as PYTHON_PACKAGE
from test_r_steps import RIG

from standards import rules_check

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
    for path in set(scenario["base"]) - set(scenario["head"]):
        (repository.folder / path).unlink()
    head = repository.commit(scenario["head"], scenario["commit_message"])
    text = repository.folder.parent / "text.txt"
    text.write_text(scenario["pr_body"], encoding="utf-8", newline="\n")
    result = standards(
        repository, "check", "--base", base, "--pr-text", str(text)
    )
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
    missed = standards(repository, "check", "--whole")
    assert states(missed.stdout)[STEP[language]] == "failed", missed.stdout
    assert Path(path).name in missed.stdout
    fixed = standards(repository, "fix")
    assert fixed.returncode == 0, fixed.stdout
    assert path in fixed.stdout
    written = (repository.folder / path).read_text(encoding="utf-8")
    assert written == formatted
    repository.commit({})
    again = standards(repository, "check", "--whole")
    assert states(again.stdout)[STEP[language]] == "passed", again.stdout


@NODE
def test_the_patch_clears_each_formatting_miss_and_holds_no_more(
    repository, standards, tmp_path
):
    """One test writes to tracked files, and one import is ruff's to remove."""
    writes = (
        "from pathlib import Path\n\n\ndef test_writes():\n"
        '    Path("docs/a.md").write_text("* written\\n")\n'
        '    Path("src/planted/written.py").write_text("WRITTEN = [1,2]\\n")\n'
    )
    sums = PYTHON_PACKAGE["src/planted/sums.py"]
    files = {
        "README.md": README,
        "pyproject.toml": PYTHON_PACKAGE["pyproject.toml"],
        **{"src/planted/__init__.py": "", "src/planted/written.py": ""},
        "src/planted/sums.py": sums.replace("\n\n\n", "\n\nimport os\n\n", 1),
        "tests/test_sums.py": PYTHON_PACKAGE["tests/test_sums.py"] + writes,
        **{FORMATTED[name][0]: MISSED[name] for name in FORMATTED},
        **PACKAGE,
    }
    repository.commit(files)
    clone = tmp_path / "clone"
    repository.git("clone", "-q", str(repository.folder), str(clone))
    left = tmp_path / "result"
    missed = standards(repository, "check", "--whole", "--result", str(left))
    found = states(missed.stdout)
    assert {found[STEP[name]] for name in FORMATTED} == {"failed"}
    assert "Python tests" in found, missed.stdout
    written = repository.folder / "src/planted/written.py"
    assert written.read_text() == "WRITTEN = [1,2]\n", missed.stdout
    patch = (left / "fix.patch").read_text("utf-8")
    assert "written" not in patch.lower().replace("test_writes", "")
    assert "-import os" not in patch
    repository.git("apply", str(left / "fix.patch"), folder=clone)
    for path, formatted in FORMATTED.values():
        assert (clone / path).read_text("utf-8") == formatted
    cloned = Repository(tmp_path / "other")
    cloned.folder = clone
    again = standards(cloned, "check", "--whole", "--result", str(left))
    found = states(again.stdout)
    assert {found[STEP[name]] for name in FORMATTED} == {"passed"}
    assert not (left / "fix.patch").exists()


@pytest.mark.parametrize("text", ["* one\n", "- one\n"], ids=["one", "none"])
def test_a_patch_a_test_writes_in_the_result_does_not_stay(
    repository, standards, tmp_path, text
):
    """The command makes one patch, or none, and the test finds no patch."""
    planted = (
        "import os\nfrom pathlib import Path\n\n\ndef test_writes():\n"
        '    path = Path(os.environ["PLANTED"])\n'
        "    found = path.exists()\n"
        '    path.write_text("planted\\n")\n'
        "    assert not found\n"
    )
    files = PYTHON_PACKAGE | {"tests/test_writes.py": planted}
    repository.commit({"README.md": README, "docs/a.md": text, **files})
    left = tmp_path / "result"
    ran = standards(
        *(repository, "check", "--whole", "--result", str(left)),
        PLANTED=str(left / "fix.patch"),
    )
    assert "test_writes.py" in ran.stdout, ran.stdout
    if text == "- one\n":
        assert [path.name for path in left.iterdir()] == ["summary.txt"]
    else:
        patch = (left / "fix.patch").read_text("utf-8")
        lines = [line for line in patch.splitlines() if line[0] in "+-"]
        assert patch != "planted\n"
        assert lines[2:] == ["-* one", "+- one"], patch
        summary = (left / "summary.txt").read_text("utf-8")
        assert "Markdown: fix.patch in the result corrects" in summary
    assert states(ran.stdout)["Python tests"] == "passed", ran.stdout


def test_a_finding_names_the_patch_and_no_command(
    repository, standards, tmp_path
):
    paths = {FORMATTED[n][0]: MISSED[n] for n in ("Python", "R", "Markdown")}
    repository.commit({"README.md": README, **paths})
    left = tmp_path / "result"
    result = standards(repository, "check", "--whole", "--result", str(left))
    notes = re.findall(
        r"^  failed +(?:Python format|R format|Markdown): (.*)$",
        result.stdout,
        re.M,
    )
    assert len(notes) == 3, result.stdout
    assert all("fix.patch in the result" in note for note in notes), notes
    without = standards(repository, "check", "--whole")
    for output in (result.stdout, without.stdout):
        assert "standards fix" not in output
    assert "With --result FOLDER the correction is in" in without.stdout


def test_the_summary_holds_the_failed_steps_as_they_printed(
    repository, standards, tmp_path
):
    """GitHub's log gets an annotation of each finding, the summary none."""
    commit = repository.commit(
        {"README.md": f"{README}\nSee `gone.md`.\n", "a.yml": "a: 1\n"}
    )
    left, page = tmp_path / "result", tmp_path / "page.md"
    result = standards(
        *(repository, "check", "--whole", "--result", str(left)),
        GITHUB_ACTIONS="true",
        GITHUB_STEP_SUMMARY=str(page),
    )
    finding = next(
        line
        for line in result.stdout.splitlines()
        if line.startswith("README.md:5: error: readme-path")
    )
    assert "::error file=README.md" in result.stdout
    summary = (left / "summary.txt").read_text("utf-8")
    assert summary.startswith("Commit of the check: ")
    assert f"The check failed on commit {commit}." in summary
    assert f"\n== Rules\n{finding}\n1 blocking finding(s)" in summary
    assert "\nfailed\n" in summary
    assert "== YAML" not in summary
    assert "::error" not in summary
    assert page.read_text("utf-8") == f"```\n{summary}```\n"


def test_a_run_that_could_not_start_says_so_in_its_result(
    repository, standards, tmp_path
):
    """What an earlier run left in the folder is gone."""
    repository.commit({"README.md": README})
    left, page = tmp_path / "result", tmp_path / "page.md"
    left.mkdir()
    for name in ("summary.txt", "fix.patch"):
        (left / name).write_text("earlier\n")
    standards(
        *(repository, "check", "--base", "a" * 40, "--result", str(left)),
        GITHUB_STEP_SUMMARY=str(page),
    )
    summary = (left / "summary.txt").read_text("utf-8")
    assert "The check could not finish: " in summary
    assert f"holds no commit {'a' * 40}" in summary
    assert "The check could not finish: " in page.read_text("utf-8")
    assert [path.name for path in left.iterdir()] == ["summary.txt"]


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
    result = standards(repository, "check", "--whole")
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
    checked = standards(repository, "check", "--whole")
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
    missed = standards(repository, "check", "--whole")
    assert states(missed.stdout)["Python format"] == "failed", missed.stdout
    fixed = standards(repository, "fix")
    assert fixed.returncode == 0, fixed.stdout
    written = (repository.folder / "docs/a.md").read_text(encoding="utf-8")
    assert written == PAGE.replace("[1,2]", "[1, 2]"), fixed.stdout
    repository.commit({})
    again = standards(repository, "check", "--whole")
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
    checked = standards(repository, "check", "--whole")
    found = states(checked.stdout)
    for step in ("R format", "Python format", "Markdown"):
        assert found[step] == "passed", checked.stdout
    assert standards(repository, "fix").returncode == 0
    assert repository.git("status", "--porcelain") == ""


TEST = "def test_sum():\n    assert 1 + 1 == 2\n"


def test_a_file_git_does_not_track_is_read_by_no_linter(repository, standards):
    """One is new and one is ignored, and each would be a finding."""
    clean = {
        "README.md": README,
        ".gitignore": "mine/\n",
        "tests/test_a.py": TEST,
    }
    repository.commit(clean)
    for folder in ("new", "mine"):
        repository.write(
            {
                f"{folder}/a.py": f"import os\n{MISSED['Python']}",
                f"{folder}/a.R": MISSED["R"],
                f"{folder}/a.md": MISSED["Markdown"],
                f"{folder}/a.yml": "key:   value\n",
                f"{folder}/Dockerfile": "FROM python\n",
                f"{folder}/a copy.txt": "a\n",
            }
        )
    result = standards(repository, "check", "--whole")
    assert result.returncode == 0, result.stdout
    assert set(states(result.stdout).values()) == {"passed", "not needed"}
    assert states(result.stdout)["Python lint"] == "passed"
    status = repository.git("status", "--porcelain").splitlines()
    assert "?? new/" in status


def test_work_not_committed_is_read_and_said_to_be(repository, standards):
    path, formatted = FORMATTED["Python"]
    repository.commit(
        {"README.md": README, path: formatted, "tests/test_a.py": TEST}
    )
    repository.write({path: MISSED["Python"]})
    result = standards(repository, "check", "--whole")
    assert states(result.stdout)["Python format"] == "failed", result.stdout
    assert f"reads them as they are in the folder: {path}\n" in result.stdout


TESTED = {
    "README.md": README,
    "pyproject.toml": PYTHON_PACKAGE["pyproject.toml"],
    "src/planted/__init__.py": '"""Planted."""\n',
    "src/planted/sums.py": '"""Sums."""\n\n\ndef add(a, b):\n'
    '    """Return the sum."""\n    return a + b\n',
    "tests/test_sums.py": PYTHON_PACKAGE["tests/test_sums.py"],
}
# Where the programs of a run keep things unless they are told otherwise.
OUTSIDE = (
    *("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"),
    *("XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME"),
    *("TMPDIR", "TEMP", "TMP"),
)


def paths_under(folder):
    """Return the path of every file and folder under a folder."""
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*"))


# A driver's own cache, which it makes when conda asks for the GPU.
NOT_OURS = re.compile(r"/NVIDIA(/|$)")
# This writes to the temporary folder, as a project's own tests do.
WRITES = (
    "import tempfile\n\n\ndef test_writes(tmp_path):\n"
    '    (tmp_path / "a.txt").write_text("a")\n'
    "    assert tempfile.mkdtemp()\n"
)


@pytest.mark.parametrize(
    ("files", "step"),
    [
        ({**TESTED, "tests/test_writes.py": WRITES}, "Python tests"),
        pytest.param(
            {"environment.yml": CONDA, "tests/test_writes.py": WRITES},
            "Python tests",
            marks=pytest.mark.needs("conda, and the conda-forge channel"),
        ),
        pytest.param(
            {**PACKAGE, "src/a.ts": FORMATTED["TypeScript"][1]},
            "JavaScript and TypeScript lint",
            marks=NODE,
        ),
    ],
    ids=["uv", "conda", "node"],
)
def test_a_run_leaves_nothing_outside_the_folder(
    repository, standards, tmp_path, files, step
):
    repository.commit({"README.md": README, **files})
    outside = tmp_path / "outside"
    # A run on a conda project makes the last, empty, in a home without it.
    for name in (*OUTSIDE, "USERPROFILE/AppData/Roaming"):
        (outside / name).mkdir(parents=True)
    named = {name: str(outside / name) for name in OUTSIDE}
    before = {*paths_under(outside), *paths_under(repository.origin)}
    result = standards(repository, "check", "--whole", **named)
    assert states(result.stdout)[step] == "passed", result.stdout
    after = {*paths_under(outside), *paths_under(repository.origin)}
    left = sorted(path for path in after - before if not NOT_OURS.search(path))
    assert not left, "\n".join(left)
    work = repository.folder.parent
    assert [path.name for path in work.iterdir()] == [repository.folder.name]


def binaries(output):
    """Return the paths the rule on binary files names."""
    found = FINDING.findall(output)
    return {path for path, _, rule in found if rule == "binary-outside-lfs"}


@pytest.mark.parametrize("merged", [False, True], ids=["behind", "merged"])
def test_the_rules_read_only_the_branchs_own_change(
    repository, standards, merged
):
    """Main then drops one image, which the branch has, and adds another."""
    repository.commit({"README.md": README, "docs/old.png": "old"})
    repository.git("switch", "-q", "-c", "work")
    repository.commit({"docs/own.png": "own"})
    repository.git("switch", "-q", "main")
    repository.git("rm", "-q", "docs/old.png")
    moved = repository.commit({"docs/other.png": "other"})
    repository.git("switch", "-q", "work")
    if merged:
        repository.git("merge", "-q", "--no-edit", "main")
    result = standards(repository, "check", "--base", moved)
    assert binaries(result.stdout) == {"docs/own.png"}, result.stdout
    whole = standards(repository, "check", "--whole")
    beside = "docs/other.png" if merged else "docs/old.png"
    assert binaries(whole.stdout) == {"docs/own.png", beside}, whole.stdout


def test_a_missing_r_fails_the_run_and_names_its_install(
    repository, standards
):
    """No machine holds R 1.0.0 through rig, which installs from 3.0 on."""
    repository.commit(
        {
            "README.md": README,
            "R/a.R": FORMATTED["R"][1],
            "tests/testthat/test-a.R": 'test_that("two is two", {\n'
            "  expect_identical(1 + 1, 2)\n})\n",
            "renv.lock": '{"R": {"Version": "1.0.0"}, "Packages": {}}\n',
        }
    )
    result = standards(repository, "check", "--whole")
    found = states(result.stdout)
    assert found["R and its packages"] == "could not run", result.stdout
    assert found["R lint"] == "could not run"
    assert re.search(r"R and its packages: .*Run: .*rig", result.stdout)
    assert "failed" not in found.values(), result.stdout
    assert result.returncode == 2


def test_a_lock_file_with_no_version_of_r_is_in_the_results_summary(
    repository, standards, tmp_path
):
    repository.commit(
        {
            "README.md": README,
            "R/a.R": FORMATTED["R"][1],
            "renv.lock": '{"R": {"Version": null}, "Packages": {}}\n',
        }
    )
    path = stand_in(tmp_path / "programs", "rig", RIG)
    left = tmp_path / "result"
    result = standards(
        *(repository, "check", "--whole", "--result", str(left)), PATH=path
    )
    summary = (left / "summary.txt").read_text("utf-8")
    said = "renv.lock records no version of R, so the check took R 4.6.2, "
    assert f"\n{said}the release.\n" in summary, result.stdout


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
    result = standards(repository, "check", "--whole")
    found = states(result.stdout)
    assert found[step] == "failed", result.stdout
    assert re.search(f"failed +{step}: .*{path}", result.stdout)
    assert list(found)[-1] == "Coverage"
    assert result.returncode == 1


def test_git_variables_of_the_caller_do_not_choose_what_is_read(
    repository, standards
):
    """An alias of git sets GIT_DIR, here to a repository with no commit."""
    repository.commit({"README.md": README})
    result = standards(
        *(repository, "check", "--whole"),
        GIT_DIR=str(repository.origin),
    )
    assert states(result.stdout)["Rules"] == "passed", result.stdout
    assert result.returncode == 0


def test_a_clean_change_passes_on_its_commit(repository, standards):
    base = repository.commit({"README.md": README}, "Start")
    commit = repository.commit({"docs/a.md": FORMATTED["Markdown"][1]})
    result = standards(repository, "check", "--base", base)
    assert result.returncode == 0, result.stdout
    assert f"The check passed on commit {commit}." in result.stdout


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
    result = standards(repository, "check", "--whole")
    assert states(result.stdout)["Python tests"] == "passed", result.stdout
    summary = result.stdout[result.stdout.rindex("== Summary") :]
    assert "1 test(s) left out because they need: a GPU" in summary


def test_an_environment_yml_that_makes_nothing_fails_its_step(
    repository, standards, tmp_path
):
    """The stand-in for conda makes nothing."""
    repository.commit(
        {
            "README.md": README,
            "environment.yml": CONDA,
            "tests/test_a.py": TEST,
        }
    )
    path = stand_in(tmp_path / "programs", "conda", "raise SystemExit(1)\n")
    result = standards(repository, "check", "--whole", PATH=path)
    named = "failed         Python environment: environment.yml did not make"
    assert named in result.stdout, result.stdout
    assert result.returncode == 1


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
    result = standards(repository, "check", "--whole")
    assert states(result.stdout)["Python environment"] == "failed"
    assert "Add a pyproject.toml or an environment.yml" in result.stdout
    assert result.returncode == 1


@pytest.mark.needs("R 4.6.1 through rig, and Posit's package server")
def test_an_r_analysis_is_restored_linted_and_tested(repository, standards):
    fixture = Path(__file__).parent / "fixtures" / "r-analysis"
    files = {
        path.relative_to(fixture).as_posix(): path.read_text(encoding="utf-8")
        for path in fixture.rglob("*")
        if path.is_file()
    }
    repository.commit({"README.md": README, **files})
    result = standards(repository, "check", "--whole")
    found = states(result.stdout)
    for step in ("R and its packages", "R format", "R lint", "R tests"):
        assert found[step] == "passed", result.stdout
    assert found["R coverage"] == found["Coverage"] == "passed"


def declaring(line):
    """Return a pyproject.toml whose requires-python is this line."""
    return f'[project]\nname = "planted"\nrequires-python = "{line}"\n'


def read_with_a_patch(repository, standards, left):
    """Run the file steps with a result folder; return the run and the patch."""
    ran = standards(
        repository, "check", "--whole", "--files-only", "--result", str(left)
    )
    patch = left / "fix.patch"
    return ran, patch.read_text("utf-8") if patch.exists() else ""


def test_the_patch_formats_the_code_as_the_oldest_python(
    repository, standards, tmp_path
):
    """Python 3.11 cannot reuse the quote, so the format changes it there."""
    code = '"""A."""\n\nB = f"{"c"}"\n'
    files = {"README.md": README, "a.py": code}
    repository.commit(files | {"pyproject.toml": declaring(">=3.12")})
    newer, patch = read_with_a_patch(repository, standards, tmp_path / "new")
    assert states(newer.stdout)["Python format"] == "passed", newer.stdout
    assert patch == ""
    repository.commit({"pyproject.toml": declaring(">=3.11")})
    older, patch = read_with_a_patch(repository, standards, tmp_path / "old")
    assert states(older.stdout)["Python format"] == "failed", older.stdout
    assert "+B = f\"{'c'}\"" in patch


@pytest.mark.parametrize(
    ("manifest", "said"),
    [
        (declaring("<3.13"), "requires-python names no oldest Python."),
        ("[project\n", "pyproject.toml cannot be read."),
    ],
    ids=["no-oldest", "a-header-cut-short"],
)
def test_a_python_that_cannot_be_read_stops_neither_the_patch_nor_the_run(
    repository, standards, tmp_path, manifest, said
):
    files = {"a.py": '"""A."""\n\nB = [1,2]\n', "docs/a.md": "# A\n\n* one\n"}
    repository.commit(files | {"pyproject.toml": manifest})
    ran, patch = read_with_a_patch(repository, standards, tmp_path / "left")
    found = states(ran.stdout)
    assert [found["Python lint"], found["Python format"]] == ["failed"] * 2
    assert said in ran.stdout
    assert "+- one" in patch
    assert "a.py" not in patch
    summary = (tmp_path / "left" / "summary.txt").read_text("utf-8")
    assert "fix.patch may lack format changes to Python." in summary


def test_a_pyproject_that_is_gone_from_the_folder_stops_no_patch(
    repository, standards, tmp_path
):
    files = {"a.py": '"""A."""\n\nB = [1,2]\n', "docs/a.md": "# A\n\n* one\n"}
    repository.commit(files | {"pyproject.toml": declaring(">=3.11")})
    (repository.folder / "pyproject.toml").unlink()
    ran, patch = read_with_a_patch(repository, standards, tmp_path / "left")
    found = states(ran.stdout)
    assert found["Python lint"] == "passed", ran.stdout
    assert found["Python format"] == "failed", ran.stdout
    assert "+- one" in patch
    assert "+B = [1, 2]" in patch

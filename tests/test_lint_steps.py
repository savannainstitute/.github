"""The steps that read files, each on a planted checkout."""

import json
import sys

import pytest

from standards import check, checkout, lint_steps
from standards.run import Run

LFS = "*.png filter=lfs diff=lfs merge=lfs -text\n"


@pytest.fixture
def start(repository, tmp_path):
    """Return a function that commits files and gives a run on them."""

    def make(files):
        repository.commit(files)
        made = checkout.at(repository.folder, None)
        return Run(made, tmp_path / "run")

    return make


def test_a_large_file_whose_content_is_in_the_folder_passes(repository, start):
    repository.git("lfs", "install", "--local", "--skip-repo")
    run = start({".gitattributes": LFS, "a.png": "the image"})
    assert lint_steps.large_files(run).state == "passed"
    path = run.checkout.folder / "a.png"
    assert path.read_text() == "the image"


def test_a_large_file_with_no_content_in_the_folder_fails(start):
    """The pointer is committed by hand, so no clone holds its content."""
    pointer = (
        "version https://git-lfs.github.com/spec/v1\n"
        f"oid sha256:{'a' * 64}\nsize 12\n"
    )
    run = start({".gitattributes": LFS, "a.png": pointer})
    outcome = lint_steps.large_files(run)
    assert outcome.state == "failed"
    assert "a.png" in outcome.note


def test_a_large_file_named_with_a_dash_is_read_by_its_whole_name(
    repository, start
):
    """The folder holds the content of the first and not of the second."""
    repository.git("lfs", "install", "--local", "--skip-repo")
    pointer = (
        "version https://git-lfs.github.com/spec/v1\n"
        f"oid sha256:{'a' * 64}\nsize 12\n"
    )
    files = {"docs/site - plot.png": "the image", "docs/a - b.png": pointer}
    run = start({".gitattributes": LFS, **files})
    outcome = lint_steps.large_files(run)
    assert "has no content for docs/a - b.png. Run" in outcome.note


def test_a_secret_removed_in_a_later_commit_is_still_found(
    repository, start, capsys
):
    """The value is random characters in the shape of a GitHub token."""
    token = "ghp_" + "x7Kq2mZ9vLw4Rt8Yb3Nc6Hd1Js5Fg0PaUeXi"
    repository.commit({"a.txt": f"token = {token}\n"})
    run = start({"a.txt": "nothing\n"})
    assert lint_steps.secrets(run).state == "failed"
    assert token not in capsys.readouterr().out


# Random characters in the shape of a GitHub token, whole in no file here.
FIRST_KEY = "ghp_" + "x7Kq2mZ9vLw4Rt8Yb3Nc6Hd1Js5Fg0PaUeXi"
SECOND_KEY = "ghp_" + "Q3nB8tVz5Wc1Mk7Rj4Xs9Lf2Yh6Dp0GaEuTo"


def listing(commit, path):
    """Return the line that lists the key on a file's first line."""
    return f"{commit}:{path}:github-pat:1"


def test_a_key_in_the_history_is_printed_with_the_line_that_lists_it(
    repository, start, capsys
):
    commit = repository.commit({"docs/a.txt": f"token = {FIRST_KEY}\n"})
    run = start({"docs/a.txt": "nothing\n"})
    assert lint_steps.secrets(run).state == "failed"
    printed = capsys.readouterr().out
    assert f"docs/a.txt:1: github-pat, in commit {commit}\n" in printed
    assert printed.count("Revoke each key where it was issued") == 1
    assert "\nA revoked key still fails this step when its commit" in printed
    assert f"\n{listing(commit, 'docs/a.txt')}\n" in printed
    assert run.notes == []


def test_a_listed_key_passes_and_the_summary_says_one_is_listed(
    repository, start
):
    commit = repository.commit({"a.txt": f"token = {FIRST_KEY}\n"})
    listed = f"# Revoked.\n\n{listing(commit, 'a.txt')}\n"
    run = start({"a.txt": "nothing\n", ".gitleaksignore": listed})
    assert lint_steps.secrets(run).state == "passed"
    said = "The secret scan skips the 1 finding that .gitleaksignore lists."
    assert said in check.summary(run)


def test_two_listed_keys_pass_and_the_summary_says_two_are_listed(
    repository, start
):
    first = repository.commit({"a.txt": f"token = {FIRST_KEY}\n"})
    second = repository.commit({"b.txt": f"token = {SECOND_KEY}\n"})
    listed = f"{listing(first, 'a.txt')}\n{listing(second, 'b.txt')}\n"
    run = start({".gitleaksignore": listed})
    assert lint_steps.secrets(run).state == "passed"
    said = "The secret scan skips the 2 findings that .gitleaksignore lists."
    assert said in check.summary(run)


def test_a_list_saved_with_a_byte_order_mark_clears_its_first_line(
    repository, start
):
    """The mark is what some Windows editors put before a file's text."""
    commit = repository.commit({"a.txt": f"token = {FIRST_KEY}\n"})
    run = start({".gitleaksignore": f"\ufeff{listing(commit, 'a.txt')}\n"})
    assert lint_steps.secrets(run).state == "passed"
    said = "The secret scan skips the 1 finding that .gitleaksignore lists."
    assert said in check.summary(run)


def test_a_list_of_comments_alone_adds_no_line_to_the_summary(start):
    run = start({".gitleaksignore": "# No key is listed.\n\n"})
    assert lint_steps.secrets(run).state == "passed"
    assert run.notes == []


@pytest.mark.parametrize(
    ("text", "encoding"),
    [
        pytest.param("{line}\n", "utf-16", id="utf-16-with-its-mark"),
        pytest.param("# Révoqué.\n{line}\n", "cp1252", id="windows-1252"),
    ],
)
def test_a_list_that_is_not_saved_as_utf_8_is_told_to_be(
    repository, start, capsys, text, encoding
):
    """Windows PowerShell 5.1 writes UTF-16 with a mark for its `>`."""
    commit = repository.commit({"a.txt": f"token = {FIRST_KEY}\n"})
    written = text.format(line=listing(commit, "a.txt")).encode(encoding)
    (repository.folder / ".gitleaksignore").write_bytes(written)
    outcome = lint_steps.secrets(start({}))
    assert outcome.state == "failed"
    assert outcome.note == (
        ".gitleaksignore is not saved as UTF-8, so the check cannot read it. "
        "Save the file again with the encoding UTF-8."
    )
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("a.txt:github-pat:1", id="no-commit"),
        pytest.param("a.txt", id="a-file-alone"),
        pytest.param("{commit:.7}:a.txt:github-pat:1", id="a-short-commit"),
        pytest.param("{commit}:a.txt:github-pat", id="no-line-number"),
        pytest.param("{commit}:a.txt:github-pat:1 # old", id="words-after"),
    ],
)
def test_a_list_with_a_line_the_step_does_not_print_fails_before_the_scan(
    repository, start, capsys, line
):
    """The key is listed as it should be, so nothing else fails the step."""
    commit = repository.commit({"a.txt": f"token = {FIRST_KEY}\n"})
    wrong = line.format(commit=commit)
    listed = f"# Revoked.\n{listing(commit, 'a.txt')}\n\n{wrong}\n"
    run = start({".gitleaksignore": listed})
    outcome = lint_steps.secrets(run)
    assert outcome.state == "failed"
    assert outcome.note.startswith("Take line 4 out of .gitleaksignore.")
    assert "one that the Secrets step printed for a finding" in outcome.note
    assert capsys.readouterr().out == ""


def test_two_keys_on_one_line_print_the_line_to_add_once(
    repository, start, capsys
):
    commit = repository.commit({"a.txt": f"{FIRST_KEY} {SECOND_KEY}\n"})
    run = start({"a.txt": "nothing\n"})
    assert lint_steps.secrets(run).state == "failed"
    printed = capsys.readouterr().out.splitlines()
    assert printed.count(f"a.txt:1: github-pat, in commit {commit}") == 2
    assert printed.count(listing(commit, "a.txt")) == 1


def test_a_second_key_that_is_not_listed_is_the_only_one_printed(
    repository, start, capsys
):
    first = repository.commit({"a.txt": f"token = {FIRST_KEY}\n"})
    second = repository.commit({"b.txt": f"token = {SECOND_KEY}\n"})
    run = start({".gitleaksignore": f"{listing(first, 'a.txt')}\n"})
    assert lint_steps.secrets(run).state == "failed"
    printed = capsys.readouterr().out
    assert f"\n{listing(second, 'b.txt')}\n" in printed
    assert first not in printed


def test_a_comment_on_the_line_of_a_key_does_not_clear_it(
    repository, start, capsys
):
    line = f"token = {FIRST_KEY}  # gitleaks:allow\n"
    commit = repository.commit({"a.txt": line})
    run = start({"a.txt": "nothing\n"})
    assert lint_steps.secrets(run).state == "failed"
    assert commit in capsys.readouterr().out


def test_a_repositorys_own_gitleaks_settings_clear_no_key(
    repository, start, capsys
):
    """The settings leave out every path."""
    commit = repository.commit({"a.txt": f"token = {FIRST_KEY}\n"})
    run = start({".gitleaks.toml": "[allowlist]\npaths = ['''.*''']\n"})
    assert lint_steps.secrets(run).state == "failed"
    assert f"\n{listing(commit, 'a.txt')}\n" in capsys.readouterr().out


# It leaves the report it is given, or none, and ends with the code given.
GITLEAKS = """
import sys
from pathlib import Path

code, report = {code!r}, {report!r}
[path] = [a for a in sys.argv if a.startswith("--report-path=")]
if report is not None:
    Path(path.partition("=")[2]).write_text(report)
raise SystemExit(code)
"""


class RunWithStandIn(Run):
    """A run whose first program is replaced by a planted Python script."""

    script = None

    def call(self, *command, env=None):
        """Run the script with the program's arguments."""
        return super().call(sys.executable, self.script, *command[1:], env=env)


@pytest.mark.parametrize(
    ("code", "report"),
    [
        pytest.param(1, None, id="an-error-of-its-own"),
        pytest.param(126, None, id="an-unknown-flag"),
        pytest.param(3, None, id="no-report"),
        pytest.param(3, "", id="an-empty-report"),
        pytest.param(3, '[{"File": ', id="a-broken-report"),
        pytest.param(3, "{}", id="a-report-that-is-no-list"),
        pytest.param(3, "[]", id="a-report-with-no-finding"),
    ],
)
def test_a_secret_scan_that_did_not_finish_could_not_run(
    repository, tmp_path, code, report
):
    repository.commit({"a.txt": "nothing\n"})
    made = checkout.at(repository.folder, None)
    run = RunWithStandIn(made, tmp_path / "run")
    run.script = tmp_path / "gitleaks.py"
    run.script.write_text(GITLEAKS.format(code=code, report=report))
    outcome = check.answer(run, lint_steps.secrets)
    assert outcome.state == "could not run"
    assert "secret scan" in outcome.note


def test_a_secret_scan_that_stopped_is_told_where_to_read_why(
    repository, tmp_path
):
    repository.commit({"a.txt": "nothing\n"})
    made = checkout.at(repository.folder, None)
    run = RunWithStandIn(made, tmp_path / "run")
    run.script = tmp_path / "gitleaks.py"
    run.script.write_text(GITLEAKS.format(code=1, report=None))
    outcome = check.answer(run, lint_steps.secrets)
    assert outcome.note == (
        "The secret scan stopped with exit code 1. This step's lines say why."
    )


def test_a_format_finding_with_no_patch_points_at_the_steps_lines(
    start, tmp_path
):
    run = start({"a.py": "A = [1,2]\n"})
    run.result = tmp_path / "result"
    note = lint_steps.python_format(run).note
    assert note == "Correct the format of what this step's lines name"


def test_a_markdown_finding_asks_for_hand_work_only_beside_a_patch(
    start, tmp_path
):
    """The notes are of no --result, of no patch made, and of a patch."""
    run = start({"a.md": "# A\n\n* one\n"})
    notes = [lint_steps.markdown(run).note]
    run.result = tmp_path / "result"
    notes.append(lint_steps.markdown(run).note)
    run.patch = b"a patch"
    notes.append(lint_steps.markdown(run).note)
    assert notes == [
        "With --result FOLDER the correction is in fix.patch",
        "Correct the format of what this step's lines name",
        "fix.patch in the result corrects the format; correct by hand what "
        "that leaves",
    ]


def test_a_file_git_does_not_track_is_no_yaml_finding(start):
    """A restored renv library holds a YAML file nobody here wrote."""
    run = start({"a.yaml": "key: value\n"})
    library = run.checkout.folder / "renv" / "library"
    library.mkdir(parents=True)
    (library / "config.yml").write_text("key:   value   \n")
    assert lint_steps.yaml(run).state == "passed"


def test_a_tracked_yaml_file_is_linted(start, capsys):
    run = start({"docs/a.yml": "key:   value\n"})
    assert lint_steps.yaml(run).state == "failed"
    assert "too many spaces after colon" in capsys.readouterr().out


def test_a_dockerfile_is_linted(start, capsys):
    """DL3006 asks for a tag on the image."""
    run = start({"app/Dockerfile": "FROM python\n"})
    assert lint_steps.dockerfiles(run).state == "failed"
    assert "DL3006" in capsys.readouterr().out


def test_a_repositorys_markdownlint_settings_are_refused(start):
    run = start({"README.md": "# A\n", "docs/.markdownlint.json": "{}\n"})
    outcome = lint_steps.markdown(run)
    assert outcome.state == "failed"
    assert "docs/.markdownlint.json" in outcome.note


def test_a_line_the_formatter_cannot_wrap_is_a_finding_only_past_100(
    start, capsys
):
    """E501 on two strings the formatter has no place to break."""
    ninety = f'A = "{"a" * 84}"'
    past = f'B = "{"b" * 95}"'
    assert (len(ninety), len(past)) == (90, 101)
    run = start({"a.py": f'"""A."""\n\n{ninety}\n{past}\n'})
    assert lint_steps.python_format(run).state == "passed"
    assert lint_steps.python_lint(run).state == "failed"
    output = capsys.readouterr().out
    assert "(101 > 100)" in output
    assert output.count("E501") == 1, output


def test_a_windows_launcher_alone_is_linted_and_format_checked(start, capsys):
    """An unused import is ruff's F401, and the list lacks a space."""
    run = start({"launch.pyw": '"""A."""\n\nimport os\n\nA = [1,2]\n'})
    assert lint_steps.python_lint(run).state == "failed"
    assert lint_steps.python_format(run).state == "failed"
    assert "F401" in capsys.readouterr().out


def test_a_tracked_python_file_git_ignores_is_linted(start, capsys):
    """An unused import is ruff's F401."""
    files = {".gitignore": "a.py\n", "a.py": '"""A."""\n\nimport os\n'}
    run = start({"a.py": files["a.py"]})
    ignore = run.checkout.folder / ".gitignore"
    ignore.write_text(files[".gitignore"])
    assert lint_steps.python_lint(run).state == "failed"
    assert "F401" in capsys.readouterr().out


# Only Python 3.12 and later read the first, and reuse the quote in the second.
ALIAS = '"""A."""\n\ntype X = int\n'
QUOTES = '"""A."""\n\nB = f"{"c"}"\n'


def declaring(line):
    """Return a pyproject.toml whose requires-python is this line."""
    return f'[project]\nname = "planted"\nrequires-python = "{line}"\n'


def declare(repository, line):
    """Commit a requires-python and return a run on the commit."""
    repository.commit({"pyproject.toml": declaring(line)})
    made = checkout.at(repository.folder, None)
    return Run(made, repository.folder.parent / "run")


def test_syntax_newer_than_the_oldest_python_fails_python_lint_by_line(
    repository, start, capsys
):
    run = start({"pyproject.toml": declaring(">=3.11"), "a.py": ALIAS})
    assert lint_steps.python_lint(run).state == "failed"
    printed = capsys.readouterr().out
    assert "a.py:3:1" in printed
    assert "on Python 3.11" in printed
    assert lint_steps.python_lint(declare(repository, ">=3.12")).state == (
        "passed"
    )


def test_python_format_reads_the_code_as_the_oldest_python(
    repository, start, capsys
):
    """Python 3.11 cannot reuse the quote, so the format changes it."""
    run = start({"pyproject.toml": declaring(">=3.11"), "a.py": QUOTES})
    assert lint_steps.python_format(run).state == "failed"
    assert "a.py" in capsys.readouterr().out
    assert lint_steps.python_format(declare(repository, ">=3.12")).state == (
        "passed"
    )


def test_a_notebook_and_a_markdown_block_are_read_at_the_same_python(
    start, capsys
):
    cell = {"cell_type": "code", "metadata": {}, "source": ["type X = int"]}
    cell |= {"execution_count": None, "outputs": []}
    notebook = {"cells": [cell], "metadata": {}, "nbformat": 4}
    run = start(
        {
            "pyproject.toml": declaring(">=3.11"),
            "a.ipynb": json.dumps(notebook | {"nbformat_minor": 5}) + "\n",
            "a.md": '# A\n\n```python\nB = f"{"c"}"\n```\n',
        }
    )
    assert lint_steps.python_lint(run).state == "failed"
    assert "a.ipynb" in capsys.readouterr().out
    assert lint_steps.python_format(run).state == "failed"
    assert "a.md" in capsys.readouterr().out


def test_the_check_reads_the_pyproject_git_tracks_and_no_other(
    repository, start
):
    run = start({"a.py": ALIAS})
    repository.write({"pyproject.toml": declaring(">=3.11")})
    assert lint_steps.python_lint(run).state == "passed"
    repository.git("add", "pyproject.toml")
    assert lint_steps.python_lint(run).state == "failed"


PYTHON_STEPS = [lint_steps.python_lint, lint_steps.python_format]


@pytest.mark.parametrize("step", PYTHON_STEPS, ids=["lint", "format"])
@pytest.mark.parametrize(
    ("manifest", "said"),
    [
        (
            declaring("<3.13"),
            "In pyproject.toml, requires-python names no oldest Python. Write "
            "the oldest Python the code runs on, such as requires-python = "
            '">=3.11".',
        ),
        (
            declaring(">=3.16"),
            'In pyproject.toml, requires-python = ">=3.16" allows no Python '
            "from 3.7 to 3.15. Write the oldest Python the code runs on, such "
            'as requires-python = ">=3.11".',
        ),
        (
            declaring("3.11"),
            "In pyproject.toml, requires-python has to be a range of versions "
            "in quotes. Write the oldest Python the code runs on, such as "
            'requires-python = ">=3.11".',
        ),
        (
            "project = 1\n",
            "In pyproject.toml, project has to be a section of its own. Write "
            "the line [project], and below it a line for each of its settings, "
            'such as name = "a-package".',
        ),
    ],
    ids=[
        "no-oldest",
        "none-allowed",
        "no-range",
        "a-project-that-is-a-number",
    ],
)
def test_a_python_step_fails_by_name_where_no_python_can_be_read(
    start, step, manifest, said
):
    run = start({"pyproject.toml": manifest, "a.py": '"""A."""\n'})
    outcome = check.answer(run, step)
    assert (outcome.state, outcome.note) == ("failed", said)


@pytest.mark.parametrize("step", PYTHON_STEPS, ids=["lint", "format"])
def test_a_python_step_says_what_is_wrong_in_a_pyproject_it_cannot_read(
    start, step
):
    run = start({"pyproject.toml": "[project\n", "a.py": '"""A."""\n'})
    outcome = check.answer(run, step)
    assert outcome.state == "failed"
    assert outcome.note.startswith(
        "pyproject.toml cannot be read. Correct the place this names: "
    )


def test_a_repository_with_no_python_is_not_asked_for_an_oldest_python(start):
    run = start({"pyproject.toml": declaring("<3.13"), "a.md": "# A\n"})
    assert check.answer(run, lint_steps.python_lint).state == "not needed"
    assert check.answer(run, lint_steps.python_format).state == "not needed"


@pytest.mark.parametrize(
    ("step", "code"),
    list(zip(PYTHON_STEPS, [ALIAS, QUOTES], strict=True)),
    ids=["lint", "format"],
)
def test_a_python_step_reads_a_gone_pyproject_as_none(
    repository, start, step, code
):
    """The committed line names 3.11, which fails on either code."""
    run = start({"pyproject.toml": declaring(">=3.11"), "a.py": code})
    (repository.folder / "pyproject.toml").unlink()
    outcome = check.answer(run, step)
    assert outcome.state == "passed", outcome.note

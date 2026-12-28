"""The files standards fix writes to, and what it says about them."""

import pytest


def changed(output):
    """Return the paths a run says it changed."""
    prefix = "Changed: "
    lines = output.splitlines()
    return [
        line.removeprefix(prefix) for line in lines if line.startswith(prefix)
    ]


def test_the_files_are_the_tracked_and_the_new_ones(repository, standards):
    """A worktree inside the folder and a deleted file are left out."""
    miss = "A = [1,2]\n"
    repository.commit(
        {".gitignore": "scratch/\n", "a.py": miss, "gone.py": miss}
    )
    folder = repository.folder
    inner = folder / "worktrees" / "inner"
    repository.git("worktree", "add", "-q", "-b", "inner", str(inner))
    repository.write({"new dir/new.py": miss, "scratch/d.py": miss})
    (folder / "gone.py").unlink()
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    assert changed(result.stdout) == ["a.py", "new dir/new.py"]
    assert (inner / "a.py").read_text() == miss
    assert (folder / "scratch" / "d.py").read_text() == miss


def test_a_windows_launcher_is_formatted_and_published_code_is_kept(
    repository, standards
):
    miss = "A = [1,2]\n"
    repository.commit({"launch.pyw": miss, "publication-data/a.py": miss})
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    assert changed(result.stdout) == ["launch.pyw"]
    published = repository.folder / "publication-data" / "a.py"
    assert published.read_text() == miss


def test_a_file_a_formatter_cannot_read_fails_and_the_rest_are_written(
    repository, standards
):
    repository.commit({"bad.py": "def (\n", "a.md": "* one\n"})
    result = standards(repository, "fix")
    assert result.returncode == 1
    assert "could not format a file: " in result.stdout
    assert (repository.folder / "a.md").read_text() == "- one\n"


def test_a_formatted_folder_is_left_as_it_is(repository, standards):
    repository.commit({"README.md": "# A\n"})
    result = standards(repository, "fix")
    assert result.returncode == 0
    assert "Every file was already formatted." in result.stdout


# Python 3.11 cannot reuse the quote, so the format changes it there alone.
QUOTES = 'B = f"{"c"}"\n'


def declaring(line):
    """Return a pyproject.toml whose requires-python is this line."""
    return f'[project]\nname = "planted"\nrequires-python = "{line}"\n'


def test_fix_formats_the_code_as_the_oldest_python(repository, standards):
    """The second pyproject.toml is written and not committed."""
    repository.commit({"pyproject.toml": declaring(">=3.12"), "a.py": QUOTES})
    newer = standards(repository, "fix")
    assert (newer.returncode, changed(newer.stdout)) == (0, []), newer.stdout
    repository.write({"pyproject.toml": declaring(">=3.11")})
    older = standards(repository, "fix")
    assert older.returncode == 0, older.stdout
    assert changed(older.stdout) == ["a.py"]


def test_ruffs_fixes_take_the_oldest_python_from_a_file_git_can_add(
    repository, standards
):
    """Python 3.10 has no tomllib, so its import belongs apart."""
    together = '"""A."""\n\nimport sys\nimport tomllib\n\nA = (sys, tomllib)\n'
    repository.commit({".gitignore": "pyproject.toml\n", "a.py": together})
    repository.write({"pyproject.toml": declaring(">=3.10")})
    ignored = standards(repository, "fix")
    assert changed(ignored.stdout) == [], ignored.stdout
    repository.write({".gitignore": ""})
    listed = standards(repository, "fix")
    assert listed.returncode == 0, listed.stdout
    apart = together.replace("sys\nimport", "sys\n\nimport")
    assert (repository.folder / "a.py").read_text() == apart


@pytest.mark.parametrize(
    ("manifest", "said"),
    [
        (
            declaring("<3.13"),
            "In pyproject.toml, requires-python names no oldest Python. Write "
            "the oldest Python the code runs on, such as requires-python = "
            '">=3.11".',
        ),
        ("[project\n", "pyproject.toml cannot be read. Correct the place"),
    ],
    ids=["no-oldest", "a-header-cut-short"],
)
def test_fix_that_can_read_no_python_formats_every_other_language(
    repository, standards, manifest, said
):
    miss = "import os\nA = [1,2]\n"
    files = {"pyproject.toml": manifest, "a.py": miss, "a.md": "* one\n"}
    repository.commit(files)
    result = standards(repository, "fix")
    assert result.returncode == 1, result.stdout
    assert result.stdout.count(said) == 1, result.stdout
    assert "could not format a file: Python\n" in result.stdout
    assert changed(result.stdout) == ["a.md"]
    assert (repository.folder / "a.py").read_text() == miss


def test_fix_asks_no_oldest_python_of_a_repository_with_no_python_file(
    repository, standards
):
    files = {"pyproject.toml": declaring("<3.13"), "a.md": "* one\n"}
    repository.commit(files)
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    assert "requires-python" not in result.stdout
    assert changed(result.stdout) == ["a.md"]


def test_fix_formats_markdown_alone_as_the_oldest_python(
    repository, standards
):
    """The second pyproject.toml is written and not committed."""
    block = f"A block.\n\n```python\n{QUOTES}```\n"
    repository.commit({"pyproject.toml": declaring(">=3.12"), "a.md": block})
    newer = standards(repository, "fix")
    assert (newer.returncode, changed(newer.stdout)) == (0, []), newer.stdout
    repository.write({"pyproject.toml": declaring(">=3.11")})
    older = standards(repository, "fix")
    assert older.returncode == 0, older.stdout
    assert changed(older.stdout) == ["a.md"]

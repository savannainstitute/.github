"""The files standards fix writes to, and what it says about them."""

import os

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


def test_a_symbolic_link_is_not_written_through(
    repository, standards, tmp_path
):
    """Each formatter's kind of file has a link to a miss outside."""
    # Without it, git on Windows takes a file in a link's place for the link.
    repository.git("config", "core.symlinks", "true")
    misses = {"py": "A = [1,2]\n", "md": "* one\n", "R": "x<-1\n"}
    for suffix, text in misses.items():
        outside = tmp_path / f"outside.{suffix}"
        outside.write_text(text, encoding="utf-8", newline="\n")
        os.symlink(outside, repository.folder / f"link.{suffix}")
    repository.commit({"a.py": misses["py"]})
    modes = repository.git("ls-files", "-s", "link.*").splitlines()
    assert [line.split()[0] for line in modes] == ["120000"] * len(misses)
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    for suffix, text in misses.items():
        assert (tmp_path / f"outside.{suffix}").read_text("utf-8") == text
        assert (repository.folder / f"link.{suffix}").is_symlink()
    assert changed(result.stdout) == ["a.py"]
    # A file that takes a link's place is the person's own.
    (repository.folder / "link.py").unlink()
    repository.write({"link.py": misses["py"]})
    result = standards(repository, "fix")
    assert changed(result.stdout) == ["link.py"], result.stdout


def test_a_file_in_a_linked_folder_is_not_written(
    repository, standards, tmp_path
):
    miss = "A = [1,2]\n"
    repository.commit({"d/a.py": miss})
    moved = tmp_path / "moved"
    (repository.folder / "d").rename(moved)
    os.symlink(moved, repository.folder / "d", target_is_directory=True)
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    assert (moved / "a.py").read_text("utf-8") == miss


def test_a_link_git_checks_out_as_text_is_not_written(repository, standards):
    repository.git("config", "core.symlinks", "false")
    repository.write({"CLAUDE.md": "AGENTS.md"})
    blob = repository.git("hash-object", "-w", "CLAUDE.md")
    entry = f"120000,{blob},CLAUDE.md"
    repository.git("update-index", "--add", "--cacheinfo", entry)
    repository.commit({"AGENTS.md": "# A\n"})
    assert repository.git("ls-files", "-s", "CLAUDE.md").startswith("120000 ")
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    assert (repository.folder / "CLAUDE.md").read_bytes() == b"AGENTS.md"


def test_fix_formats_beside_a_submodule_git_cannot_open(repository, standards):
    """The submodule's .git file names a folder that is not there."""
    held = repository.commit({"a.py": "A = [1, 2]\n"})
    repository.git("update-index", "--add", "--cacheinfo", f"160000,{held},sm")
    repository.git("commit", "-q", "-m", "Add a submodule")
    repository.write(
        {"sm/.git": "gitdir: ../nowhere\n", "a.py": "A = [1,2]\n"}
    )
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    assert changed(result.stdout) == ["a.py"]


def test_fix_reads_the_oldest_python_through_a_linked_pyproject(
    repository, standards
):
    repository.git("config", "core.symlinks", "true")
    repository.write({"config/pyproject.toml": declaring(">=3.11")})
    stated = repository.folder / "config" / "pyproject.toml"
    os.symlink(stated, repository.folder / "pyproject.toml")
    repository.commit({"a.py": QUOTES})
    mode = repository.git("ls-files", "-s", "pyproject.toml").split()[0]
    assert mode == "120000"
    result = standards(repository, "fix")
    assert result.returncode == 0, result.stdout
    assert changed(result.stdout) == ["a.py"]
    assert (repository.folder / "pyproject.toml").is_symlink()

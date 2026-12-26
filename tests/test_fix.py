"""The files standards fix writes to, and what it says about them."""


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

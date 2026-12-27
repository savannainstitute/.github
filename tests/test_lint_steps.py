"""The steps that read files, each on a planted checkout."""

import pytest

from standards import checkout, lint_steps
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

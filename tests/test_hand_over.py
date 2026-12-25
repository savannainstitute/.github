"""In the standards repository a commit is checked by its own check."""

import json
from pathlib import Path

import pytest
from conftest import Repository, uv_without_network

ROOT = Path(__file__).parents[1]
README = "# Planted\n\nA planted repository.\n"
# A package whose standards command prints its text and its arguments.
STUB = {
    "README.md": README,
    "pyproject.toml": '[build-system]\nrequires = ["setuptools>=75"]\n'
    'build-backend = "setuptools.build_meta"\n\n'
    '[project]\nname = "savannainstitute-standards"\nversion = "0"\n\n'
    '[project.scripts]\nstandards = "stub:main"\n\n'
    '[tool.setuptools]\npy-modules = ["stub"]\n',
}
CODE = """import sys


def main():
    print("{text}", *sys.argv[1:])
    return 0 if "--help" in sys.argv else {code}
"""


@pytest.fixture
def own(tmp_path):
    """Return a clone of a stand-in for the standards repository."""
    return Repository(tmp_path, ".github")


def test_a_commit_of_the_standards_repository_runs_its_own_check(
    own, standards, tmp_path
):
    text = tmp_path / "a text.txt"
    text.write_text("Why.\n", encoding="utf-8")
    first = own.commit(STUB | {"stub.py": CODE.format(text="first", code=1)})
    second = own.commit({"stub.py": CODE.format(text="second", code=2)})
    own.write({"stub.py": CODE.format(text="not committed", code=0)})
    earlier = standards(own, "check", first)
    assert f"first check {first}\n" in earlier.stdout, earlier.stdout
    assert earlier.returncode == 1
    newest = standards(own, "check", "--pr-text", str(text))
    given = f"second check {second} --pr-text {text}\n"
    assert given in newest.stdout, newest.stdout
    assert newest.returncode == 2
    assert "second mark\n" in standards(own, "mark").stdout
    sent = standards(own, "send", "--pr-text", str(text)).stdout
    assert f"second send --pr-text {text}\n" in sent


def test_with_no_network_the_commits_own_check_starts_from_what_uv_kept(
    own, standards, tmp_path
):
    commit = own.commit(STUB | {"stub.py": CODE.format(text="kept", code=1)})
    assert "kept check" in standards(own, "check").stdout
    path = uv_without_network(tmp_path / "programs")
    result = standards(own, "check", PATH=path)
    assert "from what uv has kept" in result.stdout, result.stdout
    assert f"kept check {commit}\n" in result.stdout
    assert result.returncode == 1


def test_the_commits_own_check_is_told_to_update_no_further(own, standards):
    """Else it would bring itself back to main and hand over again."""
    code = "import os\n\n\ndef main():\n"
    code += '    print("told", os.environ.get("STANDARDS_STARTED"))\n'
    own.commit(STUB | {"stub.py": code})
    assert "told 1" in standards(own, "check").stdout


def test_asked_for_this_version_the_commits_own_check_does_not_run(
    own, standards
):
    """A trial reads this repository with main's check and the change's."""
    own.commit(STUB | {"stub.py": CODE.format(text="its own", code=0)})
    result = standards(own, "check", "--this-version")
    assert "its own check" not in result.stdout
    assert "== Summary" in result.stdout, result.stdout


def test_a_commit_that_does_not_install_ends_as_not_finished(own, standards):
    commit = own.commit({"README.md": README, "pyproject.toml": "[project\n"})
    result = standards(own, "check")
    assert result.returncode == 2, result.stdout
    assert f"could not start the check of commit {commit}" in result.stdout


def test_the_version_of_a_run_here_is_the_commit_checked(own, standards, data):
    """The planted commit is this package, and it is the run's version."""
    package = {
        path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8")
        for path in (ROOT / "src" / "standards").rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    manifest = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    commit = own.commit(
        {"README.md": README, "pyproject.toml": manifest, **package}
    )
    result = standards(own, "check")
    kept = data / "repos" / "savannainstitute--.github" / "results"
    path = kept / f"{commit}.json"
    assert path.is_file(), result.stdout
    assert json.loads(path.read_text("utf-8"))["version"] == commit


def test_another_repository_is_checked_by_the_installed_command(
    repository, standards
):
    repository.commit(STUB | {"stub.py": CODE.format(text="mine", code=0)})
    result = standards(repository, "check")
    assert "mine check" not in result.stdout
    assert "== Summary" in result.stdout

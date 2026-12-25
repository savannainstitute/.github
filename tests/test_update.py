"""The command brings itself to the standards repository's main."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import Repository, uv_without_network
from test_mark import GitHub

TESTS = Path(__file__).parent
# Stands for the commit the command was installed from.
INSTALLED = "5" * 40
README = "# Planted\n\nA planted repository.\n"
# A package whose standards command says which it is and what it was told.
PACKAGE = {
    "pyproject.toml": '[build-system]\nrequires = ["setuptools>=75"]\n'
    'build-backend = "setuptools.build_meta"\n\n'
    '[project]\nname = "savannainstitute-standards"\nversion = "0"\n\n'
    '[project.scripts]\nstandards = "stub:main"\n\n'
    '[tool.setuptools]\npy-modules = ["stub"]\n',
}
CODE = """import os
import sys


def main():
    started = os.environ.get("STANDARDS_STARTED")
    held = os.environ.get("STANDARDS_NOT_UPDATED")
    print("{name}", *sys.argv[1:], "started", started, "held", held)
    return 0 if "--help" in sys.argv else 1
"""


@pytest.fixture
def main_branch(tmp_path):
    """Return a stand-in for the standards repository with one version."""
    repository = Repository(tmp_path / "source", ".github")
    publish(repository, "first")
    return repository


def publish(source, name):
    """Put a version of the stub on the source's main; return its commit."""
    commit = source.commit(PACKAGE | {"stub.py": CODE.format(name=name)})
    source.push()
    return commit


def lose(source):
    """Take the source's address away, as a computer with no network does."""
    source.origin.rename(source.origin.with_name("away.git"))


@pytest.fixture
def command(repository, main_branch, tmp_path):
    """Return a function that runs the command with the update on."""
    repository.commit({"README.md": README})
    state = GitHub(repository, tmp_path / "data", tmp_path / "github.json")
    address = main_branch.origin.as_uri()

    def run(*arguments, installed=INSTALLED, **variables):
        """Run the command in the repository and return what it did."""
        env = {
            name: value
            for name, value in os.environ.items()
            if name not in ("STANDARDS_STARTED", "STANDARDS_NOT_UPDATED")
        }
        env |= {"STANDARDS_DATA": str(tmp_path / "data")}
        env |= {"PLANTED_SOURCE": address} | variables
        script = str(TESTS / "github_stand_in.py")
        return subprocess.run(
            [sys.executable, script, str(state.path), installed, *arguments],
            cwd=repository.folder,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    run.marks = state.marks
    return run


def test_the_newest_main_runs_in_the_commands_place(command, main_branch):
    """No step of the installed command runs beside it."""
    result = command("check")
    assert "first check started 1 held None" in result.stdout, result.stdout
    assert result.returncode == 1
    assert "== " not in result.stdout
    publish(main_branch, "second")
    result = command("fix")
    assert "second fix started 1" in result.stdout, result.stdout


def test_mains_command_gets_arguments_the_installed_one_does_not_know(
    command,
):
    """An old install hands over before it reads the command line."""
    result = command("added-later", "--new")
    assert "first added-later --new started 1" in result.stdout, result.stdout


def test_with_no_network_the_last_main_resolved_runs_offline(
    command, main_branch, tmp_path
):
    assert "first check" in command("check").stdout
    lose(main_branch)
    result = command("check", PATH=uv_without_network(tmp_path / "programs"))
    assert "The command could not update" in result.stdout, result.stdout
    assert "first check started 1 held 1" in result.stdout, result.stdout
    assert result.returncode == 1


def test_with_no_network_and_no_main_resolved_the_installed_command_runs(
    command, main_branch
):
    lose(main_branch)
    result = command("check")
    assert "The command could not update" in result.stdout, result.stdout
    assert "The check passed on commit" in result.stdout, result.stdout
    assert result.returncode == 0


def test_a_command_that_could_not_update_posts_no_mark(
    command, main_branch, repository
):
    repository.push()
    lose(main_branch)
    result = command("mark")
    assert "The check passed on commit" in result.stdout, result.stdout
    assert "could not update, so no mark is posted" in result.stdout
    assert result.returncode == 2
    assert command.marks() == []


def test_a_main_that_uv_cannot_start_leaves_the_installed_command(
    command, main_branch
):
    main_branch.commit({"pyproject.toml": "[project\n"})
    main_branch.push()
    result = command("check")
    assert "The command could not update" in result.stdout, result.stdout
    assert "The check passed on commit" in result.stdout, result.stdout


def test_the_installed_command_runs_itself_when_it_is_main(
    command, main_branch
):
    newest = main_branch.git("rev-parse", "HEAD")
    result = command("check", installed=newest)
    assert "The check passed on commit" in result.stdout, result.stdout
    assert "first check" not in result.stdout


@pytest.mark.parametrize(
    ("installed", "variables"),
    [
        (INSTALLED, {"PLANTED_OFF": "1"}),
        (INSTALLED, {"STANDARDS_STARTED": "1"}),
        ("", {}),
    ],
    ids=["as shipped", "started by another", "installed from a folder"],
)
def test_the_command_does_not_update(command, installed, variables):
    result = command("check", installed=installed, **variables)
    assert "The check passed on commit" in result.stdout, result.stdout
    assert "first check" not in result.stdout
    assert "could not update" not in result.stdout

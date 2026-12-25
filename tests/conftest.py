"""A person's repository with its remote, and the command as they run it."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from standards import machine


def pytest_configure(config):
    """Declare the needs marker for a run that does not load the plugin."""
    config.addinivalue_line(
        "markers",
        "needs(reason): the test needs what the reason names; "
        "leave these out with -m 'not needs'",
    )


class Repository:
    """A clone at folder whose origin is a bare repository beside it."""

    def __init__(self, root, name="planted"):
        """Make the bare origin savannainstitute/<name> and an empty clone."""
        self.folder = root / "work" / name
        self.origin = root / "remote" / "savannainstitute" / f"{name}.git"
        self.folder.mkdir(parents=True)
        self.origin.mkdir(parents=True)
        self.git("init", "-q", "--bare", "-b", "main", folder=self.origin)
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", self.origin.as_posix())

    def git(self, *args, folder=None):
        """Run git with no setting of this machine and return its output."""
        env = dict(
            os.environ,
            # A machine's own commit hook can refuse a planted message.
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="t",
            GIT_AUTHOR_EMAIL="t@example.org",
            GIT_COMMITTER_NAME="t",
            GIT_COMMITTER_EMAIL="t@example.org",
        )
        return subprocess.run(
            ["git", "-C", str(folder or self.folder), *args],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        ).stdout.strip()

    def write(self, files):
        """Write each path's text into the clone, with no line ending added."""
        for path, text in files.items():
            target = self.folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, files, message="Change"):
        """Write the files, commit everything not ignored, return the id."""
        self.write(files)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def push(self):
        """Push the commit checked out to the origin's main."""
        self.git("push", "-q", "origin", "HEAD:refs/heads/main")


def stand_in(folder, name, code):
    """Plant a program that runs this Python code, and return a PATH with it.

    A command run with that PATH finds it ahead of the computer's own.
    """
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / f"planted_{name}.py"
    script.write_text(code, encoding="utf-8")
    if os.name == "nt":
        line = f'@"{sys.executable}" "{script}" %*\n'
        (folder / f"{name}.cmd").write_text(line, encoding="utf-8")
    # git's own shell, on Windows too, runs this one and not a .cmd.
    program = folder / name
    python = Path(sys.executable).as_posix()
    line = f'#!/bin/sh\nexec "{python}" "{script.as_posix()}" "$@"\n'
    program.write_text(line, encoding="utf-8", newline="\n")
    program.chmod(0o755)
    return f"{folder}{os.pathsep}{os.environ['PATH']}"


def uv_without_network(folder):
    """Plant a uv that reaches no network, and return a PATH with it.

    It refuses a call without --offline and passes every other one to uv.
    """
    code = (
        "import subprocess\nimport sys\n\n"
        'if "--offline" not in sys.argv:\n'
        '    sys.exit("error: Failed to fetch: planted, with no network")\n'
        f"uv = {machine.find('uv')!r}\n"
        "sys.exit(subprocess.run([uv, *sys.argv[1:]]).returncode)\n"
    )
    return stand_in(folder, "uv", code)


@pytest.fixture
def repository(tmp_path):
    """Return a new clone with its origin."""
    return Repository(tmp_path)


@pytest.fixture(scope="session")
def data(tmp_path_factory):
    """Return the folder the command keeps its files in for these tests."""
    return tmp_path_factory.mktemp("data")


@pytest.fixture
def standards(data):
    """Return a function that runs the command in a repository's folder."""

    def run(repository, *args, **variables):
        return subprocess.run(
            [sys.executable, "-m", "standards", *args],
            cwd=repository.folder,
            env={**os.environ, "STANDARDS_DATA": str(data), **variables},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    return run

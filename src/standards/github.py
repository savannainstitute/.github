"""Calls to GitHub, made by the person's own gh with its sign-in."""

import json
import shutil
import subprocess

from standards import machine
from standards.machine import CannotRunError

# The id winget lists, and the page CONTRIBUTING.md links.
INSTALL = (
    "winget install --id GitHub.cli"
    if machine.WINDOWS
    else "install the GitHub CLI from https://cli.github.com"
)
# Where its Windows installer puts it, for a shell opened before it ran.
PLACE = str(machine.PROGRAM_FILES / "GitHub CLI")


def find(search=None, place=PLACE):
    """Return the path of gh, on the PATH or at its place, or raise."""
    found = shutil.which("gh", path=search) or shutil.which("gh", path=place)
    if found is None:
        raise CannotRunError(
            f"gh is not installed. Run: {INSTALL}, then: gh auth login"
        )
    return found


def call(method, path, fields=None, program=None):
    """Return what GitHub's REST API answers, or raise CannotRunError.

    fields is the body of a call that writes. program stands in for gh.
    """
    command = [*(program or [find()]), "api", "--method", method, path]
    if fields is not None:
        command += ["--input", "-"]
    result = subprocess.run(
        command,
        input="" if fields is None else json.dumps(fields),
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=machine.environment(GH_PROMPT_DISABLED="1"),
        check=False,
    )
    if result.returncode:
        raise CannotRunError(
            f"GitHub did not take {method} {path}: {result.stderr.strip()}"
        )
    return json.loads(result.stdout)

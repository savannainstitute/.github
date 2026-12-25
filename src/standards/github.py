"""Calls to GitHub, made by the person's own gh with its sign-in."""

import json
import subprocess

from standards import machine
from standards.machine import CannotRunError

# The most GitHub's REST page allows for a list.
PAGE = 100


def pages(gh, path):
    """Yield every item of a list that GitHub gives a page at a time.

    gh is the function that calls GitHub.
    """
    joined = "&" if "?" in path else "?"
    page = 1
    while items := gh("GET", f"{path}{joined}per_page={PAGE}&page={page}"):
        yield from items
        page += 1


def call(method, path, fields=None, program=None):
    """Return what GitHub's REST API answers, or raise CannotRunError.

    fields is the body of a call that writes. program stands in for gh.
    """
    gh = program or [machine.find("gh")]
    command = [*gh, "api", "--method", method, path]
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

"""Calls to GitHub, made by the person's own gh with its sign-in."""

import json
import subprocess

from standards import machine
from standards.machine import CannotRunError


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

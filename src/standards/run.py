"""One run of the check: what a step is given and what it answers."""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from standards import machine
from standards.checkout import Checkout

PASSED = "passed"
FAILED = "failed"
NOT_NEEDED = "not needed"
COULD_NOT_RUN = "could not run"
LEFT_OUT = re.compile(r"^\d+ test\(s\) left out because they need: .+$", re.M)
# Windows takes 32,767 characters in one command line; paths fill part of it.
BATCH = 24_000


@dataclass(frozen=True)
class Outcome:
    """What a step answers: one of the four states above, and a note."""

    state: str
    note: str = ""


def ended(code, note=""):
    """Return the outcome of a tool that ended with this exit code."""
    return Outcome(FAILED, note) if code else Outcome(PASSED)


def not_needed(reason):
    """Return the outcome of a step that has nothing to read."""
    return Outcome(NOT_NEEDED, reason)


def batches(paths):
    """Yield the paths in lists that each fit in one command line."""
    batch, size = [], 0
    for path in paths:
        if batch and size + len(path) + 3 > BATCH:
            yield batch
            batch, size = [], 0
        batch.append(path)
        size += len(path) + 3
    if batch:
        yield batch


def call(command, folder, env):
    """Run a program, print its output as it comes, return (code, output)."""
    lines = []
    with subprocess.Popen(
        [str(part) for part in command],
        cwd=folder,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
    ) as process:
        for line in process.stdout:
            print(line, end="", flush=True)
            lines.append(line)
    return process.returncode, "".join(lines)


@dataclass
class Run:
    """The checkout under check, and what earlier steps left for later ones."""

    checkout: Checkout
    data: Path
    pr_text: str = ""
    outcomes: dict = field(default_factory=dict)
    left_out: list = field(default_factory=list)
    reports: list = field(default_factory=list)
    env: dict = field(default_factory=machine.environment)
    # What the installs found, read by the steps that use it.
    node: object = None
    python: object = None
    r: object = None

    def call(self, *command, env=None):
        """Run a program in the checkout and return (exit code, output)."""
        code, output = call(
            command, self.checkout.folder, self.env if env is None else env
        )
        self.left_out += LEFT_OUT.findall(output)
        return code, output

    def each(self, command, paths, env=None):
        """Run a program over the paths in batches; return the worst code."""
        return max(
            self.call(*command, *batch, env=env)[0] for batch in batches(paths)
        )

    def has(self, *patterns):
        """Whether git tracks a path that matches one of the patterns."""
        return bool(self.checkout.tracked(*patterns))

    def report(self, name):
        """Return where a test step writes its coverage report."""
        return self.checkout.home / "coverage" / name

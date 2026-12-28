"""One run of the check: what a step is given and what it answers."""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from standards import machine
from standards.checkout import Checkout
from standards.result import PATCH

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
    """The checkout under check, and what earlier steps left for later ones.

    folder is the run's own temporary folder, which takes all it installs or
    downloads, but for what install_r allows. install_r lets the R step
    install, on this computer, the R it needs and the system packages its R
    packages need. result is the folder that takes the summary and the patch,
    or None. files_only leaves out each step that is not in check.FILES_ONLY.
    printed holds what each step printed. patch holds the patch's bytes, or
    None where none was made.
    lacking names each formatter that stopped, in a line for the summary.
    notes holds each line for the summary that no step's state carries.
    warnings holds the line of each finding of the rules that does not block.
    """

    checkout: Checkout
    folder: Path
    pr_text: str = ""
    install_r: bool = False
    result: Path | None = None
    files_only: bool = False
    outcomes: dict = field(default_factory=dict)
    printed: dict = field(default_factory=dict)
    left_out: list = field(default_factory=list)
    patch: bytes | None = None
    lacking: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    reports: list = field(default_factory=list)
    env: dict = field(init=False)
    # What the installs found, read by the steps that use it.
    node: object = None
    python: object = None
    r: object = None

    def __post_init__(self):
        """Set the variables the steps' programs run with."""
        self.env = machine.environment(**machine.contained(self.folder))

    def call(self, *command, env=None):
        """Run a program in the checkout and return (exit code, output)."""
        code, output = call(
            command, self.checkout.folder, self.env if env is None else env
        )
        self.left_out += LEFT_OUT.findall(output)
        return code, output

    def has(self, *patterns):
        """Whether git tracks a path that matches one of the patterns."""
        return bool(self.checkout.tracked(*patterns))

    def correction(self):
        """Return the note of a format finding: where its correction is."""
        if self.result is None:
            return f"With --result FOLDER the correction is in {PATCH}"
        if self.patch is not None:
            return f"{PATCH} in the result corrects the format"
        return "Correct the format of what this step's lines name"

    def report(self, name):
        """Return where a test step writes its coverage report."""
        folder = self.folder / "coverage"
        folder.mkdir(exist_ok=True)
        return folder / name

"""In the standards repository, the check of a commit is that commit's own.

A run there is handed to the command as the commit under check has it,
installed by uv from the person's clone at that commit. So a change to the
check is checked, and marked, by its own version.
"""

import subprocess

from standards import checkout, machine
from standards.machine import CannotRunError
from standards.python_steps import PYTHON

# The repository the install command in CONTRIBUTING.md names.
STANDARDS = "savannainstitute/.github"


def own_check(folder, revision, installed):
    """Return the commit whose own check has to run, or None for this one."""
    source = checkout.top(folder)
    if checkout.remote(source)[0] != STANDARDS:
        return None
    commit = checkout.commit_of(source, revision)
    return None if commit == installed else commit


def hand_over(folder, commit, arguments):
    """Run the command of a commit in the folder and return its exit code."""
    address = f"git+{checkout.top(folder).as_uri()}@{commit}"
    command = [
        *(machine.find("uv"), "tool", "run", "--isolated"),
        *("--python", PYTHON, "--from", address, "standards"),
    ]
    env = machine.environment()
    print(f"The check of commit {commit} is its own.", flush=True)
    # uv ends with 1 when it cannot install, which would read as a finding.
    tried = subprocess.run(
        [*command, "--help"],
        cwd=folder,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=False,
    )
    if tried.returncode:
        raise CannotRunError(
            f"uv could not start the check of commit {commit}; it says why "
            "above."
        )
    return subprocess.run(
        [*command, *arguments], cwd=folder, env=env, check=False
    ).returncode

"""Run another version of this command, installed by uv from a commit.

In the standards repository, the check of a commit is that commit's own: a
run there is handed to the command as the commit under check has it,
installed from the person's clone at that commit. So a change to the check is
checked, and marked, by its own version. Where uv cannot start it, it is
started from what uv has kept.
"""

import subprocess

from standards import checkout, machine
from standards.machine import CannotRunError
from standards.python_steps import PYTHON

# The repository the install command in CONTRIBUTING.md names.
STANDARDS = "savannainstitute/.github"
# Set for a command another command started, which updates no further.
STARTED = "STANDARDS_STARTED"


def environment(**variables):
    """Return the variables a command started by this one runs with."""
    return machine.environment(**{STARTED: "1"}, **variables)


def command_of(address, what, folder, offline=False):
    """Return the command line of the version at a git address.

    what names that version when uv cannot start it. offline has uv use only
    what it has kept.
    """
    command = [
        *(machine.find("uv"), "tool", "run", "--isolated"),
        *(["--offline"] if offline else []),
        *("--python", PYTHON, "--from", address, "standards"),
    ]
    # uv ends with 1 when it cannot install, which would read as a finding.
    tried = subprocess.run(
        [*command, "--help"],
        cwd=folder,
        env=environment(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=False,
    )
    if tried.returncode:
        raise CannotRunError(f"uv could not start {what}; it says why above.")
    return command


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
    print(f"The check of commit {commit} is its own.", flush=True)
    what = f"the check of commit {commit}"
    try:
        command = command_of(address, what, folder)
    except CannotRunError:
        print(
            f"uv could not start {what} as it stands, so it is started from "
            "what uv has kept, with no network.",
            flush=True,
        )
        command = command_of(address, what, folder, offline=True)
    return subprocess.run(
        [*command, *arguments], cwd=folder, env=environment(), check=False
    ).returncode

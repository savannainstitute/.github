"""Bring the command to the standards repository's main before it runs.

before() resolves main to a commit and, when this command was installed from
another one, has uv run that commit's command in this one's place, so one run
is one version's. With no network it runs the last commit it resolved, from
what uv kept, or else itself, says it could not update, and sets NOT_UPDATED,
under which no mark is posted.
"""

import os
import subprocess
import sys
from pathlib import Path

from standards import checkout, hand_over, machine
from standards.machine import CannotRunError

# Off until a merge to main here needs the owner, issue #22 (requirement 3).
ON = False
# The address the install command in CONTRIBUTING.md names.
SOURCE = f"https://github.com/{hand_over.STANDARDS}"
NOT_UPDATED = "STANDARDS_NOT_UPDATED"


def current_main(address, folder):
    """Return the commit that main holds at a git address."""
    listed = checkout.git(folder, "ls-remote", address, "refs/heads/main")
    if not listed:
        raise CannotRunError(f"{address} has no branch main.")
    return listed.split()[0]


def could_not(error):
    """Say that the command could not update, and keep it from marking."""
    print(
        f"The command could not update, so it posts no mark:\n{error}",
        file=sys.stderr,
        flush=True,
    )
    os.environ[NOT_UPDATED] = "1"


def before(arguments, installed, on=ON, source=SOURCE):
    """Run main's command in this one's place, or return None.

    arguments are the command line's, and installed the function that gives
    this command's commit, or None for an install from a folder. Return the
    exit code of the run made. None leaves this command to run: the update is
    off, another command started this one, it was installed from a folder, or
    it is the version wanted.
    """
    if not on or os.environ.get(hand_over.STARTED):
        return None
    own = installed()
    if not own:
        return None
    data = machine.data_folder()
    data.mkdir(parents=True, exist_ok=True)
    kept = data / "main"
    offline = False
    try:
        commit = current_main(source, data)
    except CannotRunError as error:
        could_not(error)
        offline = True
        commit = kept.read_text("utf-8") if kept.is_file() else own
    command = None
    if commit != own:
        try:
            command = hand_over.command_of(
                f"git+{source}@{commit}",
                f"the command of commit {commit}",
                Path.cwd(),
                offline,
            )
        except CannotRunError as error:
            could_not(error)
            return None
    if not offline:
        kept.write_text(commit, encoding="utf-8")
    if command is None:
        return None
    return subprocess.run(
        [*command, *arguments], env=hand_over.environment(), check=False
    ).returncode

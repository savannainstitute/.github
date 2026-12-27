"""The repository under check, read in the folder the command starts in.

at() says which commit is checked out there and which commit the change is
read against. Nothing here asks a remote or changes a file, a branch or a
setting of the repository.
"""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from standards import machine
from standards.machine import CannotRunError

# The same commit on every computer, so a whole reading has a stable base.
EMPTY = {
    "GIT_AUTHOR_NAME": "standards",
    "GIT_AUTHOR_EMAIL": "standards@example.org",
    "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
    "GIT_COMMITTER_NAME": "standards",
    "GIT_COMMITTER_EMAIL": "standards@example.org",
    "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
}


@dataclass(frozen=True)
class Checkout:
    """One commit, checked out in a folder.

    base is the commit the change is read against, and repository is the
    owner/name of the remote named origin, or None.
    """

    folder: Path
    commit: str
    base: str
    repository: str | None

    def git(self, *args, **variables):
        """Run git in the folder and return its output."""
        return git(self.folder, *args, **variables)

    def tracked(self, *patterns):
        """Return the tracked paths that match any of the git patterns."""
        return paths(self.git("ls-files", "-z", "--", *patterns))

    def differing(self):
        """Return the tracked paths that differ from the commit."""
        return paths(self.git("diff", "--name-only", "-z", "HEAD"))


def git(folder, *args, **variables):
    """Run git in a folder and return its output, or raise CannotRunError."""
    result = subprocess.run(
        ["git", "-C", str(folder), *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=machine.environment(**variables),
    )
    if result.returncode:
        raise CannotRunError(
            f"git {' '.join(args[:2])} failed in {folder}: "
            + result.stderr.strip()
        )
    return result.stdout


def paths(listed):
    """Return the paths of a list git printed with -z."""
    return [path for path in listed.split("\0") if path]


def repository_name(address):
    """Return owner/name, the last two parts of a remote's address."""
    parts = re.split(r"[/:\\]+", address.rstrip("/\\"))
    if len(parts) < 2:
        raise CannotRunError(f"The remote's address {address} names no owner.")
    return f"{parts[-2]}/{parts[-1].removesuffix('.git')}"


def origin(folder):
    """Return the owner/name of the remote named origin, or None."""
    if "origin" not in git(folder, "remote").split():
        return None
    return repository_name(
        git(folder, "config", "--get", "remote.origin.url").strip()
    )


def empty(folder):
    """Return a commit that holds no file, made in the repository."""
    tree = git(folder, "mktree").strip()
    return git(folder, "commit-tree", tree, "-m", "Empty", **EMPTY).strip()


def top(folder):
    """Return the top folder of the repository a folder is in."""
    return Path(git(folder, "rev-parse", "--show-toplevel").strip())


def commit_of(folder, revision):
    """Return the full id of the commit a revision names."""
    try:
        return git(
            folder, "rev-parse", "--verify", f"{revision}^{{commit}}"
        ).strip()
    except CannotRunError as error:
        raise CannotRunError(
            f"{folder} holds no commit {revision}."
        ) from error


def merge_base(folder, commit, base):
    """Return the newest commit the base shares with the commit."""
    try:
        return git(folder, "merge-base", commit, base).strip()
    except CannotRunError as error:
        raise CannotRunError(
            f"Commit {commit} shares no history with {base}."
        ) from error


def at(folder, base):
    """Return the Checkout of the repository a folder is in.

    The change is read from where the commit checked out left base. With no
    base every tracked line and every commit message is read as new.
    """
    folder = top(folder)
    commit = commit_of(folder, "HEAD")
    if git(folder, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise CannotRunError(
            "This clone holds only part of the history. "
            "Run: git fetch --unshallow"
        )
    if base is None:
        start = empty(folder)
    else:
        start = merge_base(folder, commit, commit_of(folder, base))
    return Checkout(folder, commit, start, origin(folder))

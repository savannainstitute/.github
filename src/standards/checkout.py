"""The check's own checkout of one commit, apart from the person's files.

prepare() reads the person's repository, never writes to it, and sets a
checkout under the check's data folder to the exact commit: every file as
committed, with no line-ending conversion and nothing else beside it. The
branches and tags are fetched from the repository's remote first, and
base_of() says which commit the change is read against. A remote that does
not answer leaves what an earlier run fetched in its place.
"""

import hashlib
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from standards import machine
from standards.machine import CannotRunError, StepFailedError

# The same commit on every computer, so a new repository has a stable base.
EMPTY = {
    "GIT_AUTHOR_NAME": "standards",
    "GIT_AUTHOR_EMAIL": "standards@example.org",
    "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
    "GIT_COMMITTER_NAME": "standards",
    "GIT_COMMITTER_EMAIL": "standards@example.org",
    "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
}
SETTINGS = """[core]
\tautocrlf = false
\teol = lf
\tlongpaths = true
\thooksPath = /dev/null
\tfsmonitor = false
[gc]
\tauto = 0
[maintenance]
\tauto = false
"""
# In info/attributes this wins over the repository's own text and eol lines.
AS_COMMITTED = "* -text\n"
# In the checkout's .git, so it goes when the fetched refs it names do.
SEEN = "standards-default-branch"


@dataclass(frozen=True)
class Checkout:
    """One commit set out for the check.

    home holds what the check keeps for the repository, folder is the
    checkout in it, source is the person's repository, and address and
    repository are its remote's address and owner/name, or None. unreached
    is why git could not read the remote, or None when it could.
    """

    home: Path
    folder: Path
    commit: str
    base: str
    source: Path
    address: str | None
    repository: str | None
    unreached: str | None = None

    def git(self, *args, **variables):
        """Run git in the checkout and return its output."""
        return git(self.folder, *args, **variables)

    def tracked(self, *patterns):
        """Return the tracked paths that match any of the git patterns."""
        out = self.git("ls-files", "-z", "--", *patterns)
        return [path for path in out.split("\0") if path]

    def not_installed(self, message):
        """Return what a step raises for an install that did not succeed.

        With the remote unread that is a step that could not run, and no
        finding about the commit.
        """
        raised = CannotRunError if self.unreached else StepFailedError
        return raised(message)


def git(folder, *args, settings=(), **variables):
    """Run git in a folder and return its output, or raise CannotRunError.

    Each of settings is a name=value that holds for this command alone.
    """
    given = [part for setting in settings for part in ("-c", setting)]
    result = subprocess.run(
        ["git", "-C", str(folder), *given, *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=machine.environment(GIT_TERMINAL_PROMPT="0", **variables),
    )
    if result.returncode:
        raise CannotRunError(
            f"git {' '.join(args[:2])} failed in {folder}: "
            + result.stderr.strip()
        )
    return result.stdout


def repository_name(address):
    """Return owner/name, the last two parts of a remote's address."""
    parts = re.split(r"[/:\\]+", address.rstrip("/\\"))
    if len(parts) < 2:
        raise CannotRunError(f"The remote's address {address} names no owner.")
    return f"{parts[-2]}/{parts[-1].removesuffix('.git')}"


def remote(source):
    """Return (name, address to fetch) of origin, or (None, None)."""
    if "origin" not in git(source, "remote").split():
        return None, None
    # get-url applies the person's insteadOf lines; the name must not.
    named = git(source, "config", "--get", "remote.origin.url").strip()
    return repository_name(named), git(
        source, "remote", "get-url", "origin"
    ).strip()


def home_of(data, source, name):
    """Return the folder the check keeps for one repository."""
    if name:
        folder = name.replace("/", "--")
    else:
        key = hashlib.sha256(str(source).encode()).hexdigest()[:12]
        folder = f"no-remote--{source.name}-{key}"
    return data / "repos" / folder


def initialize(folder):
    """Make the checkout's repository, or write its settings again."""
    config = folder / ".git" / "config"
    config.unlink(missing_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    git(folder, "init", "-q", "--template=")
    with open(config, "a", encoding="utf-8", newline="\n") as stream:
        stream.write(SETTINGS)
    info = folder / ".git" / "info"
    info.mkdir(exist_ok=True)
    (info / "attributes").write_text(AS_COMMITTED, encoding="utf-8")


def fetch_commit(folder, source, commit):
    """Bring the commit and its history from the person's repository."""
    git(
        folder,
        "-c",
        "protocol.version=2",
        "fetch",
        "--quiet",
        "--no-tags",
        "--no-write-fetch-head",
        str(source),
        commit,
    )


def heads(folder, address):
    """Return what git ls-remote says of the remote's HEAD and branches."""
    return git(
        folder, "ls-remote", "--symref", address, "HEAD", "refs/heads/*"
    )


def default_branch(folder, address):
    """Return the remote's default branch, or None when it has no branch."""
    return named_default(heads(folder, address), address)


def named_default(out, address):
    """Return the default branch heads() listed, or None for no branch."""
    if not out.strip():
        return None
    head = re.search(r"^ref: refs/heads/(\S+)\tHEAD$", out, re.M)
    if head is None or f"\trefs/heads/{head[1]}\n" not in out:
        raise CannotRunError(
            f"{address} has branches, and its default branch is none of them."
        )
    return head[1]


def fetch_remote(folder, address):
    """Bring every branch and tag of the remote, dropping the ones it lost."""
    git(
        folder,
        "fetch",
        "--quiet",
        "--force",
        "--prune",
        "--no-write-fetch-head",
        address,
        "+refs/heads/*:refs/remotes/origin/*",
        "+refs/tags/*:refs/tags/*",
    )


def fetch_base(folder, address):
    """Fetch the remote; return (default branch, why git could not read it).

    A remote git cannot read leaves what an earlier run fetched in place.
    With no earlier run there is no base, and the run stops.
    """
    seen = folder / ".git" / SEEN
    try:
        listed = heads(folder, address)
        fetch_remote(folder, address)
    except CannotRunError as error:
        if not seen.is_file():
            raise CannotRunError(
                f"{error}\nNo earlier run fetched this repository, so there "
                "is no base to read the change against."
            ) from error
        return seen.read_text("utf-8") or None, str(error)
    branch = named_default(listed, address)
    seen.write_text(branch or "", encoding="utf-8")
    return branch, None


def empty(folder):
    """Return a commit that holds no file, made in the checkout."""
    tree = git(folder, "mktree").strip()
    return git(folder, "commit-tree", tree, "-m", "Empty", **EMPTY).strip()


def base_of(folder, commit, branch):
    """Return the commit a change is read against.

    That is its merge base with the remote's default branch. Once the branch
    holds the commit it is the commit's first parent, and an empty commit
    stands in where there is no parent, or no branch.
    """
    if branch is None:
        return empty(folder)
    shared = merge_base(folder, commit, branch)
    if shared != commit:
        return shared
    parents = parents_of(folder, commit)
    return parents[0] if parents else empty(folder)


def parents_of(folder, commit):
    """Return the ids of the commit's parents, none for a first commit."""
    return git(folder, "rev-parse", f"{commit}^@").split()


def merge_base(folder, commit, branch):
    """Return the newest commit the remote's branch shares with the commit."""
    try:
        return git(
            folder, "merge-base", commit, f"refs/remotes/origin/{branch}"
        ).strip()
    except CannotRunError as error:
        raise CannotRunError(
            f"Commit {commit} shares no history with the remote's {branch}."
        ) from error


def set_to(folder, commit):
    """Leave exactly the commit's files in the checkout."""
    git(folder, "clean", "-ffdxq")
    git(
        folder,
        "checkout",
        "--quiet",
        "--force",
        "--detach",
        commit,
        # The LFS step brings these files, so that a missing one is reported.
        GIT_LFS_SKIP_SMUDGE="1",
    )


def top(folder):
    """Return the top folder of the repository a folder is in."""
    return Path(git(folder, "rev-parse", "--show-toplevel").strip())


def commit_of(source, revision):
    """Return the full id of the commit a revision names."""
    return git(
        source, "rev-parse", "--verify", f"{revision}^{{commit}}"
    ).strip()


def prepare(source, revision, data):
    """Return the Checkout of a revision of the repository at source."""
    commit = commit_of(source, revision)
    if git(source, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise CannotRunError(
            "This clone holds only part of the history. "
            "Run: git fetch --unshallow"
        )
    name, address = remote(source)
    home = home_of(data, source, name)
    folder = home / "checkout"
    try:
        initialize(folder)
        if has_commit(folder):
            set_to(folder, "HEAD")
    except CannotRunError:
        # A run that was stopped can leave a lock or half a file.
        machine.remove(folder)
        initialize(folder)
    fetch_commit(folder, source, commit)
    branch, unreached = None, None
    if address:
        branch, unreached = fetch_base(folder, address)
    set_to(folder, commit)
    base = base_of(folder, commit, branch)
    return Checkout(
        home, folder, commit, base, source, address, name, unreached
    )


def has_commit(folder):
    """Whether an earlier run set the checkout to a commit."""
    head = folder / ".git" / "HEAD"
    return head.is_file() and not head.read_text("utf-8").startswith("ref:")

"""Put the check's mark on a commit GitHub holds.

The mark is the commit status named standards, which the organization's rule
asks of a pull request's newest commit. send() checks the commit of the
branch checked out, pushes it, opens or updates its pull request and marks
it. mark() marks a commit GitHub already has. Each takes gh, the function
that calls GitHub, and installed, the version of the check. Where the first
call to GitHub does not succeed, each runs the check and posts nothing.
"""

import os

from standards import check, checkout, github, update
from standards.machine import CannotRunError
from standards.run import FAILED, PASSED

# The status the organization's ruleset named standards requires.
CONTEXT = "standards"
# Two of the states GitHub's REST page on commit statuses lists.
STATES = {PASSED: "success", FAILED: "failure"}
# The line CONTRIBUTING.md gives for starting a change.
NEW_BRANCH = "Run: git switch -c a-short-name"
AGAIN = "Put that right, then run:"


def named(source, installed):
    """Return the repository's owner/name, or say why no mark can post."""
    if installed is None:
        raise CannotRunError(
            "this command was installed from a folder, so its version has no "
            "name to put in a mark. Install it as CONTRIBUTING.md says."
        )
    name = checkout.remote(source)[0]
    if name is None:
        raise CannotRunError(
            "No remote is named origin, so this folder has no repository on "
            "GitHub."
        )
    return name


def default_of(name, found):
    """Return the default branch of what GitHub holds, or refuse to mark."""
    if found["full_name"].lower() != name.lower():
        raise CannotRunError(
            f"{name} is now {found['full_name']} on GitHub. Run: git remote "
            f"set-url origin https://github.com/{found['full_name']}"
        )
    if not found["permissions"]["push"]:
        raise CannotRunError(
            f"you lack write access to {name}. Ask its owner for it, or ask "
            "the owner to run the check and mark the change."
        )
    return found["default_branch"]


def unheard(source, commit, pr_text, installed, error, again):
    """Run the check where GitHub could not be asked; return the exit code.

    Nothing is pushed or posted, and no result is kept. again is the command
    to run once GitHub answers.
    """
    print(
        "The first call to GitHub did not succeed, so only the check runs:\n"
        f"{error}",
        flush=True,
    )
    outcome = check.checked(source, commit, pr_text, installed, keep=False)[1]
    print(
        f"The check {outcome or 'did not finish'}, and GitHub has not heard. "
        "Nothing was pushed or marked."
    )
    print(f"{AGAIN} {again}")
    return check.EXIT[FAILED if outcome == FAILED else None]


def is_from_a_fork(source, branch):
    """Whether gh pr checkout made the branch for a fork's pull request."""

    def setting(name):
        """Return the branch's setting of this name, or an empty text."""
        key = f"branch.{branch}.{name}"
        return checkout.git(
            source, "config", "--default", "", "--get", key
        ).strip()

    # git writes "." for a branch that follows another one of this clone.
    return setting("remote") not in ("", ".", "origin") or setting(
        "merge"
    ).startswith("refs/pull/")


def branch_to_send(source, default):
    """Return (branch, whether GitHub holds a branch yet), or refuse."""
    branch = checkout.git(source, "branch", "--show-current").strip()
    if not branch:
        raise CannotRunError(f"No branch is checked out. {NEW_BRANCH}")
    if is_from_a_fork(source, branch):
        raise CannotRunError(
            f"{branch} is the branch of a pull request from a fork. Run: "
            "standards mark"
        )
    existing = checkout.default_branch(source, checkout.remote(source)[1])
    if existing is None and branch != default:
        raise CannotRunError(
            f"the repository has no commit on GitHub yet, and the first one "
            f"goes to {default}, not {branch}. Run: git branch -m {default}"
        )
    if existing == branch:
        raise CannotRunError(
            f"{branch} is the default branch, which takes a change only by a "
            f"pull request. {NEW_BRANCH}, then send again."
        )
    return branch, existing is not None


def push(source, made, branch):
    """Push the checked commit to the branch and read the branch back."""
    ref = f"refs/heads/{branch}"
    checkout.git(source, "push", "--quiet", "origin", f"{made.commit}:{ref}")
    held = checkout.git(source, "ls-remote", made.address, ref).split()
    if held[:1] != [made.commit]:
        raise CannotRunError(
            f"{branch} does not hold commit {made.commit} on GitHub after "
            "the push."
        )
    print(f"Pushed commit {made.commit} to {branch}.")


def open_pulls(gh, name):
    """Return every open pull request of the repository, page by page."""
    return github.pages(gh, f"repos/{name}/pulls?state=open")


def title_of(source, made, branch):
    """Return the subject of the change's first commit."""
    subjects = checkout.git(
        *(source, "log", "--reverse", "--no-merges", "--format=%s"),
        f"{made.base}..{made.commit}",
    ).splitlines()
    return subjects[0] if subjects else branch


def set_pull_request(gh, source, made, branch, default, pr_text):
    """Give the branch's pull request this text, opening it where absent."""
    path = f"repos/{made.repository}/pulls"
    wanted = (made.repository.lower(), branch, default)
    for pull in open_pulls(gh, made.repository):
        head, base = pull["head"], pull["base"]
        # A fork that is gone leaves its pull request with no repository.
        holder = head["repo"]["full_name"].lower() if head["repo"] else None
        if (holder, head["ref"], base["ref"]) == wanted:
            gh("PATCH", f"{path}/{pull['number']}", {"body": pr_text})
            print(f"Updated the pull request {pull['html_url']}")
            return
    fields = {
        "title": title_of(source, made, branch),
        "body": pr_text,
        "head": branch,
        "base": default,
    }
    print(f"Opened the pull request {gh('POST', path, fields)['html_url']}")


def post(gh, made, outcome, installed):
    """Post the outcome of the check on the commit it ran on."""
    if made.unreached:
        raise CannotRunError(
            "git could not read the remote, so no mark is posted."
        )
    if os.environ.get(update.NOT_UPDATED):
        raise CannotRunError(
            "the command could not update, so no mark is posted."
        )
    gh(
        "POST",
        f"repos/{made.repository}/statuses/{made.commit}",
        {
            "state": STATES[outcome],
            "context": CONTEXT,
            "description": f"The check {outcome}. Its version is {installed}",
        },
    )
    print(
        f"Marked commit {made.commit} of {made.repository} as {outcome}, "
        f"by the check's version {installed}."
    )


def not_heard(outcome, error, advice):
    """Say that the check ended and its mark is not on GitHub; return 2."""
    print(f"The check {outcome}, and GitHub has not heard: {error}")
    print(advice)
    return check.EXIT[None]


def is_in(made, branch):
    """Whether the remote's branch already holds the commit."""
    shared = checkout.merge_base(made.folder, made.commit, branch)
    return shared == made.commit


def send(folder, pr_text, installed, gh=github.call):
    """Check, push and mark the branch's commit; return the exit code."""
    source = checkout.top(folder)
    commit = checkout.commit_of(source, "HEAD")
    name = named(source, installed)
    try:
        found = gh("GET", f"repos/{name}")
    except CannotRunError as error:
        again = "standards send, with the same text"
        return unheard(source, commit, pr_text, installed, error, again)
    default = default_of(name, found)
    branch, by_pull_request = branch_to_send(source, default)
    if by_pull_request and not pr_text.strip():
        raise CannotRunError(
            "the pull request needs a text that says what the change is and "
            "why. Write it to a file and run: standards send --pr-text FILE"
        )

    def refuse(made):
        """Stop where the branch has nothing to send."""
        if by_pull_request and is_in(made, default):
            raise CannotRunError(
                f"{branch} holds nothing that {default} lacks."
            )

    made, outcome = check.checked(
        source, commit, pr_text, installed, refuse=refuse
    )
    if outcome != PASSED:
        print("Nothing was pushed.")
        return check.EXIT[outcome]
    advice = f"{AGAIN} standards send, with the same text"
    try:
        push(source, made, branch)
        if by_pull_request:
            set_pull_request(gh, source, made, branch, default, pr_text)
        elif checkout.parents_of(source, commit):
            advice = (
                f"The commits are on GitHub, and {default} needs no mark, so "
                "nothing is left to do."
            )
        else:
            advice = f"{AGAIN} standards mark"
        post(gh, made, outcome, installed)
    except (CannotRunError, OSError) as error:
        return not_heard(outcome, error, advice)
    return check.EXIT[outcome]


def mark(folder, installed, gh=github.call):
    """Mark the commit checked out, which GitHub has; return the exit code.

    The rules read the text of each open pull request that ends at the
    commit. A commit the default branch holds is refused, save one with no
    parent, since nothing there tells its whole change apart.
    """
    source = checkout.top(folder)
    commit = checkout.commit_of(source, "HEAD")
    name = named(source, installed)
    try:
        found = gh("GET", f"repos/{name}")
    except CannotRunError as error:
        print(
            "The pull request's text could not be read, so the rules that "
            "read it saw none."
        )
        return unheard(
            source, commit, "", installed, error, "standards mark"
        )
    default = default_of(name, found)
    try:
        gh("GET", f"repos/{name}/commits/{commit}")
    except CannotRunError as error:
        raise CannotRunError(
            f"{error}\nIf GitHub does not have commit {commit} yet, run: "
            "standards send"
        ) from error
    texts = [
        pull["body"] or ""
        for pull in open_pulls(gh, name)
        if pull["head"]["sha"] == commit
    ]
    if not texts:
        print(f"No open pull request ends at commit {commit}.")

    def refuse(made):
        """Stop where the default branch holds more than a first commit."""
        if is_in(made, default) and checkout.parents_of(source, commit):
            raise CannotRunError(
                f"{default} already holds commit {commit}. The mark is for a "
                "pull request's commit, so nothing is left to do."
            )

    text = "\n\n".join(texts)
    made, outcome = check.checked(
        source, commit, text, installed, reuse=True, refuse=refuse
    )
    if outcome is None:
        print("No mark was posted.")
        return check.EXIT[outcome]
    try:
        post(gh, made, outcome, installed)
    except (CannotRunError, OSError) as error:
        return not_heard(outcome, error, f"{AGAIN} standards mark")
    return check.EXIT[outcome]

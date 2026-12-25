"""The standards command.

Run it inside a repository. `standards check` says whether a commit meets the
Savanna Institute's standards, `standards fix` formats the files, and
`standards send` checks a change, pushes it and marks it on GitHub.
"""

import argparse
import sys
from pathlib import Path

from standards import (
    check,
    fix,
    github,
    hand_over,
    mark,
    render_rules,
    update,
)
from standards.machine import CannotRunError

CHECK = """Run the whole check on one commit: the secret scan, the linters and
formatters, the rules, the tests and the coverage.

It reads the commit and no other file, in a checkout of its own, so commit
the work first. It changes nothing in your files."""
CHECK_END = """It ends with 0 when the check passed, 1 when the work needs a
correction, and 2 when the check could not finish, such as for a program that
is not installed. The summary at the end says which step and what to do.

STANDARDS_DATA names the folder the check keeps its checkouts, environments
and tools in, instead of its place in your data folder."""
FIX = """Format every Python, R, Markdown, JavaScript, TypeScript, CSS and
HTML file, and make ruff's own fixes.

It writes to your files, new ones included, and commits nothing. Files git
ignores are left alone. Look over the changes, then commit them."""
SEND = """Check the newest commit of the branch you are on, push it, open or
update its pull request and post the mark that lets it merge.

Commit the work first, then write what the change is and why in a text file,
which becomes the pull request's text:

  standards send --pr-text FILE

A failing check pushes nothing. The first commit of a new repository goes to
its default branch, with no pull request and no text."""
SEND_END = """It ends with 0 when the commit is pushed and marked, 1 when the
work needs a correction, and 2 when it could not finish. In the last two the
message says what to do."""
MARK = """Mark a commit GitHub already has, such as an edit made on its
website or a pull request from a fork. Check it out first:

  gh pr checkout NUMBER
  standards mark

It marks a commit of a pull request, or a new repository's single first commit.

It runs the check, unless an earlier run of the same check on the same commit
and text finished, and posts what the check found. The check runs the
change's tests on your computer, so read a fork's change first."""
MARK_END = """It ends with 0 when it marked the commit as passed, 1 when it
marked it as failed, and 2 when it could not finish. `standards check` shows
the findings again."""
# How the message of a command that could not finish begins.
STOPPED = {"send": "Nothing was sent", "mark": "No mark was posted"}


def parser():
    """Return the command line's parser."""
    layout = {"formatter_class": argparse.RawDescriptionHelpFormatter}
    top = argparse.ArgumentParser(
        prog="standards", description=__doc__, **layout
    )
    commands = top.add_subparsers(dest="command", required=True)
    checking = commands.add_parser(
        "check",
        help="run the whole check on a commit",
        description=CHECK,
        epilog=CHECK_END,
        **layout,
    )
    checking.add_argument(
        "commit",
        nargs="?",
        default="HEAD",
        help="the commit to check; the one checked out when left out",
    )
    checking.add_argument(
        "--pr-text",
        type=Path,
        metavar="FILE",
        help="a file holding the pull request's text, which a rule reads",
    )
    sending = commands.add_parser(
        "send",
        help="check, push and mark a change",
        description=SEND,
        epilog=SEND_END,
        **layout,
    )
    sending.add_argument(
        "--pr-text",
        type=Path,
        metavar="FILE",
        help="a UTF-8 file holding the pull request's text",
    )
    commands.add_parser(
        "mark",
        help="mark a commit GitHub already has",
        description=MARK,
        epilog=MARK_END,
        **layout,
    )
    commands.add_parser(
        "fix", help="format the files", description=FIX, **layout
    )
    rendering = commands.add_parser(
        "render-rules",
        help="write docs/RULES.md of the standards repository",
        description="Write docs/RULES.md from the rule list. Run it in the "
        "standards repository after a rule changes.",
    )
    rendering.add_argument(
        "--check",
        action="store_true",
        help="write nothing, and exit with 1 when the file is stale",
    )
    return top


def read_text(path):
    """Return the text of a UTF-8 file, less a byte order mark."""
    try:
        return path.read_text("utf-8-sig")
    except UnicodeDecodeError as error:
        raise CannotRunError(
            f"{path} is not UTF-8 text. Save it again as UTF-8."
        ) from error


def run_check(args, folder, gh, installed):
    """Run check, send or mark on a commit and return the exit code."""
    revision = args.commit if args.command == "check" else "HEAD"
    path = None if args.command == "mark" else args.pr_text
    text = read_text(path) if path else ""
    commit = hand_over.own_check(folder, revision, installed)
    if commit:
        arguments = [args.command]
        arguments += [commit] if args.command == "check" else []
        arguments += ["--pr-text", str(path)] if path else []
        return hand_over.hand_over(folder, commit, arguments)
    if args.command == "send":
        return mark.send(folder, text, installed, gh)
    if args.command == "mark":
        return mark.mark(folder, installed, gh)
    return check.EXIT[check.checked(folder, revision, text, installed)[1]]


def main(
    argv=None, gh=github.call, installed=check.version, before=update.before
):
    """Run one subcommand and return its exit code.

    gh is the function that calls GitHub, installed the one that gives the
    version of this command, and before the one that runs a newer version in
    its place.
    """
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    arguments = sys.argv[1:] if argv is None else argv
    args = parser().parse_args(arguments)
    # The rules it renders are those of the clone it runs in.
    if args.command == "render-rules":
        return render_rules.update(Path.cwd(), args.check)
    try:
        ran = before(arguments, installed)
        if ran is not None:
            return ran
        if args.command == "fix":
            return fix.fix(Path.cwd())
        return run_check(args, Path.cwd(), gh, installed())
    except (CannotRunError, OSError) as error:
        stopped = STOPPED.get(args.command, "The check could not finish")
        print(f"{stopped}: {error}", file=sys.stderr)
        return check.EXIT[None]

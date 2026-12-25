"""The standards command.

Run it inside a repository. `standards check` says whether a commit meets the
Savanna Institute's standards, `standards fix` formats the files, and
`standards send` checks a change, pushes it and marks it on GitHub. In the
standards repository, `standards try` shows what a change to the check does.
"""

import argparse
import json
import sys
from pathlib import Path

from standards import (
    check,
    fix,
    github,
    hand_over,
    mark,
    plugin_hooks,
    render_rules,
    trial,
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
HTML file, every Python notebook and the Python code in Markdown, and make
ruff's own fixes.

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
the findings again. Where GitHub cannot be asked, it runs the check, marks
nothing, and ends with 1 when the check failed and 2 otherwise."""
TRY = """Try a change to the check on every repository of the organization
that is not archived, before it merges. Run it in a clone of
savannainstitute/.github with the change committed."""
TRY_END = """Each repository's newest commit is read whole, by main's check and
by the change's, and what the change adds and removes is printed. The public
repositories' part is also written to a file for the pull request; the private
ones appear on the screen alone. It ends with 0 when both versions read every
repository, and 2 when one was not read or it could not start."""
HOOK = """Answer a hook of the plugin. Claude Code runs it, and nobody has to.

session-start prints what the setup has left to do in your Claude Code
settings, or nothing. before-push reads a tool call on its standard input and
prints a refusal where the call pushes to a repository that asks for the
check's mark. It ends with 0 either way."""
# What answers at once, and is never handed to a newer version.
AT_ONCE = {"render-rules", "hook"}
# How the message of a command that could not finish begins.
STOPPED = {
    "send": "Nothing was sent",
    "mark": "No mark was posted",
    "try": "Nothing was tried",
}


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
    # standards try gives both to each version it runs.
    for flag in ("--this-version", "--no-tests"):
        checking.add_argument(
            flag, action="store_true", help=argparse.SUPPRESS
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
    trying = commands.add_parser(
        "try",
        help="try a change to the check on every repository",
        description=TRY,
        epilog=TRY_END,
        **layout,
    )
    trying.add_argument(
        "--tests",
        action="store_true",
        help="also run each repository's tests, which runs their code here",
    )
    rendering = commands.add_parser(
        "render-rules",
        help="write the rendered rules of the standards repository",
        description="Write docs/RULES.md and the plugin's rules.md from the "
        "rule list. Run it in the standards repository after a rule changes.",
    )
    rendering.add_argument(
        "--check",
        action="store_true",
        help="write nothing, and exit with 1 when a file is stale",
    )
    hooking = commands.add_parser(
        "hook",
        help="answer a hook of the Claude Code plugin",
        description=HOOK,
        **layout,
    )
    hooking.add_argument("event", choices=["session-start", "before-push"])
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
    this = args.command == "check" and args.this_version
    tests = not (args.command == "check" and args.no_tests)
    commit = None
    if not this:
        commit = hand_over.own_check(folder, revision, installed)
    if commit:
        arguments = [args.command]
        arguments += [commit] if args.command == "check" else []
        arguments += [] if tests else ["--no-tests"]
        arguments += ["--pr-text", str(path)] if path else []
        return hand_over.hand_over(folder, commit, arguments)
    if args.command == "send":
        return mark.send(folder, text, installed, gh)
    if args.command == "mark":
        return mark.mark(folder, installed, gh)
    checked = check.checked(folder, revision, text, installed, tests=tests)
    return check.EXIT[checked[1]]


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
    command = arguments[0] if arguments else None
    try:
        # Ahead of the parser, which may not know what a newer version takes.
        if command not in AT_ONCE:
            ran = before(arguments, installed)
            if ran is not None:
                return ran
        args = parser().parse_args(arguments)
        if args.command == "render-rules":
            return render_rules.update(Path.cwd(), args.check)
        if args.command == "hook":
            if args.event == "session-start":
                return plugin_hooks.session_start()
            return plugin_hooks.before_push(json.load(sys.stdin.buffer), gh)
        if args.command == "fix":
            return fix.fix(Path.cwd())
        if args.command == "try":
            return trial.run(Path.cwd(), args.tests, gh)
        return run_check(args, Path.cwd(), gh, installed())
    except (CannotRunError, OSError) as error:
        stopped = STOPPED.get(command, "The check could not finish")
        print(f"{stopped}: {error}", file=sys.stderr)
        return check.EXIT[None]

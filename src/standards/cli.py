"""The standards command.

Run it inside a repository. `standards check` says whether a commit meets the
Savanna Institute's standards, and `standards fix` formats the files.
"""

import argparse
import sys
from pathlib import Path

from standards import check, fix, render_rules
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
    commands.add_parser(
        "fix", help="format the files", description=FIX, **layout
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
    return top


def read_text(path):
    """Return the text of a UTF-8 file, less a byte order mark."""
    try:
        return path.read_text("utf-8-sig")
    except UnicodeDecodeError as error:
        raise CannotRunError(
            f"{path} is not UTF-8 text. Save it again as UTF-8."
        ) from error


def main(argv=None):
    """Run one subcommand and return its exit code."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    try:
        if args.command == "render-rules":
            return render_rules.update(Path.cwd(), args.check)
        if args.command == "fix":
            return fix.fix(Path.cwd())
        text = read_text(args.pr_text) if args.pr_text else ""
        outcome = check.checked(
            Path.cwd(), args.commit, text, check.version()
        )[1]
        return check.EXIT[outcome]
    except (CannotRunError, OSError) as error:
        print(f"The check could not finish: {error}", file=sys.stderr)
        return check.EXIT[None]

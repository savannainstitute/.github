"""The standards command.

Run it inside a repository. `standards check` says whether a commit meets the
Savanna Institute's standards, and `standards fix` formats the files.
"""

import argparse
import sys
from pathlib import Path

from standards import check, fix, render_rules, result, trial
from standards.machine import CannotRunError

CHECK = """Run the whole check on the commit checked out: the secret scan, the
linters and formatters, the rules, the tests and the coverage.

It reads the folder it is started in, and of it the files git tracks, so
commit the work first. The project's own tools run there too, and leave there
what they make: npm ci replaces node_modules. All else the run installs or
downloads goes in a temporary folder and is removed at the end, but for the R
and the system packages that --install-r lets it install, which stay on the
computer."""
CHECK_END = """It ends with 0 when the check passed, 1 when the work needs a
correction, and 2 when the check could not finish, such as for a program that
is not installed. The summary at the end says which step and what to do."""
FIX = """Format every Python, R, Markdown, JavaScript, TypeScript, CSS and
HTML file, every Python notebook and the Python code in Markdown, and make
ruff's own fixes.

It writes to your files, new ones included, and commits nothing. Files git
ignores are left alone. Look over the changes, then commit them."""

TRY = """Run two versions of the check over the clones in a folder, and say
what the new one finds that the old one does not, and the reverse.

Only the steps that read files run: the secret scan, the rules, the Python,
YAML, Dockerfile and Markdown lint, and the Python, Markdown and R format
steps. No code of a repository is started. It clones and installs nothing.
It ends with 0 when both versions read every clone, whatever they found,
and 2 otherwise."""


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
    reading = checking.add_mutually_exclusive_group(required=True)
    reading.add_argument(
        "--base",
        metavar="COMMIT",
        help="read the change from where this folder's commit left COMMIT",
    )
    reading.add_argument(
        "--whole",
        action="store_true",
        help="read every tracked line and every commit as the change",
    )
    checking.add_argument(
        "--pr-text",
        type=Path,
        metavar="FILE",
        help="a file holding the pull request's text, which a rule reads",
    )
    checking.add_argument(
        "--result",
        type=Path,
        metavar="FOLDER",
        help="leave summary.txt there, with the findings, and fix.patch "
        "where a formatter would change a file",
    )
    checking.add_argument(
        "--install-r",
        action="store_true",
        help="let the check install, on this computer, the R the repository "
        "needs and the system packages its R packages need, bringing up to "
        "date those already there where a new one needs it",
    )
    checking.add_argument(
        "--files-only",
        action="store_true",
        help="run only the steps that read files, which start none of the "
        "repository's code; standards try gives this",
    )
    trying = commands.add_parser(
        "try",
        help="compare two versions of the check over clones",
        description=TRY,
        **layout,
    )
    for name, version in (("--old", "today's"), ("--new", "the changed")):
        trying.add_argument(
            name,
            required=True,
            metavar="PROGRAM",
            help=f"{version} standards program",
        )
    trying.add_argument(
        "folder",
        type=Path,
        metavar="FOLDER",
        help="a folder that holds one clone per repository",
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
        if args.command == "try":
            return trial.run(args.old, args.new, args.folder)
        if args.result:
            result.clear(args.result)
        text = read_text(args.pr_text) if args.pr_text else ""
        outcome = check.checked(
            Path.cwd(),
            args.base,
            pr_text=text,
            install_r=args.install_r,
            result=args.result,
            files_only=args.files_only,
        )
        return check.EXIT[outcome]
    except (CannotRunError, OSError) as error:
        told = f"The check could not finish: {error}"
        print(told, file=sys.stderr)
        if args.command == "check":
            result.leave(args.result, check.version(), told)
        return check.EXIT[None]

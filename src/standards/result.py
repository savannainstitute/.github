"""What a run leaves for the person: its summary, and a patch of its format.

Both go in the folder --result names. The summary also goes on the run's
summary page where GitHub names one.
"""

import io
import os
import re
from pathlib import Path

SUMMARY = "summary.txt"
PATCH = "fix.patch"
# GitHub takes this much from a step (docs.github.com, "Workflow commands").
PAGE_BYTES = 1024 * 1024
COLOR = re.compile(r"\x1b\[[0-9;]*m")
# A line that GitHub's log turns into an annotation repeats the one above.
ANNOTATION = re.compile(r"^::(error|warning|notice)\b.*\n?", re.M)


class Copied(io.TextIOBase):
    """A stream that writes to another one and keeps what it wrote."""

    def __init__(self, stream):
        """Write to stream and start with nothing kept."""
        self.stream = stream
        self.kept = io.StringIO()

    def write(self, text):
        """Write the text to both."""
        self.kept.write(text)
        return self.stream.write(text)

    def flush(self):
        """Flush the other stream."""
        self.stream.flush()


def clear(folder):
    """Make the folder and remove what an earlier run left in it."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in (SUMMARY, PATCH):
        (folder / name).unlink(missing_ok=True)


def plain(output):
    """Return what a step printed, less its colors and its annotations."""
    return ANNOTATION.sub("", COLOR.sub("", output)).strip("\n")


def fenced(text, kind=""):
    """Return the text in a Markdown fence that nothing in it closes."""
    longest = max(map(len, re.findall("`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{kind}\n{text}\n{fence}\n"


def write_page(markdown, rest):
    """Add to the run's summary page where GitHub names one.

    What is over GitHub's limit is cut, and rest says where it is whole.
    """
    page = os.environ.get("GITHUB_STEP_SUMMARY")
    if not page:
        return
    content = markdown.encode("utf-8")
    if len(content) > PAGE_BYTES:
        notice = f"\nThe rest is over GitHub's limit. {rest}\n".encode()
        kept = content[: PAGE_BYTES - len(notice)]
        content = kept[: kept.rfind(b"\n") + 1] + notice
    with Path(page).open("ab") as stream:
        stream.write(content)


def leave(folder, version, text):
    """Write the summary to the folder, when one is given, and to the page.

    version is the commit the check was installed from, or None.
    """
    named = version or "none, since it was installed from a folder"
    summary = f"Commit of the check: {named}\n{text}\n"
    if folder is not None and folder.is_dir():
        (folder / SUMMARY).write_text(summary, encoding="utf-8", newline="\n")
    write_page(fenced(summary.rstrip("\n")), f"{SUMMARY} holds it whole.")

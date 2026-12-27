"""What a run leaves for the person: its summary, and a patch of its format.

Both go in the folder --result names. The summary also goes on the run's
summary page where GitHub names one.
"""

import io
import os
import re
import shutil
from pathlib import Path

SUMMARY = "summary.txt"
PATCH = "fix.patch"
# GitHub takes this much from a step (docs.github.com, "Workflow commands").
PAGE_BYTES = 1024 * 1024
COLOR = re.compile(r"\x1b\[[0-9;]*m")
# A command to GitHub's log, `::error file=a.py,line=1::text`.
COMMAND = re.compile(
    r"::(error|warning|notice|group|endgroup)(?: (.*?))?::(.*)"
)
PROPERTY = re.compile(r"(\w+)=(.*?)(?=,\w+=|$)")
# What GitHub has a command write for these characters, the last one last.
ESCAPED = (
    *(("%0D", "\r"), ("%0A", "\n"), ("%3A", ":"), ("%2C", ",")),
    ("%25", "%"),
)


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
    """Make the folder and remove what has the summary's or patch's name."""
    folder.mkdir(parents=True, exist_ok=True)
    for path in (folder / SUMMARY, folder / PATCH):
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)


def in_words(kind, properties, message):
    """Return a command to GitHub's log as a line for a person to read."""
    if kind == "group":
        return message
    named = dict(PROPERTY.findall(properties))
    place = ":".join(
        named[key] for key in ("file", "line", "col") if key in named
    )
    text = f"{place}: {kind}: {message}" if place else f"{kind}: {message}"
    for written, character in ESCAPED:
        text = text.replace(written, character)
    return text


def plain(output):
    """Return what a step printed, for a reader with no GitHub log.

    Colors go. A command to GitHub's log is put in words, unless the line
    above it already says the same of the same file.
    """
    lines, above = [], ""
    for line in COLOR.sub("", output).splitlines():
        command = COMMAND.fullmatch(line)
        if command is None:
            lines.append(line)
            above = line
            continue
        kind, properties, message = command.groups(default="")
        named = dict(PROPERTY.findall(properties))
        said = above.endswith(message) and (
            "file" not in named or above.startswith(named["file"])
        )
        if kind != "endgroup" and not (above and said):
            lines.append(in_words(kind, properties, message))
        above = ""
    return "\n".join(lines).strip("\n")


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


def leave(folder, version, text, patch=None):
    """Write the summary to the folder, when one is given, and to the page.

    version is the commit the check was installed from, or None. patch is the
    patch's bytes, or None for a folder that is to hold no patch. What a step
    wrote in the folder under either name is removed first.
    """
    named = version or "none, since it was installed from a folder"
    summary = f"Commit of the check: {named}\n{text}\n"
    if folder is not None and folder.is_dir():
        clear(folder)
        if patch is not None:
            (folder / PATCH).write_bytes(patch)
        (folder / SUMMARY).write_text(summary, encoding="utf-8", newline="\n")
    write_page(fenced(summary.rstrip("\n")), f"{SUMMARY} holds it whole.")

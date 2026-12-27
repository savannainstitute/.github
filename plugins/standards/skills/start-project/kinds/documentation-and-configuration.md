# Documentation and configuration

Documents people read, or the settings a tool reads, with little or no code.

## What the computer needs

Nothing, for documents alone. The settings test and any code run with uv. Look for it as the page
for a [Python package](python-package.md) says, and use uv where it is found. Where it is not, tell
the person, write the files and send the change: GitHub's run tests it. Install uv only when the
person asks to run the work on this computer, as that page says.

Where there is a test or code, tell the person each of these that applies, since no run on GitHub
tests that work:

- a repository the organization's rule leaves out gets no run, which step 6 of
  `standards:send-change` shows how to tell
- a test marked `needs` is left out on GitHub

## Layout

- `README.md`: what the documents and settings are for, who reads them, which tool reads the
  settings, and a list of what is where.
- `docs/`: every document beyond the README, one topic per file, with a file name that says what it
  holds.
- `tests/`: where the repository holds JSON settings, a test that they can be read.

The files a tool reads go in the folder and under the names that tool asks for. What people should
know about them goes in `docs`.

## Documents

- A file has one top heading, on its first line.
- Lines are filled to 100 characters, and the patch of a failed run fills them. A table and a block
  of code keep their lines, but a block of Python is formatted as a Python file is, where the
  repository tracks a Python file or notebook.
- A block of code names its language after the opening backticks, or `text` when it has none.
- A file or folder that is there is named in backticks, with its path from the top of the repository
  or from the document's own folder. The check looks for each, so describe one that is not there yet
  in words.
- A link to another document here is a path from this document's folder, such as `../README.md`.
- An address on the web is a link, or stands in angle brackets.

## Settings

- The check reads YAML with yamllint, and a finding names the file and the line. The patch holds no
  YAML change, so correct each finding by hand.
- Two spaces, and `true` and `false` in place of `yes` and `no`, are the organization's convention.
- No path that exists on one computer alone is in a settings file.

A repository with no code and no JSON settings needs no test. One that holds JSON settings has this
small test, which reads each JSON file git knows. Write it as `tests/test_settings.py`:

```python
"""Every JSON file of the repository can be read."""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LISTED = subprocess.run(
    ["git", "-C", str(ROOT), "ls-files", "*.json"],
    capture_output=True,
    text=True,
    check=True,
)


@pytest.mark.parametrize("path", LISTED.stdout.splitlines())
def test_a_settings_file_is_valid_json(path):
    text = (ROOT / path).read_text(encoding="utf-8")
    assert json.loads(text) is not None
```

Where uv is found, run it with `uvx pytest tests`. The check runs the tests with pytest alone.

## Code

A script that grows here, such as one that makes a table for a document, needs what a Python project
needs:

- a `pyproject.toml` at the top with what it imports, as the page for a
  [Python package](python-package.md) shows
- a test file named for it under `tests/`

When the code becomes the point of the repository, it is a project of another kind.

"""No tracked file holds or names what the standards no longer have."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
# What each pattern stands for. It is read in each tracked file and its path.
GONE = {
    "the old conda environment": r"savannainstitute-templates",
    # git's own --template option names something else.
    "a template folder": r"(?<!--)\btemplates?\b",
    "the pin's command, module and rule": (
        r"standards-adopt|release[-_]bundle|standards-copy"
    ),
    "a caller of the workflow at a ref": r"checks\.yml@",
    "a release of the standards to adopt": (
        r"\badopt|\bstandards release|\brelease commit"
    ),
    "a pre-commit hook for another repository": r"pre[-_]?commit",
    "a module or a settings file that is gone": (
        r"agent_files|shared_files|render[-_]agent|rules_hook"
        r"|standards/agent\b|configs/(caller|gitattributes|gitignore)"
    ),
}
# These two hold such words in order to look for them.
SEARCHERS = {"tests/test_removals.py", "tests/test_render_rules.py"}
REMOVED = (
    "templates/",
    "src/standards/agent/",
    "src/standards/agent_files.py",
    "src/standards/shared_files.py",
    "src/standards/render_agent.py",
    "src/standards/release_bundle.py",
    "src/standards/configs/caller.yml",
    "src/standards/configs/gitattributes",
    "src/standards/configs/gitignore",
    "src/standards/r/helper-needs.R",
)


def tracked():
    """Return the path of every file git tracks here."""
    listed = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"],
        capture_output=True,
        check=True,
        encoding="utf-8",
    ).stdout
    return [path for path in listed.split("\0") if path]


@pytest.mark.parametrize("gone", GONE)
def test_no_tracked_file_names_it(gone):
    pattern = re.compile(GONE[gone], re.IGNORECASE)
    found = []
    for path in tracked():
        if path in SEARCHERS:
            continue
        text = (ROOT / path).read_text("utf-8", "replace")
        # Line 0 stands for the path itself.
        found += [
            f"{path}:{number}: {line.strip()}"
            for number, line in enumerate([path, *text.split("\n")])
            if pattern.search(line)
        ]
    assert found == []


@pytest.mark.parametrize("removed", REMOVED)
def test_no_tracked_file_is_left_of_it(removed):
    assert [path for path in tracked() if path.startswith(removed)] == []

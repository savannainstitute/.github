"""No tracked file holds or names what the standards no longer have."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
# What each pattern stands for. It is read in each tracked file and its path.
GONE = {
    "the old conda environment": r"savannainstitute-templates",
    # A path, a quoted name, a folder by that name, or a kind's template.
    "a template folder": (
        r"(?<![\w-])templates/|[\"'`]templates[\"'`]"
        r"|\btemplates?[\s`]+(folders?|director(y|ies))\b"
        r"|\b(folders?|director(y|ies))[\s`]+(from|in|under)[\s`]+"
        r"(the[\s`]+)?templates\b"
        r"|\b(project|package|pipeline|analysis|app|web|R)[\s`]+templates?\b"
    ),
    "the pin's command, module and rule": (
        r"standards-adopt|release[-_]bundle|standards-copy"
    ),
    "a caller of the workflow at a ref": r"checks\.yml@",
    "a release of the standards to adopt": (
        r"\badopt\w*\b[^.]{0,40}\breleases?\b|\brelease[\s`]+adoption\b"
        r"|\bstandards[\s`]+releases?\b|\brelease[\s`]+commit\b"
        r"|\breleases?[\s`]+of[\s`]+the[\s`]+standards\b"
        r"|\bselected[\s`]+releases?\b"
    ),
    "a pre-commit hook for another repository": (
        r"\.pre-commit-(config|hooks)\.yaml|\bpre-commit[\s`]+hooks?\b"
        r"|\bpre-commit[\s`]+(run|install|autoupdate|configuration)\b"
        r"|\bpip[\s`]+install\b[^\n]*\bpre-commit\b"
    ),
    "a module or a settings file that is gone": (
        r"agent_files|shared_files|render[-_]agent|rules_hook"
        r"|standards/agent\b|configs/(caller|gitattributes|gitignore)"
    ),
    "a command that is gone": r"\bstandards[\s`]+(send|mark|hook)\b",
    "the mark and its commit status": (
        r"\bcommit[\s`]+status\b|\bmark[\s`]+named\b"
        r"|\b(passing|failing|its|check's|for[\s`]+the)[\s`]+mark\b"
        r"|\bposts?[\s`]+(the|a)[\s`]+(failing[\s`]+)?mark\b"
    ),
}
# This file holds the patterns.
SEARCHER = "tests/test_removals.py"
# A line that holds such words on purpose, and no other line of its file.
ON_PURPOSE = {
    "tests/test_render_rules.py": (
        'gone = ("pre-commit", "hosted", "repository settings", '
        '"standards-adopt")'
    ),
}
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


def tracked(root):
    """Return the path of every file git tracks at root."""
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        check=True,
        encoding="utf-8",
    ).stdout
    return [path for path in listed.split("\0") if path]


def named(root, gone):
    """Return each place a file git tracks at root matches gone's pattern."""
    pattern = re.compile(GONE[gone], re.IGNORECASE)
    found = []
    for path in tracked(root):
        if path == SEARCHER:
            continue
        text = (root / path).read_text("utf-8", "replace")
        if path in ON_PURPOSE:
            text = text.replace(ON_PURPOSE[path], "")
        # Line 0 stands for the path; a phrase may run over a line's end.
        whole = f"{path}\n{text}"
        found += [
            f"{path}:{whole.count(chr(10), 0, match.start())}: {match[0]}"
            for match in pattern.finditer(whole)
        ]
    return found


@pytest.mark.parametrize("gone", GONE)
def test_no_tracked_file_names_it(gone):
    assert named(ROOT, gone) == []


@pytest.mark.parametrize(
    "said",
    ["templates directory", "template directories", "directory in templates"],
)
def test_a_folder_of_templates_is_found_when_called_a_directory(
    repository, said
):
    repository.commit({"a.md": f"See the {said}.\n"})
    assert named(repository.folder, "a template folder") == [f"a.md:1: {said}"]


@pytest.mark.parametrize("removed", REMOVED)
def test_no_tracked_file_is_left_of_it(removed):
    left = [path for path in tracked(ROOT) if path.startswith(removed)]
    assert left == []

"""Each link of the documents to a file of this repository finds the file."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
MAIN = "https://github.com/savannainstitute/.github/blob/main/"
LINK = re.compile(r"\]\(([^)\s]+)\)")
DOCUMENTS = (
    "README.md",
    "CONTRIBUTING.md",
    "docs/POLICY.md",
    "docs/RULES.md",
    "docs/scientific-review.md",
    "src/standards/overrides/README.md",
    *(
        path.relative_to(ROOT).as_posix()
        for path in sorted((ROOT / "plugins").rglob("*.md"))
    ),
)


def test_the_plugins_pages_are_among_the_documents():
    """The README, a skill and a page two folders below it are found."""
    skill = "plugins/standards/skills/start-project"
    assert {
        "plugins/standards/README.md",
        f"{skill}/SKILL.md",
        f"{skill}/kinds/r-package.md",
    } <= set(DOCUMENTS)


@pytest.mark.parametrize("document", DOCUMENTS)
def test_a_link_to_a_file_here_finds_it(document):
    path = ROOT / document
    missing = []
    for link in LINK.findall(path.read_text(encoding="utf-8")):
        target = link.split("#")[0]
        if link.startswith(MAIN):
            found = (ROOT / target.removeprefix(MAIN)).is_file()
        else:
            found = "://" in link or (path.parent / target).exists()
        if not found:
            missing.append(link)
    assert missing == []

"""Render the rule list for people and for the plugin, or check both files.

docs/RULES.md is the reference a person reads. plugins/standards/rules.md is
what the plugin gives Claude at the start of a session, one item a rule.
"""

from pathlib import Path

from standards.markdown_wrap import fill
from standards.rules import RULES

INTRO = [
    "These are the rules the check reads in Savanna Institute repositories. "
    "Active repositories meet them by March 5, 2027.",
    "The check is required in a new repository from its first pull request, "
    "and in a repository that existed before the check's rule once its name "
    "is taken off the list that rule leaves out. "
    "Each run reads the whole repository; rules identified as "
    "change-specific inspect the pull request's changes. The same "
    "requirements apply to all authors, including work produced with coding "
    "agents.",
    "Blocking findings fail the check, and where the check is required a "
    "failing change cannot merge. Advisory findings are warnings for review "
    "and do not fail the check. Each entry gives the rule ID reported in the "
    "output, its scope, the requirement, and the corrective action. Examples "
    "illustrate detected patterns; they are not an exhaustive "
    "specification.",
    "GitHub runs the check on each pull request of a repository under the "
    "check's rule. Besides these rules it runs "
    "language-specific formatting, static analysis, tests, coverage checks, "
    "and secret scanning. Those can fail independently of the rules below. "
    "See [CONTRIBUTING](https://github.com/savannainstitute/"
    ".github/blob/main/CONTRIBUTING.md) "
    "for how to send a change and what to do when the check fails.",
    "Coverage reports identify untested lines. Numeric coverage targets "
    "are optional and repository-specific, recorded with a rationale in "
    "the standards repository. Configured targets block on insufficient "
    "coverage or missing measurements. Failed tests block independently of "
    "coverage targets. See [coverage policy configuration]"
    "(../src/standards/overrides/README.md#coverage-targets).",
    "Scientific validation is a review responsibility described in the "
    "[policy](https://github.com/savannainstitute/"
    ".github/blob/main/docs/POLICY.md#scientific-validation). Automated "
    "tests and coverage cannot establish that a method, reference result, "
    "or scientific interpretation is correct.",
    "American English applies to project-authored prose. Preserve external "
    "identifiers, data values, quotations, and reference titles. A warning "
    "does not require a change to an external interface or scientific "
    "meaning.",
]

PLUGIN_INTRO = (
    "GitHub runs the check on each pull request of a repository under the "
    "check's rule, against these rules. A rule that blocks fails the "
    "check, and a rule that warns is shown in the run's summary and does not "
    "block. The "
    "[reference](https://github.com/savannainstitute/"
    ".github/blob/main/docs/RULES.md) shows the shapes each rule looks for."
)

PYTHON_READ = [
    "The Python lint and Python format steps, and the patch a run makes, "
    "read the code as the oldest Python that `requires-python` allows, in the "
    "`pyproject.toml` at the top of the repository. They read no other "
    "`pyproject.toml`. Syntax that this Python lacks is a finding, and the "
    "format and the order of the imports are the ones for this Python.",
    "A project that states no `requires-python` under `[project]` is read as "
    "Python 3.13. The two steps fail where the line names no oldest Python, "
    "such as `<3.13`, where it allows no Python from 3.7 to 3.15, and where "
    "it is no range of versions in quotes. They fail too where "
    "`pyproject.toml` cannot be read, and where `project` in it is no table "
    "of settings, as when it is given a text, a number or a list, or is "
    "written `[[project]]`.",
]

SETTINGS_INTRO = (
    "The test steps start each language's own test program in the "
    "repository, and that program reads the project's settings:"
)
SETTINGS_READ = [
    "pytest reads one settings file, the first it finds in `tests/` and then "
    "in the folders above it: pytest.toml, .pytest.toml, pytest.ini, "
    ".pytest.ini, or a pyproject.toml, tox.ini or setup.cfg with a section "
    "for pytest. It also runs the conftest.py files, and each pytest plugin "
    "that the project's `test` extra or its environment.yml installs.",
    "coverage reads .coveragerc, .coveragerc.toml, setup.cfg, tox.ini or "
    "pyproject.toml. They change which lines are measured, and no test.",
    "vitest reads the project's vitest.config file, or its vite.config file "
    "where there is none.",
    "The Types step reads tsconfig.json. It runs no test.",
    "testthat runs the helper and setup files of `tests/testthat/`, and each "
    "R step that starts in the repository runs the project's .Rprofile.",
]
SETTINGS_FAIL = [
    "A pytest setting or plugin that leaves out a test pytest had collected, "
    "such as `-k`, `-m`, `--deselect`, `--collect-only`, `--setup-only` or a "
    "conftest.py that deselects. The step names each test left out. A test "
    "marked `needs` with a reason is not one of them.",
    "`--ignore` or `--ignore-glob` in pytest's settings.",
    "A setting that ends pytest before the tests run, such as `--help` or "
    "`--fixtures`.",
    "A setting that spreads the tests over several processes with "
    "pytest-xdist, such as `-n`. The check runs them one after another.",
    "`--cov` in pytest's settings, in a repository with Python code outside "
    "its tests. It turns on pytest-cov, which measures coverage in the "
    "check's place.",
    "An R test that skips with no `needs()`.",
]
SETTINGS_UNSEEN = [
    "a Python test file or folder kept out by `python_files` or "
    "`norecursedirs`, or by `collect_ignore`, `collect_ignore_glob` or a "
    "`pytest_ignore_collect` hook in a conftest.py",
    "a Python test kept out by `python_classes` or `python_functions`",
    "a test of a `unittest.TestCase` class where `addopts` holds "
    "`-p no:unittest`",
    "a test that its file imports from another, where the settings hold "
    "`collect_imported_tests = false`",
    "a Python test file that `--last-failed` passes over, on a computer that "
    "holds pytest's cache of an earlier run",
    "a test kept out by any vitest setting, such as `include` or `exclude`",
    "a file in `tests/testthat/` whose name does not start with test",
]
SETTINGS_SKIP = (
    "A skip written in the code is no setting. The rule `silenced-check` "
    "reads the line it is on, and not whether the test ran."
)


def wrap(paragraph):
    """Return the paragraph filled to the Markdown width and a blank line."""
    return fill(paragraph) + "\n\n"


def listed(items):
    """Return the items as a filled Markdown list and a blank line."""
    return "".join(fill(item, "- ", "  ") + "\n" for item in items) + "\n"


def settings():
    """Return the section on what the test steps read of a project."""
    return "".join(
        [
            "## What the test steps read of a project\n\n",
            wrap(SETTINGS_INTRO),
            listed(SETTINGS_READ),
            wrap("Each of these fails the test step:"),
            listed(SETTINGS_FAIL),
            wrap(
                "The check does not see a test that is never collected, so "
                "each of these can leave one out and pass:"
            ),
            listed(SETTINGS_UNSEEN),
            wrap(SETTINGS_SKIP),
        ]
    )


def render():
    """Return the Markdown text of the rule list."""
    parts = [
        "# Automated check reference\n\n",
        *(wrap(paragraph) for paragraph in INTRO),
    ]
    parts.append("## Feedback\n\n")
    parts.append(
        wrap(
            "Report a wrong finding or a rule that blocks valid work as an "
            "[issue](https://github.com/savannainstitute/"
            ".github/issues/new). Give the rule ID, the line it read, "
            "and the practical effect. This repository is public: keep "
            "private examples out of the issue."
        )
    )
    for heading, blocks in (
        ("Blocking requirements", True),
        ("Advisory findings", False),
    ):
        parts.append(f"## {heading}\n\n")
        for rule in RULES:
            if rule.blocks != blocks:
                continue
            parts.append(f"### {rule.id}\n\n")
            parts.append(wrap(f"Scope: {rule.scope}."))
            parts.append(wrap(rule.rule + " " + rule.fix))
            if rule.examples:
                parts.append("```text\n")
                parts.extend(f"{example}\n" for example in rule.examples)
                parts.append("```\n\n")
    parts.append("## The Python version the lint reads\n\n")
    parts.extend(wrap(paragraph) for paragraph in PYTHON_READ)
    parts.append(settings())
    parts.append("## Maintaining this reference\n\n")
    parts.append(
        wrap(
            "The rule descriptions are generated from "
            "`src/standards/rules.py` using `standards render-rules`. "
            "Update that source and regenerate this file "
            "when revising a rule description."
        )
    )
    return "".join(parts).rstrip("\n") + "\n"


def render_plugin():
    """Return the rule list as the plugin gives it, one item a rule."""
    parts = ["# The rules the check reads\n\n", wrap(PLUGIN_INTRO)]
    for heading, blocks in (
        ("Rules that block", True),
        ("Rules that warn", False),
    ):
        parts.append(f"## {heading}\n\n")
        parts.extend(
            fill(f"`{rule.id}`: {rule.rule} {rule.fix}", "- ", "  ") + "\n"
            for rule in RULES
            if rule.blocks == blocks
        )
        parts.append("\n")
    return "".join(parts).rstrip("\n") + "\n"


FILES = {
    "docs/RULES.md": render,
    "plugins/standards/rules.md": render_plugin,
}


def update(root, check):
    """Write each file under root, or with check return 1 if one is stale."""
    stale = 0
    for name, rendered in FILES.items():
        path = Path(root) / name
        text = rendered()
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {path}")
        elif not path.is_file() or path.read_text("utf-8") != text:
            print(f"{path} is stale; run standards render-rules")
            stale = 1
    return stale

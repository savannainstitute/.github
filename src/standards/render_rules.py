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
    "The check becomes required in a repository once it has passed there. "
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
    "organization's rule. Besides these rules it runs "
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
    "organization's rule, against these rules. A rule that blocks fails the "
    "check, and a rule that warns is shown in the run's summary and does not "
    "block. The "
    "[reference](https://github.com/savannainstitute/"
    ".github/blob/main/docs/RULES.md) shows the shapes each rule looks for."
)


def wrap(paragraph):
    """Return the paragraph filled to the Markdown width and a blank line."""
    return fill(paragraph) + "\n\n"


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

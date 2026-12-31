"""The rule list: one entry per check the rule check performs.

This module is the single source of the rule ids, their severity and their
wording. The rendered list in docs/RULES.md is generated from it, and the rule
check reports findings by these ids. A rule that blocks fails the check; a
rule that warns is printed and does not fail it. The examples are the shapes
the check looks for; they are rendered inside a code block so that the
rendered list does not trip the check itself.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    """One check: id, severity, where it looks, what it asks, how to fix it."""

    id: str
    blocks: bool
    scope: str
    rule: str
    fix: str
    examples: tuple = ()


TREE = "every tracked file"
CODE = "code files"
PATHS = "file paths"
DIFF = "the pull request's changes"
TEXT = "commit messages and the pull request text"

RULES = (
    Rule(
        "chat-residue",
        True,
        CODE,
        'Source files must contain complete code. Conversation fragments, '
        'Markdown fences, placeholder comments, and function bodies that '
        'only raise NotImplementedError are rejected.',
        'Implement the missing behavior or remove the incomplete code.',
        (
            "here is the updated code",
            "rest of the code unchanged",
            "... existing code",
            "TODO: implement",
            'stop("not implemented")',
        ),
    ),
    Rule(
        "copy-suffix",
        True,
        PATHS,
        'Version, new, final, backup, old, copy, and date suffixes in '
        'filenames are rejected, and so is a date at the start of the name '
        'of a code file or notebook. Files under data/, raw_data/ and '
        'inst/extdata/ are exempt.',
        'Maintain one current file and use Git history for earlier versions.',
        (
            "analysis_v2.py",
            "model_new.R",
            "report-new.Rmd",
            "run_20221108.R",
            "map_2026-08-24.py",
            "2026-08-24_map.py",
        ),
    ),
    Rule(
        "machine-file",
        True,
        PATHS,
        'Machine-specific files, caches, and build outputs must not be '
        'committed.',
        'Remove the tracked file and add its pattern to .gitignore where '
        'needed.',
        (
            ".DS_Store",
            "Thumbs.db",
            ".Rhistory",
            ".RData",
            "__pycache__/",
            "*.pyc",
            "*.egg-info/",
            "node_modules/",
            ".ipynb_checkpoints/",
            "dist/",
            "build/",
            ".vscode/",
            ".Rproj.user/",
        ),
    ),
    Rule(
        "notebook-output",
        True,
        "Jupyter notebooks",
        'Committed Jupyter notebooks must have empty cell outputs.',
        'Clear the outputs before committing.',
    ),
    Rule(
        "silent-default",
        False,
        CODE,
        'Fallback values for required inputs are flagged for review.',
        'Raise an error when required input is absent, or document why the '
        'default is valid.',
        (
            '.get(key, None)',
            '.get(key, "")',
            "x %||% y",
            "ifelse(is.na(x), 0, x)",
            "x ?? null",
        ),
    ),
    Rule(
        "machine-path",
        True,
        CODE + " and Markdown",
        'Paths tied to an individual machine or user account are prohibited.',
        'Supply paths through arguments, configuration, or environment '
        'variables.',
        ("C:\\Users\\", "/Users/<name>/", "/home/<name>/", "~/Dropbox/"),
    ),
    Rule(
        "silenced-check",
        True,
        CODE,
        "A silenced lint, type or test check names the rule it silences and "
        "the reason, on the same line. The pytest marker needs(\"reason\") "
        "is the way to mark a test the check cannot run.",
        "Fix the finding, or write the rule code and the reason after the "
        "marker.",
        (
            "# noqa",
            "# type: ignore",
            "# nolint",
            "eslint-disable",
            "shellcheck disable",
            "pragma: no cover",
            "@pytest.mark.skip",
            "@pytest.mark.xfail",
            "# hadolint ignore=DL3008",
            'it.skip("a test name"',
        ),
    ),
    Rule(
        "unsourced-constant",
        False,
        CODE,
        'A numeric constant assigned to an uppercase name requires a '
        'source comment on the same or preceding line.',
        'Identify the configuration, dataset, publication, or measurement '
        'that supplies the value.',
    ),
    Rule(
        "swallowed-error",
        False,
        "R files",
        'R error handlers that discard failures are flagged. Python '
        'equivalents are checked by Ruff rules E722, BLE001, S110, and '
        'S112.',
        'Propagate the error or explicitly handle and document the '
        'expected failure condition.',
        ("tryCatch(..., error = function(e) NULL)", "try(..., silent = TRUE)"),
    ),
    Rule(
        "always-true-test",
        True,
        "test files",
        'Tests must include assertions capable of failing when behavior is '
        'incorrect. Unconditionally true assertions are rejected.',
        'Use a controlled input and document how the expected result was '
        'independently derived.',
        ("assert True", "expect_true(TRUE)", "expect(true).toBe(true)"),
    ),
    Rule(
        "unverified-citation",
        False,
        TREE,
        'A DOI requires an accompanying source URL.',
        'Provide the URL used to verify the reference. A URL makes the '
        'reference traceable; the automated check cannot establish that it '
        'was read.',
    ),
    Rule(
        "synthetic-fallback",
        False,
        CODE,
        'Substitution of example or synthetic data when an input file is '
        'missing is flagged for review.',
        'Fail explicitly for missing required inputs. Identify intentional '
        'example datasets in data/README.md.',
        (
            "sample",
            "example",
            "synthetic",
            "dummy",
            "rnorm",
            "runif",
            "np.random",
        ),
    ),
    Rule(
        "silent-row-drop",
        False,
        CODE,
        'Calls that drop or fill missing rows require a same-line comment '
        'stating the count or reason.',
        'Document the treatment of missing values and report affected row '
        'counts in the output.',
        ("dropna(", "fillna(", "na.omit(", "drop_na(", "filter(!is.na("),
    ),
    Rule(
        "untested-code",
        True,
        CODE,
        'Each source file defining a function or class requires a '
        'corresponding test file: `test_<name>.py`, `test-<name>.R`, or '
        '`<name>.test.ts`. Repositories containing code require at least '
        'one test file. Scripts defining no functions or classes do not '
        'require an individual test file.',
        'Add the indicated test file and test the behavior defined by the '
        'source file.',
    ),
    Rule(
        "readme-path",
        True,
        "README files and docs/",
        'Repository paths in inline code in README files and docs/ must '
        'resolve to existing files or directories.',
        'Correct the path or remove the invalid reference.',
    ),
    Rule(
        "secret-literal",
        True,
        CODE,
        "A string assigned to a name like password, token, secret or "
        "api_key is not committed unless the line says it is a public "
        "fixture and the repo's entry under src/standards/overrides/ in the "
        ".github repository cites where it is published.",
        "Read the value from the environment or a file outside the repo. "
        "For a public test fixture, add the comment and the cited allowlist "
        "entry.",
    ),
    Rule(
        "test-removed",
        True,
        DIFF,
        'A change that removes a test function must say why in a commit '
        'message of the change, a merge commit\'s included, on a line that '
        'begins `Tests removed or skipped:`. A later commit of the same '
        'change may carry the line.',
        'Write the removed tests and the reason after those words, on the '
        'same line, or retain the test.',
    ),
    Rule(
        "attribution",
        True,
        TEXT,
        'Commit messages, those of merge commits included, and pull request '
        'descriptions must omit coding-tool attribution, including '
        'model-vendor co-author trailers, generated-with statements, and '
        'vendor noreply addresses.',
        'Remove the attribution and turn off the coding tool\'s automatic '
        'credit in your own settings.',
        (
            "Co-authored-by: Claude <noreply@anthropic.com>",
            "Generated with [Claude Code]",
        ),
    ),
    Rule(
        "installer-committed",
        True,
        PATHS,
        'Third-party software distributions, including wheels, '
        'executables, and installers, must not be committed.',
        'Remove the distribution and document installation in the README '
        'or environment specification.',
        ("metashape.whl", "setup.exe", "tool.msi", "app.dmg", "lib.deb"),
    ),
    Rule(
        "binary-outside-lfs",
        True,
        DIFF,
        "A pull request that adds a binary file (an image, raster, point "
        "cloud, video, model, archive, PDF, spreadsheet or R data file; "
        "SVG is text) adds it through Git LFS: the path matches a "
        "filter=lfs line in .gitattributes and the committed file is the "
        "LFS pointer.",
        "Run git lfs install once, add the pattern to .gitattributes with "
        "git lfs track, and commit the file again. A large or growing "
        "collection belongs in object storage, named in data/README.md.",
    ),
    Rule(
        "data-unlisted",
        False,
        "files under data/",
        'Each file under data/ must be listed in data/README.md with its '
        'source, date, license, units, and input or output status.',
        'Add the missing entry or move a file that does not belong in data/.',
    ),
)

BY_ID = {rule.id: rule for rule in RULES}

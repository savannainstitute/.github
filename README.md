# Savanna Institute standards

This repository holds how Savanna Institute repositories are kept: the contribution guide, the pull
request template, the check that runs on each pull request, its settings, and the project templates.

[`CONTRIBUTING.md`](CONTRIBUTING.md) is the guide, and `.github/pull_request_template.md` is the
description every new pull request starts from. GitHub shows both in every repository of the
organization that has no copy of its own.

To start a repository, copy a template folder from this repository's `main`. Its caller and its
pre-commit configuration name the release a new repository starts on. A caller that names the former
standards repository no longer runs, since that repository is gone. To adopt a release there, first
set the `repo:` of the standards entry in its `.pre-commit-config.yaml` to
<https://github.com/savannainstitute/.github>, then run the command below.

## What the check does

When you open a pull request, a check named `checks / lint` runs. It looks at seven things, and
skips the ones for a language the repository does not use:

1. Secrets. Any password, token or key committed anywhere in the repository's history fails the
   check.
2. Python style. Code is formatted and linted with ruff, using the settings in
   `src/standards/configs/ruff.toml`. The settings cannot be changed inside your repository.
3. R style. Code is formatted with Air and linted with lintr, using `src/standards/configs/air.toml`
   and `src/standards/r/lintr_settings.R`. A package's help pages must match its code.
4. JavaScript and TypeScript style and types, with ESLint, Prettier and the TypeScript compiler,
   using the settings in `src/standards/configs/`.
5. YAML files are well formed. Markdown is formatted like code: Prettier wraps it to 100 columns and
   lines up its tables, and markdownlint checks the rest. Every Dockerfile passes hadolint with the
   settings in `src/standards/configs/hadolint.yaml`.
6. Tests. Python tests run with pytest, R tests with testthat and JavaScript tests with vitest.
   Every file of code that defines a function needs its own test file. Coverage reports identify
   untested lines. Numeric targets are set per repository through a reviewed policy in the selected
   standards release; without a target, coverage is reported for review. See
   [repository coverage policies](overrides/README.md#coverage-targets) for configuration.
7. The rules in `docs/RULES.md`. Each rule says what it looks for, whether it blocks the merge or
   only warns, and how to fix a finding.

The rules about writing style (dashes and capitals, long comment blocks, a few phrasings and words)
only warn. Blocking checks include secrets, machine-specific files, conversation fragments in
source, unexplained suppression of checks, and unexplained removal of tests.

A failing check prints one line per finding: the file, the line, the rule, and what to change. Every
part of the check runs even when an earlier part fails, so one push shows every finding. Fix them
and push again; the check runs again on its own.

## Running the checks on your own computer

Each repository made from a template carries a `.pre-commit-config.yaml` that runs the same checks
when you commit. Install Python 3.11 or later and Node.js 24 including npm. The Markdown hook
downloads the pinned Prettier version into npm's cache on first use; subsequent runs reuse it.
Install pre-commit once:

```text
pip install pre-commit
pre-commit install
```

After that, every commit runs the checks on the files you changed. To run them over the whole
repository:

```text
pre-commit run --all-files
```

The pull request rules (a new dependency with no explanation, a removed test, a changed source file
with no test) need the pull request itself and run only on GitHub. The pull request template carries
the headings those rules read; write under a heading when it applies and leave it alone when it does
not.

## Tests the hosted check cannot run

A test that needs a GPU, a licensed program, another operating system or an outside service carries
a marker that says what it needs:

```python
@pytest.mark.needs("a Metashape license")
def test_reconstruction(): ...
```

The hosted check leaves those tests out and prints how many it left out and why. On your own
machine, `pytest` with no options runs them all. R and JavaScript tests have the same marker: the R
templates carry it as `needs("a reason")` in a helper file under their tests folder, and the web
template carries it in its tests folder as well. Each template's README shows how to use it.

## Files for coding agents

Every repository that runs the check carries the same seven files for people who work with a coding
agent such as Claude Code, Codex or Gemini:

- AGENTS.md: the rules, written as instructions. Codex reads it on its own.
- CLAUDE.md: one line that makes Claude Code read AGENTS.md.
- The Gemini settings make Gemini read AGENTS.md, and run the hook when Gemini ends its turn.
- The Codex hooks file runs the hook when Codex ends its turn.
- The Claude Code settings turn off the attribution lines Claude Code adds to commits and pull
  requests, and run the hook below.
- The hook, a Python file and its patterns. When the agent ends its turn, the hook runs pre-commit
  on every file changed in the working tree, if pre-commit is installed, and reads those files for
  the writing rules and for a decision credited to a person or a date. If pre-commit fails or a line
  would be reported, it sends the agent back once with the list to fix. It also tells Claude Code,
  after each file it writes, which lines the check will report, and stops it from deleting a folder
  outside the project. It never refuses a write. The hook needs Python on your computer, as
  `python`.

Their source is `src/standards/agent/`, and each template holds a copy. This repository is the one
exception: it has none at its root.

Without pre-commit, the hook covers only the writing rules and `decision-attribution`, which it can
read with Python alone. With pre-commit installed, the agent also gets Ruff's fixes and findings and
the rule check before it finishes. Air, lintr, markdownlint and the tests run only in the check on
the pull request.

The hook scripts require Python; the full local check also requires pre-commit and Node.js as
described above. Verify that the installed agent loads the project configuration and runs a planted
test finding. Codex requires project trust and review of new or changed hooks through `/hooks`, as
described in the [official hook documentation](https://learn.chatgpt.com/docs/hooks). A tested hook
script does not establish that every client version loads it. Gemini CLI configuration does not
establish Antigravity support. Run pre-commit explicitly if hooks are unavailable. Local hooks are
optional; required pull-request checks provide enforcement.

A repository may add its own notes to AGENTS.md and CLAUDE.md below the marker line; everything
above it, and the other five files, must match that source, and the check says so when they do not.

## Layout of this repository

- `src/standards/`: the `standards` Python package. `src/standards/rules.py` is the rule list,
  `src/standards/rules_check.py` is the check, `src/standards/configs/` holds the linter settings.
- `src/standards/agent/`: the organization's copy of the files for coding agents. AGENTS.md and the
  hook's patterns are rendered from the rule list with `render-agent`, which also refreshes the copy
  in each template.
- `docs/RULES.md`: the rule list, rendered from `src/standards/rules.py`.
- `docs/scientific-review.md`: the record of who checked a change to a method or a result, and how.
- `.github/workflows/checks.yml`: the reusable workflow every repository calls.
  `.github/workflows/self-checks.yml` runs it on this one.
- `.pre-commit-hooks.yaml`: the hooks a repository's `.pre-commit-config.yaml` points at.
- `templates/`: one folder per kind of project. `templates/review-environment.yml` is the conda
  environment of the check's R and Node tools, to run its steps on them by hand; gitleaks and
  roxygen2 are installed beside it.
- `overrides/`: per-repository exceptions, each in a folder named for the repository.
- `tests/`: the self-test. Every rule is planted in a fixture and caught.

## Changing a rule

To work on this repository, activate a Python virtual environment and install the working copy and
pre-commit before running the local checks:

```sh
python -m pip install -e . pre-commit
pre-commit install
pre-commit run --all-files
```

These local hooks use that environment so they check the working source and its repository-specific
exceptions. Consumer repositories use the versioned hooks described above.

Open a pull request here. The rule list is `src/standards/rules.py`; `docs/RULES.md` is rendered
from it with `render-rules` and the files for coding agents with `render-agent`, and the self-test
fails if either is out of date or if a rule has no planted example. Repositories adopt a release
commit through an update pull request. The workflow and local hooks must reference that same commit;
agent files must match the selected release. Do not update hooks independently with
`pre-commit autoupdate`.

## Adopting and rolling back a release

The release is the commit the templates' callers name. A template copied from that commit itself
still names the release before it, so copy templates from `main`. With the release commit available
in a local checkout of this repository, prepare the consumer's update on a branch:

```sh
standards-adopt --repo-dir PROJECT --standards-root STANDARDS --revision FULL_COMMIT_SHA
```

The command reads committed files at the selected revision, updates the caller, hooks, and agent
files together, and preserves project instructions below the agent-file marker. Other pre-commit
repositories and configured hooks are retained. Inspect the diff, run local checks, and open a pull
request. The command does not commit, push, merge, or change repository protections. It rejects a
moving reference or missing release files before writing the bundle.

To roll back, run the same command with the previous release's full SHA and test the resulting pull
request. A failed update is left unmerged.

<!-- A trial line of a pull request that is closed unmerged. -->

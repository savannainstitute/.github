# Automated check reference

These are the rules the check reads in Savanna Institute repositories. Active repositories meet them
by March 5, 2027.

The check is required in a new repository from its first pull request, and in a repository that
existed before the check's rule once its name is taken off the list that rule leaves out. Each run
reads the whole repository; rules identified as change-specific inspect the pull request's changes.
The same requirements apply to all authors, including work produced with coding agents.

Blocking findings fail the check, and where the check is required a failing change cannot merge.
Advisory findings are warnings for review and do not fail the check. Each entry gives the rule ID
reported in the output, its scope, the requirement, and the corrective action. Examples illustrate
detected patterns; they are not an exhaustive specification.

GitHub runs the check on each pull request of a repository under the check's rule. Besides these
rules it runs language-specific formatting, static analysis, tests, coverage checks, and secret
scanning. Those can fail independently of the rules below. See
[CONTRIBUTING](https://github.com/savannainstitute/.github/blob/main/CONTRIBUTING.md) for how to
send a change and what to do when the check fails.

Coverage reports identify untested lines. Numeric coverage targets are optional and
repository-specific, recorded with a rationale in the standards repository. Configured targets block
on insufficient coverage or missing measurements. Failed tests block independently of coverage
targets. See [coverage policy configuration](../src/standards/overrides/README.md#coverage-targets).

Scientific validation is a review responsibility described in the
[policy](https://github.com/savannainstitute/.github/blob/main/docs/POLICY.md#scientific-validation).
Automated tests and coverage cannot establish that a method, reference result, or scientific
interpretation is correct.

American English applies to project-authored prose. Preserve external identifiers, data values,
quotations, and reference titles. A warning does not require a change to an external interface or
scientific meaning.

## Feedback

Report a wrong finding or a rule that blocks valid work as an
[issue](https://github.com/savannainstitute/.github/issues/new). Give the rule ID, the line it read,
and the practical effect. This repository is public: keep private examples out of the issue.

## Blocking requirements

### chat-residue

Scope: code files.

Source files must contain complete code. Conversation fragments, Markdown fences, placeholder
comments, and function bodies that only raise NotImplementedError are rejected. Implement the
missing behavior or remove the incomplete code.

```text
here is the updated code
rest of the code unchanged
... existing code
TODO: implement
stop("not implemented")
```

### copy-suffix

Scope: file paths.

Version, new, final, backup, old, copy, and date suffixes in filenames are rejected, and so is a
date at the start of the name of a code file or notebook. Files under data/, raw_data/ and
inst/extdata/ are exempt. Maintain one current file and use Git history for earlier versions.

```text
analysis_v2.py
model_new.R
report-new.Rmd
run_20221108.R
map_2026-08-24.py
2026-08-24_map.py
```

### machine-file

Scope: file paths.

Machine-specific files, caches, and build outputs must not be committed. Remove the tracked file and
add its pattern to .gitignore where needed.

```text
.DS_Store
Thumbs.db
.Rhistory
.RData
__pycache__/
*.pyc
*.egg-info/
node_modules/
.ipynb_checkpoints/
dist/
build/
.vscode/
.Rproj.user/
```

### notebook-output

Scope: Jupyter notebooks.

Committed Jupyter notebooks must have empty cell outputs. Clear the outputs before committing.

### machine-path

Scope: code files and Markdown.

Paths tied to an individual machine or user account are prohibited. Supply paths through arguments,
configuration, or environment variables.

```text
C:\Users\
/Users/<name>/
/home/<name>/
~/Dropbox/
```

### silenced-check

Scope: code files.

A silenced lint, type or test check names the rule it silences and the reason, on the same line. The
pytest marker needs("reason") is the way to mark a test the check cannot run. Fix the finding, or
write the rule code and the reason after the marker.

```text
# noqa
# type: ignore
# nolint
eslint-disable
shellcheck disable
pragma: no cover
@pytest.mark.skip
@pytest.mark.xfail
# hadolint ignore=DL3008
it.skip("a test name"
```

### always-true-test

Scope: test files.

Tests must include assertions capable of failing when behavior is incorrect. Unconditionally true
assertions are rejected. Use a controlled input and document how the expected result was
independently derived.

```text
assert True
expect_true(TRUE)
expect(true).toBe(true)
```

### untested-code

Scope: code files.

Each source file defining a function or class requires a corresponding test file: `test_<name>.py`,
`test-<name>.R`, or `<name>.test.ts`. Repositories containing code require at least one test file.
Scripts defining no functions or classes do not require an individual test file. Add the indicated
test file and test the behavior defined by the source file.

### readme-path

Scope: README files and docs/.

Repository paths in inline code in README files and docs/ must resolve to existing files or
directories. Correct the path or remove the invalid reference.

### secret-literal

Scope: code files.

A string assigned to a name like password, token, secret or api_key is not committed unless the line
says it is a public fixture and the repo's entry under src/standards/overrides/ in the .github
repository cites where it is published. Read the value from the environment or a file outside the
repo. For a public test fixture, add the comment and the cited allowlist entry.

### test-removed

Scope: the pull request's changes.

A change that removes a test function must say why in a commit message of the change, a merge
commit's included, on a line that begins `Tests removed or skipped:`. A later commit of the same
change may carry the line. Write the removed tests and the reason after those words, on the same
line, or retain the test.

### attribution

Scope: commit messages and the pull request text.

Commit messages, those of merge commits included, and pull request descriptions must omit
coding-tool attribution, including model-vendor co-author trailers, generated-with statements, and
vendor noreply addresses. Remove the attribution and turn off the coding tool's automatic credit in
your own settings.

```text
Co-authored-by: Claude <noreply@anthropic.com>
Generated with [Claude Code]
```

### installer-committed

Scope: file paths.

Third-party software distributions, including wheels, executables, and installers, must not be
committed. Remove the distribution and document installation in the README or environment
specification.

```text
metashape.whl
setup.exe
tool.msi
app.dmg
lib.deb
```

### binary-outside-lfs

Scope: the pull request's changes.

A pull request that adds a binary file (an image, raster, point cloud, video, model, archive, PDF,
spreadsheet or R data file; SVG is text) adds it through Git LFS: the path matches a filter=lfs line
in .gitattributes and the committed file is the LFS pointer. Run git lfs install once, add the
pattern to .gitattributes with git lfs track, and commit the file again. A large or growing
collection belongs in object storage, named in data/README.md.

## Advisory findings

### silent-default

Scope: code files.

Fallback values for required inputs are flagged for review. Raise an error when required input is
absent, or document why the default is valid.

```text
.get(key, None)
.get(key, "")
x %||% y
ifelse(is.na(x), 0, x)
x ?? null
```

### unsourced-constant

Scope: code files.

A numeric constant assigned to an uppercase name requires a source comment on the same or preceding
line. Identify the configuration, dataset, publication, or measurement that supplies the value.

### swallowed-error

Scope: R files.

R error handlers that discard failures are flagged. Python equivalents are checked by Ruff rules
E722, BLE001, S110, and S112. Propagate the error or explicitly handle and document the expected
failure condition.

```text
tryCatch(..., error = function(e) NULL)
try(..., silent = TRUE)
```

### unverified-citation

Scope: every tracked file.

A DOI requires an accompanying source URL. Provide the URL used to verify the reference. A URL makes
the reference traceable; the automated check cannot establish that it was read.

### synthetic-fallback

Scope: code files.

Substitution of example or synthetic data when an input file is missing is flagged for review. Fail
explicitly for missing required inputs. Identify intentional example datasets in data/README.md.

```text
sample
example
synthetic
dummy
rnorm
runif
np.random
```

### silent-row-drop

Scope: code files.

Calls that drop or fill missing rows require a same-line comment stating the count or reason.
Document the treatment of missing values and report affected row counts in the output.

```text
dropna(
fillna(
na.omit(
drop_na(
filter(!is.na(
```

### data-unlisted

Scope: files under data/.

Each file under data/ must be listed in data/README.md with its source, date, license, units, and
input or output status. Add the missing entry or move a file that does not belong in data/.

## The Python version the lint reads

The Python lint and Python format steps, and the patch a run makes, read the code as the oldest
Python that `requires-python` allows, in the `pyproject.toml` at the top of the repository. They
read no other `pyproject.toml`. Syntax that this Python lacks is a finding, and the format and the
order of the imports are the ones for this Python.

A project that states no `requires-python` under `[project]` is read as Python 3.13. The two steps
fail where the line names no oldest Python, such as `<3.13`, where it allows no Python from 3.7 to
3.15, and where it is no range of versions in quotes. They fail too where `pyproject.toml` cannot be
read, and where `project` in it is no table of settings, as when it is given a text, a number or a
list, or is written `[[project]]`.

## What the test steps read of a project

The test steps start each language's own test program in the repository, and that program reads the
project's settings:

- pytest reads one settings file, the first it finds in `tests/` and then in the folders above it:
  pytest.toml, .pytest.toml, pytest.ini, .pytest.ini, or a pyproject.toml, tox.ini or setup.cfg with
  a section for pytest. It also runs the conftest.py files, and each pytest plugin that the
  project's `test` extra or its environment.yml installs.
- coverage reads .coveragerc, .coveragerc.toml, setup.cfg, tox.ini or pyproject.toml. They change
  which lines are measured, and no test.
- vitest reads the project's vitest.config file, or its vite.config file where there is none.
- The Types step reads tsconfig.json. It runs no test.
- testthat runs the helper and setup files of `tests/testthat/`, and each R step that starts in the
  repository runs the project's .Rprofile.

Each of these fails the test step:

- A pytest setting or plugin that leaves out a test pytest had collected, such as `-k`, `-m`,
  `--deselect`, `--collect-only`, `--setup-only` or a conftest.py that deselects. The step names
  each test left out. A test marked `needs` with a reason is not one of them.
- `--ignore` or `--ignore-glob` in pytest's settings.
- A setting that ends pytest before the tests run, such as `--help` or `--fixtures`.
- A setting that spreads the tests over several processes with pytest-xdist, such as `-n`. The check
  runs them one after another.
- `--cov` in pytest's settings, in a repository with Python code outside its tests. It turns on
  pytest-cov, which measures coverage in the check's place.
- An R test that skips with no `needs()`.

The check does not see a test that is never collected, so each of these can leave one out and pass:

- a Python test file or folder kept out by `python_files` or `norecursedirs`, or by
  `collect_ignore`, `collect_ignore_glob` or a `pytest_ignore_collect` hook in a conftest.py
- a Python test kept out by `python_classes` or `python_functions`
- a test of a `unittest.TestCase` class where `addopts` holds `-p no:unittest`
- a test that its file imports from another, where the settings hold
  `collect_imported_tests = false`
- a Python test file that `--last-failed` passes over, on a computer that holds pytest's cache of an
  earlier run
- a test kept out by any vitest setting, such as `include` or `exclude`
- a file in `tests/testthat/` whose name does not start with test

A skip written in the code is no setting. The rule `silenced-check` reads the line it is on, and not
whether the test ran.

## Maintaining this reference

The rule descriptions are generated from `src/standards/rules.py` using `standards render-rules`.
Update that source and regenerate this file when revising a rule description.

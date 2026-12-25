# Rules for coding agents

Every pull request in this repository runs the organization's check, which appears as
`checks / lint` and blocks the merge when it fails. The rules below are that check's list, with the
same ids its findings print. The full list with every shape the check looks for is at
<https://github.com/savannainstitute/.github/blob/main/docs/RULES.md>.

## Before you commit

- Run `pre-commit run --all-files`. It runs the same check on this computer. Fix each finding it
  prints; do not silence it.
- This repository holds no linter settings. They live in the organization's .github repository, and
  a settings file added here is ignored.
- Write commit messages and pull request text that say what the change does. Add no tool
  attribution: no co-author trailer and no generated-with line.
- The pull request text is read by the check. A new dependency is named on a `Dependencies:` line. A
  new Markdown file outside the docs folder is listed under a `Docs added` heading. A removed test
  is listed under a `Tests removed or skipped` heading. A source change with no test carries a
  `No test because` line.
- A test the hosted check cannot run is marked with what it needs, such as
  `@pytest.mark.needs("a GPU")`. A bare skip is refused.
- A test asserts on a value computed from a planted input, and the comment beside the expected value
  derives it.

## Rules that block the merge

- `chat-residue`: Source files must contain complete code. Conversation fragments, Markdown fences,
  placeholder comments, and function bodies that only raise NotImplementedError are rejected. To fix
  it: Implement the missing behavior or remove the incomplete code.

  ```text
  here is the updated code
  rest of the code unchanged
  ... existing code
  TODO: implement
  stop("not implemented")
  ```

- `copy-suffix`: Version, new, final, backup, old, copy, and date suffixes in filenames are
  rejected. Files under data/ and raw_data/ are exempt. To fix it: Maintain one current file and use
  Git history for earlier versions.

  ```text
  analysis_v2.py
  model_new.R
  report-new.Rmd
  run_20221108.R
  map_2026-08-24.py
  ```

- `machine-file`: Machine-specific files, caches, and build outputs must not be committed. To fix
  it: Remove the tracked file and add its pattern to .gitignore where needed.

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

- `notebook-output`: Committed Jupyter notebooks must have empty cell outputs. To fix it: Clear the
  outputs before committing.

- `machine-path`: Paths tied to an individual machine or user account are prohibited. To fix it:
  Supply paths through arguments, configuration, or environment variables.

  ```text
  C:\Users\
  /Users/<name>/
  /home/<name>/
  ~/Dropbox/
  ```

- `silenced-check`: A silenced lint, type or test check names the rule it silences and the reason,
  on the same line. The pytest marker needs("reason") is the way to mark a test the check cannot
  run. To fix it: Fix the finding, or write the rule code and the reason after the marker.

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

- `always-true-test`: Tests must include assertions capable of failing when behavior is incorrect.
  Unconditionally true assertions are rejected. To fix it: Use a controlled input and document how
  the expected result was independently derived.

  ```text
  assert True
  expect_true(TRUE)
  expect(true).toBe(true)
  ```

- `untested-code`: Each source file defining a function or class requires a corresponding test file:
  `test_<name>.py`, `test-<name>.R`, or `<name>.test.ts`. Repositories containing code require at
  least one test file. Scripts defining no functions or classes do not require an individual test
  file. To fix it: Add the indicated test file and test the behavior defined by the source file.

- `readme-path`: Repository paths in inline code in README files and docs/ must resolve to existing
  files or directories. To fix it: Correct the path or remove the invalid reference.

- `secret-literal`: A string assigned to a name like password, token, secret or api_key is not
  committed unless the line says it is a public fixture and the repo's entry under
  src/standards/overrides/ in the .github repository cites where it is published. To fix it: Read
  the value from the environment or a file outside the repo. For a public test fixture, add the
  comment and the cited allowlist entry.

- `test-removed`: A change that removes a test function must say why in a commit message of the
  change, on a line that begins `Tests removed or skipped:`. A later commit of the same change may
  carry the line. To fix it: Write the removed tests and the reason after those words, on the same
  line, or retain the test.

- `attribution`: Commit messages and pull request descriptions must omit coding-tool attribution,
  including model-vendor co-author trailers, generated-with statements, and vendor noreply
  addresses. To fix it: Remove the attribution and turn off the coding tool's automatic credit in
  your own settings.

  ```text
  Co-authored-by: Claude <noreply@anthropic.com>
  Generated with [Claude Code]
  ```

- `installer-committed`: Third-party software distributions, including wheels, executables, and
  installers, must not be committed. To fix it: Remove the distribution and document installation in
  the README or environment specification.

  ```text
  metashape.whl
  setup.exe
  tool.msi
  app.dmg
  lib.deb
  ```

- `binary-outside-lfs`: A pull request that adds a binary file (an image, raster, point cloud,
  video, model, archive, PDF, spreadsheet or R data file; SVG is text) adds it through Git LFS: the
  path matches a filter=lfs line in .gitattributes and the committed file is the LFS pointer. To fix
  it: Run git lfs install once, add the pattern to .gitattributes with git lfs track, and commit the
  file again. A large or growing collection belongs in object storage, named in data/README.md.

## Rules that warn

- `silent-default`: Fallback values for required inputs are flagged for review. To fix it: Raise an
  error when required input is absent, or document why the default is valid.

  ```text
  .get(key, None)
  .get(key, "")
  x %||% y
  ifelse(is.na(x), 0, x)
  x ?? null
  ```

- `unsourced-constant`: A numeric constant assigned to an uppercase name requires a source comment
  on the same or preceding line. To fix it: Identify the configuration, dataset, publication, or
  measurement that supplies the value.

- `swallowed-error`: R error handlers that discard failures are flagged. Python equivalents are
  checked by Ruff rules E722, BLE001, S110, and S112. To fix it: Propagate the error or explicitly
  handle and document the expected failure condition.

  ```text
  tryCatch(..., error = function(e) NULL)
  try(..., silent = TRUE)
  ```

- `unverified-citation`: A DOI requires an accompanying source URL. To fix it: Provide the URL used
  to verify the reference. A URL makes the reference traceable; the automated check cannot establish
  that it was read.

- `synthetic-fallback`: Substitution of example or synthetic data when an input file is missing is
  flagged for review. To fix it: Fail explicitly for missing required inputs. Identify intentional
  example datasets in data/README.md.

  ```text
  sample
  example
  synthetic
  dummy
  rnorm
  runif
  np.random
  ```

- `silent-row-drop`: Calls that drop or fill missing rows require a same-line comment stating the
  count or reason. To fix it: Document the treatment of missing values and report affected row
  counts in the output.

  ```text
  dropna(
  fillna(
  na.omit(
  drop_na(
  filter(!is.na(
  ```

- `data-unlisted`: Each file under data/ must be listed in data/README.md with its source, date,
  license, units, and input or output status. To fix it: Add the missing entry or move a file that
  does not belong in data/.

<!-- Organization copy above; this repository's notes go below. -->

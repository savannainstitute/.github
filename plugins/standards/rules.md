# The rules the check reads

GitHub runs the check on each pull request of a repository under the check's rule, against these
rules. A rule that blocks fails the check, and a rule that warns is shown in the run's summary and
does not block. The [reference](https://github.com/savannainstitute/.github/blob/main/docs/RULES.md)
shows the shapes each rule looks for.

## Rules that block

- `chat-residue`: Source files must contain complete code. Conversation fragments, Markdown fences,
  placeholder comments, and function bodies that only raise NotImplementedError are rejected.
  Implement the missing behavior or remove the incomplete code.
- `copy-suffix`: Version, new, final, backup, old, copy, and date suffixes in filenames are
  rejected, and so is a date at the start of the name of a code file or notebook. Files under data/,
  raw_data/ and inst/extdata/ are exempt. Maintain one current file and use Git history for earlier
  versions.
- `machine-file`: Machine-specific files, caches, and build outputs must not be committed. Remove
  the tracked file and add its pattern to .gitignore where needed.
- `notebook-output`: Committed Jupyter notebooks must have empty cell outputs. Clear the outputs
  before committing.
- `machine-path`: Paths tied to an individual machine or user account are prohibited. Supply paths
  through arguments, configuration, or environment variables.
- `silenced-check`: A silenced lint, type or test check names the rule it silences and the reason,
  on the same line. The pytest marker needs("reason") is the way to mark a test the check cannot
  run. Fix the finding, or write the rule code and the reason after the marker.
- `always-true-test`: Tests must include assertions capable of failing when behavior is incorrect.
  Unconditionally true assertions are rejected. Use a controlled input and document how the expected
  result was independently derived.
- `untested-code`: Each source file defining a function or class requires a corresponding test file:
  `test_<name>.py`, `test-<name>.R`, or `<name>.test.ts`. Repositories containing code require at
  least one test file. Scripts defining no functions or classes do not require an individual test
  file. Add the indicated test file and test the behavior defined by the source file.
- `readme-path`: Repository paths in inline code in README files and docs/ must resolve to existing
  files or directories. Correct the path or remove the invalid reference.
- `secret-literal`: A string assigned to a name like password, token, secret or api_key is not
  committed unless the line says it is a public fixture and the repo's entry under
  src/standards/overrides/ in the .github repository cites where it is published. Read the value
  from the environment or a file outside the repo. For a public test fixture, add the comment and
  the cited allowlist entry.
- `test-removed`: A change that removes a test function must say why in a commit message of the
  change, a merge commit's included, on a line that begins `Tests removed or skipped:`. A later
  commit of the same change may carry the line. Write the removed tests and the reason after those
  words, on the same line, or retain the test.
- `attribution`: Commit messages, those of merge commits included, and pull request descriptions
  must omit coding-tool attribution, including model-vendor co-author trailers, generated-with
  statements, and vendor noreply addresses. Remove the attribution and turn off the coding tool's
  automatic credit in your own settings.
- `installer-committed`: Third-party software distributions, including wheels, executables, and
  installers, must not be committed. Remove the distribution and document installation in the README
  or environment specification.
- `binary-outside-lfs`: A pull request that adds a binary file (an image, raster, point cloud,
  video, model, archive, PDF, spreadsheet or R data file; SVG is text) adds it through Git LFS: the
  path matches a filter=lfs line in .gitattributes and the committed file is the LFS pointer. Run
  git lfs install once, add the pattern to .gitattributes with git lfs track, and commit the file
  again. A large or growing collection belongs in object storage, named in data/README.md.

## Rules that warn

- `silent-default`: Fallback values for required inputs are flagged for review. Raise an error when
  required input is absent, or document why the default is valid.
- `unsourced-constant`: A numeric constant assigned to an uppercase name requires a source comment
  on the same or preceding line. Identify the configuration, dataset, publication, or measurement
  that supplies the value.
- `swallowed-error`: R error handlers that discard failures are flagged. Python equivalents are
  checked by Ruff rules E722, BLE001, S110, and S112. Propagate the error or explicitly handle and
  document the expected failure condition.
- `unverified-citation`: A DOI requires an accompanying source URL. Provide the URL used to verify
  the reference. A URL makes the reference traceable; the automated check cannot establish that it
  was read.
- `synthetic-fallback`: Substitution of example or synthetic data when an input file is missing is
  flagged for review. Fail explicitly for missing required inputs. Identify intentional example
  datasets in data/README.md.
- `silent-row-drop`: Calls that drop or fill missing rows require a same-line comment stating the
  count or reason. Document the treatment of missing values and report affected row counts in the
  output.
- `data-unlisted`: Each file under data/ must be listed in data/README.md with its source, date,
  license, units, and input or output status. Add the missing entry or move a file that does not
  belong in data/.

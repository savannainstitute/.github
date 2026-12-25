# Fixtures for the self-test

`planted_a.json` describes a small repository: a base tree, a head tree, the head commit's message
and the pull request text. The test builds it as a git repository, runs the rule check over it and
compares the findings with `expected_a.json`, which is written by hand from the text of the fixture.
Each expected entry is a rule id, a path and a line; line 0 means the finding is about the file or
the pull request rather than one line.

The fixtures are stored as ASCII-escaped JSON so that this repository's own check does not read the
planted violations as violations of these files.

The scenario plants one violation of every rule, plus shapes that must not be reported: a dated file
under the data folder, an LFS pointer under a filter line and named in the data list, and a silenced
lint line, a skipped test and a hadolint ignore that each give a reason.

`r-analysis/` is a small R analysis with its renv lock file, its functions, its scripts and its
tests. A test commits it to a new repository and runs the whole check on it, and the tests of the
script that runs R tests take its `needs` helper.

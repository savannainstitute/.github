# Savanna Institute standards

This repository, `savannainstitute/.github`, holds the check of the Savanna Institute's
repositories: the `standards` command, its rules and settings, the policy, and a Claude Code plugin.
A repository needs no file copied from this one.

- [`CONTRIBUTING.md`](CONTRIBUTING.md) is the one page on how to work: what to do, what the check
  looks at, and what to do when it fails. GitHub shows it in every repository of the organization
  that has no copy of its own.
- [`docs/POLICY.md`](docs/POLICY.md) is the organization's policy: access, review, scientific
  validation, writing, repository layout and data, compute and maintenance.
- [`docs/RULES.md`](docs/RULES.md) lists each rule the check reads and whether it blocks or warns.
- [The plugin's page](plugins/standards/README.md) says how to install it and what it does.

## Where the check runs, and how it reaches a computer

The check runs on your own computer, by one command, `standards`. It reads a commit in a checkout of
its own, so work you have not committed plays no part. GitHub runs the same command on the pull
requests of this repository alone, by `.github/workflows/checks.yml`.

The command reaches a computer in one of two ways:

- With the plugin, for people who write code in the innovation program: Claude installs it when you
  ask it to set up your computer.
- By hand, on a computer that has git with Git LFS, uv and the GitHub CLI, signed in with
  `gh auth login`:

  ```text
  uv tool install --python 3.13 git+https://github.com/savannainstitute/.github
  ```

Some languages need more: R through rig, Node 24, or conda. A run that lacks one names it and how to
install it.

| Command                 | What it does                                                        |
| ----------------------- | ------------------------------------------------------------------- |
| `standards check`       | runs the whole check on a commit                                    |
| `standards fix`         | formats your files; commits nothing                                 |
| `standards send`        | checks a commit, pushes it, opens its pull request and marks it     |
| `standards mark`        | marks a commit GitHub already has                                   |
| `standards try`         | tries a change to the check on the organization's repositories      |
| `standards render-rules`| writes the rendered rule lists of this repository                   |

## What gates a merge, and in which repositories

A commit status named `standards`, the mark. `standards send` posts it once the check has passed on
the commit, and a failing check pushes nothing. `standards mark` posts what the check found, passing
or failing. An organization ruleset, also named `standards`, requires the status on the default
branch. Where it applies, a pull request whose newest commit has no passing mark cannot merge.

Today the rule covers only repositories whose names match `standards-test-*`. It is to widen to
every repository of the organization but those it leaves out by name, and one of those joins when
its name leaves that list.

A test that needs a GPU, a licensed program or an outside service is marked with what it needs, and
the check leaves it out and says so.
[The page on the marker](plugins/standards/skills/start-project/needs-marker.md) shows how for
Python, R and web projects.

## How a rule is changed and tried

1. Change the rule's words in `src/standards/rules.py` and what reads for it in
   `src/standards/rules_check.py`. Plant a case in `tests/fixtures/planted_a.json` and list it in
   `tests/fixtures/expected_a.json`: the self-test fails for a rule with no planted case.
2. In the environment below, run `python -m standards render-rules`. It writes `docs/RULES.md` and
   the plugin's `plugins/standards/rules.md` from the rule list.
3. Run `python -m pytest tests`, and commit.
4. Run `standards try` in your clone. It runs the check of `main` and your change's on the newest
   commit of the default branch of each repository of the organization that is not archived and that
   your GitHub sign-in can list, and prints what the change adds and removes. What it finds in
   public repositories is also written to a file for the pull request. What it finds in private ones
   appears on your screen alone. Tests are left out unless you add `--tests`, which runs each
   repository's code on your computer.
5. Open the pull request with `standards send --pr-text FILE`, the public findings in that file.

A change to a setting in `src/standards/configs/` or to a tool's version goes the same way. In this
repository `standards check`, `send` and `mark` run the check as the commit itself has it, so a
change to the check is checked and marked by its own version.

## The environment the work here uses

One conda environment, `savannainstitute-standards`, made from `environment.yml`. In your main
checkout of this repository:

```text
conda env create -f environment.yml
conda activate savannainstitute-standards
python -m pytest tests
```

It holds Python 3.13 and the package, installed from that checkout with the tools it pins. The tests
also use git with Git LFS and uv from your computer. Some need R, Node or conda as well and say so;
`python -m pytest tests -m "not needs"` leaves those out.

pytest does not run the R tests in `tests/testthat/`, those of the scripts in `src/standards/r/`
among them. They run in the check's R tests step, so after a change there, commit and run
`standards check`.

## Where a repository's exception is recorded

Here, and never in the repository it concerns. Each repository that needs one has a folder named for
it on GitHub, and an exception reaches the check by a pull request here:

- `src/standards/overrides/<repository>/exempt.yaml` exempts a file from a rule, with a reason.
- `src/standards/overrides/<repository>/public_fixtures.yaml` lists published test logins.
- `src/standards/overrides/<repository>/coverage.yaml` sets coverage targets.

[Per-repository exceptions](src/standards/overrides/README.md) shows each file.

## What happens when the check changes

- The check has one current version, the `main` of this repository.
- A computer gets it when you ask, with `uv tool upgrade savannainstitute-standards`. The command
  does not update itself.
- A mark says which version ran. A mark already posted stands, and the next commit meets the version
  that checks it.
- No repository has a copy to update.
- The plugin is updated apart from the command, as its page says.

## Layout of this repository

- `src/standards/`: the `standards` Python package. `src/standards/rules.py` is the rule list,
  `src/standards/rules_check.py` reads for it, `src/standards/configs/` holds the settings of the
  tools, `src/standards/r/` the R scripts and `src/standards/overrides/` the exceptions.
- `plugins/standards/`: the Claude Code plugin, listed by `.claude-plugin/marketplace.json`. Its
  `standards:start-project` skill lays out a new project of seven kinds from a page of text each.
- `docs/`: the policy, the rule list and `docs/scientific-review.md`, the record of who checked a
  change to a method or a result, and how.
- `tests/`: the self-test. Every rule is planted in a fixture and caught.

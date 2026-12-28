# Savanna Institute standards

This repository, `savannainstitute/.github`, holds the check of the Savanna Institute's
repositories, its rules and settings, the policy and a Claude Code plugin. A repository needs no
file copied from this one.

- [`CONTRIBUTING.md`](CONTRIBUTING.md) is the one page on how to work: what to do, what the check
  looks at, and what to do when it fails. GitHub shows it in every repository of the organization
  that has no copy of its own.
- [`docs/POLICY.md`](docs/POLICY.md) is the organization's policy: access, review, scientific
  validation, writing, repository layout and data, compute and maintenance.
- [`docs/RULES.md`](docs/RULES.md) lists each rule the check reads and whether it blocks or warns.
- [The plugin's page](plugins/standards/README.md) says how to install it and what it does.

## Where the check runs

On GitHub's machines, on each pull request of a repository under the check's rule.
`.github/workflows/checks.yml` is the check, kept here alone: it installs the package of this
repository at the workflow's own commit, installs what the repository under check needs for its
languages, and runs the check on the pull request's last commit. It reads the files git tracks,
makes no second copy of the repository and keeps nothing between runs. Nobody installs anything for
it on their own computer.

## What gates a merge, and in which repositories

The organization ruleset `standards-check` requires that workflow, as it is on the `main` of this
repository, on the default branch of every repository it does not leave out by name. In a repository
it covers, a pull request merges only once the run of its newest commit has passed. A repository it
leaves out gets no run.

A second organization ruleset, `default-branch`, asks for a pull request with no approval, and
allows no force push and no deletion, on the default branch of every repository, those that
`standards-check` leaves out included.

This prints the rules on one repository's `main`, and it lists `workflows` where the check is
required. Where the default branch has another name, that name goes in place of `main`:

```text
gh api repos/savannainstitute/REPOSITORY/rules/branches/main
```

A test that needs a GPU, a licensed program or an outside service is marked with what it needs, and
the check leaves it out and says so.
[The page on the marker](plugins/standards/skills/start-project/needs-marker.md) shows how for
Python, R and web projects.

## How a rule is changed and tried

1. Change the rule's words in `src/standards/rules.py` and what reads for it in
   `src/standards/rules_check.py`. Plant a case in `tests/fixtures/planted_a.json` and list it in
   `tests/fixtures/expected_a.json`: the self-test fails for a rule with no planted case. The id of
   a new rule, or of one that changes between blocking and warning, also goes in one of the two sets
   of ids at the top of `tests/test_rules_check.py`.
2. In the environment below, run `python -m standards render-rules`. It writes `docs/RULES.md` and
   the plugin's `plugins/standards/rules.md` from the rule list.
3. Run `python -m pytest tests -n 8`, commit, and open a pull request.
4. `.github/workflows/try.yml` runs on that pull request and writes to the run's summary what the
   change adds and removes in each public repository of the organization that is not archived. It
   runs the steps that need neither R, Node nor a repository's own packages: the secret scan, the
   rules, the Python, YAML, Dockerfile and Markdown lint, and the Python, Markdown and R format
   steps. It reads each repository whole, with no pull request, so the rule `test-removed` and what
   the rule `attribution` reads in a pull request's text have nothing to read there. A change to
   either of those, or to any other step, is shown by the tests here. It shows nothing of a private
   repository, which meets the change at its next pull request.

A change to a setting in `src/standards/configs/` or to a tool's version goes the same way. A pull
request here is also checked, as in any other repository, by the check on `main`.

`python -m standards fix` formats the files here. `standards try --old PROGRAM --new PROGRAM FOLDER`
compares two installed versions of the check over the clones in a folder.

## The environment the work here uses

One conda environment, `savannainstitute-standards`, made from `environment.yml`. In your main
checkout of this repository:

```text
conda env create -f environment.yml
conda activate savannainstitute-standards
python -m pytest tests -n 8
```

It holds Python 3.13 and the package, installed from that checkout with the tools it pins. The tests
also use git with Git LFS from your computer, and the network. Some need more, such as R, Node,
conda or PowerShell, and say so; `python -m pytest tests -m "not needs"` leaves those out.

`-n 8` runs the tests in 8 processes. Without it they run one at a time, which took two to four
times as long on the one computer it was measured on, a Windows laptop with 16 logical processors.
The flag is given on the command line and is no setting, because the check fails a project whose
pytest settings spread the tests over several processes
([`docs/RULES.md`, "What the test steps read of a project"](docs/RULES.md#what-the-test-steps-read-of-a-project)).

pytest does not run the R tests in `tests/testthat/`, those of the scripts in `src/standards/r/`
among them. They run in the check's R tests step, so GitHub runs them on the pull request.

## Where a repository's exception is recorded

Here, for all but the secret scan. Each repository that needs one has a folder named for it on
GitHub, and an exception reaches the check by a pull request here. That pull request comes from a
fork, since only this repository's owner pushes a branch here.

- `src/standards/overrides/<repository>/exempt.yaml` exempts a file from a rule, with a reason.
- `src/standards/overrides/<repository>/public_fixtures.yaml` lists published test logins.
- `src/standards/overrides/<repository>/coverage.yaml` sets coverage targets.

[Per-repository exceptions](src/standards/overrides/README.md) shows each file.

An exception to the secret scan is recorded in the repository that has the finding, for a key in a
commit that cannot be taken out of the history. First the key is revoked where it was issued. Then
the finding is listed, by its commit, in a file named .gitleaksignore at the top of that repository.
The check prints the line to add for each finding, and any other line but a comment fails the check.
Its summary says how many findings the file lists. A `gitleaks:allow` comment clears no finding.

What a rule itself accepts is written in the repository it concerns: a silenced finding with its
reason, a test marked with what it needs, the `Tests removed or skipped:` line of a commit message,
and, beside its entry here, the comment that names a published test login as a public fixture.
[`docs/RULES.md`](docs/RULES.md) says what each rule asks.

## What happens when the check changes

- The check has one current version, the `main` of this repository.
- A merge here applies to the next pull request in every covered repository, with no step by anyone.
- A run's summary names the commit of the check that ran. A run that has finished stands, and the
  next push meets the version current then.
- No repository has a copy to update.
- The plugin is updated apart from the check, as its page says.

## Layout of this repository

- `.github/workflows/`: the check, and the workflow that tries a change to it.
- `src/standards/`: the Python package the check installs. `src/standards/rules.py` is the rule
  list, `src/standards/rules_check.py` reads for it, `src/standards/configs/` holds the settings of
  the tools, `src/standards/r/` the R scripts and `src/standards/overrides/` the exceptions.
- `plugins/standards/`: the Claude Code plugin, listed by `.claude-plugin/marketplace.json`. Its
  `standards:start-project` skill lays out a new project of seven kinds from a page of text each.
- `docs/`: the policy, the rule list and `docs/scientific-review.md`, the record of who checked a
  change to a method or a result, and how.
- `tests/`: the self-test. Every rule is planted in a fixture and caught.

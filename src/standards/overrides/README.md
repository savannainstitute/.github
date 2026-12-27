# Per-repository exceptions

When one repository needs an exception, it is recorded here, in a folder named after that
repository, and reaches the check through a pull request to this repository. One differs: the secret
scan takes its exceptions from the repository it reads, in a file named .gitleaksignore at its top.
First the key is revoked where it was issued. Then the file lists each finding by its commit, file,
rule and line, one to a line, as the check prints it, and any other line but a comment fails the
check. A `gitleaks:allow` comment clears no finding.

Repository policies and exceptions are reviewed through pull requests.

## A file exempt from a rule

`src/standards/overrides/<repository>/exempt.yaml` lists paths and the rules they are exempt from,
each with a reason:

```yaml
exempt:
  - path: src/standards/rules.py
    rules: [chat-residue]
    reason: the rule examples in this file are the shapes the rule looks for
```

An entry with no reason, or naming a rule that does not exist, stops the check with an error.

## A public test fixture

A test account password that a public project publishes in its own documentation, such as a database
image's default login, may appear in source if the line says so and the fixture is listed in
`src/standards/overrides/<repository>/public_fixtures.yaml` with the page it comes from:

```yaml
public_fixtures:
  - value: the-literal-as-it-appears-in-source
    published_at: https://the.page/that/publishes/it
```

A line in that repository then passes the secret-literal rule when it carries the words "public
fixture" in a comment and its literal matches an entry whose `published_at` is a URL.

## Coverage targets

Coverage is reported by default. Failed tests still fail the check. A repository owner and reviewer
select any numeric targets based on the project's intended use, consequences of failure, and
existing tests. Record the behavior and failure cases that need testing in the project
documentation, including scientific reference cases where applicable. A percentage does not replace
that evidence.

To enforce targets, add `src/standards/overrides/<repository>/coverage.yaml` in this repository:

```yaml
floor_percent: 60
changed_lines_percent: 80
rationale: Preserve the tested import and export paths while extending validation of new inputs.
```

The numbers illustrate configuration; they are not recommended defaults. Each target is optional and
must be between 0 and 100. A rationale is required. The overall target applies to every measured
run, and the changed-line target applies even if overall coverage exceeds its target. A change with
no measured executable lines has no changed-line target to evaluate. A report that a test step
should have written and did not fails the check. An empty report fails when either target is
configured. Malformed policies fail validation.

Review the policy, test cases, measurement scope, and expected pass/fail results together before
merging it here. Targets are read from the version of the check that runs, never from the project
being checked, so a changed target holds from the next run after it is merged.

Existing `start_percent` records with `measured_at_commit` remain enforceable as an overall minimum.
They do not imply a changed-line target. Use either `start_percent` or `floor_percent`, not both.

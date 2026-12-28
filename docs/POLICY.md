# Policy for Savanna Institute repositories

This guide says how Savanna Institute repositories are kept. Active repositories meet it by March 5,
2027.

The [automated check reference](https://github.com/savannainstitute/.github/blob/main/docs/RULES.md)
describes the available checks.

## Ownership and access

Each repository has a designated owner responsible for its contributors, maintenance, and merges.
Owners and designated contributors work on branches within the repository. Other contributors use
forks where access and forking permissions allow. If private repository access or forking
restrictions prevent a contribution, contact the owner to arrange access. If ownership is unclear,
open an [issue](https://github.com/savannainstitute/.github/issues/new). Two-factor sign-in is
required of members and outside collaborators.

After a repository's first commit, changes to its default branch go through pull requests, including
the owner's work. Only the owner merges. Owners may merge their own pull requests once required
checks pass; a second GitHub approval is not generally required. Scientific review below is a
separate responsibility. After its first commit, the default branch is never pushed to directly, and
it is never force pushed or deleted. One rule of the organization keeps every repository's default
branch. The check is required in a new repository from its first pull request, and in a repository
that existed before the check's rule once its name is taken off the list that rule leaves out.

A new repository is public by default unless its owner identifies a reason for privacy, such as
personal data, unpublished results, sensitive locations, or partner restrictions. The owner of a
private repository makes it public after a look at its full history for secrets, personal data,
unpublished results, sensitive locations, and partner restrictions. A successful secret scan alone
does not establish that publication is appropriate.

## Tests and review

Tests that require unavailable hardware or services must declare what they need using the project's
supported test markers, rather than silently skipping.

Tests should demonstrate the behavior affected by a change, including consequential calculations,
data preservation, and relevant failure cases. Expected results need an independent basis, and tests
must fail when the behavior is wrong. The owner and reviewer identify testing criteria based on
intended use, consequences of errors, and the existing test suite. Record these criteria and the
commands or procedures used to evaluate them in the repository. Update the documentation a change
affects.

Coverage reports identify untested lines. Numeric targets are set per repository when justified by
its testing needs; coverage otherwise reports without a percentage gate. Failed tests still block
merging. Any targets and their rationale are reviewed in the .github repository and take effect at
the next run of the check. Test the intended pass/fail behavior before a target takes effect. The
[coverage policy reference](https://github.com/savannainstitute/.github/blob/main/src/standards/overrides/README.md#coverage-targets)
describes configuration and missing-report handling. Scientific validation requires the evidence and
review described below, regardless of the coverage percentage.

The owner reviews the change and its validation evidence before merging.

## Scientific validation

The owner identifies changes that could affect scientific interpretation or data integrity. Examples
include calculations, model assumptions, filtering, units, missing-value handling, specimen
identity, and data import or export. Pure formatting changes do not require a new scientific review.

For a consequential change, the contributor provides the following in the pull request or linked
repository documentation:

1. The intended method, assumptions, units, valid input range, and treatment of missing or invalid
   values, with a source or rationale for the method.
2. Small reference inputs with expected outputs derived independently of the implementation. State
   how each expected value was obtained and any numerical tolerance. Include relevant edge cases,
   such as zero versus missing values, unit conversion, and records that must retain their identity.
3. A reproducible command or application procedure, the actual output, and its comparison with the
   expected output. Use synthetic or appropriately deidentified data where necessary.
4. The scientific reviewer, review outcome, and remaining limitations. Keep this review record in
   the pull request; project documentation records the method and limitations.

The owner arranges review by someone with relevant scientific expertise, preferably someone other
than the author. That reviewer can assess the method, reference cases, and outputs without reading
the implementation language. Technical review may require a different person. If suitable review is
unavailable, record that limitation and resolve it before relying on affected results for research
or operational decisions.

Automate the reference comparisons where practical. A deliberately wrong result must fail the
comparison, and a correct reference case must pass. An agent's output or a previous program's output
alone is not an independent expected result. Changes to reference values or tolerances need the same
scientific justification and review as the method. For data-collection software, test preservation
of records, identifiers, units, and missing values through storage and export as applicable.

This review is made by a person, and no automated check replaces it. The distinction between
scientific and technical expertise is consistent with
[Ten simple rules for scientific code review](https://doi.org/10.1371/journal.pcbi.1012375).

Use the
[scientific review record](https://github.com/savannainstitute/.github/blob/main/docs/scientific-review.md)
to document method checks and expected results.

## Writing consistency and coding agents

Use American English and the shared formatting conventions in project-authored prose. Coding agents
must read the repository instructions, apply the formatting the check gives, review changed prose
for consistency, and push again after corrections. Contributors remain responsible for the result.

Preserve external API names, identifiers required by file formats, data values, quotations, and
reference titles. A spelling correction must not change a public interface or scientific meaning.
Review the diff after an agent's correction pass; a second formatting pass should leave it
unchanged.

Do not change a required literal merely to remove a warning. The existing tools do not provide a
verified automatic correction process across all supported coding agents.

## Repository structure, data, and deployments

Use lowercase, hyphenated repository names and the layout of the project's kind. Include a README,
repository description, and .gitignore. Public repositories require a license; MIT is the
organization's default, subject to third-party obligations. Versions cited in publications use a
protected `published/<name>` tag identifying the code used.

Small text datasets may be tracked in Git. Binary data uses Git LFS; large or growing collections
belong in suitable external storage with their locations documented. Record sources, dates,
licenses, units, and input or output status in the data README. Do not commit credentials,
third-party installers, or software distributions. Coordinate historical data cleanup and any
history rewrite with the owner and affected contributors, including instructions for refreshing
existing clones.

Services the organization relies on use organization-owned hosting accounts with more than one
administrator and deploy from the default branch through the hosting integration. Review existing
deployments individually. If a service cannot support that arrangement, document the alternative,
responsible maintainer, access recovery, and deployment procedure with the owner. Record who can
maintain the service and recover access.

## Standards updates and compute

The check has one current version, the `main` of the standards repository. A change to it is run
over the organization's public repositories before it merges, and its pull request shows what it
adds and removes there.

Routine checks run on GitHub's machines, on each pull request, and use small representative
datasets. Where a repository runs a workflow of its own, cancel superseded runs, set timeouts, cache
dependencies, and limit artifact retention. Assess long analyses, training, specialized hardware,
and platform tests separately with the owner. A self-hosted runner requires an identified maintainer
and an isolation and recovery plan.

## Migration and maintenance

A repository is cleaned first. The owner identifies the cleanup it needs, scientific reference cases
where applicable, compute needs, and any access or deployment constraints. Then its name is taken
off the list the check's rule leaves out, and its owner removes what was copied from the standards.
It has joined when the owner can make a normal change, read the result, and merge without help.

Current rules check the whole repository unless their scope explicitly limits them to changed files.
Staging does not exempt old files automatically. Coordinate renaming, restructuring, data
relocation, history cleanup, and hosting changes separately. Record a temporary exception's scope,
reason, responsible owner, and review date; test any check configuration needed to implement it.
Raise deadline risks early. The target for active repositories is March 5, 2027; inactive
repositories may be archived, with compliance required before work resumes.

The standards coordinator maintains the shared checks and operating instructions. Review recurring
failures and contributor feedback periodically; responses may include clearer instructions, a change
to a kind's page, correcting or removing a check, or adding a tested rule. Publish material
requirements changes, and run each over the organization's public repositories before it merges.

## Feedback on the standards

Report a problem with the standards as an
[issue](https://github.com/savannainstitute/.github/issues/new). Give the requirement or rule ID,
the work affected, and the practical effect, with an example and a suggested alternative where
possible. Say whether work is blocked and any deadline. The issue is public: keep private examples
out of it.

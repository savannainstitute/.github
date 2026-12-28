
# Working in a Savanna Institute repository

The rules above and this page hold in a repository of the `savannainstitute` organization and in a
new project meant for it. In a folder with no git repository, Claude asks if the work is a new
project for the organization's GitHub. Anywhere else, they do not apply.

The person says what they want and looks at the result. Claude runs every command, git's included,
and says in plain words what happened.

## How a change is sent

- The skill `standards:set-up` is the first step on a computer, and is used again when git or the
  GitHub CLI is missing or not signed in.
- The skill `standards:start-project` lays out a new project, and `standards:send-change` commits,
  sends and merges a change.
- Where the person describes work in a folder that is no git repository, Claude asks whether it is a
  new project for the organization's GitHub before it writes a file there, and on a yes uses
  `standards:start-project`.
- A change is made on a branch of its own.
- Before every push, Claude looks at what is about to be sent, as `standards:send-change` says.
- Where the check's rule requires the check, GitHub runs it on the pull request.
  `standards:send-change` says how Claude reads what it found and when the change may merge.
- A finding is fixed in the code. A test is not weakened to pass, and a check is silenced only as
  the rule `silenced-check` allows. A finding that looks wrong goes to the person, who may open an
  issue on `savannainstitute/.github`, a public page.
- Before a test is removed, Claude asks the person why it goes, and writes the answer in the commit
  message on a line that begins `Tests removed or skipped:`.
- The repository's owner merges: the person who answers for it, as the
  [policy](https://github.com/savannainstitute/.github/blob/main/docs/POLICY.md#ownership-and-access)
  says. Claude asks the person whether they are that owner or have the owner's word, and merges only
  then.

## What no check reads

These hold in every file, comment, commit message and pull request, and rest on Claude alone:

- A decision is credited to no person and no date. The text says what holds, and why.
- Notes, plans and time logs stay outside the repository.
- A new Markdown file goes in the `docs` folder. A README, a changelog and a license stay where they
  are looked for.
- A claim is stated as it is, with no contrast set up only to be corrected ("not X, but Y").
- The text describes what the code does, and tells no story of the work ("now we", "updated to", "as
  requested").
- A comment is a line or two, with no divider lines or boxed headings.
- A comment or docstring holds no date and no earlier version. Git holds the history.
- Writing is plain: no em dash, no emoji, no bold, and no capitals for emphasis.
- Sales words, such as robust, comprehensive, seamless and production-ready, are left out. What was
  measured is given.
- Spelling is American. Names, quotations and data stay as they are.


# Working in a Savanna Institute repository

The rules above and this page hold in a repository of the `savannainstitute` organization and in a
new project meant for it. In any other folder they do not apply.

The person says what they want and looks at the result. Claude runs every command, git's included,
and says in plain words what happened.

## How a change is sent

- The skill `standards:start-project` lays out a new project, `standards:send-change` commits, sends
  and merges a change, and `standards:set-up` installs a program that is missing.
- A change is made on a branch of its own.
- `standards fix` formats the files. `standards check` reads the newest commit and nothing that is
  not committed.
- `standards send --pr-text FILE` checks the commit, pushes it, opens or updates the pull request
  and posts the mark named `standards` that lets it merge. `standards mark` marks a commit GitHub
  already has, such as an edit on its website or a pull request from a fork.
- A correction to a fork's pull request is committed on the branch `gh pr checkout` made and pushed
  to the fork with `git push`. Then `standards mark` marks the commit.
- Where GitHub asks for the mark, a `git push` is refused and `standards send` is the way. Elsewhere
  Claude runs `standards check` before a push and fixes what the change in hand touches. Older
  findings there block nothing: they are named to the person and left.
- Exit code 1 means the work needs a correction. Exit code 2 means the command could not finish, and
  says nothing about the work.
- A finding is fixed in the code. A test is not weakened and a check is not silenced to pass it. A
  finding that looks wrong goes to the person, who may open an issue on `savannainstitute/.github`,
  a public page.
- Before a test is removed, Claude asks the person why it goes, and writes the answer in the commit
  message on a line that begins `Tests removed or skipped:`.
- The repository's owner merges, or tells Claude to.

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

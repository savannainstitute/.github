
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
- Where GitHub asks for the mark, a `git push` is refused and `standards send` is the way. Elsewhere
  run `standards check` before a push and fix what the change in hand touches. Older findings there
  block nothing: name them and leave them.
- Exit code 1 means the work needs a correction. Exit code 2 means the command could not finish, and
  says nothing about the work.
- A finding is fixed in the code. A test is not weakened and a check is not silenced to pass it. A
  finding that looks wrong goes to the person, who may open an issue on `savannainstitute/.github`,
  a public page.
- Before a test is removed, ask the person why it goes, and write the answer in the commit message
  on a line that begins `Tests removed or skipped:`.
- The repository's owner merges, or tells Claude to.

## What no check reads

These hold in every file, comment, commit message and pull request:

- Credit no decision to a person or a date. Say what holds, and why.
- Keep notes, plans and time logs outside the repository.
- Put a new Markdown file in the `docs` folder. A README, a changelog and a license stay where they
  are looked for.
- State the claim, with no contrast set up only to be corrected ("not X, but Y").
- Describe what the code does, and tell no story of the work ("now we", "updated to", "as
  requested").
- Keep a comment to a line or two, with no divider lines or boxed headings.
- Put no date and no earlier version in a comment or docstring. Git holds the history.
- Write plainly: no em dash, no emoji, no bold, and no capitals for emphasis.
- Use no sales words, such as robust, comprehensive, seamless or production-ready. Give what was
  measured.
- Use American spelling, and leave names, quotations and data as they are.

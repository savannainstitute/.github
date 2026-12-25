# What to do

You need a GitHub account. A change reaches a repository through a pull request, which asks to merge
it. A check on your own computer looks at the change first and posts the result on GitHub as a mark
named `standards`.

If you write code in the innovation program, use Claude Code with the organization's plugin. Claude
Code and git have to be on your computer first: get them from
[Claude Code's setup page](https://code.claude.com/docs/en/setup) and
[git's download page](https://git-scm.com/downloads). Then install the plugin once, from a terminal:

```text
claude plugin marketplace add savannainstitute/.github
claude plugin install standards@savannainstitute
```

Then start Claude Code in your project's folder and say what you want. Claude does the git work.

1. The first time, Claude installs what is missing and may ask you to start it again.
2. For a new project, say which kind: Python package, Python pipeline, R analysis, R package, Shiny
   app, web or mobile app, or documentation and configuration.
3. For a change, describe it. Claude makes it, runs the check, fixes what the check finds, opens the
   pull request and posts the mark.
4. The repository's owner reviews the change and merges it, or tells Claude to.

A change that could affect a scientific result also needs
[review by a person](https://github.com/savannainstitute/.github/blob/main/docs/POLICY.md#scientific-validation).
The organization's [policy](https://github.com/savannainstitute/.github/blob/main/docs/POLICY.md)
covers access, review, data and maintenance.

Without the plugin, run the command yourself. Install git with Git LFS,
[uv](https://docs.astral.sh/uv/getting-started/installation/) and the
[GitHub CLI](https://cli.github.com/), sign in with `gh auth login`, then install the command:

```text
uv tool install --python 3.13 git+https://github.com/savannainstitute/.github
```

If the terminal cannot find `standards`, run `uv tool update-shell` and open a new terminal. The
command updates only when you ask, with `uv tool upgrade savannainstitute-standards`.

Change your files, then run these in your project's folder, one at a time, to start a branch, format
and commit:

```text
git switch -c a-short-name
standards fix
git add the-files-you-changed
git commit -m "What changed"
```

`standards fix` lets the formatting tools rewrite your files, which is why the commit comes after
it. Then `standards send` checks the commit, pushes it, opens or updates the pull request and posts
the mark. It takes a text file that describes the change, and `standards send --help` shows how to
give it. To check a commit and send nothing, run `standards check`.

A new repository that holds no commit on GitHub yet is different once: leave out the first line. Its
first commit goes straight to the default branch, with no pull request, and `standards send` needs
no text file for it.

## What the check looks at

The check reads what you have committed, and only for the languages the repository holds. A change
you have not committed is not looked at.

- Secrets: a password, token or key anywhere in the repository's history.
- Format and style: Python, R, JavaScript and TypeScript with their types, YAML, Markdown and
  Dockerfiles. An R package's help pages must match its code.
- Tests: Python, R and JavaScript tests must pass. Each file of code that defines a function or
  class needs a test file. Coverage, the share of lines the tests ran, blocks only where the
  repository has set a target.
- The organization's [rules](https://github.com/savannainstitute/.github/blob/main/docs/RULES.md),
  such as no paths tied to your computer, no saved notebook output, binary files in Git LFS, and no
  credit to a coding tool. Some block a merge and some only warn.

A test that needs a GPU, a licensed program or an outside service is marked with `needs` and a
reason. The check leaves it out and says how many it left out. If you remove a test, a commit
message of the change needs a line that begins `Tests removed or skipped:` and says why.

In a repository under the organization's rule, a pull request merges only when its newest commit has
a passing mark. In a repository not yet under it, the check reports and does not block the merge.

## What to do when it fails

Read what the command printed. There are three different outcomes.

1. The work needs a correction. Each finding names the file, what is wrong and what to change.
   `standards send` then pushes nothing, and `standards mark` posts a failing mark. Ask Claude to
   fix the findings, or run `standards fix`, correct the rest, commit and send again.
2. The check could not finish. The message names a missing program and how to install it, such as R,
   conda or Node, or says something could not be fetched. This says nothing about your work. Install
   what it names, or reconnect to the network, and run it again.
3. The work passed and GitHub has not heard: the pull request still has no `standards` mark. You ran
   only `standards check`, or posting failed for lack of network or sign-in. Run `standards send`
   again, or `standards mark` if GitHub already has the commit. If you lack write access, sending
   again fails the same way: ask the repository's owner for write access, or ask the owner to run
   the check and mark the change.

A commit made on GitHub's website, such as an edit in the browser or an updated branch, has no mark.
Ask Claude to check and mark the pull request, or run these, with the pull request's number in place
of `NUMBER`:

```text
gh pr checkout NUMBER
standards mark
```

A pull request from a fork (another person's copy of the repository) is marked the same way, by
someone with write access. Read the change first, because the check runs its tests on your computer.

If a finding is wrong or a rule blocks valid work, open an
[issue](https://github.com/savannainstitute/.github/issues/new) with the rule ID and what it
stopped. The issue is public: keep private examples out of it.

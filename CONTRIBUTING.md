# What to do

You need a GitHub account. A change reaches a repository through a pull request, which asks to merge
it. GitHub runs the check on each pull request of a repository under the check's rule, so there is
nothing to install for the check.

If you write code in the Innovation Program, use Claude Code with the organization's plugin. Claude
Code and git have to be on your computer first: get them from
[Claude Code's setup page](https://code.claude.com/docs/en/setup) and
[git's download page](https://git-scm.com/downloads). Then install the plugin once, from a terminal:

```text
claude plugin marketplace add savannainstitute/.github
claude plugin install standards@savannainstitute
```

Then start Claude Code in your project's folder and say what you want. Claude does the git work.

1. The first time, Claude sets up your computer. It installs what is still missing, asks you to sign
   in to GitHub, and may ask you to start it again.
2. For a new project, say what it is for. Claude picks the kind and tells you which: Python package,
   Python pipeline, R analysis, R package, Shiny app, web or mobile app, or documentation and
   configuration. Claude asks whether there is a reason to keep the repository private, and makes it
   public when there is none.
3. For a change, describe it. Claude makes it, opens the pull request, waits for the check, fixes
   what it finds and pushes again until the check passes.
4. The repository's owner reviews the change and merges it, or tells Claude to.

Without Claude, git and a web browser are enough. Make your changes on a branch of its own, in your
project's folder:

```text
git switch -c a-short-name
git add the-files-you-changed
git commit -m "What changed"
git push -u origin a-short-name
```

Then open a pull request for that branch on the repository's page on GitHub. Each later `git push`
of the branch updates it.

The first commit of a new repository goes straight to its default branch, with
`git push -u origin main`, and has no pull request.

A pushed branch of a public repository can be read by anyone before the check has run. Look at what
you are about to send for passwords, data files and unpublished results before you push.

A change that could affect a scientific result also needs
[review by a person](https://github.com/savannainstitute/.github/blob/main/docs/POLICY.md#scientific-validation).
The organization's [policy](https://github.com/savannainstitute/.github/blob/main/docs/POLICY.md)
covers access, review, data and maintenance.

## What the check looks at

The check reads what you have pushed, on the pull request's newest commit, and only for the
languages the repository holds.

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

In a repository under the check's rule, a pull request merges only when the run of its newest commit
passes. A pull request in a repository the rule leaves out gets no run.

## What to do when it fails

The pull request lists the run under the name `check`. Its link leads to the run, and the run's
summary page shows what it found. With Claude, say that the check failed, and Claude reads it and
fixes it. There are two different outcomes.

1. The work needs a correction. Each finding names the file, what is wrong and what to change. Where
   the formatting is wrong, the summary page also offers a download named `standards`, kept seven
   days, which holds a file named `fix.patch`. Unpack it, and in your project's folder run
   `git apply` with the path of that file. Apply no patch from the run of a pull request that comes
   from someone else's fork, since it was made from their code. Correct the other findings by hand,
   commit and push.
2. The check could not finish. The message names what stopped it, and it says nothing about your
   work. Where the cause is in the repository, such as a lock file that names a version of R that
   cannot be installed, correct it, commit and push. Where it is the network or GitHub, close the
   pull request and reopen it to run the check again.

A finding in the pull request's text is corrected by editing that text on GitHub. Editing the text
starts no run by itself: close the pull request and reopen it, or push a commit. Close and reopen a
pull request too when it was open before the rule reached the repository, since GitHub starts no run
for it by itself. A finding in a commit's message that a later commit cannot clear, such as credit
to a coding tool, needs a new branch with a new message and a new pull request.

A password, token or key that the check found is revoked first, where it was issued, since a later
commit does not take it out of the history. Where its commit cannot be taken out of the history,
such as one on the default branch, then list the finding in a file named `.gitleaksignore` at the
top of the repository. The check prints the line to add for each finding, which names the commit,
and any other line but a comment fails the check. Commit the file and push. A branch made before the
file was added keeps failing until you merge the default branch into it. A `gitleaks:allow` comment
clears no finding.

If a finding is wrong or a rule blocks valid work, open an
[issue](https://github.com/savannainstitute/.github/issues/new) with the rule ID and what it
stopped. The issue is public: keep private examples out of it.

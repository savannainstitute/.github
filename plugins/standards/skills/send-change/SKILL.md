---
name: send-change
description: Commits a change, runs the Savanna Institute's check on it, sends it to GitHub as a pull request with its mark, and merges it on the owner's word. Use when work in a Savanna Institute repository is to be saved, committed, pushed, sent, shared, reviewed, released or merged, when a pull request lacks its standards mark, or when a git push was refused.
---

# Send a change

Run every command here yourself. The person describes the change, answers questions about it and
says when to merge.

## 1. A branch for the change

`git status --short --branch` shows the branch and what is not committed. A change has a branch of
its own, made from the newest default branch. This prints the default branch's name, which stands as
DEFAULT below:

```text
gh repo view --json defaultBranchRef --jq .defaultBranchRef.name
```

When that branch is checked out:

```text
git pull --ff-only origin DEFAULT
git switch -c a-short-name
```

The first commit of a new repository is the one exception: it is made and sent on the branch that is
checked out, which is `main` in a project `standards:start-project` made.

## 2. Format and commit

```text
standards fix
git status --short
```

`standards fix` rewrites files to the standard format. Look over the list, and at `git diff` where a
file changed that you did not touch. Add the files of this change by name, then commit:

```text
git add FILES
git commit -m "What the change does, in one line"
```

- When a test was removed or skipped, ask the person why, in plain words. Write what they say on a
  line of the commit message that begins `Tests removed or skipped:`, and name the test there. Use a
  second `-m` for it.
- An image, raster, archive or other binary file goes through Git LFS. `git lfs ls-files` lists it
  once it is committed so.

## 3. The pull request's text

Write a UTF-8 text file outside the repository, such as in the computer's temporary folder. Say what
the change is, why it is made and how it was tested. Do not credit a tool or a person.

A change that could affect a scientific result says more: the method with its source, the units, how
missing values are treated, and an expected result that was worked out apart from the code, beside
the actual one. A person with the expertise reviews it. The
[policy](https://github.com/savannainstitute/.github/blob/main/docs/POLICY.md#scientific-validation)
lists what the review reads.

## 4. Send it

Ask GitHub whether the repository's default branch takes a change only with the mark:

```text
gh api "repos/{owner}/{repo}/rules/branches/DEFAULT" --jq ".[].parameters.required_status_checks[]?.context"
```

Leave `{owner}` and `{repo}` as they are, since `gh` fills them in.

### When it prints `standards`

```text
standards send --pr-text FILE
```

It checks the commit, pushes it, opens the pull request or replaces its text, and posts the mark.
The first commit of a new repository is sent with `standards send` alone.

A first run can take some minutes while it installs what the project needs. Run it with a timeout of
ten minutes, the longest a command in the foreground gets unless the person's settings raise it. Go
by the exit code:

- 0: sent and marked. Give the person the pull request's address.
- 1: the work needs a correction, and nothing was pushed. Each finding names the file and what to
  change. Correct the code, commit and send again.
- 2: it could not finish, which says nothing about the work. The message names what is missing. For
  a program use the skill `standards:set-up`. With no network it runs the check alone and says that
  GitHub has not heard. Send again once the network is back.

### When it prints nothing, or not that name

No mark is asked for, so nothing stops a push. Run the check anyway:

```text
standards check --pr-text FILE
```

Fix what it finds in what this change touches, commit and check again. Leave the older findings, and
tell the person how many there are. Then send it:

```text
git push -u origin a-short-name
gh pr create --title "What the change does" --body-file FILE
```

For a pull request that is open already, the push alone updates it.

## 5. Merge, on the owner's word

Only the repository's owner merges. When the owner says to merge:

```text
gh pr merge NUMBER --merge --delete-branch
```

When GitHub refuses because the `standards` status is missing or failed, the newest commit has no
passing mark. Send again, or mark it as below. When the repository allows another way of merging
alone, use that way in place of `--merge`. Never use `--admin`.

## A commit made on GitHub

An edit in the browser, an updated branch and a pull request from a fork have no mark. With
everything of yours committed:

```text
gh pr checkout NUMBER
standards mark
```

It runs the check and posts what it found, a failure as well. Its exit codes are those of
`standards send`. The check runs the change's tests on this computer, so read a fork's change first
with `gh pr diff NUMBER`, and ask the person before you run it when anything in it looks unsafe.

`standards send` does not push to a fork. To correct a fork's pull request, commit on the branch
that `gh pr checkout` made and run `git push`, which goes to the fork where the pull request allows
edits by maintainers. Then run `standards mark`. Where the push does not go through, the fork's
owner makes the correction.

## A release

A release and its tag are made on GitHub, once the change that sets the version is merged:

```text
gh release create v0.2.0 --target DEFAULT --title "v0.2.0" --notes-file FILE
```

A version that a publication cites also gets the tag `published/NAME` the same way. That tag cannot
be moved or deleted later, so ask the person before making it.

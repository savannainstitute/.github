# The standards plugin

A Claude Code plugin for people who write code in the innovation program. With it you say what you
want, and Claude keeps to the organization's rules, checks each change on your computer and sends it
to GitHub.

You need a GitHub account that is a member of the `savannainstitute` organization, and a Claude
account that can use Claude Code.

## Install it

1. Install [Claude Code](https://code.claude.com/docs/en/setup) and
   [git](https://git-scm.com/downloads). Git comes first because the plugin is fetched with it.
2. In a terminal, run these once:

   ```text
   claude plugin marketplace add savannainstitute/.github
   claude plugin install standards@savannainstitute
   ```

3. Start Claude Code in any folder and say "set up my computer". Claude installs the rest, asks you
   to sign in to GitHub, and says when to start it again.

## What it does

- At the start of a session it gives Claude the rules the check reads and how a change is sent.
- It refuses a `git push` where GitHub asks for the check's mark, and has Claude run
  `standards send` in its place.
- It adds three skills. You can ask for each in your own words:
  - `standards:set-up` installs what is missing and leaves a working program alone.
  - `standards:start-project` lays out a new project of one of seven kinds.
  - `standards:send-change` checks a change, opens its pull request, and merges it when the
    repository's owner says so.

The refusal is a help, and the mark is what GitHub asks for: a push that gets past it still cannot
merge without one. It lets a push go when it is not certain where the push runs or where it goes:

- after `pushd`, `popd`, `cd -`, a folder held in a variable, a script that is sourced, or a `cd`
  that may not run
- after a command sent to the background with `&`, or a Git Bash path such as `/tmp` that names no
  drive
- to a remote other than `origin`, or from the branch of a fork's pull request
- after `gh` in the same line, or a git command that could change git's remotes or settings
- with no remote named, after a git command in the same line that could change the branch or its
  upstream, as `git switch`, `git branch`, `git pull` and an earlier `git push` can
- in a command that names another repository, as `GIT_DIR` and `--git-dir` do
- inside a script, an alias, a function, a quoted string, or a program that runs another
- in a command it cannot read to its end
- when GitHub does not answer

It also refuses a few commands that push nothing: `git --help push`, `git push` written after a `;`
in a string inside another string, and a PowerShell block kept in a variable that holds a push.

And it refuses a push that an earlier part of a Bash line sent to another remote out of its sight:
in a quoted `$(...)`, through `sh -c` or a variable that holds `git`, or in a heredoc a shell reads.

It writes no file of its own into a project. The setup changes your own Claude Code settings in two
places: it turns off the credit Claude Code adds to commits and pull requests, and it turns on this
plugin's automatic update.

## Update it

The plugin follows the `main` branch of this repository. Once the setup has turned the automatic
update on, Claude Code fetches a new version in the background after a session starts, and the next
session uses it. To fetch it by hand:

```text
claude plugin update standards@savannainstitute
```

The `standards` command is updated apart from the plugin:

```text
uv tool upgrade savannainstitute-standards
```

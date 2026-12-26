# The standards plugin

A Claude Code plugin for people who write code in the innovation program. With it you say what you
want, and Claude keeps to the organization's rules, sends each change to GitHub and fixes what the
check there finds. The check runs on GitHub, so there is nothing to install for it.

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

3. Start Claude Code in any folder and say "set up my computer". Claude installs the GitHub CLI and
   Git LFS where they are missing, asks you to sign in to GitHub, and says when to start it again.

## What it does

- At the start of a session it gives Claude the rules the check reads and how a change is sent.
- It adds three skills. You can ask for each in your own words:
  - `standards:set-up` sets up git and the GitHub CLI, and leaves a working program alone.
  - `standards:start-project` lays out a new project of one of seven kinds. Its repository is public
    unless you give a reason for privacy. What the kind's own work needs on your computer, such as R
    or conda, Claude asks about before it installs it.
  - `standards:send-change` opens a change's pull request, waits for the check, fixes what it finds,
    and merges it when the repository's owner says so.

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

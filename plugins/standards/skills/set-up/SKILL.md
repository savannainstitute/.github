---
name: set-up
description: Sets up a computer for the Savanna Institute's standards. Installs git with Git LFS and the GitHub CLI where missing, signs in to GitHub, sets the name and email of commits, turns off Claude Code's credit and turns on this plugin's automatic update. Use when the person asks to set up their computer, on the first use of the plugin on a computer, or when git or gh is missing or not signed in.
---

# Set up the computer

Run every command here yourself. The person does what only they can: allows an install when the
computer asks, gives the name and email their commits carry, signs in to GitHub and starts Claude
again.

Leave a program that works alone, whatever it was installed from. Install only what is missing. What
a project's own work needs, such as R or conda, is not installed here: the page of the project's
kind names it, in the skill `standards:start-project`.

## 1. See what is there

Run each line. An answer with a version means the program is there.

```text
git --version
git lfs version
gh --version
```

A program that is not found may be installed and only unknown to this session. On Windows, look for
`gh.exe` in `C:/Program Files/GitHub CLI` before installing it.

## 2. Install what is missing

Say what you are about to install and why. Say also that Windows may ask for permission in a window
of its own, and that the install waits there without a word in the terminal. The window can be
behind the others.

On Windows, run
`winget install --id ID --exact --accept-source-agreements --accept-package-agreements` for each
one:

| Program    | ID              | macOS and Linux                   |
| ---------- | --------------- | --------------------------------- |
| git        | `Git.Git`       | <https://git-scm.com/downloads>   |
| Git LFS    | `GitHub.GitLFS` | <https://git-lfs.com>             |
| GitHub CLI | `GitHub.cli`    | <https://cli.github.com>          |

Run an install with a timeout of ten minutes, the longest a command in the foreground gets unless
the person's settings raise it. When it takes longer, ask the person to look for the permission
window.

## 3. Start Claude again

A session does not find a program installed after it started. When you installed anything in step 2,
ask the person to close Claude and every terminal window, open it again and say "go on with the
setup". Then begin again at step 1, which finds what is done.

## 4. Git and GitHub

```text
git lfs install
git config --global user.name
git config --global user.email
```

When either of the last two prints nothing, ask the person for the name and the email address their
commits should carry, and set them with the same line and the value after it, in quotes.

Look at the sign-in with `gh auth status`. When nobody is signed in, the person signs in, because
the sign-in needs them in the browser. Ask them to open a terminal and run this line, then to tell
you when it says they are logged in:

```text
gh auth login --hostname github.com --git-protocol https --web
```

Then run `gh auth setup-git`, so git uses that sign-in. A person with no GitHub account makes one at
<https://github.com/signup> first and asks the organization to add it.

## 5. The person's Claude Code settings

The settings file is `~/.claude/settings.json`, which on Windows is in the folder `.claude` under
`%USERPROFILE%`. Where the variable `CLAUDE_CONFIG_DIR` is set, it is `settings.json` in the folder
that variable names.

Tell the person what you are about to change in it and why:

- `attribution` turns off the credit Claude Code adds to commits and pull requests, which the check
  does not allow.
- `autoUpdate` has Claude Code fetch each new version of this plugin.

Read the file whole and change only these keys, leaving everything else in it as it is. Where there
is no file, make one.

```json
{
  "attribution": { "commit": "", "pr": "", "sessionUrl": false },
  "extraKnownMarketplaces": {
    "savannainstitute": { "autoUpdate": true }
  }
}
```

The entry `savannainstitute` is already there with its `source`, written when the marketplace was
added. Add `autoUpdate` beside the `source`, and leave the `source` as it is. When the entry is
missing, leave `extraKnownMarketplaces` out and ask the person to run `/plugin`, open the
Marketplaces tab, choose `savannainstitute` and turn its automatic update on.

Read the file back and see that it is still valid JSON.

## 6. See that it works

```text
git lfs version
gh auth status
git config --global user.name
git config --global user.email
```

Each prints an answer. When the settings changed in this session, ask the person to start Claude
again before the first commit.

Tell the person what was installed, what was there already, and that they can now describe a new
project or open one they have.

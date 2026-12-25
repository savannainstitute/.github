---
name: set-up
description: Sets up a computer for the Savanna Institute's standards. Installs git with Git LFS, uv, the standards command, the GitHub CLI and its sign-in, and R, conda or Node for the person's kind of project, and turns off Claude Code's credit. Use when the person asks to set up their computer, when a session starts by saying that the command or a setting is missing, or when a program is not found.
---

# Set up the computer

Run every command here yourself. The person does three things: allows an install when the computer
asks, signs in to GitHub, and starts Claude again.

Leave a program that works alone, whatever it was installed from. Install only what is missing.

## 1. See what is there

Run each line. An answer with a version means the program is there.

```text
git --version
git lfs version
uv --version
gh --version
standards --help
```

Then ask which kinds of project the person works on, and look for what those need:

| Kind                            | Needs                    | Look with         |
| ------------------------------- | ------------------------ | ----------------- |
| Python package                  | nothing more             |                   |
| Documentation and configuration | nothing more             |                   |
| Python pipeline                 | conda                    | `conda --version` |
| R analysis, R package           | rig and R                | `rig list`        |
| Shiny app                       | rig, R and Google Chrome | `rig list`        |
| Web or mobile app               | Node 24 or later         | `node --version`  |

A program that is not found may be installed and only unknown to this session. On Windows look in
its folder before installing it: `C:/Program Files/nodejs` for Node, `C:/Program Files/rig` for rig,
`C:/Program Files/GitHub CLI` for `gh`, `~/miniforge3/Scripts` for conda, and `~/.local/bin` for
`uv` and `standards`. The check looks there too. When conda is there and is still not found after a
new start, run it by its whole path.

## 2. Install what is missing

Say what you are about to install and why. Say also that Windows may ask for permission in a window
of its own, as it does for rig, R and Rtools, and that the install waits there without a word in the
terminal. The window can be behind the others.

On Windows, run
`winget install --id ID --exact --accept-source-agreements --accept-package-agreements` for each
one:

| Program       | ID                      | macOS and Linux                                    |
| ------------- | ----------------------- | -------------------------------------------------- |
| git           | `Git.Git`               | <https://git-scm.com/downloads>                    |
| Git LFS       | `GitHub.GitLFS`         | <https://git-lfs.com>                              |
| uv            | `astral-sh.uv`          | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| GitHub CLI    | `GitHub.cli`            | <https://cli.github.com>                           |
| rig           | `Posit.rig`             | <https://github.com/r-lib/rig>                     |
| conda         | `CondaForge.Miniforge3` | <https://conda-forge.org/download>                 |
| Node 24       | `OpenJS.NodeJS.24`      | <https://nodejs.org>                               |
| Google Chrome | `Google.Chrome`         | <https://www.google.com/chrome/>                   |

Run an install with a timeout of ten minutes, the longest a command in the foreground gets unless
the person's settings raise it. When it takes longer, ask the person to look for the permission
window.

## 3. Start Claude again

A session does not find a program installed after it started. When you installed anything in step 2,
ask the person to close Claude and every terminal window, open it again and say "go on with the
setup". Then begin again at step 1, which finds what is done.

## 4. R, for the R kinds

R comes from rig, after rig is found. Look first at what is there. These lines install nothing, and
the last is for Windows alone:

```text
rig list
rig resolve release
rig system rtools list
```

Then run a line below only for what is missing. A version that `rig list` prints is installed,
whatever stands beside it. The word `release` beside one is a name this computer gave it and can be
out of date, so compare the numbers: when the number `rig resolve release` prints is in the list,
nothing is added for it.

- `rig add release`, when the version `rig resolve release` prints first is not in `rig list`. It
  installs the current R, which the check runs a repository with R files and no `renv.lock` on.
- `rig add 4.6.1`, for a repository with a `renv.lock`, when the version written near the top of
  that file is not in `rig list`. Put that version in the line. Do not change the lock file to fit
  the R that is there.
- `rig add rtools`, on Windows, when `rig system rtools list` lists no version, or when the check
  says that no compiler was found. Rtools builds packages that come as source.

Before each of these on Windows, tell the person that a permission window may open, perhaps behind
the others. A window that nobody answers ends the line: one run of `rig add rtools` ended after two
minutes with `Error: The operation was canceled by the user.` Ask the person to look for the window,
and run the line again once they are at the computer.

Where rig asks for the computer's password, have the person run the line in a terminal of their own.

## 5. The command, git and GitHub

Install the command when `standards --help` found nothing:

```text
uv tool install --python 3.13 git+https://github.com/savannainstitute/.github
uv tool update-shell
```

When it is there and older than this plugin, such as one that does not know `standards hook`, update
it with `uv tool upgrade savannainstitute-standards`. It does not update by itself.

Set git up once:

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

## 6. The person's Claude Code settings

Run `standards hook session-start`. It prints nothing when the credit is off, and otherwise names
the settings file. Tell the person what you are about to change in it and why:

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

## 7. See that it works

```text
standards --help
standards hook session-start
gh auth status
```

The first prints the subcommands, the second prints nothing, and the third names the account. When
`standards` is still not found, or the settings changed in this session, ask the person to start
Claude again before the first commit.

Tell the person what was installed, what was there already, and that they can now describe a new
project or open one they have.

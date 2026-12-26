# R on the computer

The R kinds need R, installed with rig, for the project's own lock file and tests. Ask the person
before you install any of it, and say that Windows may ask for permission in a window of its own.

Install rig when `rig list` is not found. On Windows look in `C:/Program Files/rig` first.

| System          | How to install rig                     |
| --------------- | -------------------------------------- |
| Windows         | `winget install --id Posit.rig`        |
| macOS and Linux | <https://github.com/r-lib/rig>         |

Once rig is found, look at what is there. These lines install nothing, and the last is for Windows
alone:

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
  installs the current R, which the check also uses for a repository with R files and no
  `renv.lock`.
- `rig add VERSION`, for a repository with a `renv.lock`, when the version written near the top of
  that file is not in `rig list`. Put that version in place of `VERSION`, and do not change the lock
  file to fit the R that is there.
- `rig add rtools`, on Windows, when `rig system rtools list` lists no version, or when installing a
  package says that no compiler was found. Rtools builds packages that come as source.

A permission window may be behind the others, and one that nobody answers ends the line with
`Error: The operation was canceled by the user.` Ask the person to look for the window, and run the
line again once they are at the computer. Where rig asks for the computer's password, have the
person run the line in a terminal of their own.

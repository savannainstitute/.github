---
name: start-project
description: Lays out a new Savanna Institute project of one of seven kinds, sends its first commit to a new GitHub repository, public unless there is a reason for privacy, and adds the first function with its test. Use when the person asks for a new project, repository, package, pipeline, analysis, app or documentation set, or when an existing folder of theirs has to be brought to the organization's layout.
---

# Start a project

Run every command here yourself. The person says what the project is for and looks at the result.

The kinds' pages describe files; there is no file to copy. Write each file for this project, with
its real name and purpose, and leave out what the project does not need yet.

## 1. Ask

- Which kind it is. Pick it yourself from what the person said and what is in the folder, and say
  which you picked. Ask only when you cannot tell. Each has a page to read whole before anything is
  written:
  - [Python package](kinds/python-package.md): code that other people install.
  - [Python pipeline](kinds/python-pipeline.md): stages that turn input files into output files.
  - [R analysis](kinds/r-analysis.md): scripts that answer one question with figures and tables.
  - [R package](kinds/r-package.md): R functions that other people install.
  - [Shiny app](kinds/shiny-app.md): an interactive page written in R.
  - [Web or mobile app](kinds/web-or-mobile-app.md): a page or app written in TypeScript.
  - [Documentation and configuration](kinds/documentation-and-configuration.md): documents, or the
    settings a tool reads, with little or no code.
- What it is for, in one or two sentences, and who uses it.
- What it is called: lowercase words joined by hyphens.
- Where on the computer it goes.
- Whether there is a reason to keep it private: personal data, unpublished results, sensitive
  locations or partner restrictions. Ask who will answer for the repository, its owner. That person
  decides, and it is public unless a reason is given.

Each kind's page says what its work needs on the computer. Look whether it is there.

- uv or conda, whichever the kind's page names (uv for a Python package and for the documentation
  kind's test and code, conda for a pipeline): use it where it is found. Neither stands in for the
  other. Where it is not, tell the person, write the files and send the change: GitHub's run tests
  it. Install it only when the person asks to run the work on this computer.
- Anything else: ask the person before you install it. For an R kind, read
  [R on the computer](r-on-the-computer.md) whole before you install R, rig or Rtools.

After an install, have the person start Claude again, as step 3 of the skill `standards:set-up`
says, and then go on here.

## 2. The files every kind has

Start the folder with `git init -b main`.

`.gitignore` holds these lines, and the ones the kind's page adds:

```text
.DS_Store
Thumbs.db
.Rhistory
.RData
.Rproj.user/
__pycache__/
*.pyc
*.egg-info/
node_modules/
.ipynb_checkpoints/
dist/
build/
.vscode/
.idea/
.venv/
venv/
.env
.pytest_cache/
.ruff_cache/
```

`.gitattributes` starts with the one line `* text=auto eol=lf`. Then this adds a line for each kind
of binary file, so that Git LFS holds them:

```text
git lfs track "*.png" "*.jpg" "*.jpeg" "*.gif" "*.bmp" "*.webp" "*.heic" "*.tif" "*.tiff"
git lfs track "*.las" "*.laz" "*.ply" "*.pcd" "*.mp4" "*.mov" "*.avi"
git lfs track "*.rds" "*.rda" "*.RData" "*.pt" "*.pth" "*.h5" "*.hdf5" "*.onnx" "*.pkl"
git lfs track "*.joblib" "*.npy" "*.npz" "*.zip" "*.tar" "*.gz" "*.tgz" "*.7z" "*.pdf"
git lfs track "*.gpkg" "*.shp" "*.dbf" "*.parquet" "*.feather" "*.xlsx" "*.docx" "*.pptx"
```

These patterns match by case on GitHub's machine, and the rule `binary-outside-lfs` does not. A file
whose name ends in capitals, such as `a.JPG`, needs a line of its own, and `.gitattributes` is
committed with it:

```text
git lfs track "*.JPG"
git add .gitattributes a.JPG
```

For such a file that is already committed:

```text
git lfs track "*.JPG"
git add .gitattributes
git add --renormalize a.JPG
git commit -m "Track JPG files with Git LFS"
```

`LICENSE` is the MIT license, the organization's default. `gh api licenses/mit --jq .body` prints
its text. Put this year in place of `[year]` and `Savanna Institute` in place of `[fullname]`. An R
package keeps that text in `LICENSE.md`, and its page says what its `LICENSE` holds. Ask first when
the project builds on work under another license.

`README.md` says, in this order: the project's name as the one top heading, what it does and for
whom, how to set it up, how to run it, the layout as a list of its files and folders, and how to run
the tests. Each path in backticks must exist, since the check looks for it. Describe a file or
folder that is not there yet in words. A longer document goes in a `docs` folder once there is one
to write.

`data/README.md` is there as soon as the project keeps a file under `data`. It names each file with
its source, the date it was fetched, its license, its units and whether it is an input or an output.
Never invent one of these: ask the person.

Write no instruction or settings file for a coding tool, no copy of the check's settings, and no
workflow that runs the check. The plugin gives the instructions, and GitHub runs the check with its
own settings.

## 3. The first commit and the repository

The first commit is the layout: the files of step 2 and what sets the project up, such as
`pyproject.toml`, `environment.yml`, `DESCRIPTION`, `package.json` or what renv writes, with no
function and no test. It gets no run and goes straight to `main`, so the code comes with the first
change, which the check reads.

```text
git add FILES
git commit -m "Lay out the project"
```

Tell the person the repository's name and whether it will be public or private, and go on once they
agree. Then look at what is about to be pushed, as "Look before a push" in the skill
`standards:send-change` says, make the repository and push:

```text
gh repo create savannainstitute/NAME --public --description "What it is for" --source . --remote origin
git push -u origin main
```

With a reason for privacy, `--private` stands in place of `--public`. Whoever answers for a private
repository makes it public later, after a look through its history.

## 4. The first change

Everything after the first commit goes by a pull request. Make a branch and add the first real
function with its test, as the kind's page says. For any code:

- Each file that defines a function has a test file named for it.
- A test compares with a value worked out by hand from a small input, and a comment says how.
- A function stops with a message on a missing column, a blank value or a unit it cannot know. It
  guesses nothing.
- A test that needs a GPU, a licensed program, another operating system or an outside service is
  marked, as [the page on the marker](needs-marker.md) says.

Run the tests as the kind's page says, then follow the skill `standards:send-change`. Where the kind
needs uv or conda and it is missing, follow it without that run. Tell the person each of these that
applies, since no run on GitHub tests that work:

- a repository the check's rule leaves out gets no run, which step 6 of `standards:send-change`
  shows how to tell
- a test marked `needs` is left out on GitHub

## A folder that already holds work

Read what is there and name the kind whose page fits, and look at every file before any is added or
sent. Move and delete nothing the person did not agree to.

- A repository on GitHub: make the layout's changes on a branch and send them as a change, as
  `standards:send-change` says.
- A folder with no commit yet: make the first commit of the layout alone, as step 3 says, and bring
  the work in with the first change, so that the check reads it.
- A git repository with commits that is not on GitHub: the look before a push covers every commit,
  which `git log -p --stat` shows, since the run's Secrets step reads all history. Where it finds a
  key, or a data file, an unpublished result, personal data or a sensitive location that the person
  has not said may go out, stop before any push and tell the person which commit holds what: taking
  it out of old commits rewrites the folder's history, which is the person's to decide. Where it
  finds nothing of that kind, then with the person's word its existing commits become the default
  branch: make the repository as step 3 says. In place of step 3's push line, push them with
  `git push -u origin HEAD:main`. Then make the layout's changes on a branch and send them as a pull
  request, which gets the run.

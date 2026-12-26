---
name: start-project
description: Lays out a new Savanna Institute project of one of seven kinds, sends its first commit to a new GitHub repository, public unless there is a reason for privacy, and adds the first function with its test. Use when the person asks for a new project, repository, package, pipeline, analysis, app or documentation set, or when an existing folder of theirs has to be brought to the organization's layout.
---

# Start a project

Run every command here yourself. The person says what the project is for and looks at the result.

The kinds' pages describe files; there is no file to copy. Write each file for this project, with
its real name and purpose, and leave out what the project does not need yet.

## 1. Ask

- Which kind it is. Each has a page to read whole before anything is written:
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
  locations or partner restrictions. The person, as the repository's owner, decides, and it is
  public unless a reason is given.

Each kind's page says what its work needs on the computer. Look whether it is there, and ask the
person before you install it. For an R kind, read [R on the computer](r-on-the-computer.md) whole
before you install R, rig or Rtools. A session does not find a program installed after it started,
so after an install ask the person to close Claude and every terminal window and open it again.

## 2. The files every kind has

Start the folder with `git init -b main` and `git lfs install --local`.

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

`LICENSE` is the MIT license, the organization's default. `gh api licenses/mit --jq .body` prints
its text. Put this year in place of `[year]` and `Savanna Institute` in place of `[fullname]`. Ask
first when the project builds on work under another license.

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

## 3. The code

Follow the kind's page. For any code:

- Each file that defines a function has a test file named for it.
- A test compares with a value worked out by hand from a small input, and a comment says how.
- A function stops with a message on a missing column, a blank value or a unit it cannot know. It
  guesses nothing.
- A test that needs a GPU, a licensed program, another operating system or an outside service is
  marked, as [the page on the marker](needs-marker.md) says.

Run the tests as the kind's page says.

## 4. The first commit and the repository

The first commit is the layout, and goes straight to `main`:

```text
git add FILES
git commit -m "Lay out the project"
```

Tell the person the repository's name and whether it will be public or private, and go on once they
agree. A public repository shows the first commit at once, so look at it first, as "Look before a
push" in the skill `standards:send-change` says. Then make the repository and push:

```text
gh repo create savannainstitute/NAME --public --description "What it is for" --source . --remote origin
git push -u origin main
```

With a reason for privacy, `--private` stands in place of `--public`. The owner of a private
repository makes it public later, after a look through its history.

The check runs on pull requests, so this commit gets no run. The first pull request's run reads the
whole repository.

## 5. The first change

Everything after the first commit goes by a pull request. Make a branch, add the first real function
with its test, and follow the skill `standards:send-change`.

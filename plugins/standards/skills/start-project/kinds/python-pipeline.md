# Python pipeline

Stages that turn input files into output files, run by one command in a conda environment. The
examples use the name `treecount`: put the pipeline's own import name, which is lowercase with no
hyphen, in its place.

## Contents

- What the computer needs
- Layout
- `environment.yml`
- `pyproject.toml`
- The command
- Code the check accepts
- Run it

## What the computer needs

conda, which Miniforge brings. Look with `conda --version`, and on Windows in `~/miniforge3/Scripts`
too, and use conda where it is found. Where it is not, tell the person, write the files and send the
change: GitHub's run tests it. Install conda only when the person asks to run the work on this
computer. This installs it on Windows:

```text
winget install --id CondaForge.Miniforge3 --exact --accept-source-agreements --accept-package-agreements
```

On macOS and Linux it comes from <https://conda-forge.org/download>. When conda is there and is
still not found after a new start, run it by its whole path.

Tell the person each of these that applies, since no run on GitHub tests that work:

- a repository the organization's rule leaves out gets no run, which step 6 of
  `standards:send-change` shows how to tell
- a test marked `needs` is left out on GitHub

## Layout

- `environment.yml`: the conda environment. A package that conda has to give, such as GDAL, is
  listed here.
- `pyproject.toml`: the pipeline's name, its Python packages and its command.
- `src/treecount/`: the code, one file per stage.
  - `src/treecount/__init__.py`: a docstring and nothing else.
  - `src/treecount/cli.py`: the command, with one subcommand per stage.
- `tests/`: one test file per code file, so `src/treecount/cli.py` has `tests/test_cli.py`. A test
  writes its small inputs into pytest's `tmp_path`.
- `data/README.md`: where each input comes from and how to fetch it.

Under `data`, the inputs go in a folder named `inputs` and are never changed. Everything the
pipeline writes goes in a folder named `outputs` and can be made again. Add `data/outputs/` to
`.gitignore`, and `data/inputs/` as well when the inputs are too large for the repository. A growing
collection, such as the tiles of every flight, lives in object storage, and `data/README.md` says
where.

A notebook shows a walkthrough and holds no code the pipeline needs.

## `environment.yml`

```yaml
name: treecount
channels:
  - conda-forge
dependencies:
  - python=3.13
  - pip
  - pip:
      - -e .[test]
```

## `pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "treecount"
version = "0.1.0"
description = "One sentence on what the pipeline produces"
readme = "README.md"
license = "MIT"
requires-python = ">=3.11"
dependencies = []

[project.optional-dependencies]
test = ["pytest"]

[project.scripts]
treecount = "treecount.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
```

A package that comes from pip goes under `dependencies` here. One that comes from conda goes in
`environment.yml`, and is not listed twice. The check installs no extra by itself here, so keep the
line `-e .[test]` in `environment.yml`, which brings the packages that only a test imports.

## The command

`src/treecount/cli.py` has a `build_parser()` that makes one subcommand per stage with `argparse`,
and a `main(argv=None)` that runs the chosen one and returns 0. Each stage takes the folders it
reads and writes as required arguments, such as `--inputs` and `--outputs`. No path to a folder on
this computer is written in the code.

Each stage lives in a file of its own and is a function that takes paths, so a test can call it
without the command. A stage that finds an input missing or a column blank stops and says which.
When it leaves rows or images out, it prints how many and why.

## Code the check accepts

- The check asks for code wrapped at 79 characters, and the patch of a failed run wraps it. A line
  it cannot wrap is a finding only past 100.
- Each module, class and function has a docstring whose first line is a sentence that ends with a
  period. Nothing under a `tests` folder needs one.
- An `except` names the error it expects, and does something with it.
- A test with parameters names them as a tuple of strings, `("count", "area")`, or as one string
  where there is one, and gives its cases as a list, of tuples where the names are several. A
  `pytest.raises` block holds one statement, and a broad error such as `ValueError` takes a `match`.
  An `assert` checks one thing, and a fixture with no arguments is written `@pytest.fixture`, with
  no brackets.
- A threshold or other number given a name in capitals has a comment on the line above saying where
  it comes from.

## Run it

The project's README gives these lines. Run them yourself where conda is found. Where it is not,
send the change without running them.

```text
conda env create --file environment.yml
conda run --name treecount pytest
conda run --name treecount treecount --help
```

Where conda is found, run `conda env update --file environment.yml --prune` after `environment.yml`
changes. The check makes an environment of its own from the same file.

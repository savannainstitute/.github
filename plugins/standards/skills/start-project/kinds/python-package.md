# Python package

Code that other people install with pip or uv and import, or run as a command. The examples use the
name `plotmeans`: put the package's own import name, which is lowercase with no hyphen, in its
place.

## Contents

- What the computer needs
- Layout
- `pyproject.toml`
- `src/plotmeans/__init__.py`
- Code the check accepts
- Run it
- What the README adds

## What the computer needs

uv, for the environment and the tests. Look with `uv --version`, and on Windows for `uv.exe` in its
folder under `AppData/Local/Microsoft/WinGet/Packages` in the person's user folder too, and use uv
where it is found. Where it is not, tell the person, write the files and send the change: GitHub's
run tests it. Install uv only when the person asks to run the work on this computer. This installs
it on Windows:

```text
winget install --id astral-sh.uv --exact --accept-source-agreements --accept-package-agreements
```

On macOS and Linux it is `curl -LsSf https://astral.sh/uv/install.sh | sh`. When uv is there and is
still not found by its name, run it by its whole path.

Tell the person each of these that applies, since no run on GitHub tests that work:

- a repository the organization's rule leaves out gets no run, which step 6 of
  `standards:send-change` shows how to tell
- a test marked `needs` is left out on GitHub

## Layout

- `pyproject.toml`: the name, the version, what the package needs and its command. It is the one
  list of dependencies.
- `src/plotmeans/`: the code, one file per topic.
  - `src/plotmeans/__init__.py`: reads the version, and holds nothing else.
  - `src/plotmeans/__main__.py`: the command, where the package has one. It reads the arguments and
    calls the code, and its test is `tests/test___main__.py`.
- `tests/`: one test file per code file, so `src/plotmeans/means.py` has `tests/test_means.py`.
  Fixtures that more than one test file uses go in `tests/conftest.py`. No test changes the import
  path, since the package is installed.
- `CHANGELOG.md`: one entry per released version, newest first, for someone who installs the
  package.

Real sample files the tests read go in a data folder under `tests`, each named for where it came
from.

## `pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "plotmeans"
version = "0.1.0"
description = "One sentence saying what the package does"
readme = "README.md"
license = "MIT"
requires-python = ">=3.11"
dependencies = []

[project.optional-dependencies]
test = ["pytest"]

[project.scripts]
plotmeans = "plotmeans.__main__:main"

[tool.setuptools.packages.find]
where = ["src"]
```

- Leave `[project.scripts]` out when there is no command.
- List under `dependencies` every package that the code imports.
- A package that only a test imports is listed under `test`, beside pytest, which is there for the
  run on this computer. On GitHub the check installs the project with its `test` extra, and brings
  its own version of pytest and of coverage: a `test` extra that does not allow those versions fails
  the check.
- Write the key as `test`, in this table. The check does not read a `test` extra that setuptools
  makes dynamic, a key spelled any other way, or `[dependency-groups]`.

## `src/plotmeans/__init__.py`

```python
"""The package: one module per topic; the version comes from the metadata."""

from importlib.metadata import version

__version__ = version("plotmeans")
```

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

## Run it

The project's README gives these lines. Run them yourself where uv is found. Where it is not, send
the change without running them.

```text
uv venv --python 3.13
uv pip install -e ".[test]"
uv run --no-sync pytest
```

The check makes an environment of its own on Python 3.13 with what `dependencies` and `test` list,
so a package that neither lists fails the check even where this computer has it.

## What the README adds

How to install a released version, with the repository's name:

```text
pip install "plotmeans @ git+https://github.com/savannainstitute/REPOSITORY@v0.1.0"
```

A version is released once the pull request that sets it in `pyproject.toml` and `CHANGELOG.md` is
merged. The skill `standards:send-change` has the steps.

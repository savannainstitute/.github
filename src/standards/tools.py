"""The files this package ships, and each formatter with its settings.

A formatter here takes a folder and paths inside it, so that `standards
check` and `standards fix` call it with the same settings.
"""

import shutil
import tempfile
from importlib import resources
from pathlib import Path

from standards import machine
from standards.run import batches, call

PACKAGE = Path(str(resources.files("standards")))
# The Python files ruff 0.17.0 finds with the shipped settings (ruff check --show-files).
PYTHON = ("*.py", "*.pyi", "*.pyw", "*.ipynb")
R_SOURCES = ("*.R", "*.r")
JAVASCRIPT = tuple(
    f"*.{suffix}"
    for suffix in ("js", "jsx", "mjs", "cjs", "ts", "tsx", "mts", "cts")
)
PRETTIER = (*JAVASCRIPT, "*.css", "*.html")


def config_path(name):
    """Return the filesystem path of the shipped configuration file."""
    path = PACKAGE / "configs" / name
    if not path.is_file():
        raise SystemExit(f"no shipped configuration named {name}")
    return str(path)


def ruff(subcommand, *arguments, target=None):
    """Return the ruff command with the shipped settings.

    target is the Python version to read the code as, in place of the one the
    settings name.
    """
    version = [] if target is None else ["--target-version", target]
    return [
        machine.own_program("ruff"),
        subcommand,
        "--no-cache",
        "--config",
        config_path("ruff.toml"),
        *version,
        *arguments,
    ]


def rumdl(subcommand, *arguments):
    """Return the rumdl command with the shipped settings and no cache."""
    return [
        machine.own_program("rumdl"),
        subcommand,
        "--no-cache",
        "--config",
        config_path("rumdl.toml"),
        *arguments,
    ]


def prettier(node, *arguments):
    """Return the Prettier command of a Node installation's tools."""
    return [
        *node.script("prettier/bin/prettier.cjs"),
        "--config",
        config_path("prettierrc.yaml"),
        "--no-editorconfig",
        "--ignore-path",
        ".gitignore",
        *arguments,
    ]


def air(folder, paths, env, write):
    """Format R files; return (exit code, paths that differ).

    Air takes no settings path, so it formats copies beside the shipped
    air.toml in a scratch folder. With write, the copies that differ replace
    the files.
    """
    folder = Path(folder)
    with tempfile.TemporaryDirectory() as scratch:
        copies = Path(scratch)
        for path in paths:
            (copies / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / path, copies / path)
        shutil.copyfile(config_path("air.toml"), copies / "air.toml")
        command = [machine.own_program("air"), "format", "."]
        code, _ = call(command, copies, env)
        differ = [
            path
            for path in paths
            if (copies / path).read_bytes() != (folder / path).read_bytes()
        ]
        if write:
            for path in differ:
                shutil.copyfile(copies / path, folder / path)
    return code, differ


def each(command, paths, folder, env):
    """Run a command over the paths in batches and return the worst code."""
    return max(
        call([*command, *batch], folder, env)[0] for batch in batches(paths)
    )

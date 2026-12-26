"""The Python tests, in an environment the run makes.

An environment.yml beside a tests folder gives a conda environment made from
that file. Otherwise a pyproject.toml gives a uv virtual environment that
holds the project, and tests with no code beside them one that holds pytest
alone.
"""

import re
import shutil
import tomllib
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from standards import machine, tools
from standards.machine import CannotRunError, StepFailedError
from standards.run import ended, not_needed

# The Python the install command in CONTRIBUTING.md names.
PYTHON = "3.13"
# pyproject.toml pins both, so the installed version is the pinned one.
PINNED = ("pytest", "coverage")
# Tests, and files in a folder whose name starts with a dot, are not code.
NOT_CODE = re.compile(r"(^|/)(tests/|\.)")
OMIT = "tests/*,*/tests/*,.*/*,./**/.*/*"
PLUGIN = "standards_needs"
# From SEARCH_PATH in base/constants.py of conda 26.10, less .config's.
CONDARC = (".condarc", ".conda/.condarc", ".conda/condarc", ".conda/condarc.d")


@dataclass(frozen=True)
class Python:
    """An environment's interpreter, how to start it, and its variables."""

    path: str
    start: list
    env: dict


def code_files(run):
    """Return the tracked Python files that are not tests."""
    return [p for p in run.checkout.tracked("*.py") if not NOT_CODE.search(p)]


def pins():
    """Return the pytest and coverage requirements this package pins."""
    return [f"{name}=={metadata.version(name)}" for name in PINNED]


def check_manifest(folder):
    """Raise StepFailedError where pyproject.toml cannot be read as one."""
    text = (folder / "pyproject.toml").read_bytes()
    try:
        declared = tomllib.loads(text.decode("utf-8"))
    except ValueError as error:
        raise StepFailedError(
            f"pyproject.toml does not parse: {error}"
        ) from error
    if "project" in declared and not isinstance(declared["project"], dict):
        raise StepFailedError("In pyproject.toml, project is not a table.")


def install(run, uv, python, *requirements):
    """Install requirements with uv into the interpreter's environment."""
    code, _ = run.call(
        *(uv, "pip", "install", "--quiet", "--python", python),
        *requirements,
    )
    if code:
        raise StepFailedError(
            "The packages the project names did not install."
        )


def virtual(run, project):
    """Return the uv environment, holding the project where it has one."""
    uv = machine.find("uv")
    scripts = "Scripts" if machine.WINDOWS else "bin"
    home = run.folder / "python"
    python = home / scripts / ("python.exe" if machine.WINDOWS else "python")
    code, _ = run.call(
        *(uv, "venv", "--quiet", "--managed-python"),
        *("--python", PYTHON, home),
    )
    if code:
        raise CannotRunError(f"uv could not make a Python {PYTHON}.")
    own = ["--editable", str(run.checkout.folder)] if project else []
    install(run, uv, python, *own, *pins())
    env = machine.with_program(python, run.env) | {"VIRTUAL_ENV": str(home)}
    return Python(str(python), [str(python)], env)


def conda_home(run):
    """Return variables that give conda a home of its own in the run's folder.

    conda makes its list of environments in the home, whatever it is told.
    The settings it reads there are copied, or named where they lie.
    """
    person, own = Path.home(), run.folder / "conda-home"
    for name in CONDARC:
        source, copy = person / name, own / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, copy)
        elif source.is_file():
            shutil.copyfile(source, copy)
    named = {"XDG_CONFIG_HOME": str(person / ".config")}
    for name in ("_netrc", ".netrc"):
        if (person / name).is_file():
            named["NETRC"] = str(person / name)
    home = "USERPROFILE" if machine.WINDOWS else "HOME"
    return named | run.env | {home: str(own)}


def conda_environment(run):
    """Return the conda environment environment.yml describes."""
    conda = machine.find("conda")
    uv = machine.find("uv")
    prefix = run.folder / "conda"
    python = prefix / ("python.exe" if machine.WINDOWS else "bin/python")
    code, _ = run.call(
        *(conda, "env", "create", "--quiet", "--yes"),
        *("--prefix", prefix, "--file", "environment.yml"),
        env=conda_home(run),
    )
    if code or not python.is_file():
        raise StepFailedError("environment.yml did not make an environment.")
    install(run, uv, python, *pins())
    start = [conda, "run", "--prefix", str(prefix), "--no-capture-output"]
    return Python(str(python), [*start, "python"], run.env)


def environment(run):
    """Make the environment the Python tests run in."""
    conda = run.has("environment.yml") and run.has("tests")
    if not conda and not run.has("tests/*.py"):
        return not_needed("no Python test is tracked under tests/")
    project = run.has("pyproject.toml")
    if project:
        check_manifest(run.checkout.folder)
    if conda:
        run.python = conda_environment(run)
        return ended(0)
    if not project and code_files(run):
        raise StepFailedError(
            "This repository has Python code and tests, and nothing at its "
            "top says what the code imports. Add a pyproject.toml or an "
            "environment.yml that lists those packages."
        )
    run.python = virtual(run, project)
    return ended(0)


def tests(run):
    """Run the Python tests, measuring coverage where there is code."""
    if run.python is None:
        return not_needed("no Python test is tracked under tests/")
    plugin = run.folder / "plugin"
    plugin.mkdir(exist_ok=True)
    source = tools.PACKAGE / "pytest_needs.py"
    shutil.copyfile(source, plugin / f"{PLUGIN}.py")
    env = run.python.env | {"PYTHONPATH": str(plugin)}
    pytest = ["pytest", "-p", PLUGIN, "--no-needs", "--strict-markers"]
    pytest.append("tests")
    if not code_files(run):
        return ended(run.call(*run.python.start, "-m", *pytest, env=env)[0])
    coverage = [run.python.path, "-m", "coverage"]
    code, _ = run.call(
        *(*run.python.start, "-m", "coverage", "run", "--source=."),
        *(f"--omit={OMIT}", "-m", *pytest),
        env=env,
    )
    if code:
        return ended(code)
    report = run.report("python.xml")
    run.reports.append(report)
    code, output = run.call(*coverage, "report", "--skip-empty", env=env)
    if "No data to report" in output:
        return ended(
            code, "The tests passed and ran none of the repository's code"
        )
    if code:
        return ended(code, "Coverage could not report; see its message")
    return ended(run.call(*coverage, "xml", "-q", "-o", report, env=env)[0])

"""The Python tests, in an environment the check makes and keeps.

An environment.yml beside a tests folder gives a conda environment made from
that file. Otherwise a pyproject.toml gives a uv virtual environment that
holds the project, and tests with no code beside them one that holds pytest
alone. An environment is made again when what declares it changes, and the
project in it is built again on every run.
"""

import re
import shutil
import subprocess
import tomllib
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from urllib.request import url2pathname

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
DECLARES = ("*.toml", "*.cfg", "*.txt", "*.in", "*setup.py", "environment.yml")
# environment.yml can install a project from a folder below the top.
MANIFESTS = ("/pyproject.toml", "/setup.cfg", "/setup.py")
FROM_FILES = re.compile(r"^(-e|\S+ @) file://(\S+)$", re.M)
PLUGIN = "standards_needs"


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


def needs_follow_the_code(folder):
    """Whether what the project needs can change with no declaring file."""
    if (folder / "setup.py").is_file():
        return True
    manifest = folder / "pyproject.toml"
    if not manifest.is_file():
        return False
    try:
        declared = tomllib.loads(manifest.read_text("utf-8"))
    except ValueError as error:
        raise StepFailedError(
            f"pyproject.toml does not parse: {error}"
        ) from error
    project = declared.get("project")
    if project is None:
        return True
    if not isinstance(project, dict):
        raise StepFailedError("In pyproject.toml, project is not a table.")
    return "dependencies" in project.get("dynamic", ())


def key(run, kind):
    """Return a key that changes when the environment must be made again."""
    checkout = run.checkout
    declaring = [
        path
        for path in checkout.tracked(*DECLARES)
        if "/" not in path or path.endswith(MANIFESTS)
    ]
    parts = [kind, PYTHON, *pins()]
    for path in declaring:
        parts += [path, (checkout.folder / path).read_bytes()]
    if needs_follow_the_code(checkout.folder):
        parts.append(checkout.commit)
    return machine.digest(*parts)


def install(run, uv, python, *requirements, start=()):
    """Install requirements with uv into the interpreter's environment."""
    code, _ = run.call(
        *(*start, uv, "pip", "install", "--quiet", "--python", python),
        *requirements,
    )
    if code:
        raise run.checkout.not_installed(
            "The packages the project names did not install."
        )


def installed_from(folder, listed):
    """Return uv's arguments for each listed package a folder's files gave.

    listed is what uv pip freeze prints: `-e file:///...` for an editable
    install, and `name @ file:///...` for a copy.
    """
    top = folder.resolve()
    arguments = []
    for kind, address in FROM_FILES.findall(listed):
        path = Path(url2pathname(address)).resolve()
        if path.is_relative_to(top):
            arguments += [*(["--editable"] if kind == "-e" else []), str(path)]
    return arguments


def make_or_renew(run, home, kind, make, uv, python, start=()):
    """Make the environment at home, or bring a kept one to this commit.

    The checkout is cleaned before each run, so what the project's build
    wrote into it is gone, and a copy in the environment is an earlier
    commit's. The project is built again and the packages it needs are kept.
    """
    wanted = key(run, kind)
    kept = machine.is_current(home, wanted)
    machine.kept(home, wanted, make)
    if not kept:
        return
    listed = subprocess.run(
        [uv, "pip", "freeze", "--quiet", "--python", str(python)],
        env=run.env,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    if listed.returncode:
        raise CannotRunError(
            f"uv could not list what {home} holds: {listed.stderr.strip()}"
        )
    own = installed_from(run.checkout.folder, listed.stdout)
    if own:
        again = ("--reinstall", "--no-deps", *own)
        install(run, uv, python, *again, start=start)


def virtual(run, project):
    """Return the uv environment, holding the project where it has one."""
    uv = machine.find("uv")
    scripts = "Scripts" if machine.WINDOWS else "bin"
    home = run.checkout.home / "python"
    python = home / scripts / ("python.exe" if machine.WINDOWS else "python")

    def make(folder):
        code, _ = run.call(
            *(uv, "venv", "--quiet", "--managed-python"),
            *("--python", PYTHON, folder),
        )
        if code:
            raise CannotRunError(f"uv could not make a Python {PYTHON}.")
        own = ["--editable", str(run.checkout.folder)] if project else []
        install(run, uv, python, *own, *pins())

    kind = "project" if project else "tests"
    make_or_renew(run, home, kind, make, uv, python)
    env = machine.with_program(python, run.env) | {"VIRTUAL_ENV": str(home)}
    return Python(str(python), [str(python)], env)


def conda_environment(run):
    """Return the conda environment environment.yml describes."""
    conda = machine.find("conda")
    uv = machine.find("uv")
    prefix = run.checkout.home / "conda"
    python = prefix / ("python.exe" if machine.WINDOWS else "bin/python")

    def make(folder):
        code, _ = run.call(
            *(conda, "env", "create", "--quiet", "--yes"),
            *("--prefix", folder, "--file", "environment.yml"),
        )
        if code or not python.is_file():
            raise run.checkout.not_installed(
                "environment.yml did not make an environment."
            )
        install(run, uv, python, *pins())

    start = [conda, "run", "--prefix", str(prefix), "--no-capture-output"]
    make_or_renew(run, prefix, "conda", make, uv, python, start)
    return Python(str(python), [*start, "python"], run.env)


def environment(run):
    """Make the environment the Python tests run in."""
    folder = run.checkout.folder
    if (folder / "environment.yml").is_file() and (folder / "tests").is_dir():
        run.python = conda_environment(run)
        return ended(0)
    if not run.has("tests/*.py"):
        return not_needed("no Python test is tracked under tests/")
    project = (folder / "pyproject.toml").is_file()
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
    plugin = run.checkout.home / "plugin"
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

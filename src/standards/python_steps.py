"""The Python tests, in an environment the run makes.

An environment.yml beside a tests folder gives a conda environment made from
that file. Otherwise a pyproject.toml gives a uv virtual environment that
holds the project and its test extra, and tests with no code beside them one
that holds pytest alone.
"""

import contextlib
import json
import re
import shutil
import tomllib
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.version import InvalidVersion, Version

from standards import machine, tools
from standards.machine import CannotRunError, StepFailedError
from standards.run import ended, not_needed

# The Python the install command in CONTRIBUTING.md names.
PYTHON = "3.13"
# The 3.x that ruff 0.17.0 lists for --target-version; a test holds the two.
RUFF_MINORS = range(7, 16)
# The operators that set an oldest version, as the design of #40 lists them.
FLOORS = {">=", ">", "~=", "==", "==="}
# The example line that the design of #40 gives.
EXAMPLE = (
    "Write the oldest Python the code runs on, such as requires-python = "
    '">=3.11".'
)
# pyproject.toml pins both, so the installed version is the pinned one.
PINNED = ("pytest", "coverage")
# Tests, and files in a folder whose name starts with a dot, are not code.
NOT_CODE = re.compile(r"(^|/)(tests/|\.)")
OMIT = "tests/*,*/tests/*,.*/*,./**/.*/*"
PLUGIN = "standards_needs"
EXTRAS = "optional-dependencies"
# uv reads it from the checkout, where every call of a run starts.
WITH_TEST = ".[test]"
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


def read_project(folder):
    """Return the project table of pyproject.toml, empty where it has none.

    Raise StepFailedError where the file cannot be read as one.
    """
    text = (folder / "pyproject.toml").read_bytes()
    try:
        declared = tomllib.loads(text.decode("utf-8"))
    except ValueError as error:
        raise StepFailedError(
            "pyproject.toml cannot be read. Correct the place this names: "
            f"{error}"
        ) from error
    project = declared["project"] if "project" in declared else {}
    if not isinstance(project, dict):
        raise StepFailedError(
            "In pyproject.toml, project has to be a section of its own. Write "
            "the line [project], and below it a line for each of its "
            'settings, such as name = "a-package".'
        )
    return project


def named_releases(specifiers):
    """Yield the release of each version the specifiers name."""
    for part in specifiers:
        # === takes any text, so not every one names a version.
        with contextlib.suppress(InvalidVersion):
            yield Version(part.version.removesuffix(".*")).release


def oldest_target(stated):
    """Return ruff's name for the oldest Python a requires-python allows.

    Raise StepFailedError where it is no range of versions, sets no oldest
    one or allows none that ruff knows.
    """
    try:
        allowed = SpecifierSet(stated) if isinstance(stated, str) else None
    except InvalidSpecifier:
        allowed = None
    if allowed is None:
        raise StepFailedError(
            "In pyproject.toml, requires-python has to be a range of versions "
            f"in quotes. {EXAMPLE}"
        )
    if not FLOORS & {part.operator for part in allowed}:
        raise StepFailedError(
            "In pyproject.toml, requires-python names no oldest Python. "
            f"{EXAMPLE}"
        )
    named = list(named_releases(allowed))
    for minor in RUFF_MINORS:
        # A series begins to be allowed at its start or beside a named release.
        patches = {0}
        for release in named:
            major, its_minor, patch = (*release, 0, 0)[:3]
            if (major, its_minor) == (3, minor):
                patches |= {patch, patch + 1}
        if any(allowed.contains(f"3.{minor}.{patch}") for patch in patches):
            return f"py3{minor}"
    raise StepFailedError(
        f'In pyproject.toml, requires-python = "{stated}" allows no Python '
        f"from 3.{RUFF_MINORS[0]} to 3.{RUFF_MINORS[-1]}. {EXAMPLE}"
    )


def ruff_target(folder, listed):
    """Return the Python version ruff is to read the project as, or None.

    listed returns the paths that match a git pattern, and None stands for
    the version of the shipped settings, where the project states none.
    Raise StepFailedError where pyproject.toml gives no version to read.
    """
    there = (folder / "pyproject.toml").is_file()
    if not there or not listed("pyproject.toml"):
        return None
    project = read_project(folder)
    if "requires-python" not in project:
        return None
    return oldest_target(project["requires-python"])


def check_manifest(folder):
    """Return the project table, and raise where its extras are no table."""
    project = read_project(folder)
    if EXTRAS in project and not isinstance(project[EXTRAS], dict):
        raise StepFailedError(
            f"In pyproject.toml, {EXTRAS} has to hold named lists of "
            f"packages. Write the line [project.{EXTRAS}], and below it a "
            'line for each list, such as test = ["a-package"].'
        )
    return project


def install(run, uv, python, own=()):
    """Install the project, where own names it, and the check's two pins."""
    code, _ = run.call(
        *(uv, "pip", "install", "--quiet", "--python", python),
        *(*own, *pins()),
    )
    if not code:
        return
    brought = " and ".join(pins()).replace("==", " ")
    if not own:
        raise StepFailedError(
            f"The check's own {brought} did not install in the project's "
            "environment. This step's lines say why. Where environment.yml "
            "asks for an old Python, ask for a newer one; where a download "
            "failed, run the check again."
        )
    also = ", those under test included," if WITH_TEST in own else ""
    raise StepFailedError(
        f"The packages that pyproject.toml lists{also} did not install "
        f"together with the check's own {brought}. This step's lines say "
        "why. Correct pyproject.toml, or run the check again where a "
        "download failed."
    )


def virtual(run, own):
    """Return the uv environment; own is what names the project to uv."""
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
    install(run, uv, python, own)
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
    install(run, uv, python)
    start = [conda, "run", "--prefix", str(prefix), "--no-capture-output"]
    return Python(str(python), [*start, "python"], run.env)


def environment(run):
    """Make the environment the Python tests run in."""
    conda = run.has("environment.yml") and run.has("tests")
    if not conda and not run.has("tests/*.py"):
        return not_needed("no Python test is tracked under tests/")
    own = []
    if run.has("pyproject.toml"):
        declared = check_manifest(run.checkout.folder)
        extra = EXTRAS in declared and "test" in declared[EXTRAS]
        own = ["--editable", WITH_TEST if extra else str(run.checkout.folder)]
    if conda:
        run.python = conda_environment(run)
        return ended(0)
    if not own and code_files(run):
        raise StepFailedError(
            "This repository has Python code and tests, and nothing at its "
            "top says what the code imports. Add a pyproject.toml or an "
            "environment.yml that lists those packages."
        )
    run.python = virtual(run, own)
    return ended(0)


def check_counts(report, code):
    """Return the plugin's counts, and raise where a test was kept from running.

    report is the file the plugin writes its counts in, and code is pytest's
    exit code. A run that failed by itself need not have written the file,
    which gives None. What it raises is StepFailedError.
    """
    try:
        counts = json.loads(report.read_text("utf-8"))
    except (FileNotFoundError, ValueError) as error:
        if code:
            return None
        raise StepFailedError(
            "No test ran. A pytest setting or a conftest.py of the project "
            "ends pytest before the tests, as --help and --markers do. Look "
            "for it in the line addopts of the pytest settings and in "
            "conftest.py, and take it out."
        ) from error
    dropped = counts["dropped"]
    if dropped:
        one = dropped == 1
        tests, them = ("1 test", "it") if one else (f"{dropped} tests", "them")
        raise StepFailedError(
            f"{tests}, named in this step's lines, did not run: a pytest "
            f"setting or a conftest.py of the project leaves {them} out, as "
            "-k, -m, --deselect, --collect-only and --fixtures do. Take that "
            f"out, or mark the {'test' if one else 'tests'} with "
            'needs("a reason").'
        )
    return counts


def tests(run):
    """Run the Python tests, measuring coverage where there is code."""
    if run.python is None:
        return not_needed("no Python test is tracked under tests/")
    plugin = run.folder / "plugin"
    plugin.mkdir(exist_ok=True)
    source = tools.PACKAGE / "pytest_needs.py"
    shutil.copyfile(source, plugin / f"{PLUGIN}.py")
    env = run.python.env | {"PYTHONPATH": str(plugin)}
    needs = run.folder / "needs.json"
    pytest = ["pytest", "-p", PLUGIN, "--no-needs", "--strict-markers"]
    pytest += [f"--needs-report={needs}", "tests"]
    measured = bool(code_files(run))
    if measured:
        measure = ["coverage", "run", "--source=.", f"--omit={OMIT}", "-m"]
        pytest = [*measure, *pytest]
    code, _ = run.call(*run.python.start, "-m", *pytest, env=env)
    counts = check_counts(needs, code)
    if code or not measured:
        return ended(code)
    coverage = [run.python.path, "-m", "coverage"]
    report = run.report("python.xml")
    run.reports.append(report)
    code, output = run.call(*coverage, "report", "--skip-empty", env=env)
    if "No data to report" in output:
        if counts["pytest_cov"]:
            return ended(
                code,
                "The project's settings turn on pytest-cov, which measures "
                "coverage in the check's place, and the check has to measure "
                "it itself. Take --cov out of the settings. You can still "
                "type it when you run the tests yourself.",
            )
        return ended(
            code, "The tests passed and ran none of the repository's code"
        )
    if code:
        return ended(
            code, "Coverage could not report. This step's lines say why."
        )
    return ended(run.call(*coverage, "xml", "-q", "-o", report, env=env)[0])

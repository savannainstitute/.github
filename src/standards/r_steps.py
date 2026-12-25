"""The R steps, on the R that rig installed and libraries of the check's own.

A repository with a DESCRIPTION is a package, one with a renv.lock restores
that lock in the check's checkout, and any other has no packages of its own.
The person's R library and R profile are never read. The check's own R tools
come from one day's snapshot of the package server, so that every computer
lints and measures with the same versions.
"""

import json
import platform
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from standards import machine, tools
from standards.machine import CannotRunError, StepFailedError
from standards.run import call, ended, not_needed

SOURCES = ("*.R", "*.r", "*.Rmd")
SERVER = "https://packagemanager.posit.co/cran"
# A day the server's transaction-dates list held when this was set.
SNAPSHOT = "2026-12-22"
TOOLS = ("lintr", "testthat", "covr", "pak", "renv")
NONE = not_needed("no R file is tracked")
ROXYGEN = re.compile(r"^(?:Config/roxygen2/version|RoxygenNote): *(\S+)", re.M)
NO_COMPILER = re.compile(r"'make' not found|Rtools|tools necessary to compile")


@dataclass(frozen=True)
class R:
    """The interpreter, the kind of repository, and the R variables."""

    path: str
    kind: str
    env: dict


def rig_answer(rig, *arguments):
    """Return what rig prints as JSON, or raise CannotRunError."""
    result = subprocess.run(
        [rig, *arguments, "--json"],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    try:
        answer = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise CannotRunError(
            f"rig {' '.join(arguments)} did not answer: "
            + result.stderr.strip()
        ) from error
    # A rig that fails answers an object that holds its error.
    if result.returncode:
        raise CannotRunError(
            f"rig {' '.join(arguments)} failed: {json.dumps(answer)}"
        )
    return answer


def release(rig):
    """Return the version of R that is the release, which rig asks for."""
    try:
        return rig_answer(rig, "resolve", "release")[0]["version"]
    except CannotRunError as error:
        raise CannotRunError(
            f"rig could not ask which R is the release. {error}"
        ) from error


def kind_of(folder):
    """Return package, renv or plain."""
    if (folder / "DESCRIPTION").is_file():
        return "package"
    return "renv" if (folder / "renv.lock").is_file() else "plain"


def locked_version(folder):
    """Return the version of R that renv.lock records."""
    try:
        lock = json.loads((folder / "renv.lock").read_text("utf-8"))
        return lock["R"]["Version"]
    except (ValueError, KeyError, TypeError) as error:
        raise StepFailedError(
            "renv.lock does not parse, or names no version of R. Run "
            "renv::snapshot() and commit what it writes."
        ) from error


def rscript(version, listed):
    """Return the Rscript of an installed version, or raise CannotRunError."""
    for entry in listed:
        if entry["version"] == version:
            beside = Path(entry["binary"]).parent
            for folder in (beside, beside / "bin"):
                for name in ("Rscript.exe", "Rscript"):
                    if (folder / name).is_file():
                        return str(folder / name)
    raise CannotRunError(
        f"R {version} is not installed. Run: rig add {version}"
    )


def server(day):
    """Return the address packages come from, with binaries on Linux."""
    if platform.system() == "Linux":
        release = platform.freedesktop_os_release().get("VERSION_CODENAME")
        if release:
            return f"{SERVER}/__linux__/{release}/{day}"
    return f"{SERVER}/{day}"


def script(name):
    """Return the path of one of the R scripts this package ships."""
    return str(tools.PACKAGE / "r" / name)


def variables(run, *libraries):
    """Return the environment R runs in, less the person's own files."""
    nobody = run.data / "r" / "home"
    nobody.mkdir(parents=True, exist_ok=True)
    kept = run.env | {
        # R reads ~/.Rprofile and ~/.Renviron from R_USER on Windows.
        "HOME": str(nobody),
        "R_USER": str(nobody),
        "R_LIBS_USER": str(nobody / "no-library"),
        "R_LIBS_SITE": str(nobody / "no-library"),
        "R_USER_CACHE_DIR": str(run.data / "r" / "cache"),
        "RENV_PATHS_ROOT": str(run.data / "r" / "renv"),
        "STANDARDS_NO_NEEDS": "true",
    }
    if libraries:
        separator = ";" if machine.WINDOWS else ":"
        kept["R_LIBS"] = separator.join(str(path) for path in libraries)
    return kept


def why_not(output, windows):
    """Return what to do about an install that failed with this output."""
    if windows and NO_COMPILER.search(output):
        return (
            "An R package has to be compiled and no compiler was found. "
            "Run: rig add rtools"
        )
    return "The R packages did not install; see above."


def install(checkout, folder, path, env, name, *arguments):
    """Run one install script in the folder, or raise what failing there is."""
    code, output = call([path, script(name), *arguments], folder, env)
    if code:
        raise checkout.not_installed(why_not(output, machine.WINDOWS))


def tools_library(run, path, version):
    """Return the library of lintr, testthat and covr, made on first need."""
    key = machine.digest(version, SNAPSHOT, *TOOLS)

    def make(folder):
        folder.mkdir(parents=True)
        address = server(SNAPSHOT)
        env = variables(run, folder)
        # In the checkout a .Rprofile that starts renv would install into it.
        install(
            *(run.checkout, folder, path, env),
            *("install_tools.R", ".", address, *TOOLS),
        )

    folder = run.data / "r" / f"{version}-{SNAPSHOT}"
    return machine.kept(folder, key, make)


def package_library(run, path, version, shared):
    """Return the library of what DESCRIPTION declares, and the package."""
    folder = run.checkout.folder
    # A package may declare another encoding; the two fields read are ASCII.
    description = (folder / "DESCRIPTION").read_text("utf-8", "replace")
    roxygen = ROXYGEN.search(description)
    if roxygen is None:
        raise StepFailedError(
            "DESCRIPTION records no roxygen2 version. Run "
            "roxygen2::roxygenise() and commit what it writes."
        )

    def make(library):
        library.mkdir(parents=True)
        install(
            *(run.checkout, library, path, variables(run, library, shared)),
            *("install_package.R", folder, library, server("latest")),
            roxygen[1],
        )

    key = machine.digest(version, description)
    library = machine.kept(run.checkout.home / "r-library", key, make)
    code, _ = run.call(
        *(path, "-e", "tools::Rcmd(commandArgs(TRUE))", "INSTALL"),
        *("--no-test-load", f"--library={library}", "."),
        env=variables(run, library, shared),
    )
    if code:
        raise StepFailedError("The package itself did not install; see above.")
    return library


def packages(run):
    """Find R, and install the packages the check and the repository use."""
    if not run.has(*SOURCES):
        return NONE
    folder = run.checkout.folder
    kind = kind_of(folder)
    version = locked_version(folder) if kind == "renv" else None
    rig = machine.find("rig")
    if version is None:
        version = release(rig)
    path = rscript(version, rig_answer(rig, "list"))
    print(f"R {version}, for a repository of the kind {kind}")
    shared = tools_library(run, path, version)
    own = {"STANDARDS_R_LIB": str(shared)}
    if kind == "package":
        library = package_library(run, path, version, shared)
        env = variables(run, library, shared)
    elif kind == "renv":
        env = variables(run) | own
        install(run.checkout, folder, path, env, "restore_lock.R", shared)
    else:
        env = variables(run, shared)
    run.r = R(path, kind, env | own)
    return ended(0)


def start(run, name, *arguments):
    """Run one of the shipped R scripts on the checkout."""
    code, _ = run.call(
        run.r.path, script(name), ".", *arguments, env=run.r.env
    )
    return ended(code)


def lint(run):
    """Lint with the organization's linter list."""
    return NONE if run.r is None else start(run, "run_lintr.R")


def has_tests(run):
    """Whether the repository has a testthat folder."""
    return (run.checkout.folder / "tests" / "testthat").is_dir()


def tests(run):
    """Run the tests under tests/testthat/."""
    if run.r is None:
        return NONE
    if not has_tests(run):
        return not_needed("there is no tests/testthat folder")
    return start(run, "run_tests.R")


def coverage(run):
    """Measure what the tests cover of R/."""
    if run.r is None:
        return NONE
    if not has_tests(run):
        return not_needed("there is no tests/testthat folder")
    code_folder = run.checkout.folder / "R"
    if run.r.kind != "package" and not any(code_folder.glob("*.[Rr]")):
        return not_needed("no R file is under R/")
    report = run.report("r.xml")
    run.reports.append(report)
    return start(run, "run_coverage.R", report)


def help_pages(run):
    """Compare a package's help pages with what its code generates."""
    if run.r is None or run.r.kind != "package":
        return not_needed("no DESCRIPTION is at the top")
    return start(run, "roxygen_drift.R")

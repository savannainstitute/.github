"""The R steps, on the R that rig installed and libraries of the run's own.

A repository with a DESCRIPTION is a package, one with a renv.lock restores
that lock, and any other has no packages of its own. The person's R library
and R profile are never read. The check's own R tools come from one day's
snapshot of the package server, so that every computer lints and measures
with the same versions.
"""

import json
import os
import platform
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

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
# Source: the design's list of CRAN's own, cloud, RStudio and country hosts.
CRAN = re.compile(
    r"(?:cloud|cran|cran\.[a-z]{2})\.r-project\.org|cran\.rstudio\.com"
)
# Debian Policy 5.6.1's names, less a last "-", which apt-get takes as remove.
DEBIAN_NAME = re.compile(r"[a-z0-9][a-z0-9+.-]*[a-z0-9+.]")


@dataclass(frozen=True)
class R:
    """The interpreter, the kind of repository, and the R variables."""

    path: str
    kind: str
    env: dict


@dataclass(frozen=True)
class Linux:
    """A Linux computer: its release's codename, and whether this is root."""

    codename: str | None
    root: bool


def this_linux():
    """Return this computer as a Linux, or None where it is not one."""
    if platform.system() != "Linux":
        return None
    codename = platform.freedesktop_os_release().get("VERSION_CODENAME")
    return Linux(codename, os.geteuid() == 0)


def rig_variables(run):
    """Return the variables that keep rig's log and cache in the run's folder.

    On Linux it reads XDG_CACHE_HOME, and on Windows RIG_CACHE_DIR.
    """
    own = str(run.folder / "rig")
    return machine.environment(XDG_CACHE_HOME=own, RIG_CACHE_DIR=own)


def rig_answer(rig, env, *arguments):
    """Return what rig prints as JSON, or raise CannotRunError."""
    result = subprocess.run(
        [rig, *arguments, "--json"],
        env=env,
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


def release(rig, env):
    """Return the version of R that is the release, which rig asks for."""
    try:
        return rig_answer(rig, env, "resolve", "release")[0]["version"]
    except CannotRunError as error:
        raise CannotRunError(
            f"rig could not ask which R is the release. {error}"
        ) from error


def kind_of(checkout):
    """Return package, renv or plain."""
    if checkout.tracked("DESCRIPTION"):
        return "package"
    return "renv" if checkout.tracked("renv.lock") else "plain"


def locked_version(folder):
    """Return the version of R that renv.lock records."""
    try:
        lock = json.loads((folder / "renv.lock").read_text("utf-8"))
        return lock["R"]["Version"]
    except (ValueError, KeyError, TypeError) as error:
        raise StepFailedError(
            "renv.lock cannot be read, or names no version of R. Run "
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


def installed_versions(rig, env, version, install):
    """Return the R rig lists; with install, this version is added first."""
    listed = rig_answer(rig, env, "list")
    if not install or version in [entry["version"] for entry in listed]:
        return listed
    # rig puts R where this computer keeps it; its own pak would go to the home.
    code, _ = call([rig, "add", version, "--without-pak"], Path.cwd(), env)
    if code:
        raise CannotRunError(
            f"rig could not install R {version}. This step's lines say why."
        )
    return rig_answer(rig, env, "list")


def server(day, linux):
    """Return the address packages come from, with binaries on Linux."""
    if linux and linux.codename:
        return f"{SERVER}/__linux__/{linux.codename}/{day}"
    return f"{SERVER}/{day}"


def script(name):
    """Return the path of one of the R scripts this package ships."""
    return str(tools.PACKAGE / "r" / name)


def variables(run, *libraries):
    """Return the environment R runs in, less the person's own files."""
    own = run.folder / "r"
    nobody = own / "home"
    nobody.mkdir(parents=True, exist_ok=True)
    given = run.env | {
        # R reads ~/.Rprofile and ~/.Renviron from R_USER on Windows.
        "HOME": str(nobody),
        "R_USER": str(nobody),
        "R_LIBS_USER": str(nobody / "no-library"),
        "R_LIBS_SITE": str(nobody / "no-library"),
        "R_USER_CACHE_DIR": str(own / "cache"),
        "RENV_PATHS_ROOT": str(own / "renv"),
        # A project library in the folder would link to the root above.
        "RENV_PATHS_LIBRARY": str(own / "project"),
        "STANDARDS_NO_NEEDS": "true",
    }
    # pak installs system packages wherever it has root, unless told not to.
    if not run.install_r:
        given["PKG_SYSREQS"] = "false"
    if libraries:
        separator = ";" if machine.WINDOWS else ":"
        given["R_LIBS"] = separator.join(str(path) for path in libraries)
    return given


def why_not(output, windows):
    """Return what to do about an install that failed with this output."""
    if windows and NO_COMPILER.search(output):
        return (
            "An R package has to be compiled and no compiler was found. "
            "Run: rig add rtools"
        )
    return "The R packages did not install. This step's lines say why."


def install(folder, path, env, name, *arguments):
    """Run one install script in the folder, or raise StepFailedError."""
    code, output = call([path, script(name), *arguments], folder, env)
    if code:
        raise StepFailedError(why_not(output, machine.WINDOWS))


def tools_library(run, path):
    """Make and return the library of lintr, testthat and covr."""
    library = run.folder / "r" / "tools"
    library.mkdir(parents=True)
    # In the checkout a .Rprofile that starts renv would install into it.
    install(
        *(library, path, variables(run, library), "install_tools.R"),
        *(".", server(SNAPSHOT, this_linux()), *TOOLS),
    )
    return library


def package_library(run, path, shared):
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
    library = run.folder / "r" / "package"
    library.mkdir(parents=True)
    env = variables(run, library, shared)
    install(
        *(library, path, env, "install_package.R"),
        *(folder, library, server("latest", this_linux()), roxygen[1]),
    )
    code, _ = run.call(
        *(path, "-e", "tools::Rcmd(commandArgs(TRUE))", "INSTALL"),
        *("--no-test-load", f"--library={library}", "."),
        env=env,
    )
    if code:
        raise StepFailedError(
            "The package itself did not install. This step's lines say why."
        )
    return library


def restore_addresses(repositories, ready):
    """Return the name and address of each repository, in turns, or nothing.

    repositories is what renv.lock holds under R.Repositories. An address of
    CRAN's own is replaced by ready. Nothing is returned where none is, or
    where repositories is not a list of entries that each hold a Name and a
    URL as text, with an address that parses.
    """
    if not isinstance(repositories, list):
        return []
    found, replaced = [], False
    for entry in repositories:
        if not isinstance(entry, dict):
            return []
        name, url = entry.get("Name"), entry.get("URL")
        if not (isinstance(name, str) and isinstance(url, str)):
            return []
        try:
            host = urlsplit(url).hostname or ""
        except ValueError:
            return []
        own = CRAN.fullmatch(host) is not None
        found += [name, ready if own else url]
        replaced = replaced or own
    return found if replaced else []


def not_installed(names, why=""):
    """Return the error of system packages that did not install."""
    if why:
        print(why)
    return CannotRunError(
        f"The system packages did not install: {', '.join(names)}. "
        "This step's lines say why."
    )


def apt_install(apt, names, folder, env, root):
    """Install with apt-get those of the names that dpkg does not hold."""
    for name in names:
        if not DEBIAN_NAME.fullmatch(name):
            raise CannotRunError(
                f"renv named {name!r}, which is no name of a Debian package, "
                "so the check installed no system package. Tell whoever "
                "keeps the check."
            )
    if not names:
        return
    query = shutil.which("dpkg-query", path=env["PATH"])
    listed = subprocess.run(
        [query, "-W", "-f", r"${db:Status-Status} ${Package}\n"],
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if listed.returncode:
        raise not_installed(names, listed.stderr.strip())
    held = set(listed.stdout.splitlines())
    missing = [name for name in names if f"installed {name}" not in held]
    if not missing:
        return
    if root:
        before, env = [], env | {"DEBIAN_FRONTEND": "noninteractive"}
    else:
        sudo = shutil.which("sudo", path=env["PATH"])
        if sudo is None:
            raise not_installed(missing, "sudo is not on the PATH.")
        # sudo may not pass the caller's variables on, so env sets this one.
        before = [sudo, "-n", "env", "DEBIAN_FRONTEND=noninteractive"]
    install_words = ["install", "-y", "--no-install-recommends", *missing]
    for words in (["update"], install_words):
        code, _ = call([*before, apt, *words], folder, env)
        if code:
            raise not_installed(missing)


def system_packages(run, path, shared, linux):
    """Install the system packages renv.lock's packages need, where allowed.

    It takes --install-r, Linux and apt-get; otherwise renv is not asked.
    """
    apt = shutil.which("apt-get", path=run.env["PATH"])
    if not (run.install_r and linux and apt):
        return
    own = run.folder / "r" / "system"
    own.mkdir()
    found = own / "names.txt"
    # Started outside the checkout, R reads no .Rprofile of the project.
    code, _ = call(
        [
            path,
            script("system_packages.R"),
            shared,
            run.checkout.folder,
            found,
        ],
        own,
        variables(run, shared),
    )
    if code:
        raise CannotRunError(
            "The check could not ask which system packages the R packages "
            "need. This step's lines say why."
        )
    names = found.read_text("utf-8").splitlines()
    apt_install(apt, names, own, run.env, linux.root)


def restore_library(run, path, shared, env, linux):
    """Restore renv.lock into the run's library, system packages first."""
    system_packages(run, path, shared, linux)
    folder = run.checkout.folder
    addresses = []
    # No other computer has ready-built packages to name an address for.
    if linux and linux.codename:
        lock = json.loads((folder / "renv.lock").read_text("utf-8"))
        held = lock["R"].get("Repositories")
        addresses = restore_addresses(held, server("latest", linux))
    install(folder, path, env, "restore_lock.R", shared, *addresses)


def packages(run):
    """Find R, and install the packages the check and the repository use."""
    if not run.has(*SOURCES):
        return NONE
    folder = run.checkout.folder
    kind = kind_of(run.checkout)
    version = locked_version(folder) if kind == "renv" else None
    rig = machine.find("rig")
    env = rig_variables(run)
    if version is None:
        version = release(rig, env)
        if kind == "renv":
            run.notes.append(
                "renv.lock records no version of R, so the check took "
                f"R {version}, the release."
            )
    listed = installed_versions(rig, env, version, run.install_r)
    path = rscript(version, listed)
    print(f"R {version}, for a repository of the kind {kind}")
    shared = tools_library(run, path)
    own = {"STANDARDS_R_LIB": str(shared)}
    if kind == "package":
        library = package_library(run, path, shared)
        env = variables(run, library, shared)
    elif kind == "renv":
        env = variables(run) | own
        restore_library(run, path, shared, env, this_linux())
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
    return run.has("tests/testthat")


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
    if run.r.kind != "package" and not run.has(":(glob)R/*.[Rr]"):
        return not_needed("no R file is under R/")
    report = run.report("r.xml")
    run.reports.append(report)
    return start(run, "run_coverage.R", report)


def help_pages(run):
    """Compare a package's help pages with what its code generates."""
    if run.r is None or run.r.kind != "package":
        return not_needed("no DESCRIPTION is at the top")
    return start(run, "roxygen_drift.R")

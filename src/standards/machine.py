"""The computer the check runs on: its programs, and a run's own folder.

A program is found by its place in the command's own environment or on the
PATH; one that is missing raises CannotRunError with the line that installs
it. gitleaks and hadolint are downloaded into the run's folder and checked
against the SHA-256 held here. That folder is temporary, and it takes what
every other program of a run downloads too.
"""

import contextlib
import functools
import hashlib
import http.client
import io
import os
import platform
import shutil
import subprocess
import sysconfig
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

# Each release's own checksums file gives the values below.
GITLEAKS = "8.30.1"
HADOLINT = "2.15.1"
GITHUB = "https://github.com"
DOWNLOADS = {
    "gitleaks": {
        "Windows x64": (
            f"{GITHUB}/gitleaks/gitleaks/releases/download/v{GITLEAKS}/"
            f"gitleaks_{GITLEAKS}_windows_x64.zip",
            "d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e",
        ),
        "Linux x64": (
            f"{GITHUB}/gitleaks/gitleaks/releases/download/v{GITLEAKS}/"
            f"gitleaks_{GITLEAKS}_linux_x64.tar.gz",
            "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb",
        ),
        "macOS x64": (
            f"{GITHUB}/gitleaks/gitleaks/releases/download/v{GITLEAKS}/"
            f"gitleaks_{GITLEAKS}_darwin_x64.tar.gz",
            "dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709",
        ),
        "macOS arm64": (
            f"{GITHUB}/gitleaks/gitleaks/releases/download/v{GITLEAKS}/"
            f"gitleaks_{GITLEAKS}_darwin_arm64.tar.gz",
            "b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5",
        ),
    },
    "hadolint": {
        "Windows x64": (
            f"{GITHUB}/hadolint/hadolint/releases/download/v{HADOLINT}/"
            "hadolint-windows-x86_64.exe",
            "01d927294962b5387f9ead4f18679158452be4f17c765ad0bdffe5264b9c7b0a",
        ),
        "Linux x64": (
            f"{GITHUB}/hadolint/hadolint/releases/download/v{HADOLINT}/"
            "hadolint-linux-x86_64",
            "c7187db94eeeeca956519a6af171adc31453941a1e777961f6e680f697c8c507",
        ),
        "macOS x64": (
            f"{GITHUB}/hadolint/hadolint/releases/download/v{HADOLINT}/"
            "hadolint-macos-x86_64",
            "ffe9bb18b23d5ed1eae50237aecdbb523d016e96da0bd4e7aa432040acfc3fde",
        ),
        "macOS arm64": (
            f"{GITHUB}/hadolint/hadolint/releases/download/v{HADOLINT}/"
            "hadolint-macos-arm64",
            "5c09f3213f8e40406abe048233d985eebef336d4a6a20021be47fadb6cf480a2",
        ),
    },
}
SYSTEMS = {"Windows": "Windows", "Linux": "Linux", "Darwin": "macOS"}
MACHINES = {
    "AMD64": "x64",
    "x86_64": "x64",
    "ARM64": "arm64",
    "arm64": "arm64",
    "aarch64": "arm64",
}
WINDOWS = os.name == "nt"
INSTALL = {
    "node": "winget install --id OpenJS.NodeJS.24"
    if WINDOWS
    else "install Node 24 from https://nodejs.org",
    "rig": "winget install --id Posit.rig"
    if WINDOWS
    else "install rig from https://github.com/r-lib/rig",
    "uv": "winget install --id astral-sh.uv"
    if WINDOWS
    else "curl -LsSf https://astral.sh/uv/install.sh | sh",
    "conda": "winget install --id CondaForge.Miniforge3"
    if WINDOWS
    else "install Miniforge from https://conda-forge.org/download",
    "git-lfs": "winget install --id GitHub.GitLFS"
    if WINDOWS
    else "install Git LFS from https://git-lfs.com",
}
# Variables of the person's shell that would change what a tool reads.
PERSONAL = (
    "CONDA_DEFAULT_ENV",
    "CONDA_PREFIX",
    "CONDA_PROMPT_MODIFIER",
    "CONDA_SHLVL",
    "COVERAGE_",
    "ESLINT_",
    "GITLEAKS_",
    "NODE_OPTIONS",
    "NODE_PATH",
    "PYTEST_",
    "PYTHON",
    "RENV_",
    "RUFF_",
    "RUMDL_",
    "R_",
    "VIRTUAL_ENV",
    "VITEST",
    "YAMLLINT_",
)
# Seconds a download waits for a silent server: pip's default for --timeout.
STALL = 15


class CannotRunError(Exception):
    """A step cannot start; the message says what to do."""


class StepFailedError(Exception):
    """The repository's own files stop a step; the message says how."""


@contextlib.contextmanager
def run_folder():
    """Give a new temporary folder, and remove it at the end."""
    with tempfile.TemporaryDirectory(
        prefix="standards-", ignore_cleanup_errors=True
    ) as name:
        # A short Windows name or a link here would not match a tool's paths.
        yield Path(name).resolve()
    if Path(name).exists():
        print(f"{name} could not be removed whole. Remove it by hand.")


def contained(folder):
    """Return the variables that keep in a folder what programs download."""
    temporary = folder / "tmp"
    temporary.mkdir(parents=True)
    places = {
        "UV_CACHE_DIR": "uv",
        "UV_PYTHON_INSTALL_DIR": "uv-python",
        # npm reads its variables in any case, and Windows holds upper case.
        "NPM_CONFIG_CACHE": "npm",
        "PIP_CACHE_DIR": "pip",
        "CONDA_PKGS_DIRS": "conda-packages",
    }
    return {
        **{name: str(temporary) for name in ("TMPDIR", "TEMP", "TMP")},
        **{name: str(folder / place) for name, place in places.items()},
        # conda lists an environment in the person's home unless told not to.
        "CONDA_REGISTER_ENVS": "false",
        # With any other number conda keeps the channels' notices in the home.
        "CONDA_NUMBER_CHANNEL_NOTICES": "0",
    }


@functools.cache
def git_variables():
    """Return the variables git sets for the repository it runs a hook in."""
    return subprocess.run(
        ["git", "rev-parse", "--local-env-vars"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()


def environment(**variables):
    """Return this process's variables less the personal ones, plus these."""
    shared = {
        name: value
        for name, value in os.environ.items()
        if name not in git_variables() and not name.startswith(PERSONAL)
    }
    return shared | variables


def with_program(path, env):
    """Return env with the program's folder first on the PATH."""
    return env | {"PATH": f"{Path(path).parent}{os.pathsep}{env['PATH']}"}


def own_program(name):
    """Return the path of a program in the command's own environment."""
    suffix = ".exe" if WINDOWS else ""
    path = Path(sysconfig.get_path("scripts")) / f"{name}{suffix}"
    if not path.is_file():
        raise CannotRunError(
            f"{path} is missing; install the standards command again."
        )
    return str(path)


def find(name, search=None):
    """Return the path of a program on the PATH, or raise CannotRunError.

    search is a PATH to read in place of this process's own.
    """
    found = shutil.which(name, path=search)
    if found is None:
        raise CannotRunError(
            f"{name} is not on the PATH. Run: {INSTALL[name]}"
        )
    return found


def served():
    """Return this machine as DOWNLOADS names it, or raise CannotRunError."""
    system, machine = platform.system(), platform.machine()
    name = f"{SYSTEMS.get(system)} {MACHINES.get(machine)}"
    if name not in DOWNLOADS["gitleaks"]:
        raise CannotRunError(
            f"The check has no gitleaks or hadolint for {system} {machine}; "
            f"it serves {', '.join(DOWNLOADS['gitleaks'])}."
        )
    return name


def fetch(url, stall=STALL):
    """Return the bytes at the address; stop when nothing comes for stall."""
    try:
        with urllib.request.urlopen(url, timeout=stall) as response:
            return response.read()
    except (OSError, http.client.HTTPException) as error:
        if isinstance(getattr(error, "reason", error), TimeoutError):
            raise CannotRunError(
                f"{url} sent nothing for {stall} seconds. Check the network "
                "and run the check again."
            ) from error
        raise CannotRunError(
            f"{url} could not be downloaded: {error}"
        ) from error


def member(content, address, name):
    """Return the program inside a downloaded archive, or the file itself."""
    if address.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return archive.read(f"{name}.exe")
    if address.endswith(".tar.gz"):
        with tarfile.open(fileobj=io.BytesIO(content)) as archive:
            return archive.extractfile(name).read()
    return content


def downloaded(name, folder, read=fetch):
    """Download gitleaks or hadolint into the folder and return its path."""
    url, expected = DOWNLOADS[name][served()]
    content = read(url)
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        raise CannotRunError(
            f"{url} has SHA-256 {actual}, and the check expects "
            f"{expected}. It was not run."
        )
    path = folder / "programs" / f"{name}{'.exe' if WINDOWS else ''}"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(member(content, url, name))
    path.chmod(0o755)
    return str(path)

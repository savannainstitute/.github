"""R comes from rig, at the version the repository's kind asks for."""

import json
import os
import shutil
from pathlib import Path

import pytest
from conftest import stand_in

from standards import checkout, r_steps
from standards.machine import CannotRunError, StepFailedError
from standards.run import Run

# The summary prints a message above the step's lines and again below them.
LINES = "This step's lines say why."


@pytest.mark.parametrize(
    ("names", "kind"),
    [
        (["DESCRIPTION", "renv.lock"], "package"),
        (["renv.lock"], "renv"),
        ([], "plain"),
    ],
)
def test_the_kind_is_read_from_the_tracked_file_at_the_top(
    repository, names, kind
):
    repository.commit({"sub/DESCRIPTION": "", **dict.fromkeys(names, "")})
    repository.write({"DESCRIPTION": "", "renv.lock": ""})
    made = checkout.at(repository.folder, None)
    assert r_steps.kind_of(made) == kind


def test_a_lock_file_names_the_version_of_r(tmp_path):
    lock = {"R": {"Version": "4.5.2"}, "Packages": {}}
    (tmp_path / "renv.lock").write_text(json.dumps(lock))
    assert r_steps.locked_version(tmp_path) == "4.5.2"


@pytest.mark.parametrize("text", ['{"R": {', "{}", "[]", '{"R": 4}'])
def test_a_lock_file_that_names_no_version_fails_by_name(tmp_path, text):
    (tmp_path / "renv.lock").write_text(text)
    with pytest.raises(StepFailedError, match="renv.lock"):
        r_steps.locked_version(tmp_path)


def installed(tmp_path, version):
    """Return rig's entry for an R whose Rscript is in a planted folder."""
    folder = tmp_path / version / "bin"
    folder.mkdir(parents=True)
    (folder / "Rscript").write_text("")
    return {"version": version, "binary": str(folder / "R")}


def test_the_r_of_that_version_is_chosen_among_those_installed(tmp_path):
    listed = [installed(tmp_path, v) for v in ("4.4.3", "4.5.2")]
    chosen = r_steps.rscript("4.5.2", listed)
    assert chosen == str(tmp_path / "4.5.2" / "bin" / "Rscript")


def test_another_version_does_not_stand_in(tmp_path):
    listed = [installed(tmp_path, "4.5.1")]
    with pytest.raises(CannotRunError, match="Run: rig add 4.5.2$"):
        r_steps.rscript("4.5.2", listed)


def test_a_release_rig_cannot_ask_for_is_named_and_none_is_guessed(
    repository, standards, tmp_path
):
    """With no network rig answers an object that holds an error."""
    answer = {"causes": [], "error": "Cannot download JSON"}
    code = f"print({json.dumps(json.dumps(answer))})\nraise SystemExit(1)\n"
    repository.commit(
        {
            "README.md": "# Planted\n\nPlanted.\n",
            "a.R": "values <- c(1, 2)\n",
            "tests/testthat/test-a.R": 'test_that("two ones are two", {\n'
            "  expect_identical(1 + 1, 2)\n})\n",
        }
    )
    path = stand_in(tmp_path / "programs", "rig", code)
    result = standards(repository, "check", "--whole", PATH=path)
    named = "could not run: rig could not ask which R is the release."
    assert named in result.stdout, result.stdout
    assert "Cannot download JSON" in result.stdout
    assert "== Summary" in result.stdout
    assert result.returncode == 2


# It holds R 4.6.1 and each version it adds, and it cannot add 9.9.9.
RIG = """
import json, os, sys
from pathlib import Path

here = Path(__file__).parent
asked = sys.argv[1:]
with open(here / "asked.txt", "a") as log:
    print(*asked, file=log)
for name in ("XDG_CACHE_HOME", "RIG_CACHE_DIR"):
    with open(here / f"{name}.txt", "a") as log:
        print(os.environ.get(name), file=log)
if asked[0] == "add":
    print("adding", asked[1])
    if asked[1] == "9.9.9":
        raise SystemExit(1)
    folder = here / "R" / asked[1] / "bin"
    folder.mkdir(parents=True)
    (folder / "Rscript").write_text("")
if asked[0] == "resolve":
    print(json.dumps([{"version": "4.6.2"}]))
if asked[0] == "list":
    held = ["4.6.1", *(path.name for path in here.glob("R/*"))]
    print(json.dumps([
        {"version": name, "binary": str(here / "R" / name / "bin" / "R")}
        for name in held
    ]))
"""


@pytest.fixture
def check_with_rig(repository, standards, tmp_path):
    """Return a function that checks an R repository with the stand-in rig.

    It returns what the run printed and what rig was asked to add.
    """
    folder = tmp_path / "programs"
    path = stand_in(folder, "rig", RIG)

    def check(version, *flags):
        lock = json.dumps({"R": {"Version": version}, "Packages": {}})
        files = {"README.md": "# Planted\n\nPlanted.\n", "a.R": "x <- 1\n"}
        if version != "4.6.2":
            files["renv.lock"] = f"{lock}\n"
        repository.commit(files)
        result = standards(repository, "check", "--whole", *flags, PATH=path)
        asked = (folder / "asked.txt").read_text().splitlines()
        return result.stdout, [line for line in asked if "add" in line]

    return check


@pytest.mark.parametrize(
    "version", ["4.6.2", "4.5.3"], ids=["release", "lock"]
)
def test_the_r_picked_is_installed_where_rig_lacks_it(check_with_rig, version):
    """The stand-in's Rscript is empty, so the step stops after it is found."""
    printed, added = check_with_rig(version, "--install-r")
    assert added == [f"add {version} --without-pak"], printed
    assert f"adding {version}" in printed
    assert f"R {version}, for a repository of the kind" in printed
    assert "records no version of R" not in printed


def test_a_lock_file_that_records_no_version_is_said_in_the_summary(
    check_with_rig,
):
    """The line is there though the release it names is not installed."""
    printed, added = check_with_rig(None)
    assert added == []
    assert "Run: rig add 4.6.2" in printed
    summary = printed[printed.index("== Summary") :]
    said = "renv.lock records no version of R, so the check took R 4.6.2, "
    assert f"{said}the release.\n" in summary, printed


def test_no_r_is_installed_without_the_flag(check_with_rig):
    printed, added = check_with_rig("4.5.3")
    assert added == []
    assert "Run: rig add 4.5.3" in printed


def test_an_r_rig_holds_is_not_installed_again(check_with_rig):
    printed, added = check_with_rig("4.6.1", "--install-r")
    assert added == [], printed


def test_an_r_rig_cannot_install_leaves_the_step_not_run(check_with_rig):
    printed, added = check_with_rig("9.9.9", "--install-r")
    assert added == ["add 9.9.9 --without-pak"]
    said = f"could not run: rig could not install R 9.9.9. {LINES}"
    assert said in printed


def test_rig_keeps_its_log_in_the_runs_folder(check_with_rig, tmp_path):
    """On Linux it reads the first name, and on Windows the second."""
    printed, _ = check_with_rig("4.6.2", "--install-r")
    programs = tmp_path / "programs"
    asked = (programs / "asked.txt").read_text().splitlines()
    assert [line.split()[0] for line in asked] == [
        *("resolve", "list", "add", "list")
    ], printed
    for name in ("XDG_CACHE_HOME", "RIG_CACHE_DIR"):
        given = (programs / f"{name}.txt").read_text().splitlines()
        assert len(given) == 4
        assert len(set(given)) == 1
        place = Path(given[0])
        assert place.parent.name.startswith("standards-"), given
        assert not place.exists()


def test_packages_that_do_not_install_fail_the_step(tmp_path):
    path = stand_in(tmp_path / "programs", "Rscript", "raise SystemExit(1)\n")
    program = shutil.which("Rscript", path=path)
    with pytest.raises(StepFailedError, match=f"did not install. {LINES}"):
        r_steps.install(tmp_path, program, dict(os.environ), "restore_lock.R")


def test_a_package_that_does_not_install_itself_fails_the_step(
    repository, tmp_path
):
    """The stand-in installs what the package lists, and not the package."""
    code = 'import sys\n\nraise SystemExit("INSTALL" in sys.argv)\n'
    path = stand_in(tmp_path / "programs", "Rscript", code)
    program = shutil.which("Rscript", path=path)
    text = "Package: planted\nRoxygenNote: 7.3.2\n"
    repository.commit({"DESCRIPTION": text})
    run = Run(checkout.at(repository.folder, None), tmp_path / "run")
    with pytest.raises(StepFailedError, match=f"itself did not .*{LINES}"):
        r_steps.package_library(run, program, tmp_path)


@pytest.mark.parametrize(
    "line",
    ["Config/roxygen2/version: 8.1.1", "RoxygenNote: 7.3.2"],
)
def test_the_roxygen2_version_is_read_from_either_field(line):
    text = f"Package: planted\n{line}\nEncoding: UTF-8\n"
    assert r_steps.ROXYGEN.search(text)[1] == line.split(": ")[1]


@pytest.mark.parametrize(
    ("output", "windows", "named"),
    [
        ("Error: 'make' not found", True, True),
        ("Error: 'make' not found", False, False),
        ("Error: cannot open URL", True, False),
    ],
)
def test_a_missing_compiler_on_windows_names_rtools(output, windows, named):
    message = r_steps.why_not(output, windows)
    assert ("Run: rig add rtools" in message) is named


SERVER = "https://packagemanager.posit.co/cran/latest"
NEEDS_R = pytest.mark.needs("R 4.6.1 through rig, and Posit's package server")


def lock_file(**packages):
    """Return the text of a renv.lock on R 4.6.1 with these packages."""
    lock = {
        "R": {
            "Version": "4.6.1",
            "Repositories": [{"Name": "CRAN", "URL": SERVER}],
        },
        "Packages": packages,
    }
    return json.dumps(lock, indent=2) + "\n"


@NEEDS_R
def test_a_restore_that_fails_stops_the_r_steps_after_it(
    repository, standards
):
    """The lock file names a package that CRAN never held."""
    absent = {
        "Package": "nosuchpackageatall",
        "Version": "9.9.9",
        "Source": "Repository",
        "Repository": "CRAN",
    }
    repository.commit(
        {
            "README.md": "# Planted\n\nA planted analysis.\n",
            "renv.lock": lock_file(nosuchpackageatall=absent),
            "analysis/a.R": "values <- c(1, 2)\n",
        }
    )
    result = standards(repository, "check", "--whole")
    assert "failed         R and its packages: " in result.stdout
    assert "could not run  R lint: it needs R and its pack" in result.stdout
    assert result.returncode == 1


# The help page is what roxygen2 8.1.2 writes for the block in add.R.
HELP_PAGE_PACKAGE = {
    "README.md": "# Planted\n\nA planted package.\n",
    "DESCRIPTION": "Package: planted\nVersion: 0.1.0\n"
    "Title: A Planted Package\nDescription: Adds two numbers.\n"
    "License: MIT\nEncoding: UTF-8\nConfig/roxygen2/version: 8.1.2\n",
    "NAMESPACE": "# Generated by roxygen2: do not edit by hand\n\n",
    "R/add.R": "page <- function(folder) {\n  force(folder)\n"
    '  c("@title Add two numbers", "@name add", "@details Planted.")\n}\n\n'
    "#' @eval page(repo_dir)\n"
    "add <- function(a, b) {\n  a + b\n}\n",
    "man/add.Rd": "% Generated by roxygen2: do not edit by hand\n"
    "% Please edit documentation in R/add.R\n"
    "\\name{add}\n\\alias{add}\n\\title{Add two numbers}\n"
    "\\usage{\nadd(a, b)\n}\n"
    "\\description{\nAdd two numbers\n}\n"
    "\\details{\nPlanted.\n}\n",
}


@pytest.mark.needs("R's release through rig, and Posit's package server")
def test_a_help_page_block_cannot_read_a_name_of_the_check_script(
    repository, standards
):
    """Were repo_dir bound, the committed help page would match the source."""
    repository.commit(HELP_PAGE_PACKAGE)
    result = standards(repository, "check", "--whole")
    assert "passed         R and its packages\n" in result.stdout, (
        result.stdout
    )
    assert "object 'repo_dir' not found" in result.stdout, result.stdout
    assert "failed         R help pages" in result.stdout


@NEEDS_R
def test_an_analysis_with_a_lock_file_is_linted_tested_and_measured(
    repository, standards
):
    """The lock file has no .Rprofile beside it, so the check starts renv."""
    repository.commit(
        {
            "README.md": "# Planted\n\nA planted analysis.\n",
            "renv.lock": lock_file(),
            "R/add.R": "add <- function(a, b) {\n  a + b\n}\n",
            "tests/testthat/helper-add.R": 'code <- file.path("..", "..", '
            '"R", "add.R")\nif (Sys.getenv("STANDARDS_CODE_LOADED") != '
            '"true") {\n  source(code)\n}\n',
            "tests/testthat/test-add.R": 'test_that("add() adds", {\n'
            "  expect_identical(add(1, 2), 3)\n})\n",
        }
    )
    result = standards(repository, "check", "--whole")
    for step in ("R and its packages", "R format", "R lint", "R tests"):
        assert f"passed         {step}\n" in result.stdout, result.stdout
    assert "passed         R coverage\n" in result.stdout
    assert "Coverage is 100.0%" in result.stdout


# It notes each script it is given, and writes the names renv would have.
RSCRIPT = """
import json, os, sys
from pathlib import Path

here = Path(__file__).parent
script, *given = sys.argv[1:]
name = Path(script).name
asked = {"script": name, "given": given, "folder": os.getcwd()}
asked["PKG_SYSREQS"] = os.environ.get("PKG_SYSREQS")
with open(here / "r.jsonl", "a") as log:
    print(json.dumps(asked), file=log)
if name == "system_packages.R":
    if (here / "no-answer").exists():
        raise SystemExit(1)
    Path(given[2]).write_bytes((here / "needed.txt").read_bytes())
"""

# dpkg-query, apt-get and sudo: each notes what it is given and runs nothing.
SYSTEM = """
import json, os, sys
from pathlib import Path

here = Path(__file__).parent
name = Path(__file__).stem.removeprefix("planted_")
ran = [name, sys.argv[1:], os.environ.get("DEBIAN_FRONTEND")]
with open(here / "ran.jsonl", "a") as log:
    print(json.dumps(ran), file=log)
failing = here / "failing"
if failing.exists() and failing.read_text() in [name, *sys.argv[1:]]:
    raise SystemExit(100)
if name == "dpkg-query":
    print("installed make")
    print("installed zlib1g-dev")
    print("config-files libuv1-dev")
"""

NEEDED = "make\ncmake\nlibuv1-dev\n"
# The package server's address on a Linux whose codename is noble.
READY = "https://packagemanager.posit.co/cran/__linux__/noble/latest"
ANALYSIS = {"a.R": "x <- 1\n"}
PACKAGE = {**ANALYSIS, "DESCRIPTION": "Package: planted\nRoxygenNote: 7.3.2\n"}


def linux(codename="noble", root=True):
    """Return the Linux a test names, as r_steps.this_linux() would."""
    return r_steps.Linux(codename, root)


class Planted:
    """Stand-ins for Rscript and the system's programs, and a repository."""

    def __init__(self, repository, folder):
        """Plant the programs, which run ahead of this computer's own."""
        self.repository = repository
        self.folder = folder
        self.programs = folder / "programs"
        for name in ("dpkg-query", "apt-get", "sudo"):
            stand_in(self.programs, name, SYSTEM)
        self.path = stand_in(self.programs, "Rscript", RSCRIPT)
        self.rscript = self.program("Rscript")
        self.shared = folder / "tools"
        self.needs(NEEDED)

    def needs(self, names):
        """Set what the stand-in Rscript answers to the question of renv."""
        (self.programs / "needed.txt").write_bytes(names.encode("utf-8"))

    def fails(self, word):
        """Make the stand-in of that name, or given that argument, fail."""
        (self.programs / "failing").write_text(word)

    def program(self, name):
        """Return the path of a stand-in."""
        return shutil.which(name, path=str(self.programs))

    def run_of(self, files, install_r=True):
        """Commit the files, and return a run that finds the stand-ins."""
        self.repository.commit(files)
        made = checkout.at(self.repository.folder, None)
        run = Run(made, self.folder / "run", install_r=install_r)
        run.env["PATH"] = self.path
        return run

    def restore(self, found, held=None, install_r=True, path=None):
        """Restore a lock file on the Linux found, or on none, and return run.

        held is what the lock file's R part holds beside the version.
        """
        r_part = {"Version": "4.6.1", **(held or {})}
        lock = json.dumps({"R": r_part, "Packages": {}})
        run = self.run_of({**ANALYSIS, "renv.lock": f"{lock}\n"}, install_r)
        if path is not None:
            run.env["PATH"] = path
        env = r_steps.variables(run)
        r_steps.restore_library(run, self.rscript, self.shared, env, found)
        return run

    def noted(self, log):
        """Return what the stand-ins wrote in one log."""
        file = self.programs / log
        if not file.is_file():
            return []
        return [json.loads(line) for line in file.read_text().splitlines()]

    def asked(self, script):
        """Return what Rscript was given each time it ran the script."""
        return [
            one for one in self.noted("r.jsonl") if one["script"] == script
        ]

    def installs(self):
        """Return what ran to install, less the question of what is there."""
        return [
            one for one in self.noted("ran.jsonl") if one[0] != "dpkg-query"
        ]


@pytest.fixture
def computer(repository, tmp_path, monkeypatch):
    """Return the stand-ins, with none of this computer's own settings."""
    monkeypatch.delenv("PKG_SYSREQS", raising=False)
    # A computer that sets it would stand in for the check's own.
    monkeypatch.delenv("DEBIAN_FRONTEND", raising=False)
    return Planted(repository, tmp_path)


CLOUD = "https://cloud.r-project.org"
SNAPSHOT = "https://packagemanager.posit.co/cran/2026-01-05"
PRIVATE = "https://r.example.org/cran"


def listed(*repositories):
    """Return the R part of a lock file that lists these names and addresses."""
    return {
        "Repositories": [
            {"Name": name, "URL": url} for name, url in repositories
        ]
    }


@pytest.mark.parametrize(
    ("repositories", "given"),
    [
        *(
            pytest.param([("CRAN", url)], ["CRAN", READY], id=url)
            for url in (
                CLOUD,
                f"{CLOUD}/",
                "https://cran.r-project.org",
                "http://cran.rstudio.com/",
                "https://cran.de.r-project.org/mirror",
            )
        ),
        pytest.param([("CRAN", SERVER)], [], id="package server"),
        pytest.param([("CRAN", SNAPSHOT)], [], id="dated snapshot"),
        pytest.param([("CRAN", PRIVATE)], [], id="private named CRAN"),
        pytest.param(
            [("CRAN", "https://cran.r-project.org.example.org")],
            [],
            id="a host that only starts like CRAN's",
        ),
        pytest.param(
            [("Mirror", CLOUD)], ["Mirror", READY], id="CRAN by another name"
        ),
        pytest.param(
            [("own", PRIVATE), ("CRAN", CLOUD), ("kept", SERVER)],
            ["own", PRIVATE, "CRAN", READY, "kept", SERVER],
            id="several, one of them CRAN's",
        ),
        pytest.param(None, [], id="no Repositories"),
        pytest.param([], [], id="empty Repositories"),
    ],
)
def test_the_restore_reads_crans_own_address_from_the_ready_built_one(
    computer, repositories, given
):
    """An empty list of addresses is a restore with no repos of the check's."""
    held = {} if repositories is None else listed(*repositories)
    computer.restore(linux(), held)
    [restore] = computer.asked("restore_lock.R")
    assert restore["given"] == [str(computer.shared), *given]


@pytest.mark.parametrize(
    ("on_linux", "codename", "given"),
    [
        (True, "noble", ["CRAN", READY]),
        (True, None, []),
        (False, None, []),
    ],
    ids=["Linux", "no codename", "not Linux"],
)
def test_only_a_linux_with_a_codename_changes_the_restores_address(
    computer, on_linux, codename, given
):
    found = linux(codename) if on_linux else None
    computer.restore(found, listed(("CRAN", CLOUD)))
    [restore] = computer.asked("restore_lock.R")
    assert restore["given"] == [str(computer.shared), *given]


@pytest.mark.parametrize("root", [True, False], ids=["root", "sudo"])
def test_the_system_packages_not_yet_installed_are_installed(computer, root):
    """The stand-in holds make, and libuv1-dev only as settings left over."""
    computer.restore(linux(root=root))
    apt = computer.program("apt-get")
    update = ["update"]
    install = ["install", "-y", "--no-install-recommends"]
    install += ["cmake", "libuv1-dev"]
    if root:
        expected = [
            ["apt-get", update, "noninteractive"],
            ["apt-get", install, "noninteractive"],
        ]
    else:
        # sudo may not pass the caller's variables on, so env sets this one.
        before = ["-n", "env", "DEBIAN_FRONTEND=noninteractive", apt]
        expected = [
            ["sudo", [*before, *update], None],
            ["sudo", [*before, *install], None],
        ]
    assert computer.installs() == expected


def test_renv_is_asked_outside_the_checkout_for_the_lock_files_packages(
    computer, repository
):
    run = computer.restore(linux())
    [asked] = computer.asked("system_packages.R")
    library, checked, _ = asked["given"]
    assert library == str(computer.shared)
    assert Path(checked) == repository.folder.resolve()
    assert Path(asked["folder"]).resolve().is_relative_to(run.folder)
    scripts = [one["script"] for one in computer.noted("r.jsonl")]
    assert scripts == ["system_packages.R", "restore_lock.R"]


@pytest.mark.parametrize(
    "names",
    ["", "make\nzlib1g-dev\n"],
    ids=["an empty list", "all installed"],
)
def test_nothing_is_installed_where_no_system_package_is_missing(
    computer, names
):
    computer.needs(names)
    computer.restore(linux())
    assert len(computer.asked("system_packages.R")) == 1
    assert computer.installs() == []
    assert len(computer.asked("restore_lock.R")) == 1


@pytest.mark.parametrize(
    "name", ["cmake --purge", "-y", "Cmake", "x", "a;b", "pkg=1.0", "cmake-"]
)
def test_a_name_that_is_no_debian_package_name_is_refused(computer, name):
    computer.needs(f"cmake\n{name}\n")
    with pytest.raises(CannotRunError) as error:
        computer.restore(linux())
    assert str(error.value) == (
        f"renv named {name!r}, which is no name of a Debian package, so the "
        "check installed no system package. Tell whoever keeps the check."
    )
    assert computer.noted("ran.jsonl") == []


@pytest.mark.parametrize(
    ("word", "root"),
    [
        ("update", True),
        ("install", True),
        ("sudo", False),
        ("dpkg-query", True),
    ],
)
def test_system_packages_that_do_not_install_leave_the_step_not_run(
    computer, word, root
):
    computer.fails(word)
    with pytest.raises(CannotRunError) as error:
        computer.restore(linux(root=root))
    named = "make, cmake, libuv1-dev" if word == "dpkg-query" else None
    named = named or "cmake, libuv1-dev"
    assert str(error.value) == (
        f"The system packages did not install: {named}. {LINES}"
    )
    assert computer.asked("restore_lock.R") == []


def test_without_a_way_to_root_the_system_packages_do_not_install(
    computer, capsys
):
    """The PATH holds the programs of the step but no sudo."""
    for file in computer.programs.glob("sudo*"):
        file.unlink()
    with pytest.raises(CannotRunError) as error:
        computer.restore(linux(root=False), path=str(computer.programs))
    assert str(error.value) == (
        f"The system packages did not install: cmake, libuv1-dev. {LINES}"
    )
    assert "sudo is not on the PATH." in capsys.readouterr().out.splitlines()


def test_a_question_renv_cannot_answer_leaves_the_step_not_run(computer):
    (computer.programs / "no-answer").write_text("")
    with pytest.raises(CannotRunError) as error:
        computer.restore(linux())
    assert str(error.value) == (
        "The check could not ask which system packages the R packages need. "
        f"{LINES}"
    )
    assert computer.noted("ran.jsonl") == []


@pytest.mark.parametrize(
    ("install_r", "on_linux", "apt", "times"),
    [
        (True, True, True, 1),
        (False, True, True, 0),
        (True, True, False, 0),
        (True, False, True, 0),
    ],
    ids=["asked", "no flag", "no apt-get", "not Linux"],
)
def test_renv_is_asked_only_with_install_r_on_a_linux_with_apt_get(
    computer, install_r, on_linux, apt, times
):
    path = None
    if not apt:
        for file in computer.programs.glob("apt-get*"):
            file.unlink()
        path = str(computer.programs)
    found = linux() if on_linux else None
    computer.restore(found, install_r=install_r, path=path)
    assert len(computer.asked("system_packages.R")) == times
    assert len(computer.installs()) == 2 * times
    assert len(computer.asked("restore_lock.R")) == 1


@pytest.mark.parametrize("kind", ["package", "renv"])
@pytest.mark.parametrize(
    ("install_r", "told"),
    [(False, "false"), (True, None)],
    ids=["no flag", "install-r"],
)
def test_pak_installs_system_packages_only_with_install_r(
    computer, kind, install_r, told
):
    """PKG_SYSREQS is the variable pak reads; unset, pak decides by itself."""
    if kind == "package":
        run = computer.run_of(PACKAGE, install_r)
        r_steps.package_library(run, computer.rscript, computer.shared)
        script = "install_package.R"
    else:
        computer.restore(None, install_r=install_r)
        script = "restore_lock.R"
    [installing] = computer.asked(script)
    assert installing["PKG_SYSREQS"] == told


# What renv.lock may hold under Repositories beside a list of named addresses.
OTHER_SHAPES = {
    "a mapping of names to addresses": {"CRAN": CLOUD},
    "a text": CLOUD,
    "a number": 1,
    "null": None,
    "an entry that is no object": [CLOUD],
    "no Name": [{"URL": CLOUD}],
    "a null Name": [{"Name": None, "URL": CLOUD}],
    "no URL": [{"Name": "CRAN"}],
    "a URL that is no text": [{"Name": "CRAN", "URL": 1}],
    "an address that does not parse": [{"Name": "CRAN", "URL": "http://[bad"}],
    "a second entry with no Name": [
        {"Name": "CRAN", "URL": CLOUD},
        {"URL": PRIVATE},
    ],
}


@pytest.mark.parametrize("on_linux", [True, False], ids=["Linux", "not Linux"])
@pytest.mark.parametrize("held", OTHER_SHAPES.values(), ids=OTHER_SHAPES)
def test_a_lock_file_of_another_shape_is_restored_with_no_repos(
    computer, held, on_linux
):
    computer.restore(linux() if on_linux else None, {"Repositories": held})
    [restore] = computer.asked("restore_lock.R")
    assert restore["given"] == [str(computer.shared)]


@NEEDS_R
def test_a_lock_file_that_maps_names_to_addresses_ends_with_a_summary(
    repository, standards
):
    """A shape of Repositories that renv reads too."""
    held = {"Version": "4.6.1", "Repositories": {"CRAN": CLOUD}}
    repository.commit(
        {
            "README.md": "# Planted\n\nA planted analysis.\n",
            "renv.lock": json.dumps({"R": held, "Packages": {}}) + "\n",
            "analysis/a.R": "values <- c(1, 2)\n",
            "tests/testthat/test-a.R": 'test_that("a word has letters", {\n'
            '  expect_identical(nchar("ab"), 2L)\n})\n',
        }
    )
    result = standards(repository, "check", "--whole")
    assert "== Summary" in result.stdout, result.stdout
    assert "passed         R and its packages\n" in result.stdout
    assert result.returncode == 0, result.stdout

"""R comes from rig, at the version the repository's kind asks for."""

import json
import os
import shutil

import pytest
from conftest import stand_in

from standards import checkout, r_steps
from standards.machine import CannotRunError, StepFailedError


@pytest.mark.parametrize(
    ("names", "kind"),
    [
        (["DESCRIPTION", "renv.lock"], "package"),
        (["renv.lock"], "renv"),
        ([], "plain"),
    ],
)
def test_the_kind_is_read_from_the_file_at_the_top(tmp_path, names, kind):
    for name in names:
        (tmp_path / name).write_text("")
    assert r_steps.kind_of(tmp_path) == kind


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
    result = standards(repository, "check", PATH=path)
    named = "could not run: rig could not ask which R is the release."
    assert named in result.stdout, result.stdout
    assert "Cannot download JSON" in result.stdout
    assert "== Summary" in result.stdout
    assert result.returncode == 2


@pytest.mark.parametrize(
    ("unreached", "raised"),
    [("git failed", CannotRunError), (None, StepFailedError)],
    ids=["remote unread", "remote read"],
)
def test_packages_that_do_not_install_are_a_finding_only_with_the_remote_read(
    tmp_path, unreached, raised
):
    made = checkout.Checkout(
        *(tmp_path, tmp_path, "0" * 40, "0" * 40, tmp_path, None, None),
        unreached,
    )
    path = stand_in(tmp_path / "programs", "Rscript", "raise SystemExit(1)\n")
    program = shutil.which("Rscript", path=path)
    with pytest.raises(raised, match="did not install"):
        r_steps.install(
            made, tmp_path, program, dict(os.environ), "restore_lock.R"
        )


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
    result = standards(repository, "check")
    assert "failed         R and its packages: " in result.stdout
    assert "could not run  R lint: it needs R and its pack" in result.stdout
    assert result.returncode == 1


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
    result = standards(repository, "check")
    for step in ("R and its packages", "R format", "R lint", "R tests"):
        assert f"passed         {step}\n" in result.stdout, result.stdout
    assert "passed         R coverage\n" in result.stdout
    assert "Coverage is 100.0%" in result.stdout

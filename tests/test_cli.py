"""The command's help and the answers it gives before any step runs."""

import pytest


def test_help_says_what_each_subcommand_does(repository, standards):
    result = standards(repository, "--help", COLUMNS="40")
    assert result.returncode == 0, result.stdout
    # The help wraps its lines where the terminal is narrow.
    text = " ".join(result.stdout.split())
    for words in (
        "run the whole check on a commit",
        "format the files",
    ):
        assert words in text


@pytest.mark.parametrize("gone", ["send", "mark", "hook"])
def test_a_subcommand_that_is_gone_is_refused(repository, standards, gone):
    result = standards(repository, gone)
    assert result.returncode == 2
    assert f"invalid choice: '{gone}'" in result.stdout


def test_a_text_file_in_another_encoding_ends_as_not_finished(
    repository, standards
):
    commit = repository.commit({"README.md": "# A\n"})
    text = repository.folder.parent / "text.txt"
    text.write_text("Why.\n", encoding="utf-16")
    result = standards(repository, "check", "--whole", "--pr-text", str(text))
    assert result.returncode == 2
    assert f"{text} is not UTF-8 text" in result.stdout
    assert "Traceback" not in result.stdout
    assert f"Checking commit {commit}" not in result.stdout


def test_checks_help_gives_the_meaning_of_each_exit_code(
    repository, standards
):
    text = " ".join(standards(repository, "check", "--help").stdout.split())
    assert "0 when the check passed" in text
    assert "2 when the check could not finish" in text


def test_a_stale_rule_document_names_the_command_that_writes_it(
    repository, standards
):
    stale = standards(repository, "render-rules", "--check")
    assert stale.returncode == 1
    assert "run standards render-rules" in stale.stdout
    assert standards(repository, "render-rules").returncode == 0
    text = (repository.folder / "docs" / "RULES.md").read_text("utf-8")
    assert "using `standards render-rules`" in " ".join(text.split())
    assert standards(repository, "render-rules", "--check").returncode == 0


def test_a_stale_rule_list_of_the_plugin_is_named(repository, standards):
    assert standards(repository, "render-rules").returncode == 0
    path = repository.folder / "plugins" / "standards" / "rules.md"
    path.write_text(path.read_text("utf-8") + "- `a`: b\n", encoding="utf-8")
    stale = standards(repository, "render-rules", "--check")
    assert stale.returncode == 1
    assert f"{path} is stale" in stale.stdout


def test_a_base_the_folder_lacks_ends_as_not_finished(repository, standards):
    repository.commit({"README.md": "# A\n"})
    absent = "a" * 40
    result = standards(repository, "check", "--base", absent)
    assert result.returncode == 2
    assert "The check could not finish: " in result.stdout
    assert f"holds no commit {absent}." in result.stdout


@pytest.mark.parametrize(
    "reading", [[], ["--base", "HEAD", "--whole"]], ids=["neither", "both"]
)
def test_neither_or_both_readings_is_a_usage_error_that_names_both(
    repository, standards, reading
):
    repository.commit({"README.md": "# A\n"})
    result = standards(repository, "check", *reading)
    assert result.returncode == 2
    assert "standards check: error: " in result.stdout
    error = result.stdout.split("error: ")[1]
    assert "--base" in error
    assert "--whole" in error


def test_a_text_file_that_is_absent_ends_as_not_finished(
    repository, standards
):
    repository.commit({"README.md": "# A\n"})
    result = standards(
        repository, "check", "--whole", "--pr-text", "absent.txt"
    )
    assert result.returncode == 2
    assert "absent.txt" in result.stdout
    assert "Traceback" not in result.stdout


def test_checks_help_says_what_install_r_lets_the_check_install(
    repository, standards
):
    text = " ".join(standards(repository, "check", "--help").stdout.split())
    said = (
        "--install-r let the check install, on this computer, the R the "
        "repository needs and the system packages its R packages need, "
        "bringing up to date those already there where a new one needs it "
    )
    assert said in text


def test_checks_description_says_what_stays_outside_the_temporary_folder(
    repository, standards
):
    text = " ".join(standards(repository, "check", "--help").stdout.split())
    said = (
        "All else the run installs or downloads goes in a temporary folder "
        "and is removed at the end, but for the R and the system packages "
        "that --install-r lets it install, which stay on the computer."
    )
    assert said in text

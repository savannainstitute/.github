"""The command's help and the answers it gives before any step runs."""

import pytest


def test_help_says_what_each_subcommand_does(repository, standards):
    result = standards(repository, "--help")
    assert result.returncode == 0, result.stdout
    for line in (
        "run the whole check on a commit",
        "check, push and mark a change",
        "mark a commit GitHub already has",
        "format the files",
        "try a change to the check",
    ):
        assert line in result.stdout


def test_sends_help_shows_how_to_give_the_text(repository, standards):
    text = " ".join(standards(repository, "send", "--help").stdout.split())
    assert "standards send --pr-text FILE" in text


def test_marks_help_says_which_commits_it_marks(repository, standards):
    text = " ".join(standards(repository, "mark", "--help").stdout.split())
    assert "a commit of a pull request, or a new repository's single" in text


@pytest.mark.parametrize("command", ["check", "send"])
def test_a_text_file_in_another_encoding_ends_as_not_finished(
    repository, standards, command
):
    commit = repository.commit({"README.md": "# A\n"})
    text = repository.folder.parent / "text.txt"
    text.write_text("Why.\n", encoding="utf-16")
    result = standards(repository, command, "--pr-text", str(text))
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


def test_a_commit_that_does_not_exist_ends_as_not_finished(
    repository, standards
):
    repository.commit({"README.md": "# A\n"})
    result = standards(repository, "check", "no-such-branch")
    assert result.returncode == 2
    assert "The check could not finish: git rev-parse" in result.stdout


def test_an_earlier_commit_is_checked_by_name(repository, standards):
    first = repository.commit({"README.md": "# A\n"})
    repository.commit({"README.md": "#A\n"})
    result = standards(repository, "check", "HEAD~1")
    assert result.returncode == 0, result.stdout
    assert f"passed on commit {first}" in result.stdout


def test_a_text_file_that_is_absent_ends_as_not_finished(
    repository, standards
):
    repository.commit({"README.md": "# A\n"})
    result = standards(repository, "check", "--pr-text", "absent.txt")
    assert result.returncode == 2
    assert "absent.txt" in result.stdout
    assert "Traceback" not in result.stdout

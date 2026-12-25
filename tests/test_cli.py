"""The command's help and the answers it gives before any step runs."""


def test_help_says_what_each_subcommand_does(repository, standards):
    result = standards(repository, "--help")
    assert result.returncode == 0, result.stdout
    for line in ("run the whole check on a commit", "format the files"):
        assert line in result.stdout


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

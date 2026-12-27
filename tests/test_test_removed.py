"""A removed test is explained in a commit message of the change."""

from test_rules_check import git, write_tree

from standards import rules_check

FIRST = "def test_a():\n    assert 1 + 1 == 2\n"
SECOND = "\n\ndef test_b():\n    assert 2 + 2 == 4\n"
LINE = "Tests removed or skipped: test_b repeated test_a"


def reported(repo, messages, base_message="Base", body="", after=FIRST):
    """Return whether removing test_b is reported.

    The first message is the removing commit's; each later one is an empty
    commit of the same change. `after` is the test file's text once changed,
    or None where the change deletes the file.
    """
    git(repo, "init", "-q", "-b", "main")
    write_tree(repo, {"tests/test_sums.py": FIRST + SECOND})
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", base_message)
    base = git(repo, "rev-parse", "HEAD")
    if after is None:
        (repo / "tests/test_sums.py").unlink()
    else:
        write_tree(repo, {"tests/test_sums.py": after})
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", messages[0])
    for message in messages[1:]:
        git(repo, "commit", "-q", "--allow-empty", "-m", message)
    head = git(repo, "rev-parse", "HEAD")
    findings = rules_check.run(repo, base, head, body)
    found = {(f.rule, f.path) for f in findings}
    return ("test-removed", "tests/test_sums.py") in found


def reported_among_merges(repo, before, within):
    """Return whether removing test_b is reported.

    `before` is the message of a merge commit the base holds, and `within`
    of a merge commit the change holds.
    """
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    write_tree(repo, {"tests/test_sums.py": FIRST + SECOND})
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Base")
    git(repo, "checkout", "-q", "-b", "old")
    git(repo, "commit", "-q", "--allow-empty", "-m", "Old work")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", before, "old")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "-b", "change")
    write_tree(repo, {"tests/test_sums.py": FIRST})
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Drop a test")
    git(repo, "checkout", "-q", "-b", "side")
    git(repo, "commit", "-q", "--allow-empty", "-m", "Side work")
    git(repo, "checkout", "-q", "change")
    git(repo, "merge", "-q", "--no-ff", "-m", within, "side")
    findings = rules_check.run(repo, base, "HEAD")
    found = {(f.rule, f.path) for f in findings}
    return ("test-removed", "tests/test_sums.py") in found


def test_a_line_in_a_merge_commit_answers_from_within_the_change_alone(
    tmp_path,
):
    outside = f"Merge old\n\n{LINE}"
    assert reported_among_merges(tmp_path / "out", outside, "Merge side")
    inside = f"Merge side\n\n{LINE}"
    assert not reported_among_merges(tmp_path / "in", "Merge old", inside)


def test_a_removal_with_no_line_is_reported(tmp_path):
    assert reported(tmp_path, ["Drop a test"])


def test_a_deleted_test_file_is_reported(tmp_path):
    assert reported(tmp_path, ["Drop the tests"], after=None)


def test_the_line_answers_for_a_deleted_test_file(tmp_path):
    message = f"Drop the tests\n\n{LINE}"
    assert not reported(tmp_path, [message], after=None)


def test_the_line_in_the_removing_commit_answers(tmp_path):
    assert not reported(tmp_path, [f"Drop a test\n\n{LINE}"])


def test_the_line_in_a_later_commit_answers(tmp_path):
    assert not reported(tmp_path, ["Drop a test", f"Say why\n\n{LINE}"])


def test_the_pull_request_text_does_not_answer(tmp_path):
    assert reported(tmp_path, ["Drop a test"], body=f"{LINE}\n")


def test_a_commit_before_the_change_does_not_answer(tmp_path):
    assert reported(tmp_path, ["Drop a test"], base_message=LINE)


def test_a_line_with_no_reason_does_not_answer(tmp_path):
    message = "Drop a test\n\nTests removed or skipped:\n\nSee above."
    assert reported(tmp_path, [message])


def test_the_words_inside_a_line_do_not_answer(tmp_path):
    assert reported(tmp_path, [f"Drop a test\n\nNo {LINE}"])

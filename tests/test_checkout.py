"""The check's checkout holds the commit as committed, and nothing else."""

import pytest

from standards import checkout
from standards.machine import CannotRunError


@pytest.mark.parametrize(
    "address",
    [
        "https://github.com/savannainstitute/planted",
        "https://github.com/savannainstitute/planted.git",
        "git@github.com:savannainstitute/planted.git",
        "ssh://git@github.com/savannainstitute/planted/",
        "C:/remotes/savannainstitute/planted.git",
    ],
)
def test_the_name_is_the_last_two_parts_of_the_address(address):
    name = checkout.repository_name(address)
    assert name == "savannainstitute/planted"


def test_the_standards_repositorys_name_keeps_its_dot():
    address = "https://github.com/savannainstitute/.github.git"
    assert checkout.repository_name(address) == "savannainstitute/.github"


def names(folder):
    """Return the paths of the files in a checkout, less git's own."""
    return {
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(folder).parts
    }


def test_a_file_is_set_out_with_the_line_endings_it_was_committed_with(
    repository, tmp_path
):
    """The attributes ask for CRLF, and the committed file holds LF."""
    repository.commit(
        {".gitattributes": "*.txt text eol=crlf\n", "a.txt": "one\ntwo\n"}
    )
    made = checkout.prepare(repository.folder, "HEAD", tmp_path / "data")
    assert (made.folder / "a.txt").read_bytes() == b"one\ntwo\n"
    assert made.git("status", "--porcelain") == ""


def test_what_an_earlier_run_left_is_removed(repository, tmp_path):
    data = tmp_path / "data"
    repository.commit({"a.txt": "one\n", ".gitignore": "ignored/\n"})
    made = checkout.prepare(repository.folder, "HEAD", data)
    (made.folder / "ignored").mkdir()
    (made.folder / "ignored" / "b.txt").write_text("left")
    (made.folder / "a.txt").write_text("changed")
    # A run that was stopped leaves its lock.
    (made.folder / ".git" / "index.lock").write_text("")
    repository.git("rm", "-q", "a.txt")
    repository.commit({"c.txt": "three\n"})
    made = checkout.prepare(repository.folder, "HEAD", data)
    assert names(made.folder) == {".gitignore", "c.txt"}


def test_the_base_is_where_the_work_left_the_remotes_default_branch(
    repository, tmp_path
):
    """Main moves on at the remote after the branch leaves it."""
    left = repository.commit({"a.txt": "one\n"})
    repository.push()
    repository.git("checkout", "-q", "-b", "work")
    head = repository.commit({"b.txt": "two\n"})
    repository.git("checkout", "-q", "main")
    repository.commit({"c.txt": "three\n"})
    repository.push()
    repository.git("checkout", "-q", "work")
    made = checkout.prepare(repository.folder, "HEAD", tmp_path / "data")
    assert (made.commit, made.base) == (head, left)
    assert made.repository == "savannainstitute/planted"


def test_a_remote_with_no_branch_gives_one_empty_base(repository, tmp_path):
    repository.commit({"a.txt": "one\n"})
    bases = set()
    for data in ("first", "second"):
        made = checkout.prepare(repository.folder, "HEAD", tmp_path / data)
        assert made.git("ls-tree", made.base) == ""
        bases.add(made.base)
    assert len(bases) == 1


def test_the_base_of_a_commit_the_default_branch_holds_is_its_parent(
    repository, tmp_path
):
    """The first commit has no parent, and keeps the base it had before."""
    first = repository.commit({"a.txt": "one\n"})
    before = checkout.prepare(repository.folder, first, tmp_path / "data")
    second = repository.commit({"a.txt": "two\n"})
    repository.push()
    after = checkout.prepare(repository.folder, first, tmp_path / "data")
    assert after.base == before.base != first
    made = checkout.prepare(repository.folder, second, tmp_path / "data")
    assert made.base == first


def test_a_remote_that_does_not_answer_stops_the_run(repository, tmp_path):
    repository.commit({"a.txt": "one\n"})
    gone = (tmp_path / "gone" / "planted.git").as_posix()
    repository.git("remote", "set-url", "origin", gone)
    with pytest.raises(CannotRunError, match="ls-remote"):
        checkout.prepare(repository.folder, "HEAD", tmp_path / "data")


def test_a_remote_that_stops_answering_leaves_the_base_last_fetched(
    repository, tmp_path
):
    left = repository.commit({"a.txt": "one\n"})
    repository.push()
    repository.git("switch", "-q", "-c", "work")
    data = tmp_path / "data"
    checkout.prepare(repository.folder, "HEAD", data)
    head = repository.commit({"b.txt": "two\n"})
    repository.origin.rename(repository.origin.with_name("away.git"))
    made = checkout.prepare(repository.folder, "HEAD", data)
    assert (made.commit, made.base) == (head, left)
    assert "ls-remote" in made.unreached


def test_a_remote_last_seen_with_no_branch_keeps_the_empty_base(
    repository, tmp_path
):
    repository.commit({"a.txt": "one\n"})
    data = tmp_path / "data"
    first = checkout.prepare(repository.folder, "HEAD", data)
    repository.origin.rename(repository.origin.with_name("away.git"))
    made = checkout.prepare(repository.folder, "HEAD", data)
    assert made.base == first.base
    assert made.git("ls-tree", made.base) == ""


def test_a_clone_with_part_of_the_history_stops_the_run(repository, tmp_path):
    repository.commit({"a.txt": "one\n"})
    repository.commit({"a.txt": "two\n"})
    repository.push()
    shallow = tmp_path / "shallow"
    address = repository.origin.as_uri()
    repository.git("clone", "-q", "--depth=1", address, str(shallow))
    with pytest.raises(CannotRunError, match="git fetch --unshallow"):
        checkout.prepare(shallow, "HEAD", tmp_path / "data")


def test_a_linked_worktree_is_checked_at_its_own_commit(repository, tmp_path):
    repository.commit({"a.txt": "one\n"})
    linked = tmp_path / "linked"
    repository.git("worktree", "add", "-q", "-b", "other", str(linked))
    (linked / "b.txt").write_text("two\n")
    repository.git("add", "-A", folder=linked)
    repository.git("commit", "-q", "-m", "Other", folder=linked)
    made = checkout.prepare(checkout.top(linked), "HEAD", tmp_path / "data")
    assert names(made.folder) == {"a.txt", "b.txt"}


def test_a_repository_with_no_remote_is_read_against_nothing(
    repository, tmp_path
):
    repository.commit({"a.txt": "one\n"})
    repository.git("remote", "remove", "origin")
    made = checkout.prepare(repository.folder, "HEAD", tmp_path / "data")
    assert made.repository is None
    assert made.git("ls-tree", made.base) == ""


def test_the_persons_repository_is_left_as_it_was(repository, tmp_path):
    repository.commit({"a.txt": "one\n"})
    repository.push()
    repository.write({"new.txt": "new\n"})
    before = [
        repository.git("for-each-ref"),
        repository.git("config", "--local", "--list"),
        repository.git("status", "--porcelain"),
    ]
    checkout.prepare(repository.folder, "HEAD", tmp_path / "data")
    assert before == [
        repository.git("for-each-ref"),
        repository.git("config", "--local", "--list"),
        repository.git("status", "--porcelain"),
    ]

"""The repository is read where it lies, from the commit the caller gives."""

import pytest
from conftest import Repository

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


def test_the_folder_itself_is_read_from_any_folder_in_it(repository):
    head = repository.commit({"docs/a.md": "# A\n"})
    made = checkout.at(repository.folder / "docs", None)
    assert made.folder.samefile(repository.folder)
    assert (made.commit, made.repository) == (head, "savannainstitute/planted")


def test_the_base_is_where_the_work_left_the_commit_given(repository):
    """Main moves on after the branch leaves it."""
    left = repository.commit({"a.txt": "one\n"})
    repository.git("switch", "-q", "-c", "work")
    head = repository.commit({"b.txt": "two\n"})
    repository.git("switch", "-q", "main")
    moved = repository.commit({"c.txt": "three\n"})
    repository.git("switch", "-q", "work")
    made = checkout.at(repository.folder, moved)
    assert (made.commit, made.base) == (head, left)


def test_a_whole_reading_starts_from_one_empty_commit(repository, tmp_path):
    """Two folders with other histories give the same one."""
    other = Repository(tmp_path / "other")
    bases = set()
    for number, one in enumerate((repository, other)):
        one.commit({"a.txt": f"{number}\n"})
        made = checkout.at(one.folder, None)
        assert made.git("ls-tree", made.base) == ""
        bases.add(made.base)
    assert len(bases) == 1


def test_a_base_the_folder_lacks_stops_the_run(repository):
    repository.commit({"a.txt": "one\n"})
    with pytest.raises(CannotRunError, match=f"holds no commit {'a' * 40}"):
        checkout.at(repository.folder, "a" * 40)


def test_a_base_with_no_shared_history_stops_the_run(repository):
    repository.commit({"a.txt": "one\n"})
    repository.git("switch", "-q", "--orphan", "apart")
    apart = repository.commit({"b.txt": "two\n"})
    repository.git("switch", "-q", "main")
    with pytest.raises(CannotRunError, match="shares no history"):
        checkout.at(repository.folder, apart)


def test_a_clone_with_part_of_the_history_stops_the_run(repository, tmp_path):
    repository.commit({"a.txt": "one\n"})
    repository.commit({"a.txt": "two\n"})
    repository.push()
    shallow = tmp_path / "shallow"
    address = repository.origin.as_uri()
    repository.git("clone", "-q", "--depth=1", address, str(shallow))
    with pytest.raises(CannotRunError, match="git fetch --unshallow"):
        checkout.at(shallow, None)


def test_a_linked_worktree_is_read_at_its_own_commit(repository, tmp_path):
    repository.commit({"a.txt": "one\n"})
    linked = tmp_path / "linked"
    repository.git("worktree", "add", "-q", "-b", "other", str(linked))
    (linked / "b.txt").write_text("two\n")
    repository.git("add", "-A", folder=linked)
    repository.git("commit", "-q", "-m", "Other", folder=linked)
    made = checkout.at(linked, None)
    assert made.tracked() == ["a.txt", "b.txt"]
    assert made.commit == repository.git("rev-parse", "other")


def test_a_repository_with_no_remote_has_no_name(repository):
    repository.commit({"a.txt": "one\n"})
    repository.git("remote", "remove", "origin")
    assert checkout.at(repository.folder, None).repository is None


def test_a_remote_that_does_not_answer_stops_nothing(repository, tmp_path):
    commit = repository.commit({"a.txt": "one\n"})
    gone = (tmp_path / "gone" / "savannainstitute" / "planted").as_posix()
    repository.git("remote", "set-url", "origin", gone)
    made = checkout.at(repository.folder, commit)
    assert made.repository == "savannainstitute/planted"


def test_a_file_that_differs_from_the_commit_is_named(repository):
    repository.commit({"a b.txt": "one\n", "c.txt": "three\n"})
    repository.write({"a b.txt": "two\n", "new.txt": "new\n"})
    assert checkout.at(repository.folder, None).differing() == ["a b.txt"]


def test_the_persons_repository_is_left_as_it_was(repository):
    base = repository.commit({"a.txt": "one\n"})
    repository.commit({"b.txt": "two\n"})
    repository.write({"new.txt": "new\n"})

    def state():
        """Return the branches, the settings and the state of the files."""
        return [
            repository.git("for-each-ref"),
            repository.git("config", "--local", "--list"),
            repository.git("status", "--porcelain"),
        ]

    before = state()
    for given in (base, None):
        checkout.at(repository.folder, given)
    assert state() == before

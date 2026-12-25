"""`standards send` and `standards mark`, run as a person runs them."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
NAME = "savannainstitute/planted"
# Stands for the commit the command was installed from.
VERSION = "5" * 40
GOOD = "# Planted\n\nA planted repository.\n"
# The Markdown step reports the asterisk.
FINDING = "# Planted\n\n* one\n"
TEXT = "What changed and why.\n"
STEPS = "== Secrets"
COMMITS = """import os
import subprocess


def test_commits():
    settings = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    commit = ["commit", "-q", "--allow-empty", "-m", "Later"]
    folder = os.environ["PLANTED_CLONE"]
    subprocess.run(["git", "-C", folder, *settings, *commit], check=True)
"""


class GitHub:
    """The stand-in's state for one repository, and the command beside it."""

    def __init__(self, repository, data, path):
        """Start with a repository that has no pull request and no status."""
        self.repository = repository
        self.data = data
        self.path = path
        self.change(
            answers_to=NAME,
            full_name=NAME,
            default_branch="main",
            push=True,
            origin=str(repository.origin),
            pulls=[],
            statuses=[],
            refuses=[],
        )

    @property
    def state(self):
        """Return what GitHub holds."""
        return json.loads(self.path.read_text("utf-8"))

    def change(self, **values):
        """Change what GitHub holds."""
        state = self.state if self.path.exists() else {}
        self.path.write_text(json.dumps(state | values), encoding="utf-8")

    def run(self, *arguments):
        """Run the command in the repository and return what it did."""
        script = str(TESTS / "github_stand_in.py")
        return subprocess.run(
            [sys.executable, script, str(self.path), VERSION, *arguments],
            cwd=self.repository.folder,
            env={
                **os.environ,
                "STANDARDS_DATA": str(self.data),
                # Read by the planted test that commits during a check.
                "PLANTED_CLONE": str(self.repository.folder),
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def send(self, text=TEXT):
        """Run standards send with a file that holds the text."""
        path = self.path.with_name("text.txt")
        path.write_text(text, encoding="utf-8", newline="\n")
        return self.run("send", "--pr-text", str(path))

    def marks(self):
        """Return [(commit, state)] of the statuses posted, in order."""
        return [(s["sha"], s["state"]) for s in self.state["statuses"]]

    def branches(self):
        """Return {branch: commit} of what GitHub holds."""
        out = self.repository.git(
            "for-each-ref",
            "--format=%(refname:lstrip=2) %(objectname)",
            "refs/heads",
            folder=self.repository.origin,
        )
        return dict(line.split() for line in out.splitlines())


@pytest.fixture
def empty(repository, data, tmp_path):
    """Return a GitHub repository with no branch, and its clone."""
    return GitHub(repository, data, tmp_path / "github.json")


@pytest.fixture
def github(empty):
    """Return a GitHub repository with one commit, a clone on a branch."""
    empty.repository.commit({"README.md": GOOD}, "Start")
    empty.repository.push()
    empty.repository.git("switch", "-q", "-c", "work")
    return empty


def credit():
    """Return a text that credits a coding tool, from the planted fixture."""
    planted = (TESTS / "fixtures" / "planted_a.json").read_text("ascii")
    return json.loads(planted)["pr_body"]


def test_send_pushes_opens_the_pull_request_and_marks(github):
    main = github.branches()["main"]
    github.repository.commit({"a.txt": "one\n"}, "Add a\n\nThe first file.")
    commit = github.repository.commit({"b.txt": "two\n"}, "Add b")
    result = github.send()
    assert result.returncode == 0, result.stdout
    assert github.branches() == {"main": main, "work": commit}
    [pull] = github.state["pulls"]
    assert (pull["title"], pull["body"]) == ("Add a", TEXT)
    assert (pull["head"]["ref"], pull["base"]["ref"]) == ("work", "main")
    [status] = github.state["statuses"]
    assert (status["sha"], status["state"]) == (commit, "success")
    assert status["context"] == "standards"
    assert VERSION in status["description"]
    assert pull["html_url"] in result.stdout


def test_a_second_send_updates_the_same_pull_request(github):
    first = github.repository.commit({"a.txt": "one\n"}, "Add a")
    assert github.send().returncode == 0
    second = github.repository.commit({"a.txt": "two\n"}, "Change a")
    result = github.send("Another text.\n")
    assert result.returncode == 0, result.stdout
    [pull] = github.state["pulls"]
    assert (pull["title"], pull["body"]) == ("Add a", "Another text.\n")
    assert github.marks() == [(first, "success"), (second, "success")]


def test_a_byte_order_mark_is_no_part_of_the_text(github, tmp_path):
    """Windows PowerShell writes one before UTF-8 text."""
    github.repository.commit({"a.txt": "one\n"})
    text = tmp_path / "marked.txt"
    text.write_text(TEXT, encoding="utf-8-sig", newline="\n")
    assert github.run("send", "--pr-text", str(text)).returncode == 0
    assert github.state["pulls"][0]["body"] == TEXT


def test_a_failing_check_pushes_nothing(github):
    before = github.branches()
    github.repository.commit({"README.md": FINDING})
    result = github.send()
    assert result.returncode == 1, result.stdout
    assert "Nothing was pushed" in result.stdout
    assert github.branches() == before
    assert github.state["pulls"] == github.state["statuses"] == []


def test_a_credit_in_the_text_fails_and_pushes_nothing(github):
    before = github.branches()
    github.repository.commit({"a.txt": "one\n"})
    result = github.send(credit())
    assert result.returncode == 1, result.stdout
    assert "pull-request-body:3: error: attribution" in result.stdout
    assert github.branches() == before
    assert github.state["pulls"] == github.state["statuses"] == []


@pytest.mark.parametrize("command", ["send", "mark"])
def test_a_check_that_could_not_finish_sends_and_marks_nothing(
    github, command
):
    """No machine holds R 1.0.0 through rig, which installs from 3.0 on."""
    commit = github.repository.commit(
        {
            "R/a.R": "values <- c(1, 2)\n",
            "tests/testthat/test-a.R": 'test_that("two is two", {\n'
            "  expect_identical(1 + 1, 2)\n})\n",
            "renv.lock": '{"R": {"Version": "1.0.0"}, "Packages": {}}\n',
        }
    )
    before = github.branches()
    if command == "mark":
        github.repository.git("push", "-q", "origin", "work")
        before["work"] = commit
    result = github.send() if command == "send" else github.run("mark")
    assert result.returncode == 2, result.stdout
    assert f"could not finish on commit {commit}" in result.stdout
    assert github.branches() == before
    assert github.state["pulls"] == github.state["statuses"] == []


def test_the_first_commit_makes_the_default_branch_and_is_marked(empty):
    commit = empty.repository.commit({"README.md": GOOD}, "Start")
    result = empty.run("send")
    assert result.returncode == 0, result.stdout
    assert empty.branches() == {"main": commit}
    assert empty.marks() == [(commit, "success")]
    assert empty.state["pulls"] == []


def test_a_first_commit_that_send_refused_is_marked_as_failed(empty):
    """It is pushed by hand, so the default branch holds it."""
    commit = empty.repository.commit({"README.md": GOOD}, credit())
    refused = empty.run("send")
    assert refused.returncode == 1, refused.stdout
    assert empty.branches() == {}
    empty.repository.push()
    result = empty.run("mark")
    assert empty.marks() == [(commit, "failure")]
    assert result.returncode == 1, result.stdout


def assert_mark_refuses(github):
    """Run mark on a commit main holds; it posts nothing and says why."""
    __tracebackhide__ = True
    before = github.marks()
    result = github.run("mark")
    assert github.marks() == before, result.stdout
    assert result.returncode == 2, result.stdout
    assert "No mark was posted: main already holds commit" in result.stdout
    assert "The mark is for a pull request's commit" in result.stdout
    assert "nothing is left to do" in result.stdout
    assert STEPS not in result.stdout


def test_a_first_push_of_two_commits_is_not_marked_afterwards(empty):
    """The credit is in the first of the two."""
    empty.repository.commit({"README.md": GOOD}, credit())
    empty.repository.commit({"a.txt": "one\n"}, "Add a")
    assert empty.run("send").returncode == 1
    empty.repository.push()
    assert_mark_refuses(empty)


def test_a_branch_is_marked_until_the_default_branch_moves_to_it(github):
    github.repository.commit({"a.txt": "one\n"}, credit())
    commit = github.repository.commit({"b.txt": "one\n"}, "Add b")
    github.repository.git("push", "-q", "origin", "work")
    result = github.run("mark")
    assert result.returncode == 1, result.stdout
    assert github.marks() == [(commit, "failure")]
    github.repository.push()
    assert_mark_refuses(github)


def test_a_merge_and_the_commits_it_brought_are_not_marked(github):
    git = github.repository.git
    github.repository.commit({"a.txt": "one\n"}, credit())
    github.repository.commit({"b.txt": "one\n"}, "Add b")
    git("switch", "-q", "main")
    github.repository.commit({"c.txt": "one\n"}, "Add c")
    git("merge", "-q", "--no-ff", "-m", "Merge work", "work")
    github.repository.push()
    assert_mark_refuses(github)
    git("switch", "-q", "work")
    assert_mark_refuses(github)


def test_a_first_commit_pushed_by_hand_that_passes_is_marked(empty):
    commit = empty.repository.commit({"README.md": GOOD}, "Start")
    empty.repository.push()
    result = empty.run("mark")
    assert empty.marks() == [(commit, "success")]
    assert result.returncode == 0, result.stdout


def test_a_first_commit_whose_mark_did_not_post_is_marked_with_no_new_run(
    empty,
):
    commit = empty.repository.commit({"README.md": GOOD}, "Start")
    empty.change(refuses=["POST repos/savannainstitute/planted/statuses"])
    sent = empty.run("send")
    assert sent.returncode == 2, sent.stdout
    assert "then run: standards mark" in sent.stdout
    assert empty.branches() == {"main": commit}
    empty.change(refuses=[])
    result = empty.run("mark")
    assert STEPS not in result.stdout
    assert empty.marks() == [(commit, "success")]
    assert result.returncode == 0, result.stdout


def test_a_first_push_of_two_commits_whose_mark_did_not_post_needs_none(
    empty,
):
    empty.repository.commit({"README.md": GOOD}, "Start")
    commit = empty.repository.commit({"a.txt": "one\n"}, "Add a")
    empty.change(refuses=["POST repos/savannainstitute/planted/statuses"])
    result = empty.run("send")
    assert result.returncode == 2, result.stdout
    assert "The check passed, and GitHub has not heard" in result.stdout
    assert "commits are on GitHub, and main needs no mark" in result.stdout
    assert "run:" not in result.stdout
    assert empty.branches() == {"main": commit}


def test_the_first_commit_goes_to_no_other_branch(empty):
    empty.repository.commit({"README.md": GOOD}, "Start")
    empty.repository.git("switch", "-q", "-c", "work")
    result = empty.send()
    assert result.returncode == 2
    assert "git branch -m main" in result.stdout
    assert empty.branches() == {}


def test_a_default_branch_that_exists_is_refused_before_the_check(github):
    before = github.branches()
    github.repository.git("switch", "-q", "main")
    github.repository.commit({"a.txt": "one\n"})
    result = github.send()
    assert result.returncode == 2
    assert "git switch -c a-short-name" in result.stdout
    assert "standards mark" not in result.stdout
    assert STEPS not in result.stdout
    assert github.branches() == before
    assert github.state["statuses"] == []


def test_no_branch_checked_out_is_refused(github):
    github.repository.git("switch", "-q", "--detach")
    result = github.send()
    assert result.returncode == 2
    assert "No branch is checked out" in result.stdout


@pytest.mark.parametrize(
    ("remote", "merge"),
    [
        ("https://github.com/someone/planted.git", "refs/heads/work"),
        ("origin", "refs/pull/7/head"),
    ],
)
def test_a_forks_branch_is_not_sent(github, remote, merge):
    """A checkout of a fork's pull request by gh writes one of these."""
    github.repository.git("config", "branch.work.remote", remote)
    github.repository.git("config", "branch.work.merge", merge)
    github.repository.commit({"a.txt": "one\n"})
    result = github.send()
    assert result.returncode == 2
    assert "standards mark" in result.stdout
    assert "work" not in github.branches()


def test_a_branch_started_from_the_default_one_is_sent(github):
    """A branch made by git switch -c work origin/main follows main."""
    main = github.branches()["main"]
    github.repository.git("config", "branch.work.remote", "origin")
    github.repository.git("config", "branch.work.merge", "refs/heads/main")
    commit = github.repository.commit({"a.txt": "one\n"})
    assert github.send().returncode == 0
    assert github.branches() == {"main": main, "work": commit}


def test_a_branch_with_nothing_new_is_not_sent(github):
    result = github.send()
    assert result.returncode == 2
    assert "holds nothing that main lacks" in result.stdout
    assert STEPS not in result.stdout
    assert list(github.branches()) == ["main"]


def test_a_change_with_no_text_is_refused_before_the_check(github):
    github.repository.commit({"a.txt": "one\n"})
    for result in (github.run("send"), github.send(" \n")):
        assert result.returncode == 2
        assert "standards send --pr-text FILE" in result.stdout
        assert STEPS not in result.stdout
    assert list(github.branches()) == ["main"]


def test_a_commit_made_during_the_check_is_not_sent(github):
    """The planted test adds a commit to the branch the check came from."""
    commit = github.repository.commit({"tests/test_a.py": COMMITS})
    result = github.send()
    assert result.returncode == 0, result.stdout
    assert github.repository.git("rev-parse", "HEAD") != commit
    assert github.branches()["work"] == commit
    assert github.marks() == [(commit, "success")]


def test_a_branch_that_reads_back_as_another_commit_is_not_marked(github):
    main = github.branches()["main"]
    github.repository.commit({"a.txt": "one\n"})
    hook = github.repository.origin / "hooks" / "post-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(
        f"#!/bin/sh\ngit update-ref refs/heads/work {main}\n", newline="\n"
    )
    hook.chmod(0o755)
    result = github.send()
    assert result.returncode == 2, result.stdout
    assert "The check passed, and GitHub has not heard" in result.stdout
    assert github.state["statuses"] == []


def test_a_mark_that_failed_to_post_is_posted_by_mark_with_no_new_run(github):
    commit = github.repository.commit({"a.txt": "one\n"})
    github.change(refuses=["POST repos/savannainstitute/planted/statuses"])
    result = github.send()
    assert result.returncode == 2, result.stdout
    assert "The check passed, and GitHub has not heard" in result.stdout
    assert github.marks() == []
    github.change(refuses=[])
    result = github.run("mark")
    assert result.returncode == 0, result.stdout
    assert STEPS not in result.stdout
    assert github.marks() == [(commit, "success")]


def test_mark_posts_a_failure_and_a_pass_once_fixed(github):
    failing = github.repository.commit({"README.md": FINDING})
    github.repository.git("push", "-q", "origin", "work")
    result = github.run("mark")
    assert result.returncode == 1, result.stdout
    assert github.marks() == [(failing, "failure")]
    fixed = github.repository.commit({"README.md": GOOD, "a.txt": "one\n"})
    github.repository.git("push", "-q", "origin", "work")
    result = github.run("mark")
    assert result.returncode == 0, result.stdout
    assert github.marks()[1:] == [(fixed, "success")]


@pytest.mark.parametrize(
    ("field", "other", "posted"),
    [
        (None, None, "success"),
        ("commit", "4" * 40, "failure"),
        ("repository", "savannainstitute/other", "failure"),
        ("base", "4" * 40, "failure"),
        ("version", "4" * 40, "failure"),
        ("version", None, "failure"),
        ("pr_text", "4" * 64, "failure"),
    ],
)
def test_only_a_result_for_exactly_this_commit_and_check_is_posted(
    github, data, field, other, posted
):
    """The commit fails, and the result kept for it is made to say passed."""
    name = f"{field}-{other}.txt"
    commit = github.repository.commit({"README.md": FINDING, name: "one\n"})
    github.repository.git("push", "-q", "origin", "work")
    assert github.run("mark").returncode == 1
    home = data / "repos" / "savannainstitute--planted"
    kept = home / "results" / f"{commit}.json"
    result = json.loads(kept.read_text("utf-8")) | {"outcome": "passed"}
    if field:
        assert field in result
        result[field] = other
    kept.write_text(json.dumps(result), encoding="utf-8")
    again = github.run("mark")
    assert github.marks() == [(commit, "failure"), (commit, posted)]
    assert (STEPS in again.stdout) == (posted == "failure")


def test_mark_runs_the_check_on_a_commit_whose_parent_passed(github):
    assert github.repository.commit({"a.txt": "one\n"})
    assert github.send().returncode == 0
    later = github.repository.commit({"README.md": FINDING})
    github.repository.git("push", "-q", "origin", "work")
    result = github.run("mark")
    assert result.returncode == 1, result.stdout
    assert github.marks()[1:] == [(later, "failure")]


def test_mark_reads_the_text_github_holds(github):
    """A check that read no text passes, and its result is not posted."""
    commit = github.repository.commit({"a.txt": "one\n"})
    assert github.send().returncode == 0
    [pull] = github.state["pulls"]
    github.change(pulls=[pull | {"body": credit()}])
    assert github.run("check").returncode == 0
    result = github.run("mark")
    assert result.returncode == 1, result.stdout
    assert "pull-request-body:3: error: attribution" in result.stdout
    assert github.marks()[1:] == [(commit, "failure")]


def test_mark_reads_a_forks_pull_request_past_the_first_page(github):
    commit = github.repository.commit({"a.txt": "one\n"})
    github.repository.git("push", "-q", "origin", "HEAD:refs/pull/101/head")
    others = [
        {"number": n, "body": None, "head": {"ref": "main"}}
        for n in range(1, 101)
    ]
    fork = {"ref": "work", "sha": commit, "repo": None}
    github.change(
        pulls=[*others, {"number": 101, "body": credit(), "head": fork}]
    )
    github.repository.git("switch", "-q", "--detach")
    result = github.run("mark")
    assert "pull-request-body:3: error: attribution" in result.stdout
    assert github.marks() == [(commit, "failure")]


def test_a_run_that_cannot_reach_the_remote_checks_and_posts_no_mark(
    github, tmp_path
):
    """GitHub's calls answer, and the fetch from origin does not."""
    commit = github.repository.commit({"a.txt": "one\n"})
    github.repository.git("push", "-q", "origin", "work")
    assert github.run("check").returncode == 0
    gone = (tmp_path / "gone" / "savannainstitute" / "planted.git").as_posix()
    github.repository.git("remote", "set-url", "origin", gone)
    result = github.run("mark")
    assert f"An earlier run on commit {commit} passed" in result.stdout
    assert "git could not read the remote, so the change" in result.stdout
    assert "git could not read the remote, so no mark" in result.stdout
    assert result.returncode == 2
    assert github.marks() == []


@pytest.mark.parametrize("command", ["send", "mark"])
@pytest.mark.parametrize(
    ("readme", "found", "code"),
    [(GOOD, "passed", 2), (FINDING, "failed", 1)],
    ids=["passing", "failing"],
)
def test_where_github_does_not_answer_the_check_runs_and_nothing_is_posted(
    github, command, readme, found, code
):
    files = {"README.md": readme, f"unheard-{command}-{found}.txt": "one\n"}
    commit = github.repository.commit(files)
    github.change(refuses=["GET repos/"])
    result = github.send() if command == "send" else github.run("mark")
    assert f"The check {found} on commit {commit}" in result.stdout, (
        result.stdout
    )
    assert f"The check {found}, and GitHub has not heard." in result.stdout
    assert result.returncode == code
    assert list(github.branches()) == ["main"]
    assert github.state["pulls"] == []
    assert github.marks() == []
    kept = github.data / "repos" / "savannainstitute--planted" / "results"
    assert not (kept / f"{commit}.json").exists()
    unread = "The pull request's text could not be read" in result.stdout
    assert unread is (command == "mark")


def test_mark_says_when_github_does_not_have_the_commit(github):
    github.repository.commit({"a.txt": "one\n"})
    result = github.run("mark")
    assert result.returncode == 2
    assert "No mark was posted" in result.stdout
    assert "standards send" in result.stdout
    assert STEPS not in result.stdout
    assert github.marks() == []


@pytest.mark.parametrize("command", ["send", "mark"])
@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"push": False}, "write access"),
        ({"full_name": "savannainstitute/renamed"}, "git remote set-url"),
    ],
)
def test_a_repository_that_cannot_be_marked_is_refused_before_the_check(
    github, command, change, message
):
    github.repository.commit({"a.txt": "one\n"})
    github.change(**change)
    result = github.send() if command == "send" else github.run("mark")
    assert result.returncode == 2
    assert message in result.stdout
    assert STEPS not in result.stdout
    assert list(github.branches()) == ["main"]
    assert github.marks() == []


@pytest.mark.parametrize("command", ["send", "mark"])
def test_a_repository_with_no_remote_is_refused(github, command):
    github.repository.commit({"a.txt": "one\n"})
    github.repository.git("remote", "remove", "origin")
    result = github.send() if command == "send" else github.run("mark")
    assert result.returncode == 2
    assert "No remote is named origin" in result.stdout


@pytest.mark.parametrize("command", ["send", "mark"])
def test_an_install_from_a_folder_posts_no_mark(
    repository, standards, command
):
    """The tests' own install is from a folder, so it names no commit."""
    repository.commit({"README.md": GOOD})
    repository.git("remote", "set-url", "origin", "https://github.invalid/a/b")
    result = standards(repository, command)
    assert result.returncode == 2
    assert "was installed from a folder" in result.stdout

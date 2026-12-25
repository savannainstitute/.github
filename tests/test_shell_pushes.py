"""Which pushes are certain in a command line, and where each one goes."""

import os
from pathlib import Path

import pytest

from standards.shell_pushes import pushes

HERE = Path("start")


def found(command, powershell=False):
    """Return what is found as (folder below the start, remote) pairs."""
    return [
        (folder.relative_to(HERE).as_posix(), remote)
        for folder, remote in pushes(command, powershell, HERE)
    ]


@pytest.mark.parametrize(
    ("command", "folder"),
    [
        ("cd a && git push", "a"),
        ("cd a; cd b; git -C c push", "a/b/c"),
        ("git add . && cd a && git push", "a"),
        ("git add . &&\n  cd a &&\n  git push", "a"),
        ("(cd a && git push)", "a"),
        ("(cd a && make); git push", "."),
        ("x=$(cd a && pwd); git push", "."),
        ("cd a || exit 1; git push", "a"),
        ("cd a >/dev/null 2>&1 && git push", "a"),
        ("cd 'a b' && git push", "a b"),
        ("git push && cd a", "."),
    ],
)
def test_the_folder_is_followed_through_what_is_certain(command, folder):
    assert found(command) == [(folder, None)]


@pytest.mark.parametrize(
    "command",
    [
        "pushd a; git push",
        "pushd a && make && popd && git push",
        "cd a; cd -; git push",
        'cd "$THERE" && git push',
        "cd `pwd`/a && git push",
        "cd $(git rev-parse --show-toplevel) && git push",
        "cd a* && git push",
        "cd && git push",
        "cd -P a && git push",
        "cd a b; git push",
        "test -d a && cd a; git push",
        "test -d a &&\ncd a; git push",
        "test -d a || cd a; git push",
        "cd a | cat; git push",
        "cd a & git push",
        "cd a && make & git push",
        "cd a && (make) & git push",
        "if true; then cd a; fi; git push",
        "for x in 1 2; do\ncd a\ngit push\ndone",
        "{ cd a; git push; }",
        "echo cd a; time builtin cd a; git push",
        ". ./env.sh && git push",
        "source env.sh; git push",
        'eval "cd a"; git push',
        'git -C "$THERE" push',
    ],
)
def test_a_push_from_an_uncertain_folder_is_left_out(command):
    assert found(command) == []


@pytest.mark.parametrize(
    "command",
    [
        "Push-Location a; git push",
        "(cd a); git push",
        "cd $there; git push",
        "if ($x) { cd a }; git push",
        "if($x){cd a}; git push",
        "Set-Location -Path a; git push",
        'Write-Host "in $(cd a)"; git push',
    ],
)
def test_powershell_leaves_out_an_uncertain_folder_too(command):
    assert found(command, powershell=True) == []


@pytest.mark.parametrize(
    ("command", "remote"),
    [
        ("git push origin HEAD:work", "origin"),
        ("git push --force-with-lease -u fork work", "fork"),
        ("git push -o ci.skip fork", "fork"),
        ("git push -- fork", "fork"),
        ("git push > log.txt 2>&1", None),
        ("git push>log.txt", None),
        ("git push --tags | tail -1", None),
        ("git switch -c work && git push -u origin work", "origin"),
        ("git pull --rebase && git push origin work", "origin"),
        ("git add -u && git commit -m a && git push", None),
        ("git status && git diff && git log && git push", None),
        ("git --no-pager -c push.default=current push", None),
        ("GIT_SSH_COMMAND=ssh git push", None),
    ],
)
def test_the_remote_is_the_first_word_that_is_no_option(command, remote):
    assert found(command) == [(".", remote)]


@pytest.mark.parametrize(
    "command",
    [
        "git push --repo=fork",
        "git push --repo fork",
        "git remote set-url origin address; git push",
        "git config remote.pushDefault fork && git push",
        "gh repo fork --remote; git push origin work",
        "gh pr checkout 7 && git push",
        "git switch work && git push",
        "git checkout work; git push",
        "git switch -c work --track fork/work; git push",
        "git fetch --set-upstream fork work; git push",
        "git pull --set-upstream fork work; git push",
        "git -C . branch -u fork/work && git push",
        "git --git-dir=.git branch -u fork/work && git push",
        "git -c branch.a.b=c branch -u fork/work && git push",
        "git another-name && git push origin work",
        "timeout 9 git branch -u fork/work && git push",
        "git -c remote.pushDefault=fork push",
        "git --git-dir=other/.git push",
        "git --git-dir other/.git push",
        "GIT_DIR=other/.git git push",
        "export GIT_DIR=other/.git; git push",
    ],
)
def test_a_push_that_may_go_elsewhere_is_left_out(command):
    assert found(command) == []


@pytest.mark.parametrize(
    "command",
    [
        "make  # then; git push",
        "cat <<'END-OF'\ngit push\nEND-OF",
        "cat <<\\EOF\ngit push\nEOF",
        "cat <<-EOF\n\tgit push\n\tEOF",
        "cat <<A <<B\ngit push\nA\ngit push\nB",
        "cat <<EOF\ngit push",
        "cat <<EOF\n\tEOF\ngit push\nEOF",
        "words=(git push)",
        'echo "a; git push; b"',
        'echo "$(echo "a; git push; b")"',
        'echo "`echo "a; git push; b"`"',
        "echo $'\\'; git push; ' \\'",
        "push() { git push; }",
        "function push {\ngit push\n}",
        "echo 'a\ngit push",
        "echo ';' git push",
        "git stash push",
        "git log -- push",
        "case $x in\na) git push ;;\nesac",
        "timeout 60 git push",
        'bash -c "git push"',
    ],
)
def test_words_that_are_no_certain_push_are_left_out(command):
    assert found(command) == []


@pytest.mark.parametrize(
    "command",
    [
        "# don't forget\ngit push",
        "git add a  # it's staged\ngit push",
        "git commit -m 'fix #12; done' && git push",
        'git commit -m "fix # 12" && git push',
        "git commit -m a#b && git push",
        "git commit -F - <<'EOF'\nIt doesn't fail. # 1\nEOF\ngit push",
        'git commit -m "" && git push',
        "if ! git push; then echo failed; fi",
        "cat <<'END-OF'\na\nEND-OF\ngit push",
        "cat <<-EOF\n\ta\n\tEOF\ngit push",
        "git \\\n  push",
        "/usr/bin/git push",
        "git remote -v; git push",
    ],
)
def test_a_push_beside_quotes_and_comments_is_found(command):
    assert found(command) == [(".", None)]


@pytest.mark.parametrize(
    "command",
    [
        "<#\ngit push\n#>",
        "Get-Item a  # then; git push",
        "$text = @'\n'; git push; '\n'@",
        'Write-Host "a; git push; b"',
        "$push = { git push }",
    ],
)
def test_words_of_powershell_that_are_no_push_are_left_out(command):
    assert found(command, powershell=True) == []


def test_a_brace_of_powershell_hides_no_change_of_the_branch():
    command = "if($x){git branch -u fork/work}; git push"
    assert found(command, powershell=True) == []


def test_a_path_from_the_top_is_read_as_its_shell_reads_it():
    """Git Bash alone gives a drive as /c, and /tmp a folder of its own."""
    drive = pushes("cd /c/a/r/b && git push", False, HERE)
    if os.name == "nt":
        assert drive == [(Path("c:/a/r/b"), None)]
        assert found("cd /tmp/a && git push") == []
        assert found("cd /c/a; git push", powershell=True) == []
    else:
        assert drive == [(Path("/c/a/r/b"), None)]

"""`standards try`: what a change to the check adds and removes."""

import base64
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from conftest import Repository, stand_in
from test_mark import GitHub

TESTS = Path(__file__).parent
ROOT = TESTS.parent
README = "# Planted\n\nA planted repository.\n"
# A gh that is signed in, asked for that sign-in as git asks.
GH = """import sys

if sys.argv[1:] == ["auth", "git-credential", "get"]:
    print("username=planted")
    print("password=signed-in")
"""
# Stands for the commit the command was installed from.
INSTALLED = "5" * 40
MANIFEST = (
    '[build-system]\nrequires = ["setuptools>=75"]\n'
    'build-backend = "setuptools.build_meta"\n\n'
    '[project]\nname = "savannainstitute-standards"\nversion = "0"\n\n'
    '[project.scripts]\n{script} = "stub:main"\n\n'
    '[tool.setuptools]\npy-modules = ["stub"]\n'
)
# A check that reports each file whose name starts with one of its words.
STUB = """import sys
from pathlib import Path


def main():
    if "--help" in sys.argv:
        return 0
    words = {words}
    names = sorted(path.name for path in Path().iterdir())
    found = [name for name in names if name.startswith(words)]
    print("Checking commit")
    print("\\n== Rules")
    for name in found:
        print(f"{{name}}:0: error: planted")
    print("Read", Path.cwd() / "seen.txt", "in {time}")
    if any(name.startswith("new-") for name in found):
        print("asked", *sys.argv[1:])
    print("failed" if found else "passed")
    print("\\n== Summary")
    return 1 if found else 0
"""


def stub(words, time="3ms", script="standards"):
    """Return the files of a version whose check looks for these words."""
    return {
        "README.md": README,
        "pyproject.toml": MANIFEST.format(script=script),
        "stub.py": STUB.format(words=words, time=time),
    }


class Organization:
    """A clone of the standards repository and the repositories beside it."""

    def __init__(self, root):
        """Start with no repository and no version of the check."""
        self.root = root
        self.standards = Repository(root / "standards", ".github")
        self.data = root / "data"
        self.github = GitHub(self.standards, self.data, root / "github.json")
        self.repositories = []
        self.github.change(repositories=[], calls=[])

    def versions(self, main, change):
        """Put main's files on main, and the change's on a branch here."""
        self.standards.commit(main)
        self.standards.push()
        self.standards.git("switch", "-q", "-c", "work")
        self.standards.commit(change)

    def add(self, name, *commits, visibility="public", **fields):
        """Add a repository holding these (files, message) commits."""
        repository = Repository(self.root / "organization", name)
        for files, message in commits:
            repository.commit(files, message)
        if commits:
            repository.push()
        listed = {
            "name": name,
            "full_name": f"savannainstitute/{name}",
            "visibility": visibility,
            "archived": False,
            "clone_url": repository.origin.as_posix(),
        }
        self.repositories.append(listed | fields)
        self.github.change(repositories=self.repositories)

    def holds(self, name, *files, **listed):
        """Add a repository of one commit that holds these files."""
        content = {file: "x\n" for file in files}
        self.add(name, (content, "Start"), **listed)

    def run(self, *arguments, folder=None, **variables):
        """Run standards try in the clone of the standards repository."""
        script = str(TESTS / "github_stand_in.py")
        state = str(self.github.path)
        path = stand_in(self.root / "programs", "gh", GH)
        env = {**os.environ, "PATH": path, "STANDARDS_DATA": str(self.data)}
        return subprocess.run(
            [sys.executable, script, state, INSTALLED, "try", *arguments],
            cwd=folder or self.standards.folder,
            env=env | variables,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def pull_request_text(self):
        """Return what the run wrote for the pull request."""
        return (self.data / "try" / "pull-request.md").read_text("utf-8")


@pytest.fixture
def organization(tmp_path):
    """Return an organization with no repository yet."""
    return Organization(tmp_path)


def section(text, name):
    """Return the part of the output about one repository."""
    after = text.split(f"### savannainstitute/{name}\n", 1)[1]
    return after.split("\n### ", 1)[0]


def test_a_finding_the_change_adds_is_the_only_line_added(organization):
    organization.versions(stub(("old-",)), stub(("old-", "new-"), time="7ms"))
    organization.holds("open-one", "new-a.txt", "old-b.txt")
    organization.holds("open-two", "old-c.txt")
    result = organization.run()
    assert result.returncode == 0, result.stdout
    part = section(organization.pull_request_text(), "open-one")
    changed = [x for x in part.splitlines() if x.startswith(("+ ", "- "))]
    assert changed == [
        "+ new-a.txt:0: error: planted",
        "+ asked check --this-version --no-tests",
    ]
    assert part in result.stdout
    part = section(organization.pull_request_text(), "open-two")
    assert "No difference." in part


def test_a_finding_the_change_drops_is_shown_as_removed(organization):
    organization.versions(stub(("old-",)), stub(("gone-",)))
    organization.holds("open-one", "old-a.txt")
    result = organization.run()
    part = section(organization.pull_request_text(), "open-one")
    assert "- old-a.txt:0: error: planted" in part, result.stdout
    assert "main: failed. The change: passed." in part
    assert not any(line.startswith("+ old-") for line in part.splitlines())


def test_what_an_install_prints_is_no_difference(organization):
    """The first version to run installs what the second finds kept."""
    main = stub(("old-",))
    install = '"Node packages", "added 5 packages", "Start at  09:10:11"'
    main["stub.py"] = main["stub.py"].replace(
        'print("\\n== Rules")',
        f'print(*({install}, "passed"), sep="\\n")\n    print("\\n== Rules")',
    )
    main["stub.py"] = main["stub.py"].replace(
        '"Node packages",', '"\\n== Node packages",'
    )
    change = stub(("old-",))
    change["stub.py"] = change["stub.py"].replace(
        'print("\\n== Rules")',
        'print("\\n== Node packages\\npassed")\n    print("\\n== Rules")',
    )
    organization.versions(main, change)
    organization.holds("open-one", "old-a.txt")
    result = organization.run()
    part = section(organization.pull_request_text(), "open-one")
    assert "No difference." in part, result.stdout


def test_asked_for_tests_neither_version_leaves_them_out(organization):
    organization.versions(stub(("old-",)), stub(("old-", "new-")))
    organization.holds("open-one", "new-a.txt")
    result = organization.run("--tests")
    text = organization.pull_request_text()
    assert "+ asked check --this-version\n" in text, result.stdout
    assert "--no-tests" not in text


def test_nothing_of_a_private_repository_goes_in_the_pull_request(
    organization,
):
    organization.versions(stub(("old-",)), stub(("old-", "new-")))
    organization.holds("open-one", "new-a.txt")
    organization.holds("hidden-one", "new-b.txt", visibility="private")
    organization.holds("hidden-inner", "new-c.txt", visibility="internal")
    organization.holds(
        "hidden-lost",
        "new-d.txt",
        visibility="private",
        clone_url=(organization.root / "no" / "hidden-lost.git").as_posix(),
    )
    organization.holds("gone-one", "new-e.txt", archived=True)
    organization.add("open-bare")
    result = organization.run()
    assert result.returncode == 2, result.stdout
    text = organization.pull_request_text()
    assert "new-a.txt:0: error: planted" in text
    assert "has no commit" in section(text, "open-bare")
    for private in ("hidden", "new-b", "new-c", "new-d"):
        assert private not in text
    for name in ("open-one", "open-bare", "hidden-one", "hidden-inner"):
        assert f"savannainstitute/{name}" in result.stdout
    assert "savannainstitute/hidden-lost" in result.stdout
    assert "+ new-b.txt:0: error: planted" in result.stdout
    assert "gone-one" not in result.stdout + text
    assert str(organization.data / "try" / "pull-request.md") in result.stdout
    state = organization.github.state
    assert set(state["calls"]) == {"GET"}
    assert state["pulls"] == state["statuses"] == []


class Asking(BaseHTTPRequestHandler):
    """A repository address that asks who calls, and then holds nothing."""

    def do_GET(self):
        """Keep what the call signed in with; ask for it where it did not."""
        sent = self.headers.get("Authorization")
        self.server.sent.append(sent)
        self.send_response(404 if sent else 401)
        self.send_header("WWW-Authenticate", 'Basic realm="planted"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *_):
        """Write nothing."""


def test_a_private_repository_is_cloned_with_ghs_sign_in(organization):
    organization.versions(stub(("old-",)), stub(("old-",)))
    server = ThreadingHTTPServer(("127.0.0.1", 0), Asking)
    server.sent = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}/hidden-one.git"
    organization.holds(
        "hidden-one", "a.txt", visibility="private", clone_url=address
    )
    # This computer's own settings name a helper that would ask the person.
    result = organization.run(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        NO_PROXY="127.0.0.1",
    )
    server.shutdown()
    signed = base64.b64encode(b"planted:signed-in").decode()
    assert f"Basic {signed}" in server.sent, result.stdout


def test_no_folder_of_this_computer_goes_in_the_pull_request(organization):
    organization.versions(stub(("old-",)), stub(("old-", "new-")))
    organization.holds("open-one", "new-a.txt")
    result = organization.run()
    text = organization.pull_request_text()
    assert "Read seen.txt in 3ms" in text, result.stdout
    for folder in (organization.root, Path.home()):
        assert str(folder) not in text
        assert folder.as_posix() not in text


def test_a_main_with_no_standards_command_leaves_every_line_added(
    organization,
):
    old = stub(("old-",), script="standards-rules")
    organization.versions(old, stub(("old-",)))
    organization.holds("open-one", "old-a.txt")
    result = organization.run()
    assert result.returncode == 0, result.stdout
    text = organization.pull_request_text()
    assert "main has no standards command" in text
    assert "+ old-a.txt:0: error: planted" in section(text, "open-one")


def test_a_version_uv_cannot_start_stops_before_any_repository(organization):
    broken = {"pyproject.toml": '[project]\nscripts = {standards = "a:b"}\n'}
    organization.versions(stub(("old-",)), broken)
    organization.holds("open-one", "old-a.txt")
    result = organization.run()
    assert result.returncode == 2, result.stdout
    assert "Nothing was tried" in result.stdout
    assert "open-one" not in result.stdout


def test_work_that_is_not_committed_is_not_tried(organization):
    organization.versions(stub(("old-",)), stub(("new-",)))
    organization.standards.write({"stub.py": STUB})
    result = organization.run()
    assert result.returncode == 2, result.stdout
    assert "not committed" in result.stdout
    assert organization.github.state["calls"] == []


def test_try_runs_in_a_clone_of_the_standards_repository(
    organization, repository
):
    repository.commit({"README.md": README})
    result = organization.run(folder=repository.folder)
    assert result.returncode == 2, result.stdout
    assert "in a clone of savannainstitute/.github" in result.stdout


def package():
    """Return this package's files, as a commit of the standards repository."""
    files = {
        path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8")
        for path in (ROOT / "src" / "standards").rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    manifest = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    return {"README.md": README, "pyproject.toml": manifest, **files}


def test_each_version_of_the_check_reads_a_repository_whole(organization):
    """The change finds a word in an old commit's message alone."""
    main = package()
    rules = "src/standards/rules_check.py"
    found = r"noreply@anthropic\.com"
    assert found in main[rules]
    change = {rules: main[rules].replace(found, f"{found}|PLANTED-WORD")}
    organization.versions(main, change)
    organization.add(
        "open-planted",
        ({"README.md": README}, "Start with PLANTED-WORD"),
        ({"notes/a.txt": "one\n"}, "Add a note"),
    )
    organization.add("open-clean", ({"README.md": README}, "Start"))
    result = organization.run()
    assert result.returncode == 0, result.stdout
    text = organization.pull_request_text()
    part = section(text, "open-planted")
    assert "+ commits:1: error: attribution" in part, result.stdout
    assert "main: passed. The change: failed." in part
    assert "No difference." in section(text, "open-clean"), result.stdout

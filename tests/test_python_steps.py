"""The Python tests run in an environment made from what declares it."""

import re
from itertools import count
from pathlib import Path

import pytest
from conftest import stand_in

from standards import checkout, python_steps
from standards.machine import StepFailedError
from standards.run import Run

PROJECT = (
    '[build-system]\nrequires = ["setuptools>=75"]\n'
    'build-backend = "setuptools.build_meta"\n\n'
    '[project]\nname = "planted"\nversion = "0.1.0"\n\n'
    '[tool.setuptools.packages.find]\nwhere = ["src"]\n'
)
PACKAGE = {
    "pyproject.toml": PROJECT,
    "src/planted/__init__.py": '"""Planted."""\n',
    "src/planted/sums.py": '"""Sums."""\n\n\ndef add(a, b):\n'
    '    """Return the sum."""\n    return a + b\n\n\n'
    'def less(a, b):\n    """Return the difference."""\n    return a - b\n',
    "tests/test_sums.py": "from planted import sums\n\n\n"
    "def test_add():\n    assert sums.add(1, 2) == 3\n",
}

# Its build writes a module that git ignores, as setuptools-scm does.
BUILT = {
    **PACKAGE,
    "setup.py": "from pathlib import Path\n\nfrom setuptools import setup\n\n"
    'Path("src/planted/built.py").write_text("VALUE = 3\\n")\nsetup()\n',
    ".gitignore": "src/planted/built.py\n",
    "tests/test_sums.py": "from planted import built, sums\n\n\n"
    "def test_add():\n    assert sums.add(1, 2) == built.VALUE\n",
}
CONDA = (
    "name: planted\nchannels:\n  - conda-forge\n"
    "dependencies:\n  - python=3.13\n  - pip\n"
)


@pytest.fixture
def start(repository, tmp_path):
    """Return a function that commits files and gives a run on the commit.

    With no files it gives another run on the same commit.
    """
    # conda on Windows cannot run pip from a temporary folder with a space.
    folders = (tmp_path / f"run-{number}" for number in count(1))

    def make(files=None):
        if files is not None:
            repository.commit(files)
        return Run(checkout.at(repository.folder, None), next(folders))

    return make


def state_of(run):
    """Make the environment, run the tests and return their state."""
    assert python_steps.environment(run).state == "passed"
    return python_steps.tests(run).state


def test_a_file_the_build_writes_is_there_on_a_second_check(start):
    """What the first build wrote is gone by then, as in a clean clone."""
    run = start(BUILT)
    first = state_of(run)
    (run.checkout.folder / "src/planted/built.py").unlink()
    assert [first, state_of(start())] == ["passed", "passed"]


def test_a_package_and_a_version_of_a_later_commit_are_installed(start):
    """What the first install wrote is still in the folder."""
    listed = PROJECT.replace('where = ["src"]', 'include = ["planted*"]')
    dynamic = listed.replace('version = "0.1.0"', 'dynamic = ["version"]')
    dynamic += '\n[tool.setuptools.dynamic]\nversion = {attr = "planted.V"}\n'
    test = (
        "from importlib import metadata\n\nimport planted\n\n\n"
        "def test_version():\n"
        '    assert metadata.version("planted") == planted.V\n'
    )
    run = start(
        {
            "pyproject.toml": dynamic,
            "planted/__init__.py": 'V = "1.0"\n',
            "tests/test_a.py": test,
        }
    )
    assert state_of(run) == "passed"
    later = start(
        {
            "planted/__init__.py": 'V = "2.0"\n',
            "planted_more/__init__.py": "W = planted = 1\n",
            "tests/test_b.py": "import planted_more\n\n\n"
            "def test_more():\n    assert planted_more.W == 1\n",
        }
    )
    assert state_of(later) == "passed"


def test_a_project_is_tested_and_its_coverage_reported(start, capsys):
    """Of the 4 lines that run in sums.py, the body of less() does not."""
    run = start(PACKAGE)
    assert python_steps.environment(run).state == "passed"
    assert python_steps.tests(run).state == "passed"
    assert run.reports == [run.report("python.xml")]
    text = run.reports[0].read_text(encoding="utf-8")
    assert 'lines-valid="4" lines-covered="3"' in text, text
    assert "1 passed" in capsys.readouterr().out


def test_a_project_that_does_not_install_fails_the_step(start):
    """The project asks for a Python no computer has yet."""
    needs = PROJECT.replace(
        'version = "0.1.0"', 'version = "0.1.0"\nrequires-python = ">=9"'
    )
    with pytest.raises(StepFailedError, match="did not install"):
        python_steps.environment(start({**PACKAGE, "pyproject.toml": needs}))


@pytest.mark.parametrize(
    ("text", "named"),
    [("[project\n", "does not parse"), ("project = 1\n", "is not a table")],
)
def test_a_manifest_that_cannot_be_read_fails_by_name(start, text, named):
    with pytest.raises(StepFailedError, match=named):
        python_steps.environment(start({**PACKAGE, "pyproject.toml": text}))


def test_the_check_itself_is_not_in_the_tests_environment(start):
    files = {
        **PACKAGE,
        "tests/test_sums.py": "import importlib.util\n\n"
        "import planted.sums\n\n\n"
        "def test_absent():\n"
        '    assert importlib.util.find_spec("standards") is None\n'
        "    assert planted.sums.add(1, 1) == 2\n",
    }
    run = start(files)
    python_steps.environment(run)
    assert python_steps.tests(run).state == "passed"


def test_tests_that_run_no_code_of_the_repository_fail_by_name(start):
    text = "def test_sum():\n    assert 1 + 1 == 2\n"
    run = start({**PACKAGE, "tests/test_sums.py": text})
    python_steps.environment(run)
    outcome = python_steps.tests(run)
    assert outcome.state == "failed"
    assert "none of the repository's code" in outcome.note


def test_a_repository_with_no_python_test_needs_no_environment(start):
    run = start({"a.py": '"""A."""\n'})
    assert python_steps.environment(run).state == "not needed"
    assert python_steps.tests(run).state == "not needed"


# It says where its home is, and holds what conda would read from there.
CONDA_READS = """
import os
from pathlib import Path

home = Path(os.path.expanduser("~"))
print("home", home)
settings = Path(os.environ["XDG_CONFIG_HOME"])
for path in (*home.rglob("*"), *settings.rglob("*")):
    if path.is_file():
        print("read", path.read_text())
print("read", Path(os.environ["NETRC"]).read_text())
raise SystemExit(1)
"""


@pytest.mark.parametrize("named", [False, True], ids=["home", "named"])
def test_a_persons_settings_reach_conda_in_a_home_of_the_runs_own(
    repository, tmp_path, monkeypatch, capsys, named
):
    """A person can also name the two places that are not under the home."""
    home, other = tmp_path / "home", tmp_path / "other"
    place = other if named else home
    settings = "xdg" if named else ".config"
    for path in (
        *(home / ".condarc", home / ".conda" / ".condarc"),
        *(home / ".conda" / "condarc", home / ".conda/condarc.d/a.yml"),
        *(place / settings / "conda" / ".condarc", place / ".netrc"),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"set in {path.relative_to(tmp_path).as_posix()}")
    (home / ".conda" / "environments.txt").write_text("the person's list")
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(home))
    for name, path in (("XDG_CONFIG_HOME", settings), ("NETRC", ".netrc")):
        monkeypatch.delenv(name, raising=False)
        if named:
            monkeypatch.setenv(name, str(other / path))
    programs = stand_in(tmp_path / "programs", "conda", CONDA_READS)
    monkeypatch.setenv("PATH", programs)
    repository.commit({"environment.yml": CONDA, "tests/test_a.py": "\n"})
    run = Run(checkout.at(repository.folder, None), tmp_path / "run")
    with pytest.raises(StepFailedError, match="did not make"):
        python_steps.environment(run)
    printed = capsys.readouterr().out
    own = Path(re.search("^home (.*)$", printed, re.M)[1])
    assert own.is_relative_to(tmp_path / "run")
    where = "other" if named else "home"
    assert sorted(re.findall("^read set in (.*)$", printed, re.M)) == sorted(
        [
            *("home/.condarc", "home/.conda/.condarc", "home/.conda/condarc"),
            *("home/.conda/condarc.d/a.yml", f"{where}/.netrc"),
            f"{where}/{settings}/conda/.condarc",
        ]
    )
    assert "the person's list" not in printed


@pytest.mark.needs("conda, and the conda-forge channel")
def test_an_environment_yml_gives_a_conda_environment(start):
    """The test reads the variable conda sets for the prefix it activates."""
    run = start(
        {
            "environment.yml": CONDA,
            "tests/test_a.py": "import os\nimport sys\n\n\n"
            "def test_active():\n"
            '    assert os.path.samefile(os.environ["CONDA_PREFIX"], '
            "sys.prefix)\n",
        }
    )
    assert python_steps.environment(run).state == "passed"
    assert python_steps.tests(run).state == "passed"
    assert (run.folder / "conda" / "conda-meta").is_dir()


@pytest.mark.needs("conda, and the conda-forge channel")
def test_a_built_file_is_there_again_in_a_conda_environment(start):
    files = {**BUILT, "environment.yml": CONDA + "  - pip:\n      - -e .\n"}
    assert [state_of(start(files)), state_of(start())] == ["passed", "passed"]


@pytest.mark.needs("conda, and the conda-forge channel")
def test_a_copy_pip_made_of_the_project_follows_the_commit(start):
    """environment.yml asks for `.`, which pip copies, and the code changes."""
    first = {
        "environment.yml": CONDA + "  - pip:\n      - .\n",
        "pyproject.toml": PROJECT,
        "src/planted/__init__.py": "V = 1\n",
        "tests/test_a.py": "import planted\n\n\n"
        "def test_value():\n    assert planted.V == 1\n",
    }
    second = {
        path: first[path].replace("1", "2")
        for path in ("src/planted/__init__.py", "tests/test_a.py")
    }
    run = start(first)
    python_steps.environment(run)
    assert "1 passed" in run.call(*run.python.start, "-m", "pytest")[1]
    run = start(second)
    python_steps.environment(run)
    assert "1 passed" in run.call(*run.python.start, "-m", "pytest")[1]

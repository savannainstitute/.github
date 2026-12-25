"""The Python tests run in an environment made from what declares it."""

from pathlib import Path

import pytest

from standards import checkout, python_steps
from standards.machine import CannotRunError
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
def start(repository, data, tmp_path):
    """Return a function that commits files and gives a run on the commit.

    With no files it gives another run on the same commit.
    """

    def make(files=None):
        if files is not None:
            repository.commit(files)
        home = tmp_path / "data"
        run = Run(checkout.prepare(repository.folder, "HEAD", home), data)
        run.report("").mkdir(exist_ok=True)
        return run

    return make


def key(run):
    """Return the environment's key for a run."""
    return python_steps.key(run, "project")


def test_the_environment_is_kept_until_what_declares_it_changes(start):
    first = key(start(PACKAGE))
    edited = PACKAGE["src/planted/sums.py"] + "\nTOTAL = add(1, 2)\n"
    assert key(start({"src/planted/sums.py": edited})) == first
    needs = PROJECT.replace("[tool", 'dependencies = ["tomli"]\n\n[tool', 1)
    assert key(start({"pyproject.toml": needs})) != first


def state_of(run):
    """Make the environment, run the tests and return their state."""
    assert python_steps.environment(run).state == "passed"
    return python_steps.tests(run).state


def test_a_file_the_build_writes_is_there_on_a_second_check(start):
    """The clean checkout of each run removes what the first build wrote."""
    first, second = state_of(start(BUILT)), state_of(start())
    # A new environment, whose build uv could take from its cache.
    third = state_of(start({"requirements.txt": "# None.\n"}))
    assert [first, second, third] == ["passed"] * 3


def test_a_package_and_a_version_of_a_later_commit_are_installed(start):
    """The environment is kept, and the project's own install is not."""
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
    assert key(later) == key(run)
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


def test_a_kept_environment_that_cannot_be_read_is_named(start):
    run = start(PACKAGE)
    assert python_steps.environment(run).state == "passed"
    Path(run.python.path).unlink()
    with pytest.raises(CannotRunError, match="uv could not list"):
        python_steps.environment(start())


def test_what_came_from_the_checkout_is_told_apart(tmp_path):
    """A package of conda's names a folder of the computer that built it."""
    top = tmp_path / "a checkout"
    (top / "sub").mkdir(parents=True)
    listed = (
        f"-e {top.as_uri()}\npip @ file:///opt/feedstock/work\nruff==0.17.0\n"
        f"sub @ {(top / 'sub').as_uri()}\nother @ {tmp_path.as_uri()}\n"
    )
    assert python_steps.installed_from(top, listed) == [
        "--editable",
        str(top.resolve()),
        str((top / "sub").resolve()),
    ]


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
    assert (run.checkout.home / "conda" / "conda-meta").is_dir()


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

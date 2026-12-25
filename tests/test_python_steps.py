"""The Python tests run in an environment made from what declares it."""

import pytest

from standards import checkout, python_steps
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


@pytest.fixture
def start(repository, data, tmp_path):
    """Return a function that commits files and gives a run on them."""

    def make(files):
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


def test_a_new_package_folder_asks_a_new_environment(start):
    first = key(start(PACKAGE))
    assert key(start({"src/other/__init__.py": ""})) != first


def test_a_version_read_from_the_code_asks_one_for_each_commit(start):
    dynamic = PROJECT.replace('version = "0.1.0"', 'dynamic = ["version"]')
    first = key(start({**PACKAGE, "pyproject.toml": dynamic}))
    assert key(start({"README.md": "# A\n"})) != first


def test_a_project_is_tested_and_its_coverage_reported(start, capsys):
    """Of the 4 lines that run in sums.py, the body of less() does not."""
    run = start(PACKAGE)
    assert python_steps.environment(run).state == "passed"
    assert python_steps.tests(run).state == "passed"
    assert run.reports == [run.report("python.xml")]
    text = run.reports[0].read_text(encoding="utf-8")
    assert 'lines-valid="4" lines-covered="3"' in text, text
    assert "1 passed" in capsys.readouterr().out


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
            "environment.yml": "name: planted\nchannels:\n  - conda-forge\n"
            "dependencies:\n  - python=3.13\n  - pip\n",
            "tests/test_a.py": "import os\nimport sys\n\n\n"
            "def test_active():\n"
            '    assert os.path.samefile(os.environ["CONDA_PREFIX"], '
            "sys.prefix)\n",
        }
    )
    assert python_steps.environment(run).state == "passed"
    assert python_steps.tests(run).state == "passed"
    assert (run.checkout.home / "conda" / "conda-meta").is_dir()

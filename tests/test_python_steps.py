"""The Python tests run in an environment made from what declares it."""

import json
import re
import shutil
import subprocess
import tomllib
from itertools import count
from pathlib import Path

import pytest
from conftest import stand_in

from standards import check, checkout, python_steps, render_rules, tools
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


def fault_in(text):
    """Return what tomllib says is wrong with the text."""
    with pytest.raises(tomllib.TOMLDecodeError) as error:
        tomllib.loads(text)
    return str(error.value)


@pytest.mark.parametrize(
    ("text", "named"),
    [
        (
            "[project\n",
            "pyproject.toml cannot be read. Correct the place this names: "
            + fault_in("[project\n"),
        ),
        (
            "project = 1\n",
            "In pyproject.toml, project has to be a section of its own. Write "
            "the line [project], and below it a line for each of its settings, "
            'such as name = "a-package".',
        ),
    ],
    ids=["a-header-cut-short", "a-project-that-is-a-number"],
)
def test_a_manifest_that_cannot_be_read_fails_by_name(start, text, named):
    with pytest.raises(StepFailedError) as error:
        python_steps.environment(start({**PACKAGE, "pyproject.toml": text}))
    assert str(error.value) == named


# How a message names the two packages the check brings.
OWN = " and ".join(python_steps.pins()).replace("==", " ")
# The summary prints a message above the step's lines and again below them.
LINES = "This step's lines say why."


def with_extras(*lines):
    """Return PACKAGE with these lines as its optional dependencies."""
    table = "\n[project.optional-dependencies]\n" + "\n".join(lines) + "\n"
    return {**PACKAGE, "pyproject.toml": PROJECT + table}


@pytest.mark.parametrize(
    "extras",
    [
        ('test = ["six"]',),
        ('test = ["six"]', 'absent = ["six==99999"]'),
    ],
    ids=["alone", "beside-one-that-cannot-install"],
)
def test_a_package_the_test_extra_alone_lists_is_there(start, extras):
    """The test imports six, which neither the project nor pytest needs."""
    test = "import six\n" + PACKAGE["tests/test_sums.py"]
    run = start({**with_extras(*extras), "tests/test_sums.py": test})
    assert state_of(run) == "passed"
    assert run.reports == [run.report("python.xml")]


def test_a_test_extra_that_asks_for_an_older_pytest_fails_by_name(start):
    run = start(with_extras('test = ["pytest<9"]'))
    with pytest.raises(StepFailedError, match="did not install") as raised:
        python_steps.environment(run)
    assert "under test" in str(raised.value)
    assert f"the check's own {OWN}" in str(raised.value)


def test_optional_dependencies_that_are_no_table_fail_by_name(start):
    """The word pytest holds the word test, and the summary is whole."""
    text = PROJECT.replace(
        'version = "0.1.0"',
        'version = "0.1.0"\noptional-dependencies = "pytest"',
    )
    run = start({**PACKAGE, "pyproject.toml": text})
    outcome = check.answer(run, python_steps.environment)
    assert outcome.state == "failed"
    assert "[project.optional-dependencies]" in outcome.note
    assert 'test = ["a-package"]' in outcome.note
    run.outcomes["Python environment"] = outcome
    told, ending = check.summary(run)
    assert told == f"  failed         Python environment: {outcome.note}"
    assert ending.startswith("The check failed on commit ")


# It prints its arguments, and fails an install where the test asks for that.
UV = """
import json
import sys

print("uv", json.dumps(sys.argv[1:]))
raise SystemExit({failing} and sys.argv[1] == "pip")
"""
# It makes the file the run looks for in a new environment.
CONDA_MAKES = """
import os
import sys
from pathlib import Path

name = "python.exe" if os.name == "nt" else "bin/python"
python = Path(sys.argv[sys.argv.index("--prefix") + 1]) / name
python.parent.mkdir(parents=True, exist_ok=True)
python.touch()
"""


def installs(printed):
    """Return what each install asks uv for, after the interpreter."""
    given = [
        json.loads(line) for line in re.findall("^uv (.*)$", printed, re.M)
    ]
    asked = [arguments for arguments in given if arguments[0] == "pip"]
    for arguments in asked:
        assert arguments[:4] == ["pip", "install", "--quiet", "--python"]
    return [arguments[5:] for arguments in asked]


@pytest.fixture
def stand_in_uv(tmp_path, monkeypatch):
    """Return a function that puts a stand-in uv first on the PATH."""

    def make(*, failing=False):
        code = UV.format(failing=failing)
        folder = tmp_path / "programs"
        monkeypatch.setenv("PATH", stand_in(folder, "uv", code))

    return make


@pytest.mark.parametrize(
    "manifest",
    [PROJECT, "", "[tool.ruff]\nline-length = 79\n"],
    ids=["no-extra", "empty", "ruff-alone"],
)
def test_a_project_with_no_test_extra_is_installed_by_itself(
    start, stand_in_uv, capsys, manifest
):
    stand_in_uv()
    run = start({**PACKAGE, "pyproject.toml": manifest})
    python_steps.environment(run)
    own = ["--editable", str(run.checkout.folder)]
    asked = installs(capsys.readouterr().out)
    assert asked == [[*own, *python_steps.pins()]]


def test_an_empty_test_extra_is_asked_for(start, stand_in_uv, capsys):
    stand_in_uv()
    python_steps.environment(start(with_extras("test = []")))
    asked = installs(capsys.readouterr().out)
    assert asked == [["--editable", ".[test]", *python_steps.pins()]]


def test_an_install_that_fails_names_no_extra_where_none_is(
    start, stand_in_uv
):
    stand_in_uv(failing=True)
    with pytest.raises(StepFailedError, match="did not install") as raised:
        python_steps.environment(start(PACKAGE))
    assert "under test" not in str(raised.value)
    assert f"the check's own {OWN}. {LINES}" in str(raised.value)


@pytest.fixture
def conda_project(start, tmp_path):
    """Return a run on a project whose environment.yml installs its extra."""
    stand_in(tmp_path / "programs", "conda", CONDA_MAKES)
    listed = CONDA + "  - pip:\n      - -e .[test]\n"
    return start({**with_extras('test = ["six"]'), "environment.yml": listed})


def test_a_conda_project_is_not_installed_a_second_time(
    conda_project, stand_in_uv, capsys
):
    """Its environment.yml installs it, and the check adds the pins alone."""
    stand_in_uv()
    assert python_steps.environment(conda_project).state == "passed"
    assert installs(capsys.readouterr().out) == [python_steps.pins()]


def test_a_conda_project_is_told_that_the_checks_own_two_did_not_install(
    conda_project, stand_in_uv
):
    stand_in_uv(failing=True)
    with pytest.raises(StepFailedError, match="did not install") as raised:
        python_steps.environment(conda_project)
    assert str(raised.value).startswith(f"The check's own {OWN} did not")
    assert f"{LINES} Where environment.yml" in str(raised.value)
    assert "pyproject.toml" not in str(raised.value)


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


# As pytest it writes counts with no test left out; a coverage report fails.
NO_REPORT = """
import sys
from pathlib import Path

for argument in sys.argv:
    if argument.startswith("--needs-report="):
        counts = Path(argument.partition("=")[2])
        counts.write_text('{"dropped": 0, "pytest_cov": false}')
raise SystemExit("report" in sys.argv)
"""


def test_a_coverage_report_that_fails_is_told_where_to_read_why(
    start, tmp_path
):
    run = start({"a.py": "VALUE = 1\n"})
    folder = tmp_path / "programs"
    stand_in(folder, "python", NO_REPORT)
    program = shutil.which("python", path=str(folder))
    run.python = python_steps.Python(program, [program], run.env)
    outcome = python_steps.tests(run)
    assert outcome.state == "failed"
    assert outcome.note == (
        "Coverage could not report. This step's lines say why."
    )


def with_pytest_cov(options):
    """Return a project that lists pytest-cov, with these options in addopts."""
    settings = {"pytest.ini": f"[pytest]\naddopts = {options}\n"}
    return {**with_extras('test = ["pytest-cov"]'), **settings}


def test_a_setting_that_turns_on_pytest_cov_fails_by_name(start):
    """With pytest-cov measuring, the check's own coverage gets no data."""
    run = start(with_pytest_cov("--cov=planted"))
    python_steps.environment(run)
    outcome = python_steps.tests(run)
    assert outcome.state == "failed"
    assert "turn on pytest-cov" in outcome.note
    assert "Take --cov out of the settings" in outcome.note
    assert "none of the repository's code" not in outcome.note


@pytest.mark.parametrize("options", ["", "--cov=planted --no-cov"])
def test_pytest_cov_that_measures_nothing_leaves_the_tests_passing(
    start, options
):
    run = start(with_pytest_cov(options))
    assert state_of(run) == "passed"
    assert run.reports == [run.report("python.xml")]


def test_pytest_cov_measures_in_a_project_with_no_code_as_it_did(start):
    """The check measures nothing there, so the two do not meet."""
    files = with_pytest_cov("--cov")
    empty = files["pyproject.toml"].replace(
        '[tool.setuptools.packages.find]\nwhere = ["src"]\n',
        "[tool.setuptools]\npackages = []\n",
    )
    test = "def test_sum():\n    assert 1 + 1 == 2\n"
    kept = {"pytest.ini": files["pytest.ini"], "tests/test_sum.py": test}
    assert state_of(start({"pyproject.toml": empty, **kept})) == "passed"


def configured(options, *, code):
    """Return a project's files with these options in pytest's addopts."""
    settings = {"pytest.ini": f"[pytest]\naddopts = {options}\n"}
    if code:
        return {**PACKAGE, **settings}
    test = "def test_sum():\n    assert 1 + 1 == 2\n"
    return {"tests/test_sum.py": test, **settings}


CODE = pytest.mark.parametrize("code", [False, True], ids=["no-code", "code"])


@pytest.mark.parametrize(
    ("options", "said"),
    [
        ("-k add", "1 test, named in this step's lines, did not run: "),
        ("-k absent", "2 tests, named in this step's lines, did not run: "),
    ],
    ids=["one", "two"],
)
def test_a_setting_that_deselects_a_test_fails_the_tests(
    start, capsys, options, said
):
    more = "\n\ndef test_less():\n    assert sums.less(3, 1) == 2\n"
    files = configured(options, code=True)
    files["tests/test_sums.py"] += more
    run = start(files)
    python_steps.environment(run)
    with pytest.raises(StepFailedError) as raised:
        python_steps.tests(run)
    assert str(raised.value).startswith(said)
    assert "-k, -m, --deselect" in str(raised.value)
    assert "  tests/test_sums.py::test_less" in capsys.readouterr().out


def test_a_failing_test_fails_the_tests_with_no_word_of_a_setting(start):
    files = configured("-x", code=False)
    files["tests/test_sum.py"] = (
        "def test_a():\n    assert 1 + 1 == 3\n\n\n"
        "def test_b():\n    assert 1 + 1 == 2\n"
    )
    run = start(files)
    python_steps.environment(run)
    outcome = python_steps.tests(run)
    assert (outcome.state, outcome.note) == ("failed", "")


@CODE
@pytest.mark.parametrize("options", ["--help", "-p no:standards_needs_count"])
def test_a_setting_that_keeps_pytest_from_its_tests_fails_by_name(
    start, options, code
):
    """The second is the name of the part of the plugin that counts."""
    run = start(configured(options, code=code))
    python_steps.environment(run)
    with pytest.raises(StepFailedError, match=r"^No test ran\. .*--help"):
        python_steps.tests(run)


@pytest.mark.parametrize("options", ["--fixtures", "--fixtures-per-test"])
def test_a_setting_that_lists_the_fixtures_alone_fails_by_name(start, options):
    """For these pytest collects the tests, and ends as passed whatever."""
    run = start(configured(options, code=False))
    python_steps.environment(run)
    with pytest.raises(StepFailedError, match="^1 test, .*--fixtures"):
        python_steps.tests(run)


@CODE
def test_a_setting_that_unloads_the_plugin_by_name_changes_nothing(
    start, capsys, code
):
    """The check names the plugin after the settings, so it is loaded."""
    files = configured("-p no:standards_needs", code=code)
    files["tests/test_gpu.py"] = (
        'import pytest\n\n\n@pytest.mark.needs("a GPU")\n'
        "def test_gpu():\n    assert 1 + 1 == 3\n"
    )
    assert state_of(start(files)) == "passed"
    assert "1 test(s) left out" in capsys.readouterr().out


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


def target_of(start, files):
    """Commit the files and return the Python ruff is to read them as."""
    run = start(files)
    return python_steps.ruff_target(run.checkout.folder, run.checkout.tracked)


def stated(value):
    """Return the files of a project whose requires-python is this TOML."""
    text = f'[project]\nname = "planted"\nrequires-python = {value}\n'
    return {"pyproject.toml": text}


@pytest.mark.parametrize(
    "files",
    [
        {"a.py": ""},
        {"pyproject.toml": "[tool.ruff]\nline-length = 79\n"},
        {"pyproject.toml": '[project]\nname = "planted"\n'},
        {"pyproject.toml": '[project]\ndynamic = ["requires-python"]\n'},
        {"pyproject.toml": '[tool.poetry.dependencies]\npython = "^3.11"\n'},
        {"setup.cfg": "[options]\npython_requires = >=3.11\n"},
        {"sub/pyproject.toml": '[project]\nrequires-python = ">=3.11"\n'},
    ],
    ids=[
        "no-pyproject",
        "no-project",
        "no-requires-python",
        "dynamic",
        "poetry",
        "setup-cfg",
        "a-subfolder-alone",
    ],
)
def test_a_project_that_states_no_requires_python_keeps_the_settings_own(
    start, files
):
    assert target_of(start, files) is None


def test_a_pyproject_that_is_gone_from_the_folder_states_no_python(
    repository, start
):
    run = start(stated('">=3.11"'))
    (repository.folder / "pyproject.toml").unlink()
    listed = run.checkout.tracked
    assert python_steps.ruff_target(run.checkout.folder, listed) is None


@pytest.mark.parametrize(
    ("line", "target"),
    [
        (">=3.11", "py311"),
        ("~=3.11", "py311"),
        (">=3.13", "py313"),
        (">=3.15", "py315"),
        (">=2.7", "py37"),
        (">=3", "py37"),
        (">=3.11.4", "py311"),
        (">3.11", "py311"),
        ("~=3.11.4", "py311"),
        ("==3.11.8", "py311"),
        ("==3.11.*", "py311"),
        (">=3.11,!=3.11.0", "py311"),
        (">=3.11,!=3.11.0,!=3.11.1", "py311"),
        (">=3.11,!=3.11.*", "py312"),
        (">=3.11,<4", "py311"),
    ],
)
def test_the_oldest_python_that_requires_python_allows_is_read(
    start, line, target
):
    assert target_of(start, stated(f'"{line}"')) == target


EXAMPLE = (
    "Write the oldest Python the code runs on, such as requires-python = "
    '">=3.11".'
)


@pytest.mark.parametrize(
    "line", ["<3.13", "<=3.12,!=3.9.*", "!=3.10", "!=3.10.*,!=3.11.*", ""]
)
def test_a_requires_python_with_no_oldest_python_fails_by_name(start, line):
    with pytest.raises(StepFailedError) as raised:
        target_of(start, stated(f'"{line}"'))
    assert str(raised.value) == (
        "In pyproject.toml, requires-python names no oldest Python. " + EXAMPLE
    )


@pytest.mark.parametrize(
    "line",
    [
        ">=3.16",
        ">=4",
        ">=3.12,<3.12",
        ">=2.7,<3",
        "==3.13.0rc1",
        "===3.11",
        "===newest",
    ],
)
def test_a_requires_python_that_allows_no_python_ruff_knows_fails_by_name(
    start, line
):
    with pytest.raises(StepFailedError) as raised:
        target_of(start, stated(f'"{line}"'))
    assert str(raised.value) == (
        f'In pyproject.toml, requires-python = "{line}" allows no Python from '
        "3.7 to 3.15. " + EXAMPLE
    )


@pytest.mark.parametrize(
    "value",
    ['"^3.11"', '"3.11"', '">=3.11.*"', "3.11", '[">=3.11"]'],
    ids=["a-caret", "no-operator", "a-star", "a-number", "a-list"],
)
def test_a_requires_python_that_is_no_range_in_quotes_fails_by_name(
    start, value
):
    with pytest.raises(StepFailedError) as raised:
        target_of(start, stated(value))
    assert str(raised.value) == (
        "In pyproject.toml, requires-python has to be a range of versions in "
        "quotes. " + EXAMPLE
    )


def test_the_versions_ruff_accepts_are_the_ones_the_check_picks_from():
    done = subprocess.run(
        tools.ruff("check", "--help"),
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    listed = re.search(
        r"--target-version <TARGET_VERSION>.*?possible values: ([^\]]*)\]",
        done.stdout,
        re.S,
    )[1]
    known = [f"py3{minor}" for minor in python_steps.RUFF_MINORS]
    # ruff wraps the list where the terminal is narrow.
    assert re.split(r",\s+", listed) == known


def test_the_rule_page_says_which_python_the_lint_reads():
    text = " ".join(render_rules.render().split())
    section = text.split("## The Python version the lint reads ")[1]
    section = section.split(" ## ")[0]
    settings = tomllib.loads(
        Path(tools.config_path("ruff.toml")).read_text("utf-8")
    )
    version = settings["target-version"].removeprefix("py3")
    first, *_, last = python_steps.RUFF_MINORS
    for words in (
        *("`requires-python`", "`pyproject.toml` at the top"),
        *(f"Python 3.{version}", f"from 3.{first} to 3.{last}"),
    ):
        assert words in section, words

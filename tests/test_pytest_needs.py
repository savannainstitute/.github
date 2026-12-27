"""Under --no-needs a needs marker alone leaves a test out, with a reason."""

import json

import pytest

pytest_plugins = ["pytester"]

SUITE = """
import pytest


def test_plain():
    assert 1 + 1 == 2


@pytest.mark.needs("a GPU")
def test_gpu():
    assert 2 * 2 == 4
"""

NO_REASON = """
import pytest


@pytest.mark.needs
def test_x():
    assert 1 + 1 == 2
"""


def test_marker_deselected_with_option(pytester):
    pytester.makepyfile(test_suite=SUITE)
    result = pytester.runpytest(
        "-p", "standards.pytest_needs", "--no-needs", "--strict-markers", "-s"
    )
    result.assert_outcomes(passed=1, deselected=1)
    result.stdout.fnmatch_lines(
        ["*1 test(s) left out because they need: a GPU*"]
    )


def test_marker_runs_without_option(pytester):
    pytester.makepyfile(test_suite=SUITE)
    result = pytester.runpytest(
        "-p", "standards.pytest_needs", "--strict-markers"
    )
    result.assert_outcomes(passed=2)


def test_missing_reason_is_an_error(pytester):
    pytester.makepyfile(test_suite=NO_REASON)
    result = pytester.runpytest(
        "-p", "standards.pytest_needs", "--no-needs", "--strict-markers"
    )
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(["*needs() requires a reason*"])


CHECK = ("-p", "standards.pytest_needs", "--no-needs", "--strict-markers")
DROPPED = (
    "Left out by the project's settings or a plugin; "
    'mark the test with needs("a reason") or take the setting out:'
)
TWO = """
import pytest


def test_one():
    assert 1 + 1 == 2


@pytest.mark.slow
def test_two():
    assert 2 * 2 == 4
"""
ONE_ID, TWO_ID = "test_suite.py::test_one", "test_suite.py::test_two"
ONLY_NEEDS = """
import pytest


@pytest.mark.needs("a GPU")
def test_gpu():
    assert 2 * 2 == 4
"""
# Each setting that keeps a collected test from running, and the tests it does.
DESELECTS = [
    ("-k one", [TWO_ID]),
    ('-m "not slow"', [TWO_ID]),
    (f"--deselect={TWO_ID}", [TWO_ID]),
    ("--collect-only", [ONE_ID, TWO_ID]),
    ("--co", [ONE_ID, TWO_ID]),
    ("--setup-only", [ONE_ID, TWO_ID]),
    ("--setup-plan", [ONE_ID, TWO_ID]),
]
IGNORES = ["--ignore=test_other.py", "--ignore-glob=*_other.py"]
DESELECTING_HOOK = """
def pytest_collection_modifyitems(config, items):
    gone = [item for item in items if item.name == "test_{}"]
    config.hook.pytest_deselected(items=gone)
    items[:] = [item for item in items if item not in gone]
"""


def set_options(pytester, options):
    """Write a project's settings file with these options in addopts."""
    pytester.makeini(
        f"[pytest]\naddopts = {options}\nmarkers =\n    slow: a slow test\n"
    )


def dropped(result):
    """Return the tests the run names as left out by a setting, or None."""
    lines = result.outlines
    if DROPPED not in lines:
        return None
    named = lines[lines.index(DROPPED) + 1 :]
    return [line.strip() for line in named if line.startswith("  ")]


@pytest.mark.parametrize(("options", "gone"), DESELECTS)
def test_a_setting_that_leaves_a_test_out_fails_and_names_it(
    pytester, options, gone
):
    pytester.makepyfile(test_suite=TWO)
    set_options(pytester, options)
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert dropped(result) == gone


def test_a_setting_that_leaves_every_test_out_fails_and_names_them(pytester):
    pytester.makepyfile(test_suite=TWO)
    set_options(pytester, "-k absent")
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert dropped(result) == [ONE_ID, TWO_ID]


def test_a_conftest_that_deselects_a_test_fails_and_names_it(pytester):
    pytester.makepyfile(test_suite=TWO)
    pytester.makeconftest(DESELECTING_HOOK.format("two"))
    set_options(pytester, "")
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert dropped(result) == [TWO_ID]


NAMED = """
import pytest


@pytest.mark.parametrize("name", ["caf\\u00e9", "tea"])
def test_name(name):
    assert name


@pytest.mark.needs("a GPU")
def test_gpu():
    assert 2 * 2 == 5


def test_two():
    assert 2 * 2 == 4
"""
# Each gives a test another id than the one pytest collected it under.
RENAMES = {
    "accents": """
def pytest_collection_modifyitems(items):
    for item in items:
        name = item.nodeid.encode("utf-8").decode("unicode_escape")
        item._nodeid = name
""",
    "accents-in-the-report": """
import pytest


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport():
    report = yield
    name = report.nodeid.encode("utf-8").decode("unicode_escape")
    report.nodeid = name
    return report
""",
    "one-name-for-all": """
def pytest_collection_modifyitems(items):
    for item in items:
        item._nodeid = "a test"
""",
}


@pytest.mark.parametrize("conftest", RENAMES.values(), ids=RENAMES)
def test_a_conftest_that_renames_the_tests_passes_where_each_ran(
    pytester, conftest
):
    pytester.makepyfile(test_suite=NAMED)
    pytester.makeconftest(conftest)
    result = pytester.runpytest(*CHECK)
    result.assert_outcomes(passed=3, deselected=1)
    assert result.ret == pytest.ExitCode.OK
    assert dropped(result) is None


@pytest.mark.parametrize("conftest", RENAMES.values(), ids=RENAMES)
def test_a_test_left_out_is_named_where_a_conftest_renames_the_tests(
    pytester, conftest
):
    pytester.makepyfile(test_suite=NAMED)
    pytester.makeconftest(conftest)
    set_options(pytester, "-k 'not two'")
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert dropped(result) == [TWO_ID]


def test_a_conftest_that_ends_the_run_as_passed_does_not_hide_a_test(pytester):
    """A project can turn a run with no test left into a passing one."""
    pytester.makepyfile(test_suite=TWO)
    pytester.makeconftest(
        "import pytest\n\n\n@pytest.hookimpl(trylast=True)\n"
        "def pytest_sessionfinish(session):\n    session.exitstatus = 0\n"
    )
    set_options(pytester, "-k absent")
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert dropped(result) == [ONE_ID, TWO_ID]


@pytest.mark.parametrize("options", IGNORES)
def test_a_setting_that_ignores_a_file_stops_the_run_by_name(
    pytester, options
):
    pytester.makepyfile(test_suite=TWO, test_other=SUITE)
    set_options(pytester, options)
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    assert options in result.stderr.str()


@pytest.mark.parametrize(
    "options",
    [f"--deselect={ONE_ID.replace('one', 'x')}", "-k absent", ""],
    ids=["deselect", "keyword", "conftest"],
)
def test_a_marker_with_no_reason_stops_the_run_where_a_setting_deselects_it(
    pytester, options
):
    pytester.makepyfile(test_suite=NO_REASON)
    if not options:
        pytester.makeconftest(DESELECTING_HOOK.format("x"))
    set_options(pytester, options)
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(["*needs() requires a reason*"])


def test_a_marked_test_that_a_conftest_deselects_is_left_out_for_its_need(
    pytester,
):
    pytester.makepyfile(test_suite=SUITE)
    pytester.makeconftest(DESELECTING_HOOK.format("gpu"))
    result = pytester.runpytest(*CHECK)
    result.assert_outcomes(passed=1, deselected=1)
    assert result.ret == pytest.ExitCode.OK
    result.stdout.fnmatch_lines(
        ["*1 test(s) left out because they need: a GPU*"]
    )


def test_a_marker_a_conftest_adds_leaves_the_test_out(pytester):
    pytester.makepyfile(test_suite=TWO)
    pytester.makeconftest(
        "import pytest\n\n\ndef pytest_collection_modifyitems(items):\n"
        '    items[1].add_marker(pytest.mark.needs("a GPU"))\n'
    )
    set_options(pytester, "")
    result = pytester.runpytest(*CHECK)
    result.assert_outcomes(passed=1, deselected=1)
    assert result.ret == pytest.ExitCode.OK


def test_a_file_whose_every_test_is_marked_passes_beside_another(pytester):
    pytester.makepyfile(test_gpu=ONLY_NEEDS, test_suite=TWO)
    set_options(pytester, "")
    result = pytester.runpytest(*CHECK)
    result.assert_outcomes(passed=2, deselected=1)
    assert result.ret == pytest.ExitCode.OK


def test_a_suite_whose_every_test_is_marked_ends_with_no_test(pytester):
    pytester.makepyfile(test_gpu=ONLY_NEEDS)
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.NO_TESTS_COLLECTED
    assert dropped(result) is None


def test_a_test_that_skips_or_is_not_run_as_expected_is_not_left_out(pytester):
    """Each ends in its setup, and the line that says so is in the code."""
    pytester.makepyfile(
        test_suite="import pytest\n\nmark = pytest.mark\n\n\n"
        '@mark.skip(reason="no data")\ndef test_a():\n    assert 0\n\n\n'
        '@mark.xfail(run=False, reason="a crash")\ndef test_b():\n'
        "    assert 0\n"
    )
    result = pytester.runpytest(*CHECK)
    result.assert_outcomes(skipped=1, xfailed=1)
    assert result.ret == pytest.ExitCode.OK


@pytest.mark.parametrize("options", ["", "-x"])
def test_a_failing_test_fails_and_no_test_is_named_as_left_out(
    pytester, options
):
    pytester.makepyfile(test_suite=TWO.replace("1 + 1 == 2", "1 + 1 == 3"))
    set_options(pytester, options)
    result = pytester.runpytest(*CHECK)
    result.assert_outcomes(failed=1, passed=0 if options else 1)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert dropped(result) is None


@pytest.mark.parametrize(
    "options", [*(options for options, _ in DESELECTS), *IGNORES]
)
def test_a_persons_own_run_takes_each_setting_as_pytest_has_it(
    pytester, options
):
    pytester.makepyfile(test_suite=TWO, test_other=TWO)
    set_options(pytester, options)
    result = pytester.runpytest(
        "-p", "standards.pytest_needs", "--strict-markers"
    )
    assert result.ret == pytest.ExitCode.OK
    assert dropped(result) is None


def test_a_run_that_xdist_distributes_is_stopped_by_name(pytester):
    """The stand-in registers what pytest-xdist does when it distributes."""
    pytester.makepyfile(
        test_suite=TWO,
        planted_xdist="def pytest_configure(config):\n"
        '    config.pluginmanager.register(object(), "dsession")\n',
    )
    pytester.syspathinsert()
    set_options(pytester, "-p planted_xdist")
    result = pytester.runpytest(*CHECK)
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    message = result.stderr.str()
    assert "over several processes with pytest-xdist" in message
    assert "Take -n and --dist out of the settings" in message


def test_the_report_holds_the_counts_of_the_run(pytester):
    pytester.makepyfile(test_gpu=ONLY_NEEDS, test_suite=TWO)
    set_options(pytester, "-k 'one or gpu'")
    report = pytester.path / "needs.json"
    pytester.runpytest(*CHECK, f"--needs-report={report}")
    assert json.loads(report.read_text("utf-8")) == {
        "collected": 3,
        "ran": 1,
        "needs": 1,
        "dropped": 1,
        "pytest_cov": False,
    }


@pytest.mark.parametrize("options", ["--help", "--markers", "--cache-show"])
def test_a_run_that_collects_nothing_leaves_no_report(pytester, options):
    """Each of these ends pytest as passed before it looks for a test."""
    pytester.makepyfile(test_suite=TWO)
    set_options(pytester, options)
    report = pytester.path / "needs.json"
    result = pytester.runpytest(*CHECK, f"--needs-report={report}")
    assert result.ret == pytest.ExitCode.OK
    assert not report.exists()

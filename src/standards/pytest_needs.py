"""pytest plugin: under --no-needs the needs marker alone leaves a test out.

A test that needs a GPU, a licensed program, another operating system or an
outside service carries needs("what it needs"). With --no-needs, which
standards check passes on every computer, those tests are deselected, and the
count and the reasons are printed so nobody mistakes a smaller run for a full
one. A test that anything else keeps from running then fails the run by name.
Without the option every test runs, and a project's settings hold. The check
copies this file alone into the environment of the project it tests.
"""

import json
from pathlib import Path

import pytest

# The line above the names of the tests a setting kept from running.
DROPPED = (
    "Left out by the project's settings or a plugin; mark the test with "
    'needs("a reason") or take the setting out:'
)


def pytest_addoption(parser):
    """Add the --no-needs and --needs-report options."""
    parser.addoption(
        "--no-needs",
        action="store_true",
        default=False,
        help="deselect tests carrying the needs marker and print why",
    )
    parser.addoption(
        "--needs-report",
        metavar="FILE",
        help="with --no-needs, write how many tests ran and were left out",
    )


def pytest_configure(config):
    """Declare the needs marker, and count the tests under --no-needs."""
    config.addinivalue_line(
        "markers",
        "needs(reason): standards check leaves the test out; the reason says "
        "what it needs",
    )
    if not config.getoption("--no-needs"):
        return
    ignored = [
        *(f"--ignore={path}" for path in config.getoption("ignore") or ()),
        *(
            f"--ignore-glob={pattern}"
            for pattern in config.getoption("ignore_glob") or ()
        ),
    ]
    if ignored:
        raise pytest.UsageError(
            f"The project's settings hold {' '.join(ignored)}, and the check "
            "runs every test file under tests/. Take it out, and move what "
            "holds no test to a folder outside tests/."
        )
    config.pluginmanager.register(
        Count(config.getoption("--needs-report")), "standards_needs_count"
    )


def reason_of(item):
    """Return the reason of a test's needs marker, or None with no marker."""
    marker = item.get_closest_marker("needs")
    if marker is None:
        return None
    if not marker.args or not str(marker.args[0]).strip():
        raise pytest.UsageError(f"{item.nodeid}: needs() requires a reason")
    return str(marker.args[0])


class Count:
    """The tests of one run: those collected, those that ran, those marked.

    report is the file that takes the counts, or None. A test is known by
    id(item), since a conftest.py can change its nodeid, which pytest hashes.
    """

    def __init__(self, report):
        """Start with no test."""
        self.report = report
        self.collected = []
        self.needs = {}
        self.ran = set()
        self.running = None

    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionstart(self, session):
        """Stop a run whose tests run in other processes."""
        # pytest-xdist registers this name where it distributes the tests.
        if session.config.pluginmanager.hasplugin("dsession"):
            raise pytest.UsageError(
                "The project's settings spread the tests over several "
                "processes with pytest-xdist, and the check runs them one "
                "after another. Take -n and --dist out of the settings. You "
                "can still type them when you run the tests yourself."
            )

    @pytest.hookimpl(tryfirst=True)
    def pytest_itemcollected(self, item):
        """Keep each test and its name, before anything can change either."""
        self.collected.append((item, item.nodeid))

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection_modifyitems(self, config, items):
        """Deselect the marked tests and print their reasons.

        It acts after every other hook, so a marker that a conftest.py adds
        counts, and so does one on a test that another hook deselected.
        """
        result = yield
        for item in (*(item for item, _ in self.collected), *items):
            reason = reason_of(item)
            if reason is not None:
                self.needs[id(item)] = reason
        deselected = [item for item in items if id(item) in self.needs]
        if deselected:
            config.hook.pytest_deselected(items=deselected)
            items[:] = [i for i in items if id(i) not in self.needs]
        if self.needs:
            print(
                f"\n{len(self.needs)} test(s) left out because they need: "
                + "; ".join(sorted(set(self.needs.values())))
            )
        return result

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_protocol(self, item):
        """Keep the test whose reports come next."""
        self.running = item
        return (yield)

    def pytest_runtest_logreport(self, report):
        """Note a test that reached its call, or skipped in its setup."""
        if report.when == "call" or (
            report.when == "setup" and report.skipped
        ):
            self.ran.add(id(self.running))

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_sessionfinish(self, session, exitstatus):
        """Fail a run that left out a test with no marker, and write counts.

        A run that a failure cut short is judged by that failure alone. The
        report says too whether pytest-cov measured the run. With no test
        collected there is none.
        """
        result = yield
        dropped = []
        if exitstatus in (
            pytest.ExitCode.OK,
            pytest.ExitCode.NO_TESTS_COLLECTED,
        ):
            seen = self.ran | self.needs.keys()
            dropped = [n for item, n in self.collected if id(item) not in seen]
        if dropped:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED
            print("\n".join([f"\n{DROPPED}", *(f"  {n}" for n in dropped)]))
        if self.report and self.collected:
            option = session.config.getoption
            counts = {
                "collected": len(self.collected),
                "ran": len(self.ran),
                "needs": len(self.needs),
                "dropped": len(dropped),
                # Where pytest-cov keeps what --cov and --no-cov gave it.
                "pytest_cov": bool(option("cov_source", default=None))
                and not option("no_cov"),
            }
            Path(self.report).write_text(json.dumps(counts), encoding="utf-8")
        return result

"""Run every step of the check on one commit and keep the result.

Every step runs after another fails, but for one that reads what the failed
step should have made. A finished run writes repos/<repository>/results/
<commit>.json under the check's data folder: the repository, the commit, the
base, the version of the check and the outcome. A run in which a step could
not start, and none failed, is not finished and writes nothing.
"""

import json
import subprocess
from importlib import metadata

from standards import (
    checkout,
    coverage_gate,
    lint_steps,
    machine,
    node_steps,
    python_steps,
    r_steps,
    tools,
)
from standards.machine import CannotRunError, StepFailedError
from standards.run import (
    COULD_NOT_RUN,
    FAILED,
    PASSED,
    Outcome,
    Run,
    not_needed,
)

PACKAGE = "savannainstitute-standards"


def coverage(run):
    """Report coverage and hold it to the repository's targets."""
    source = run.checkout
    passes, message = coverage_gate.gate(
        source.folder,
        run.reports,
        source.base,
        source.commit,
        source.repository,
        tools.PACKAGE,
    )
    print(message)
    if passes and not run.reports:
        return not_needed("no test step measured code")
    return Outcome(PASSED if passes else FAILED, "" if passes else message)


NODE = "Node packages"
JS = "JavaScript and TypeScript"
R = "R and its packages"
# The linters that walk the folder come before anything installs into it.
STEPS = (
    ("Large files", lint_steps.large_files, ()),
    ("Secrets", lint_steps.secrets, ()),
    ("Dockerfiles", lint_steps.dockerfiles, ()),
    ("Python lint", lint_steps.python_lint, ()),
    ("Python format", lint_steps.python_format, ()),
    ("YAML", lint_steps.yaml, ()),
    ("Rules", lint_steps.rules, ()),
    ("Markdown", lint_steps.markdown, ()),
    ("R format", lint_steps.r_format, ()),
    (NODE, node_steps.packages, ()),
    (f"{JS} lint", node_steps.lint, (NODE,)),
    (f"{JS} format", node_steps.formatting, (NODE,)),
    ("Types", node_steps.types, (NODE,)),
    (f"{JS} tests", node_steps.tests, (NODE, "Large files")),
    ("Python environment", python_steps.environment, ()),
    (
        "Python tests",
        python_steps.tests,
        ("Python environment", "Large files"),
    ),
    (R, r_steps.packages, ()),
    ("R lint", r_steps.lint, (R,)),
    ("R tests", r_steps.tests, (R, "Large files")),
    ("R coverage", r_steps.coverage, ("R tests",)),
    ("R help pages", r_steps.help_pages, (R,)),
    (
        "Coverage",
        coverage,
        (f"{JS} tests", "Python tests", "R tests", "R coverage"),
    ),
)


def commit_in(recorded):
    """Return the commit a direct_url.json names, or None for a folder's."""
    if recorded is None:
        return None
    source = json.loads(recorded)
    return source["vcs_info"]["commit_id"] if "vcs_info" in source else None


def version():
    """Return the commit this package was installed from, or None.

    uv records it for an install from a repository. An install from a folder
    has none.
    """
    installed = metadata.distribution(PACKAGE)
    return commit_in(installed.read_text("direct_url.json"))


def blocked_by(run, needs):
    """Return the first step in needs that did not come through, or None."""
    for name in needs:
        if run.outcomes[name].state in (FAILED, COULD_NOT_RUN):
            return name
    return None


def answer(run, function):
    """Run one step's function and return its outcome."""
    try:
        return function(run)
    except StepFailedError as error:
        return Outcome(FAILED, str(error))
    except (CannotRunError, OSError, SystemExit) as error:
        return Outcome(COULD_NOT_RUN, str(error))
    except subprocess.CalledProcessError as error:
        return Outcome(COULD_NOT_RUN, f"{error} {error.stderr or ''}".strip())


def run_steps(run, steps=STEPS):
    """Run each step in order, printing its name before what it prints."""
    for name, function, needs in steps:
        print(f"\n== {name}", flush=True)
        blocker = blocked_by(run, needs)
        if blocker:
            reason = f"it needs {blocker}, which did not pass"
            outcome = Outcome(COULD_NOT_RUN, reason)
        else:
            outcome = answer(run, function)
        run.outcomes[name] = outcome
        print(": ".join(filter(None, (outcome.state, outcome.note))))


def result_of(outcomes):
    """Return passed or failed, or None for a run that did not finish."""
    states = {outcome.state for outcome in outcomes.values()}
    if FAILED in states:
        return FAILED
    return None if COULD_NOT_RUN in states else PASSED


def print_summary(run):
    """Print each step's state, the tests left out, and the result."""
    print("\n== Summary")
    for name, outcome in run.outcomes.items():
        note = f": {outcome.note}" if outcome.note else ""
        print(f"  {outcome.state:<14} {name}{note}")
    for line in run.left_out:
        print(line)
    commit = run.checkout.commit
    result = result_of(run.outcomes)
    if result == PASSED:
        print(f"The check passed on commit {commit}.")
    elif result == FAILED:
        print(f"The check failed on commit {commit}. Correct what it names.")
    else:
        print(f"The check could not finish on commit {commit}.")


def record(run, outcome):
    """Write the result of a finished run over any earlier one."""
    source = run.checkout
    path = source.home / "results" / f"{source.commit}.json"
    path.parent.mkdir(exist_ok=True)
    result = {
        "repository": source.repository,
        "commit": source.commit,
        "base": source.base,
        "version": version(),
        "outcome": outcome,
    }
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def check(folder, revision="HEAD", pr_text="", data=None):
    """Check one commit; return 0 passed, 1 failed, 2 not finished."""
    data = data or machine.data_folder()
    source = checkout.top(folder)
    home = checkout.home_of(data, source, checkout.remote(source)[0])
    with machine.locked(home / "run.lock"):
        run = Run(checkout.prepare(source, revision, data), data, pr_text)
        machine.remove(home / "coverage")
        (home / "coverage").mkdir()
        print(f"Checking commit {run.checkout.commit}", flush=True)
        if run.checkout.repository is None:
            print("No remote is named origin, so every file is read as new.")
        run_steps(run)
        print_summary(run)
        outcome = result_of(run.outcomes)
        if outcome:
            record(run, outcome)
    return {PASSED: 0, FAILED: 1, None: 2}[outcome]

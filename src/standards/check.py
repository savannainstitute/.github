"""Run every step of the check on one commit and keep the result.

Every step runs after another fails, but for one that reads what the failed
step should have made. A finished run writes repos/<repository>/results/
<commit>.json under the check's data folder: the repository, the commit, the
base, the version of the check, a hash of the pull request's text it read and
the outcome. A run in which a step could not start, and none failed, is not
finished and writes nothing, and neither does a run that left the tests out.

A run that could not read the remote writes nothing either. It puts uv in its
offline mode, and a step that only fetches or installs and does not succeed
in it could not run.
"""

import json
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
# The command's exit code for each outcome; None is a run that did not finish.
EXIT = {PASSED: 0, FAILED: 1, None: 2}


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
# These only fetch or install.
FETCHES = ("Large files", NODE, "Python environment", R)
# Of those, the ones that read no file, so each of their failures is a fetch's.
ONLY_FETCH = ("Large files", NODE)
# Said of such a step that could not run in a run with the remote unread.
UNREAD = "git could not read the remote, so the network may be down."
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
# The steps that run a repository's tests or read what they measured.
TEST_STEPS = (
    f"{JS} tests",
    "Python environment",
    "Python tests",
    "R tests",
    "R coverage",
    "Coverage",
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


def unfetched(name, outcome):
    """Return the outcome of a step that fetches, with the remote unread."""
    state = outcome.state
    if state == FAILED and name in ONLY_FETCH:
        state = COULD_NOT_RUN
    if state != COULD_NOT_RUN:
        return outcome
    return Outcome(state, f"{UNREAD} {outcome.note}")


def run_steps(run, steps=STEPS, left_out=()):
    """Run each step in order, printing its name before what it prints.

    A step named in left_out is not run.
    """
    for name, function, needs in steps:
        print(f"\n== {name}", flush=True)
        blocker = blocked_by(run, needs)
        if name in left_out:
            outcome = not_needed("tests are left out")
        elif blocker:
            reason = f"it needs {blocker}, which did not pass"
            outcome = Outcome(COULD_NOT_RUN, reason)
        else:
            outcome = answer(run, function)
        if run.checkout.unreached and name in FETCHES:
            outcome = unfetched(name, outcome)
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


def subject(source, pr_text, installed):
    """Return what a result is about: all that a run's outcome rests on."""
    return {
        "repository": source.repository,
        "commit": source.commit,
        "base": source.base,
        "version": installed,
        # Lines alone, since GitHub may keep other line endings than a file.
        "pr_text": machine.digest("\n".join(pr_text.rstrip().splitlines())),
    }


def result_path(source):
    """Return the file that holds the result of a commit."""
    return source.home / "results" / f"{source.commit}.json"


def record(source, about, outcome):
    """Write the result of a finished run over any earlier one."""
    path = result_path(source)
    path.parent.mkdir(exist_ok=True)
    result = json.dumps(about | {"outcome": outcome}, indent=2)
    path.write_text(result + "\n", encoding="utf-8")


def earlier(source, about):
    """Return the outcome kept for exactly this subject, or None."""
    path = result_path(source)
    if not path.is_file():
        return None
    result = json.loads(path.read_text("utf-8"))
    outcome = result.pop("outcome")
    return outcome if result == about else None


def checked(
    folder,
    revision,
    pr_text,
    installed,
    reuse=False,
    refuse=None,
    tests=True,
    keep=True,
):
    """Check one commit; return its Checkout and passed, failed or None.

    None is a run that did not finish. installed is the version of the
    check. With reuse, the result of an earlier run on the same repository,
    commit, base, version and text stands in for a run. refuse is given the
    Checkout before any step, and raises to stop the run. Without tests, the
    test steps are left out and no result is kept, and without keep none is.
    """
    data = machine.data_folder()
    source = checkout.top(folder)
    home = checkout.home_of(data, source, checkout.remote(source)[0])
    with machine.locked(home / "run.lock"):
        made = checkout.prepare(source, revision, data)
        if made.unreached:
            print(
                "git could not read the remote, so the change is read "
                "against the base last fetched from it:\n"
                f"{made.unreached}",
                flush=True,
            )
        if refuse:
            refuse(made)
        about = subject(made, pr_text, installed)
        outcome = earlier(made, about) if reuse else None
        if outcome:
            print(f"An earlier run on commit {made.commit} {outcome}.")
            return made, outcome
        run = Run(made, data, pr_text)
        if made.unreached:
            # uv's own variable for its --offline: what it kept, no network.
            run.env["UV_OFFLINE"] = "1"
        machine.remove(home / "coverage")
        (home / "coverage").mkdir()
        print(f"Checking commit {made.commit}", flush=True)
        if made.repository is None:
            print("No remote is named origin, so every file is read as new.")
        run_steps(run, left_out=() if tests else TEST_STEPS)
        print_summary(run)
        outcome = result_of(run.outcomes)
        # A kept result would let mark post what this run could not show.
        if outcome and tests and keep and not made.unreached:
            record(made, about, outcome)
    return made, outcome

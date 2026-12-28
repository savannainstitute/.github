"""Run every step of the check on the commit checked out in a folder.

Every step runs after another fails, but for one that reads what the failed
step should have made. A step that reads files reads the ones git tracks. The
project's own tools run in the folder and leave there what they make; all
else a run installs or downloads goes in a temporary folder, removed at the
run's end, but for the R and the system packages that install_r allows, which
stay on the computer. A run in which a step could not start, and none failed,
is not finished.
"""

import contextlib
import json
import sys
from importlib import metadata

from standards import (
    checkout,
    coverage_gate,
    fix,
    lint_steps,
    machine,
    node_steps,
    python_steps,
    r_steps,
    result,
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
WARNINGS = "Warnings of the rules, which do not block"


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
# These start no code of the repository and install nothing for it.
FILES_ONLY = (
    "Secrets",
    "Dockerfiles",
    "Python lint",
    "Python format",
    "YAML",
    "Rules",
    "Markdown",
    "R format",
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


def stated(outcome):
    """Return an outcome's state, with its note where it has one."""
    return ": ".join(filter(None, (outcome.state, outcome.note)))


def run_steps(run):
    """Run each step in order, printing its name before what it prints."""
    for name, function, needs in STEPS:
        if run.files_only and name not in FILES_ONLY:
            continue
        print(f"\n== {name}", flush=True)
        blocker = blocked_by(run, needs)
        copied = result.Copied(sys.stdout)
        if blocker:
            reason = f"it needs {blocker}, which did not pass"
            outcome = Outcome(COULD_NOT_RUN, reason)
        else:
            with contextlib.redirect_stdout(copied):
                outcome = answer(run, function)
        run.outcomes[name] = outcome
        run.printed[name] = copied.kept.getvalue()
        print(stated(outcome))


def result_of(outcomes):
    """Return passed or failed, or None for a run that did not finish."""
    states = {outcome.state for outcome in outcomes.values()}
    if FAILED in states:
        return FAILED
    return None if COULD_NOT_RUN in states else PASSED


def summary(run):
    """Return each step's state, the run's lines and how the run ended.

    The lines are its notes, its stopped formatters and its tests left out.
    """
    lines = []
    for name, outcome in run.outcomes.items():
        note = f": {outcome.note}" if outcome.note else ""
        lines.append(f"  {outcome.state:<14} {name}{note}")
    lines += [*run.notes, *run.lacking, *run.left_out]
    if run.files_only:
        lines.append("Only the steps that read files ran, for --files-only.")
    commit = run.checkout.commit
    ending = {
        PASSED: f"The check passed on commit {commit}.",
        FAILED: f"The check failed on commit {commit}. Correct what it names.",
        None: f"The check could not finish on commit {commit}.",
    }
    return [*lines, ending[result_of(run.outcomes)]]


def findings(run):
    """Return what each step printed that failed or could not run.

    The rules' warnings come last, once each, whether that step passed or not.
    """
    lines = []
    for name, outcome in run.outcomes.items():
        if outcome.state in (FAILED, COULD_NOT_RUN):
            printed = result.plain(run.printed[name]).splitlines()
            lines += ["", f"== {name}"]
            lines += [line for line in printed if line not in run.warnings]
            lines.append(stated(outcome))
    if run.warnings:
        lines += ["", f"== {WARNINGS}", *run.warnings]
    return lines


def checked(folder, base, **options):
    """Check the commit checked out; return passed, failed or None.

    None is a run that did not finish. base is the commit the change is read
    against, or None to read every tracked line. The options are the fields
    of Run a caller sets: pr_text, install_r, result and files_only.
    The patch is made before the first step and written to the result after
    the last, in place of what a step wrote there.
    """
    source = checkout.at(folder, base)
    print(f"Checking commit {source.commit}", flush=True)
    differing = source.differing()
    if differing:
        print(
            "These files differ from the commit, and the check reads them as "
            f"they are in the folder: {', '.join(differing)}"
        )
    with machine.run_folder() as own:
        run = Run(source, own, **options)
        if run.result is not None:
            run.patch = fix.patch(run)
        run_steps(run)
    told = summary(run)
    print("\n".join(["", "== Summary", *told]))
    text = "\n".join([*told, *findings(run)])
    result.leave(run.result, version(), text, run.patch)
    return result_of(run.outcomes)

"""Compare two versions of the check over clones, for `standards try`.

Each program reads every clone whole with `standards check --files-only`, so
no code of a cloned repository runs. What one prints and the other does not is
printed, and written to the run's summary page where GitHub names one.
"""

import difflib
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from standards import check, checkout, machine, result
from standards.machine import CannotRunError
from standards.run import COULD_NOT_RUN

# Differs between runs of one version: a log's clock and a duration.
RUN_TO_RUN = (
    re.compile(r"^\d{1,2}:\d{2}(AM|PM) "),
    re.compile(r"\b\d+(\.\d+)?(ms|µs|s)\b"),
)
# The word for each exit code of a check that finished.
RESULTS = {code: word for word, code in check.EXIT.items() if word}
# With these a check would write to the log and the page of the job itself.
OF_THE_JOB = ("GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY")


def program(name):
    """Return the full path of a program, or None where there is none."""
    found = shutil.which(name)
    return None if found is None else str(Path(found).absolute())


def clones(folder):
    """Return the clones in the folder, or raise CannotRunError."""
    found = sorted(folder.iterdir(), key=lambda path: path.name.lower())
    if not found:
        raise CannotRunError(f"{folder} holds no clone.")
    for path in found:
        if not (path / ".git").exists():
            raise CannotRunError(f"{path} is not a clone of a repository.")
    return found


def checked_by(command, clone):
    """Return (exit code, output) of one program's check of a clone."""
    env = machine.environment()
    for name in OF_THE_JOB:
        env.pop(name, None)
    ran = subprocess.run(
        [command, "check", "--whole", "--files-only"],
        cwd=clone,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return ran.returncode, ran.stdout


def shown(output, clone):
    """Return the output's lines, with each path in the clone from its top."""
    text = result.COLOR.sub("", output)
    native = str(clone)
    for written in (native.replace("\\", "\\\\"), native, clone.as_posix()):
        text = re.sub(re.escape(written) + r"(\\\\|\\|/)?", "", text)
    return text.splitlines()


def steps(lines):
    """Return ({heading: lines}, whether the run reached its summary).

    The summary repeats the steps and is left out. The lines above the first
    step are kept only for a run that did not reach it. A step a run does not
    have reads as one that printed nothing.
    """
    finished = "== Summary" in lines
    found, heading = defaultdict(list), ""
    for line in lines:
        if line == "== Summary":
            break
        if line.startswith("== "):
            heading = line
        elif line:
            found[heading].append(line)
    if finished:
        found.pop("", None)
    return found, finished


def alike(line):
    """Return the line as two runs of one version would both print it."""
    for pattern in RUN_TO_RUN:
        line = pattern.sub("~", line)
    return line


def differences(before, after):
    """Return what after adds (+) and drops (-), with the lines around.

    A line is marked only as often as one side holds it more than the other,
    so one that only moved is not, and a hunk with no mark is left out.
    """
    old, new = [*map(alike, before)], [*map(alike, after)]
    dropped = Counter(old) - Counter(new)
    added = Counter(new) - Counter(old)
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    lines = []
    for group in matcher.get_grouped_opcodes():
        hunk, marked = [], False
        for tag, first, last, start, end in group:
            if tag == "equal":
                hunk += [f"  {line}" for line in after[start:end]]
                continue
            for place in range(first, last):
                if dropped[old[place]]:
                    dropped[old[place]] -= 1
                    hunk.append(f"- {before[place]}")
                    marked = True
            for place in range(start, end):
                mark = " "
                if added[new[place]]:
                    added[new[place]] -= 1
                    mark, marked = "+", True
                hunk.append(f"{mark} {after[place]}")
        if marked:
            lines += hunk
    return lines


def compared(before, after, clone):
    """Return the report on one clone, and whether both runs finished.

    before and after are (exit code, output), and before is None where there
    is no old program.
    """
    sides = []
    for ran in (before, after):
        if ran is None:
            sides.append((defaultdict(list), "no check", True))
            continue
        code, output = ran
        found, finished = steps(shown(output, clone))
        word = RESULTS.get(code) if finished else None
        sides.append((found, word or "could not finish", word is not None))
    (old, was, first), (new, now, second) = sides
    changes, stopped = [], []
    for heading in [*new, *(name for name in old if name not in new)]:
        both = old[heading], new[heading]
        changed = differences(*both)
        if changed:
            changes += [heading, *changed]
        if any(x and x[-1].startswith(COULD_NOT_RUN) for x in both):
            stopped.append(heading.removeprefix("== "))
    lines = [f"Before the change: {was}. With it: {now}."]
    if stopped:
        lines.append(f"Steps that could not run: {', '.join(stopped)}.")
    if changes:
        lines += ["", result.fenced("\n".join(changes), "diff").rstrip("\n")]
    else:
        lines.append("No difference.")
    return lines, first and second


def tried(old, new, clone):
    """Return the report on one clone, and whether both programs finished."""
    if not checkout.git(clone, "for-each-ref", "--count=1"):
        return ["It has no commit, so there is nothing to check."], True
    before = checked_by(old, clone) if old else None
    return compared(before, checked_by(new, clone), clone)


def run(old, new, folder):
    """Compare the two programs over the clones and return the exit code.

    It is 0 when each program finished on every clone, and 2 otherwise.
    """
    found = clones(folder.resolve())
    before, after = program(old), program(new)
    if after is None:
        raise CannotRunError(f"{new} is not a program that can be started.")
    lines = [
        "## What the change to the check adds and removes",
        "",
        "Each repository is read whole at the commit checked out, by the "
        "steps that only read files.",
        "",
    ]
    if before is None:
        lines += [
            f"There is no program {old}, so every line the new check prints "
            "is listed as added.",
            "",
        ]
    complete = True
    for clone in found:
        print(f"Trying {clone.name}", flush=True)
        report, finished = tried(before, after, clone)
        complete = complete and finished
        lines += [f"### {clone.name}", "", *report, ""]
    text = "\n".join(lines)
    print(f"\n{text}")
    result.write_page(text, "The log of this step holds it whole.")
    return 0 if complete else check.EXIT[None]

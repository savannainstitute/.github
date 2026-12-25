"""Try a change to the check on every active repository, for `standards try`.

run() is called in a clone of the standards repository with the change
committed. Each repository of the organization that is not archived is cloned,
and the newest commit of its default branch is checked by main's command and
by the command of the commit checked out, each installed by uv. The clone's
origin is then one with no branch, so each version reads every file and every
commit message against the empty tree. What one prints and the other does not
is printed, and for the public repositories alone written to PUBLIC, for the
pull request.
"""

import difflib
import re
import subprocess
import tomllib
from collections import defaultdict
from pathlib import Path

from standards import check, checkout, github, hand_over, machine
from standards.machine import CannotRunError
from standards.run import COULD_NOT_RUN

ORGANIZATION = hand_over.STANDARDS.split("/")[0]
# The file under <data>/try that holds what a pull request may show.
PUBLIC = "pull-request.md"
NO_COMMAND = (
    "main has no standards command, so every line the change's check prints "
    "is listed as added."
)
# Differs between runs of one version: a log's clock, a duration, uv's folder.
RUN_TO_RUN = (
    re.compile(r"^\d{1,2}:\d{2}(AM|PM) "),
    re.compile(r"\bStart at +\d\d:\d\d:\d\d"),
    re.compile(r"\b\d+(\.\d+)?(ms|µs|s)\b"),
    re.compile(r"\bDuration: [\d.]+ s\b"),
    re.compile(r"\b(archive|builds)-v\d+[\\/][^\\/]+"),
)
COLOR = re.compile(r"\x1b\[[0-9;]*m")
# The word for each exit code of a check that finished.
RESULTS = {code: word for word, code in check.EXIT.items() if word}


def standards_clone(folder):
    """Return the clone, its origin's address and the commit to try."""
    source = checkout.top(folder)
    name, address = checkout.remote(source)
    if name != hand_over.STANDARDS:
        raise CannotRunError(
            f"standards try runs in a clone of {hand_over.STANDARDS}, with "
            "the change committed."
        )
    if checkout.git(source, "status", "--porcelain"):
        raise CannotRunError(
            "the change tried is the commit checked out, and this folder "
            "holds work that is not committed. Commit it, then run standards "
            "try again."
        )
    return source, address, checkout.commit_of(source, "HEAD")


def versions(source, address, change, work):
    """Return main's commit, its command and the change's command.

    main's command is None where main's package declares none.
    """
    store = work / "standards.git"
    machine.remove(store)
    checkout.git(work, "init", "--quiet", "--bare", str(store))
    ref = "refs/heads/main"
    checkout.git(store, "fetch", "--quiet", address, f"+{ref}:{ref}")
    checkout.fetch_commit(store, source, change)
    checkout.git(store, "update-ref", "refs/heads/change", change)
    main = checkout.commit_of(store, ref)

    def command(commit, what):
        """Return the command line of the version at a commit of the store."""
        at = f"git+{store.as_uri()}@{commit}"
        return hand_over.command_of(at, what, source)

    declared = tomllib.loads(
        checkout.git(store, "show", f"{main}:pyproject.toml")
    )
    before = None
    if "standards" in declared["project"]["scripts"]:
        before = command(main, f"main's check, commit {main}")
    return main, before, command(change, f"the check of commit {change}")


def active(gh):
    """Return the organization's repositories that are not archived."""
    found = github.pages(gh, f"orgs/{ORGANIZATION}/repos")
    kept = [one for one in found if not one["archived"]]
    return sorted(kept, key=lambda one: one["name"].lower())


def cloned(listed, clone, origin):
    """Clone a repository for the check; return False for one with no commit.

    The clone's origin becomes a repository that holds its tags and no
    branch, under the same owner and name.
    """
    gh = Path(machine.find("gh")).as_posix()
    # gh's own helper signs in, as the listing did; the first empties the rest.
    helpers = ("", f"!'{gh}' auth git-credential")
    checkout.git(
        clone.parent,
        *("clone", "--quiet", "--config", "core.longpaths=true"),
        listed["clone_url"],
        str(clone),
        settings=[f"credential.helper={helper}" for helper in helpers],
    )
    if not checkout.git(clone, "for-each-ref", "refs/remotes"):
        return False
    checkout.git(origin.parent, "init", "--quiet", "--bare", str(origin))
    tags = "+refs/tags/*:refs/tags/*"
    checkout.git(origin, "fetch", "--quiet", str(clone), tags)
    checkout.git(clone, "remote", "set-url", "origin", origin.as_posix())
    return True


def checked_by(command, clone, data, tests):
    """Return (exit code, output) of one version's check, or None for none."""
    if command is None:
        return None
    arguments = ["check", "--this-version"]
    arguments += [] if tests else ["--no-tests"]
    # A data folder of its own, so that mark never finds a result of a trial.
    env = hand_over.environment(STANDARDS_DATA=str(data))
    result = subprocess.run(
        [*command, *arguments],
        cwd=clone,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return result.returncode, result.stdout


def shown(output, folders):
    """Return the output's lines with this computer's folders taken out.

    folders holds (folder, what stands for it); a folder that nothing stands
    for leaves the rest of a path in it.
    """
    text = COLOR.sub("", output)
    for folder, name in folders:
        native = str(folder)
        after = "" if name else r"(\\\\|\\|/)?"
        for written in (
            native.replace("\\", "\\\\"),
            native,
            folder.as_posix(),
        ):
            text = re.sub(
                re.escape(written) + after,
                lambda _, name=name: name,
                text,
                flags=re.IGNORECASE,
            )
    return text.splitlines()


def steps(lines):
    """Return ({heading: lines}, whether the run reached its summary).

    The summary repeats the steps and is left out. The lines above the first
    step are kept only for a run that did not reach it. A step that fetches or
    installs keeps its last line, which says how it ended. A step a run does
    not have reads as one that printed nothing.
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
        # What a fetch or an install prints follows what was kept.
        for name in check.FETCHES:
            if f"== {name}" in found:
                del found[f"== {name}"][:-1]
    return found, finished


def alike(line):
    """Return the line as two runs of one version would both print it."""
    for pattern in RUN_TO_RUN:
        line = pattern.sub("~", line)
    return line


def differences(before, after):
    """Return what after adds (+) and drops (-), with the lines around."""
    matcher = difflib.SequenceMatcher(
        None,
        [alike(line) for line in before],
        [alike(line) for line in after],
        autojunk=False,
    )
    lines = []
    for group in matcher.get_grouped_opcodes():
        for tag, first, last, start, end in group:
            if tag == "equal":
                lines += [f"  {line}" for line in after[start:end]]
            else:
                lines += [f"- {line}" for line in before[first:last]]
                lines += [f"+ {line}" for line in after[start:end]]
    return lines


def compared(before, after, folders):
    """Return the report on one repository, and whether both runs finished.

    before and after are (exit code, output), and before is None where main
    has no command.
    """
    sides = []
    for ran in (before, after):
        if ran is None:
            sides.append((defaultdict(list), "no check", True))
            continue
        code, output = ran
        found, finished = steps(shown(output, folders))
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
    lines = [f"main: {was}. The change: {now}."]
    if stopped:
        lines.append(f"Steps that could not run: {', '.join(stopped)}.")
    if changes:
        lines += ["", "````diff", *changes, "````"]
    else:
        lines.append("No difference.")
    return lines, first and second


def tried(listed, before, after, work, tests):
    """Return the report on one repository, and whether both runs finished."""
    name = listed["name"]
    clone = work / "clones" / name
    origin = work / "origins" / ORGANIZATION / f"{name}.git"
    for folder in (clone, origin):
        machine.remove(folder)
        folder.parent.mkdir(parents=True, exist_ok=True)
    try:
        if not cloned(listed, clone, origin):
            return ["It has no commit, so there is nothing to check."], True
    except CannotRunError as error:
        # The error names folders of this computer, so it stays out of a file.
        print(error, flush=True)
        return ["It could not be cloned."], False
    data = work / "check"
    ran = [checked_by(one, clone, data, tests) for one in (before, after)]
    folders = [
        (checkout.home_of(data, clone, listed["full_name"]) / "checkout", ""),
        (clone, ""),
        (work, "<data>"),
        (Path.home(), "~"),
    ]
    report = compared(*ran, folders)
    machine.remove(clone)
    machine.remove(origin)
    return report


def run(folder, tests, gh=github.call):
    """Try the commit checked out on every repository; return the exit code.

    It ends with 0 when both versions read every repository, and 2 otherwise.
    """
    source, address, change = standards_clone(folder)
    work = machine.data_folder() / "try"
    written = work / PUBLIC
    public, private, complete = [], [], True
    with machine.locked(work / "lock"):
        written.unlink(missing_ok=True)
        main, before, after = versions(source, address, change, work)
        for listed in active(gh):
            print(f"Trying {listed['full_name']}", flush=True)
            report, done = tried(listed, before, after, work, tests)
            complete = complete and done
            # Only what GitHub calls public: an internal repository is not.
            part = public if listed["visibility"] == "public" else private
            part += [f"### {listed['full_name']}", "", *report, ""]
        heading = [
            "## What `standards try` found",
            "",
            f"main at {main} against the change at {change}, on each public "
            f"repository of {ORGANIZATION} that is not archived: the newest "
            "commit of its default branch, every file read as new, "
            f"{'with its tests' if tests else 'its tests left out'}.",
            "",
            *([] if before else [NO_COMMAND, ""]),
        ]
        text = "\n".join([*heading, *public])
        written.write_text(text, encoding="utf-8", newline="\n")
    print(f"\n{text}")
    if private:
        print("On this screen alone, the private repositories:\n")
        print("\n".join(private))
    print(f"The text for the pull request is in {written}")
    return 0 if complete else check.EXIT[None]

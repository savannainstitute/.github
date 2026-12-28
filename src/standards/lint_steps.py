"""The steps that read files and need no language's runtime."""

import json
import re

from standards import machine, python_steps, rules_check, tools
from standards.run import FAILED, Outcome, ended, not_needed

DOCKERFILES = ("*Dockerfile*", "*Containerfile*")
YAML = ("*.yaml", "*.yml", ".yamllint", "*/.yamllint")
MARKDOWNLINT = (".markdownlint*", "*/.markdownlint*")
# A file of any of these kinds makes the Python lint and format steps run.
PYTHON = ("*.py", "*.pyw", "*.ipynb")
# Git LFS prints a dash after the id of a file that is still its pointer.
POINTER = re.compile(r"^[0-9a-f]+ - (.+)$", re.M)
# gitleaks 8.30.1 exits 1 on its own error and 126 on a flag it does not know.
FOUND = 3
# The name gitleaks reads at the top of the folder it scans.
IGNORED = ".gitleaksignore"
# What gitleaks prints for a finding in a commit: commit:file:rule:line.
FINGERPRINT = re.compile(r"[0-9a-f]{40}:.+:[^:]+:[0-9]+")
REVOKE = f"""\
Revoke each key where it was issued.
A revoked key still fails this step when its commit cannot be taken out of the \
history, such as a commit on the default branch.
To let it pass, add the lines below to a file named {IGNORED} at the top of \
the repository. Each line names a commit and a place in a file, and holds no \
key."""


def large_files(run):
    """Find each file of Git LFS whose content is not in the folder."""
    if not run.has(":(attr:filter=lfs)"):
        return not_needed("no file goes through Git LFS")
    env = machine.with_program(machine.find("git-lfs"), run.env)
    code, listed = run.call("git", "lfs", "ls-files", env=env)
    missing = POINTER.findall(listed)
    if missing:
        return Outcome(
            FAILED,
            f"The folder has no content for {', '.join(missing)}. Run: git "
            "lfs pull. Where Git LFS holds none, add each file again and "
            "commit it.",
        )
    return ended(code)


def listed(path):
    """Return the findings an ignore file lists, and each other line's number.

    A blank line and a comment are neither. A file that is not UTF-8 raises
    UnicodeDecodeError.
    """
    findings, others = [], []
    lines = path.read_text("utf-8-sig").split("\n")
    for number, line in enumerate(map(str.strip, lines), 1):
        if FINGERPRINT.fullmatch(line):
            findings.append(line)
        elif line and not line.startswith("#"):
            others.append(number)
    return list(dict.fromkeys(findings)), others


def reported(path):
    """Return the findings in gitleaks' report, or raise CannotRunError."""
    try:
        found = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        found = None
    if not isinstance(found, list) or not found:
        raise machine.CannotRunError(
            "The secret scan found a key and left no report that can be read."
        )
    return found


def secrets(run):
    """Look for a secret anywhere in the history.

    A finding the repository lists in its .gitleaksignore is left out, and
    the summary says how many it lists. A line there that lists none, or a
    file that is not UTF-8, fails the step before the scan.
    """
    ignored = run.checkout.folder / IGNORED
    skipped = []
    if ignored.is_file():
        try:
            findings, others = listed(ignored)
        except UnicodeDecodeError:
            return Outcome(
                FAILED,
                f"{IGNORED} is not saved as UTF-8, so the check cannot read "
                "it. Save the file again with the encoding UTF-8.",
            )
        if others:
            named = ", ".join(f"line {number}" for number in others)
            return Outcome(
                FAILED,
                f"Take {named} out of {IGNORED}. Each line there has to be "
                "one that the Secrets step printed for a finding, or a "
                "comment that starts with #.",
            )
        if findings:
            count = len(findings)
            run.notes.append(
                f"The secret scan skips the {count} "
                f"finding{'' if count == 1 else 's'} that {IGNORED} lists."
            )
            # gitleaks takes a byte order mark for a part of the first line.
            copy = run.folder / "listed.txt"
            copy.write_text("\n".join(findings), "utf-8", newline="\n")
            skipped = [f"--gitleaks-ignore-path={copy}"]
    report = run.folder / "secrets.json"
    code, _ = run.call(
        machine.downloaded("gitleaks", run.folder),
        "git",
        "--config",
        tools.config_path("gitleaks.toml"),
        "--ignore-gitleaks-allow",
        "--exit-code",
        FOUND,
        *skipped,
        "--redact",
        "--no-banner",
        f"--report-path={report}",
        ".",
    )
    if code == 0:
        return ended(code)
    if code != FOUND:
        raise machine.CannotRunError(
            f"The secret scan stopped with exit code {code}. This step's "
            "lines say why."
        )
    found = reported(report)
    # gitleaks prints a place only beside the name and email of the author.
    for one in found:
        place = f"{one['File']}:{one['StartLine']}"
        print(f"{place}: {one['RuleID']}, in commit {one['Commit']}")
    print(REVOKE)
    # Two keys on one line of one commit have one fingerprint.
    for line in dict.fromkeys(one["Fingerprint"] for one in found):
        print(line)
    return ended(code)


def dockerfiles(run):
    """Lint every tracked Dockerfile."""
    paths = run.checkout.tracked(*DOCKERFILES)
    if not paths:
        return not_needed("no Dockerfile is tracked")
    hadolint = machine.downloaded("hadolint", run.folder)
    config = tools.config_path("hadolint.yaml")
    command = [hadolint, "--config", config]
    return ended(tools.each(command, paths, run.checkout.folder, run.env))


def python_lint(run):
    """Lint the Python files and notebooks."""
    if not run.has(*PYTHON):
        return not_needed("no Python file or notebook is tracked")
    checkout = run.checkout
    target = python_steps.ruff_target(checkout.folder, checkout.tracked)
    paths = checkout.tracked(*tools.PYTHON)
    command = tools.ruff("check", "--no-respect-gitignore", target=target)
    return ended(tools.each(command, paths, checkout.folder, run.env))


def python_format(run):
    """Compare the Python code, Markdown's too, with its formatted form."""
    if not run.has(*PYTHON):
        return not_needed("no Python file or notebook is tracked")
    checkout = run.checkout
    target = python_steps.ruff_target(checkout.folder, checkout.tracked)
    paths = checkout.tracked(*tools.PYTHON, "*.md")
    options = ("--check", "--no-respect-gitignore")
    command = tools.ruff("format", *options, target=target)
    code = tools.each(command, paths, checkout.folder, run.env)
    return ended(code, run.correction())


def yaml(run):
    """Lint the tracked YAML files."""
    paths = run.checkout.tracked(*YAML)
    if not paths:
        return not_needed("no YAML file is tracked")
    command = [machine.own_program("yamllint")]
    command += ["-c", tools.config_path("yamllint.yaml")]
    return ended(tools.each(command, paths, run.checkout.folder, run.env))


def rules(run):
    """Read the repository against the rule list."""
    checkout = run.checkout
    findings = rules_check.run(
        checkout.folder,
        checkout.base,
        checkout.commit,
        run.pr_text,
        checkout.repository,
        tools.PACKAGE,
    )
    rules_check.print_findings(findings)
    run.warnings = [rules_check.line_of(f) for f in findings if not f.blocks]
    blocking = len(findings) - len(run.warnings)
    print(f"{blocking} blocking finding(s), {len(run.warnings)} warning(s)")
    return ended(blocking)


def markdown(run):
    """Lint the Markdown files and compare them with their formatted form."""
    settings = run.checkout.tracked(*MARKDOWNLINT)
    if settings:
        return Outcome(
            FAILED,
            f"Remove {', '.join(settings)}: the Markdown settings live in "
            "savannainstitute/.github.",
        )
    paths = run.checkout.tracked("*.md")
    if not paths:
        return not_needed("no Markdown file is tracked")
    command = tools.rumdl("check")
    code = tools.each(command, paths, run.checkout.folder, run.env)
    note = run.correction()
    if run.patch is not None:
        note += "; correct by hand what that leaves"
    return ended(code, note)


def r_format(run):
    """Compare the R files with their formatted form."""
    paths = run.checkout.tracked(*tools.R_SOURCES)
    if not paths:
        return not_needed("no R file is tracked")
    code, differ = tools.air(run.checkout.folder, paths, run.env, write=False)
    for path in differ:
        print(f"Would reformat: {path}")
    return ended(code or len(differ), run.correction())

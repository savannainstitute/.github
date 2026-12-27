"""The steps that read files and need no language's runtime."""

import json
import re

from standards import machine, rules_check, tools
from standards.run import FAILED, Outcome, ended, not_needed

DOCKERFILES = ("*Dockerfile*", "*Containerfile*")
YAML = ("*.yaml", "*.yml", ".yamllint", "*/.yamllint")
MARKDOWNLINT = (".markdownlint*", "*/.markdownlint*")
# A file of any of these kinds makes the Python lint and format steps run.
PYTHON = ("*.py", "*.pyw", "*.ipynb")
# Git LFS prints a dash after the id of a file that is still its pointer.
POINTER = re.compile(r"^[0-9a-f]+ - (.+)$", re.M)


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


def secrets(run):
    """Look for a secret anywhere in the history."""
    report = run.folder / "secrets.json"
    code, _ = run.call(
        machine.downloaded("gitleaks", run.folder),
        "git",
        "--config",
        tools.config_path("gitleaks.toml"),
        "--redact",
        "--no-banner",
        f"--report-path={report}",
        ".",
    )
    # gitleaks prints a place only beside the name and email of the author.
    found = json.loads(report.read_text("utf-8")) if report.is_file() else []
    for one in found:
        place = f"{one['File']}:{one['StartLine']}"
        print(f"{place}: {one['RuleID']}, in commit {one['Commit']}")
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
    paths = run.checkout.tracked(*tools.PYTHON)
    command = tools.ruff("check", "--no-respect-gitignore")
    return ended(tools.each(command, paths, run.checkout.folder, run.env))


def python_format(run):
    """Compare the Python code, Markdown's too, with its formatted form."""
    if not run.has(*PYTHON):
        return not_needed("no Python file or notebook is tracked")
    paths = run.checkout.tracked(*tools.PYTHON, "*.md")
    command = tools.ruff("format", "--check", "--no-respect-gitignore")
    code = tools.each(command, paths, run.checkout.folder, run.env)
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
    note = f"{run.correction()}; correct by hand what that leaves"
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

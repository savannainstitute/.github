"""The steps that read files and need no language's runtime."""

from standards import machine, rules_check, tools
from standards.run import FAILED, Outcome, ended, not_needed

DOCKERFILES = ("*Dockerfile*", "*Containerfile*")
YAML = ("*.yaml", "*.yml", ".yamllint", "*/.yamllint")
MARKDOWNLINT = (".markdownlint*", "*/.markdownlint*")
# A file of any of these kinds makes the Python lint and format steps run.
PYTHON = ("*.py", "*.pyw", "*.ipynb")


def large_files(run):
    """Bring the content of the files Git LFS holds for this commit."""
    checkout = run.checkout
    if not checkout.tracked(":(attr:filter=lfs)"):
        return not_needed("no file goes through Git LFS")
    env = machine.with_program(machine.find("git-lfs"), run.env)
    run.call(
        "git", "lfs", "install", "--local", "--skip-repo", "--force", env=env
    )
    # The person's clone holds the files of a commit not pushed yet.
    for name, address in (
        ("person", checkout.source),
        ("origin", checkout.address),
    ):
        if address is None:
            continue
        remote = f"remote.{name}.url={address}"
        run.call(
            *("git", "-c", remote, "lfs", "fetch", name, checkout.commit),
            env=env,
        )
        run.call("git", "lfs", "checkout", env=env)
        listed = run.call("git", "lfs", "ls-files", env=env)[1]
        missing = [
            line.split(" - ", 1)[1]
            for line in listed.splitlines()
            if " - " in line
        ]
        if not missing:
            return ended(0)
    return Outcome(
        FAILED,
        "Git LFS holds no content for "
        + ", ".join(missing)
        + "; add each file again and commit it.",
    )


def secrets(run):
    """Look for a secret anywhere in the history."""
    code, _ = run.call(
        machine.downloaded("gitleaks", run.data),
        "git",
        "--config",
        tools.config_path("gitleaks.toml"),
        "--redact",
        "--no-banner",
        ".",
    )
    return ended(code)


def dockerfiles(run):
    """Lint every tracked Dockerfile."""
    paths = run.checkout.tracked(*DOCKERFILES)
    if not paths:
        return not_needed("no Dockerfile is tracked")
    hadolint = machine.downloaded("hadolint", run.data)
    config = tools.config_path("hadolint.yaml")
    command = [hadolint, "--config", config]
    return ended(tools.each(command, paths, run.checkout.folder, run.env))


def python_lint(run):
    """Lint the Python files and notebooks."""
    if not run.has(*PYTHON):
        return not_needed("no Python file or notebook is tracked")
    # Only tracked files are here yet, so a person's ignore list hides none.
    command = tools.ruff("check", "--no-respect-gitignore", ".")
    return ended(run.call(*command)[0])


def python_format(run):
    """Compare the Python code, Markdown's too, with its formatted form."""
    if not run.has(*PYTHON):
        return not_needed("no Python file or notebook is tracked")
    command = tools.ruff("format", "--check", "--no-respect-gitignore", ".")
    return ended(run.call(*command)[0], "Run: standards fix")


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
    blocking = sum(finding.blocks for finding in findings)
    print(
        f"{blocking} blocking finding(s), "
        f"{len(findings) - blocking} warning(s)"
    )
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
    return ended(code, "Run standards fix, then correct what it leaves")


def r_format(run):
    """Compare the R files with their formatted form."""
    paths = run.checkout.tracked(*tools.R_SOURCES)
    if not paths:
        return not_needed("no R file is tracked")
    code, differ = tools.air(run.checkout.folder, paths, run.env, write=False)
    for path in differ:
        print(f"Would reformat: {path}")
    return ended(code or len(differ), "Run: standards fix")

"""The JavaScript and TypeScript steps, for a package.json at the top.

The tools install from the package's lock file into the check's data folder
and run by full path, never through a script of the repository.
"""

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from standards import machine, tools
from standards.machine import CannotRunError, StepFailedError
from standards.run import call, ended, not_needed

# The major version checks.yml installs; a newer one runs too.
NODE = 24
FILES = (
    "package.json",
    "package-lock.json",
    "eslint.config.mjs",
    "vitest-needs-reporter.mjs",
)
NONE = not_needed("no package.json is at the top")


@dataclass(frozen=True)
class Node:
    """Node, the folder its tools are installed in, and its variables."""

    path: str
    folder: Path
    env: dict

    def script(self, name):
        """Return the command that starts one installed tool."""
        return [self.path, str(self.folder / "node_modules" / name)]


def major_of(node, printed):
    """Return the major version node --version printed, 24 or newer."""
    version = re.match(r"v(\d+)\.", printed)
    if version is None:
        raise CannotRunError(f"{node} --version did not answer.")
    major = int(version[1])
    if major < NODE:
        raise CannotRunError(
            f"Node {printed.strip()} is older than the check's Node {NODE}. "
            f"Run: {machine.INSTALL['node']}"
        )
    return major


def find_node():
    """Return Node's path and major version, or raise CannotRunError."""
    node = machine.find("node")
    printed = subprocess.run(
        [node, "--version"], capture_output=True, text=True, check=False
    ).stdout
    major = major_of(node, printed)
    print(f"Node {printed.strip()}; the check asks for {NODE} or newer.")
    return node, major


def npm(node):
    """Return the npm that came with this Node."""
    found = shutil.which("npm", path=str(Path(node).parent))
    if found is None:
        raise CannotRunError(f"No npm is beside {node}; install Node again.")
    return found


def installed(data, env):
    """Return Node with the pinned tools, installed on first need."""
    node, major = find_node()
    env = machine.with_program(node, env)
    texts = {
        name: Path(tools.config_path(name)).read_bytes() for name in FILES
    }
    key = machine.digest(major, *texts.values())

    def make(folder):
        folder.mkdir(parents=True)
        for name, text in texts.items():
            (folder / name).write_bytes(text)
        code, _ = call([npm(node), "ci", "--no-audit"], folder, env)
        if code:
            raise CannotRunError("The check's Node tools did not install.")

    folder = data / "node" / key[:12]
    return Node(node, machine.kept(folder, key, make), env)


def has_package(folder):
    """Whether the folder holds a Node project."""
    return (folder / "package.json").is_file()


def packages(run):
    """Install the check's Node tools and the project's own packages."""
    if not has_package(run.checkout.folder):
        return NONE
    run.node = installed(run.data, run.env)
    code, _ = run.call(npm(run.node.path), "ci", env=run.node.env)
    if code:
        raise StepFailedError("npm ci failed; see its message above.")
    return ended(0)


def lint(run):
    """Lint with ESLint."""
    if run.node is None:
        return NONE
    config = str(run.node.folder / "eslint.config.mjs")
    command = [*run.node.script("eslint/bin/eslint.js"), "--config", config]
    return ended(run.call(*command, ".", env=run.node.env)[0])


def formatting(run):
    """Compare the code, CSS and HTML with Prettier's form."""
    if run.node is None:
        return NONE
    paths = run.checkout.tracked(*tools.PRETTIER)
    if not paths:
        return not_needed("no file Prettier formats is tracked")
    command = tools.prettier(run.node, "--check")
    code = tools.each(command, paths, run.checkout.folder, run.node.env)
    return ended(code, "Run: standards fix")


def types(run):
    """Check the types with the TypeScript compiler."""
    if run.node is None:
        return NONE
    command = [*run.node.script("typescript/bin/tsc"), "--noEmit", "-p", "."]
    return ended(run.call(*command, env=run.node.env)[0])


def tests(run):
    """Run the tests with vitest, measuring the coverage of src/."""
    if run.node is None:
        return NONE
    report = run.report("js") / "cobertura-coverage.xml"
    reporter = run.node.folder / "vitest-needs-reporter.mjs"
    code, _ = run.call(
        *run.node.script("vitest/vitest.mjs"),
        "run",
        "--reporter=default",
        f"--reporter={reporter.as_uri()}",
        "--coverage.enabled",
        "--coverage.provider=v8",
        "--coverage.reporter=text",
        "--coverage.reporter=cobertura",
        f"--coverage.reportsDirectory={report.parent}",
        "--coverage.include=src/**",
        env=run.node.env | {"STANDARDS_NO_NEEDS": "true"},
    )
    if code == 0:
        run.reports.append(report)
    return ended(code)

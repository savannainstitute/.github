"""The JavaScript and TypeScript steps, for a package.json at the top.

The tools install from this package's lock file into the run's own folder and
run by full path, never through a script of the repository. The project's own
packages install beside its package.json, where Node looks for them.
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
    """Return the path of a Node the check can use, or raise CannotRunError."""
    node = machine.find("node")
    printed = subprocess.run(
        [node, "--version"], capture_output=True, text=True, check=False
    ).stdout
    major_of(node, printed)
    print(f"Node {printed.strip()}; the check asks for {NODE} or newer.")
    return node


def npm(node):
    """Return the npm that came with this Node."""
    found = shutil.which("npm", path=str(Path(node).parent))
    if found is None:
        raise CannotRunError(f"No npm is beside {node}; install Node again.")
    return found


def installed(folder, env):
    """Install the pinned tools under the folder and return them with Node."""
    node = find_node()
    env = machine.with_program(node, env)
    home = folder / "node"
    home.mkdir(exist_ok=True)
    for name in FILES:
        shutil.copyfile(tools.config_path(name), home / name)
    code, _ = call([npm(node), "ci", "--no-audit"], home, env)
    if code:
        raise CannotRunError("The check's Node tools did not install.")
    return Node(node, home, env)


def has_package(folder):
    """Whether the folder holds a Node project."""
    return (folder / "package.json").is_file()


def packages(run):
    """Install the check's Node tools and the project's own packages."""
    if not run.has("package.json"):
        return NONE
    if run.node is None:
        run.node = installed(run.folder, run.env)
    code, _ = run.call(npm(run.node.path), "ci", env=run.node.env)
    if code:
        raise StepFailedError(
            "The project's Node packages did not install: npm ci failed. This "
            "step's lines say why."
        )
    return ended(0)


def lint(run):
    """Lint with ESLint."""
    if run.node is None:
        return NONE
    paths = run.checkout.tracked(*tools.JAVASCRIPT)
    if not paths:
        return not_needed("no JavaScript or TypeScript file is tracked")
    config = str(run.node.folder / "eslint.config.mjs")
    # ESLint warns of a named file its settings leave out, unless told not to.
    command = [
        *run.node.script("eslint/bin/eslint.js"),
        *("--config", config, "--no-warn-ignored"),
    ]
    folder = run.checkout.folder
    return ended(tools.each(command, paths, folder, run.node.env))


def formatting(run):
    """Compare the code, CSS and HTML with Prettier's form."""
    if run.node is None:
        return NONE
    paths = run.checkout.tracked(*tools.PRETTIER)
    if not paths:
        return not_needed("no file Prettier formats is tracked")
    command = tools.prettier(run.node, "--check")
    code = tools.each(command, paths, run.checkout.folder, run.node.env)
    return ended(code, run.correction())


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
    # vitest writes a token under the first on Windows, the second on Linux.
    places = ("LOCALAPPDATA", "XDG_DATA_HOME")
    data = dict.fromkeys(places, str(run.folder / "vitest"))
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
        env=run.node.env | data | {"STANDARDS_NO_NEEDS": "true"},
    )
    if code == 0:
        run.reports.append(report)
    return ended(code)

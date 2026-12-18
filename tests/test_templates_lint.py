"""Each template passes the checks a repository made from it would meet.

Each test copies a template into a new folder. ruff reads its Python. The
rule check reads its tree as a new git repository, with no standards checkout
and no base: the standards copies are tested in test_shared_files.py, and the
diff rules need a base that a template's first commit does not have. A
template with Python tests runs them in a fresh virtual environment, with the
template installed as the hosted check's pip install -e . does, which fetches
the build backend from the package index.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from standards import rules_check, tools

ROOT = Path(__file__).parents[1]
TEMPLATES = sorted(
    p
    for p in (ROOT / "templates").iterdir()
    if p.is_dir() and any(p.rglob("*.py"))
)
ALL_TEMPLATES = sorted(p for p in (ROOT / "templates").iterdir() if p.is_dir())
PYTHON_TESTED = [p for p in ALL_TEMPLATES if any(p.glob("tests/*.py"))]
# The pytest_args of the Python tests step in .github/workflows/checks.yml.
PYTEST_ARGS = "-p standards.pytest_needs --no-needs --strict-markers".split()
# A gate's PYTHONPATH holds each template's src too, which would shadow a copy.
CHILD_ENV = {**os.environ, "PYTHONPATH": str(ROOT / "src")}


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
@pytest.mark.parametrize("command", [["check"], ["format", "--check"]])
def test_template_passes_ruff_on_its_own(tmp_path, template, command):
    copy = tmp_path / template.name
    shutil.copytree(template, copy)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            *command,
            "--config",
            tools.config_path("ruff.toml"),
            ".",
        ],
        cwd=copy,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def new_repository(template, tmp_path):
    """Copy the template into a new git repository with every file staged."""
    copy = tmp_path / template.name
    shutil.copytree(template, copy)
    subprocess.run(["git", "init", "-q", str(copy)], check=True)
    subprocess.run(["git", "-C", str(copy), "add", "-A"], check=True)
    return copy


def run(command, cwd):
    """Run a command and return its result, output captured as text."""
    return subprocess.run(
        command, cwd=cwd, env=CHILD_ENV, capture_output=True, text=True
    )


@pytest.mark.parametrize("template", ALL_TEMPLATES, ids=lambda p: p.name)
def test_template_passes_the_rule_check_on_its_own(tmp_path, template):
    findings = rules_check.run(new_repository(template, tmp_path))
    assert findings == [], "\n".join(
        f"{f.path}:{f.line}: {f.rule}: {f.message}" for f in findings
    )


@pytest.mark.parametrize("template", PYTHON_TESTED, ids=lambda p: p.name)
def test_template_python_tests_pass_installed_on_their_own(tmp_path, template):
    """The environment running this supplies pytest and the needs plugin."""
    copy = new_repository(template, tmp_path)
    venv = tmp_path / "venv"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "venv",
            "--system-site-packages",
            "--without-pip",
            str(venv),
        ],
        check=True,
    )
    python = str(venv / ("Scripts" if os.name == "nt" else "bin") / "python")
    if (copy / "pyproject.toml").is_file():
        install = run([python, "-m", "pip", "install", "-q", "-e", "."], copy)
        assert install.returncode == 0, install.stdout + install.stderr
    # The environment running this may hold an installed copy of the package.
    for package in (copy / "src").glob("*/__init__.py"):
        name = package.parent.name
        located = run(
            [python, "-c", f"import {name}; print({name}.__file__)"], tmp_path
        )
        assert located.returncode == 0, located.stderr
        assert Path(located.stdout.strip()).resolve() == package.resolve()
    result = run([python, "-m", "pytest", *PYTEST_ARGS, "tests"], copy)
    assert result.returncode == 0, result.stdout + result.stderr

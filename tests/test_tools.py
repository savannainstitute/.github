"""The tool entry points find the shipped settings and refuse bad usage.

The ruff settings are read by the real ruff, run in a folder of its own.
"""

import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from standards import tools

CONFIGS = Path(__file__).parents[1] / "src" / "standards" / "configs"
# Breaks each of ruff's rules D100 to D107 but D104, which reads __init__.py.
UNDOCUMENTED = """\
class TestThing:
    class Inner:
        pass

    def __init__(self):
        self.value = 1

    def __len__(self):
        return self.value

    def test_method(self):
        assert len(self) == 1


def test_function():
    assert TestThing()
"""
UNUSED_IMPORT = '"""Import a module and leave it unused."""\nimport os\n'


def test_config_path_is_the_shipped_file():
    """The returned path reads back the same text as the file in configs."""
    path = Path(tools.config_path("ruff.toml"))
    expected = (CONFIGS / "ruff.toml").read_text(encoding="utf-8")
    assert path.read_text(encoding="utf-8") == expected


def test_unknown_config_names_itself():
    with pytest.raises(SystemExit, match="no shipped configuration named x"):
        tools.config_path("x")


@pytest.mark.parametrize("argv", [[], ["lint"]])
def test_ruff_needs_check_or_format(argv):
    with pytest.raises(SystemExit, match="usage: standards-ruff"):
        tools.run_ruff(argv)


def lint(root, files):
    """Write the files under root and run ruff there as a repository would."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--no-cache",
            "--output-format",
            "concise",
            "--config",
            tools.config_path("ruff.toml"),
            ".",
        ],
        cwd=root,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("folder", ["tests", "pkg/tests", "pkg/tests/unit"])
def test_ruff_asks_no_docstring_in_a_tests_folder_at_any_depth(
    tmp_path, folder
):
    files = {f"{folder}/__init__.py": "", f"{folder}/test_x.py": UNDOCUMENTED}
    result = lint(tmp_path, files)
    assert result.returncode == 0, result.stdout + result.stderr


def test_ruff_asks_for_every_docstring_outside_a_tests_folder(tmp_path):
    result = lint(tmp_path, {"pkg/x.py": UNDOCUMENTED})
    codes = set(re.findall(r": ([A-Z]+\d+) ", result.stdout))
    expected = {"D100", "D101", "D102", "D103", "D105", "D106", "D107"}
    assert codes == expected, result.stdout + result.stderr


@pytest.mark.parametrize(
    "folder", ["publication-data/sub", "pkg/publication-data"]
)
def test_ruff_leaves_out_published_code_at_any_depth(tmp_path, folder):
    files = {"clean.py": '"""Clean."""\n', f"{folder}/a.py": UNUSED_IMPORT}
    result = lint(tmp_path, files)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "command", [["check", "--fix"], ["format"]], ids=" ".join
)
def test_ruff_hook_leaves_a_named_published_file_unchanged(
    tmp_path, monkeypatch, command
):
    published = tmp_path / "pkg" / "publication-data" / "a.py"
    published.parent.mkdir(parents=True)
    published.write_text(UNUSED_IMPORT, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    code = tools.run_ruff([*command, "pkg/publication-data/a.py"])
    assert published.read_text(encoding="utf-8") == UNUSED_IMPORT
    assert code == 0


def test_ruff_reads_a_windows_launcher(tmp_path):
    result = lint(tmp_path, {"scripts/launch.pyw": UNUSED_IMPORT})
    assert "launch.pyw:2:8: F401" in result.stdout, result.stderr


def test_config_command_needs_one_name():
    with pytest.raises(SystemExit, match="usage: standards-config NAME"):
        tools.print_config_path(["a", "b"])


def test_markdown_missing_node_explains_installation(monkeypatch):
    """A missing Node installation produces an actionable prerequisite."""
    monkeypatch.setattr(tools.shutil, "which", lambda _name: None)
    with pytest.raises(SystemExit, match="Install Node.js 24"):
        tools.main_markdown()


def test_local_rules_hook_accepts_the_standards_repository():
    """Rule examples pass when the hook loads their recorded exceptions."""
    root = Path(__file__).parents[1]
    config = yaml.safe_load((root / ".pre-commit-config.yaml").read_text())
    hooks = config["repos"][0]["hooks"]
    entry = next(
        hook["entry"] for hook in hooks if hook["id"] == "rules-check"
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "standards.rules_check",
            *shlex.split(entry)[1:],
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0 blocking finding(s)" in result.stdout

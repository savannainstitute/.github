"""An install holds every file the command reads."""

import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from standards import check, machine

ROOT = Path(__file__).parents[1]
# git ignores these, and an editable install or a run leaves them.
LEFT = shutil.ignore_patterns("*.egg-info", "__pycache__", "node_modules")


@pytest.fixture(scope="module")
def wheel(tmp_path_factory):
    """Return {path: content} of a wheel built from this repository."""
    copy = tmp_path_factory.mktemp("package")
    shutil.copytree(ROOT / "src", copy / "src", ignore=LEFT)
    for name in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copyfile(ROOT / name, copy / name)
    subprocess.run(
        [machine.find("uv"), "build", "--quiet", "--wheel", "."],
        cwd=copy,
        check=True,
    )
    (built,) = (copy / "dist").glob("*.whl")
    with zipfile.ZipFile(built) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


@pytest.mark.parametrize("folder", ["configs", "r", "overrides"])
def test_an_install_holds_every_shipped_file(wheel, folder):
    """A folder whose name starts with a dot is easy for a pattern to miss."""
    source = ROOT / "src"
    shipped = {
        path.relative_to(source).as_posix()
        for path in (source / "standards" / folder).rglob("*")
        if path.is_file()
    }
    assert shipped - wheel.keys() == set()


def test_an_install_holds_this_repositorys_own_exceptions(wheel):
    assert "standards/overrides/.github/exempt.yaml" in wheel


def test_the_one_program_is_standards(wheel):
    (entry,) = (name for name in wheel if name.endswith("entry_points.txt"))
    lines = wheel[entry].decode().split("\n")
    assert [line for line in lines if line] == [
        "[console_scripts]",
        "standards = standards.cli:main",
    ]


@pytest.mark.parametrize(
    ("recorded", "commit"),
    [
        (
            '{"url": "https://example.org/a", "vcs_info": '
            '{"vcs": "git", "commit_id": "1ef1267"}}',
            "1ef1267",
        ),
        ('{"url": "file:///a", "dir_info": {"editable": true}}', None),
        (None, None),
    ],
)
def test_the_version_is_the_commit_the_installer_recorded(recorded, commit):
    assert check.commit_in(recorded) == commit

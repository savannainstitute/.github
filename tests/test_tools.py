"""The formatters use the shipped settings, whatever the repository holds.

PLANTS holds texts that break a Markdown rule, each with the rules rumdl
reports for it. The ruff settings are read by the real ruff, run in a folder
of its own.
"""

import json
import re
import subprocess
from pathlib import Path

import pytest

from standards import markdown_wrap, rules_check, tools
from standards.machine import environment

ROOT = Path(__file__).parents[1]
CONFIGS = ROOT / "src" / "standards" / "configs"
LONG = " ".join(["word"] * 25)
PLANTS = {
    "# T\n\n### Skipped\n": {"MD001"},
    "# T\n\nTwo\n---\n\n## Three\n": {"MD003"},
    "# T\n\n- a\n- b\n\nText.\n\n* c\n* d\n": {"MD004"},
    "# T\n\n- a\n  - b\n   - c\n": {"MD005", "MD007"},
    "# T\n\n- a\n    - b\n": {"MD007"},
    "# T\n\nTrailing space. \n": {"MD009"},
    "# T\n\nA\ttab.\n": {"MD010"},
    "# T\n\n```text\n\ttab\n```\n": {"MD010"},
    "# T\n\nSee (text)[https://example.org].\n": {"MD011"},
    "# T\n\n\nText.\n": {"MD012"},
    f"# T\n\n{LONG}\n": {"MD013"},
    f"# {LONG}\n": {"MD013"},
    f"# T\n\n- {LONG}\n": {"MD013"},
    f"# T\n\n> {LONG}\n": {"MD013"},
    "# T\n\nA short\nline pair.\n": {"MD013"},
    "# T\n\n```sh\n$ ls\n```\n": {"MD014"},
    "#T\n\nText.\n": {"MD018", "MD041"},
    "#  T\n": {"MD019", "MD064"},
    "#T#\n": {"MD018", "MD041"},
    "#  T  #\n": {"MD019", "MD021", "MD064"},
    "# T\nText.\n": {"MD022"},
    "# T\n\n  ## Indented\n": {"MD023"},
    "# T\n\n## A\n\n### Same\n\n## C\n\n### Same\n": {"MD024"},
    "# T\n\nText.\n\n# U\n": {"MD025"},
    "# Title.\n": {"MD026"},
    "# T\n\n>  two spaces\n": {"MD027"},
    "# T\n\n> a\n\n> b\n": {"MD028"},
    "# T\n\n1. a\n3. b\n": {"MD029"},
    "# T\n\n-  a\n": {"MD030"},
    "# T\n\nText.\n```text\nx\n```\n": {"MD031"},
    "# T\n\nText.\n- a\n": {"MD032"},
    "# T\n\n<b>bold</b>\n": {"MD033"},
    "# T\n\nhttps://example.org/a\n": {"MD034"},
    "# T\n\n---\n\nText.\n\n***\n": {"MD035"},
    "# T\n\n**Heading like**\n\nText.\n": {"MD036"},
    "# T\n\nSome ** bold ** text.\n": {"MD037"},
    "# T\n\nSome ` code` text.\n": {"MD038"},
    "# T\n\nA [ link ](https://example.org) here.\n": {"MD039", "MD059"},
    "# T\n\n```\nx\n```\n": {"MD040"},
    "Text first.\n": {"MD041"},
    "# T\n\nAn [empty]() link.\n": {"MD042"},
    "# T\n\n![](a.png)\n": {"MD045"},
    "# T\n\n```text\nx\n```\n\nText.\n\n    indented\n": {"MD046"},
    "# T\n\nNo newline": {"MD047"},
    "# T\n\n```text\nx\n```\n\n~~~text\ny\n~~~\n": {"MD048"},
    "# T\n\nAn *a* and _b_ end.\n": {"MD049"},
    "# T\n\nA **a** and __b__ end.\n": {"MD050"},
    "# T\n\nA [name](#nowhere) end.\n": {"MD051"},
    "# T\n\nA [text][missing] end.\n": {"MD052"},
    "# T\n\nText.\n\n[unused]: https://example.org\n": {"MD053"},
    "# T\n\n| a | b |\n| - | - |\n1 | 2\n": {"MD055", "MD060"},
    "# T\n\n| a | b |\n| - | - |\n| 1 |\n": {"MD056", "MD060"},
    "# T\n\nText.\n| a | b |\n| - | - |\n| 1 | 2 |\n": {"MD058"},
    "# T\n\nClick [here](https://example.org).\n": {"MD059"},
    "# T\n\n| a | bbbb |\n|---|--- |\n| 1 | 2 |\n": {"MD060"},
    "# T\n\nTwo  spaces inside.\n": {"MD064"},
}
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


def rumdl(folder, *arguments):
    """Run rumdl with the shipped settings and return its output."""
    result = subprocess.run(
        [*tools.rumdl(*arguments), *(p.name for p in folder.glob("*.md"))],
        cwd=folder,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode in (0, 1), result.stderr
    return result.stdout


def reported(folder):
    """Return {file name: rules} for what rumdl reports in the folder."""
    found = {}
    for line in rumdl(
        folder, "check", "--output-format", "json-lines"
    ).splitlines():
        row = json.loads(line)
        found.setdefault(Path(row["file"]).name, set()).add(row["rule"])
    return found


def plant(folder):
    """Write each planted text to its own file; return {name: rules}."""
    expected = {}
    for number, (text, found) in enumerate(PLANTS.items()):
        path = folder / f"{number}.md"
        path.write_text(text, encoding="utf-8", newline="\n")
        expected[path.name] = found
    return expected


def test_each_planted_lint_failure_is_reported_by_its_rule(tmp_path):
    expected = plant(tmp_path)
    assert reported(tmp_path) == expected


def test_one_fix_leaves_only_what_a_person_corrects(tmp_path):
    """What stays is a rule with no safe fix; a second fix changes nothing."""
    plant(tmp_path)
    by_hand = {"MD001", "MD011", "MD013", "MD014", "MD018", "MD024", "MD025"}
    by_hand |= {"MD026", "MD028", "MD033", "MD036", "MD037", "MD041", "MD042"}
    by_hand |= {"MD045", "MD051", "MD052", "MD053", "MD059"}
    rumdl(tmp_path, "fmt", "--silent")
    assert set().union(*reported(tmp_path).values()) == by_hand
    once = {p.name: p.read_bytes() for p in tmp_path.glob("*.md")}
    rumdl(tmp_path, "fmt", "--silent")
    assert once == {p.name: p.read_bytes() for p in tmp_path.glob("*.md")}


def test_an_instruction_file_is_formatted_and_never_linted(tmp_path):
    """The text has no heading, inline HTML, a bare URL and a short pair."""
    text = "@AGENTS.md\n\n<b>See</b> https://example.org\nfor more.\n"
    (tmp_path / "CLAUDE.md").write_text(text, encoding="utf-8")
    assert reported(tmp_path) == {"CLAUDE.md": {"MD013"}}


def test_generated_markdown_is_filled_to_the_width_of_the_settings():
    text = (CONFIGS / "rumdl.toml").read_text(encoding="utf-8")
    assert f"\nline-length = {markdown_wrap.WIDTH}\n" in text


@pytest.mark.parametrize("write", [False, True])
def test_air_reads_the_shipped_settings_and_no_other(tmp_path, write):
    """At a width of 20 the first file would wrap; the second is a miss."""
    files = {
        "air.toml": "[format]\nline-width = 20\n",
        "R/a.R": "values <- c(100000, 200000, 300000)\n",
        "b.R": "x<-1\n",
    }
    for path, text in files.items():
        (tmp_path / path).parent.mkdir(exist_ok=True)
        (tmp_path / path).write_text(text, encoding="utf-8", newline="\n")
    code, differ = tools.air(tmp_path, ["R/a.R", "b.R"], environment(), write)
    assert (code, differ) == (0, ["b.R"])
    after = (tmp_path / "b.R").read_text(encoding="utf-8")
    assert after == ("x <- 1\n" if write else files["b.R"])
    assert (tmp_path / "air.toml").read_text() == files["air.toml"]


def test_config_path_is_the_shipped_file():
    """The returned path reads back the same text as the file in configs."""
    path = Path(tools.config_path("ruff.toml"))
    expected = (CONFIGS / "ruff.toml").read_text(encoding="utf-8")
    assert path.read_text(encoding="utf-8") == expected


def test_unknown_config_names_itself():
    with pytest.raises(SystemExit, match="no shipped configuration named x"):
        tools.config_path("x")


def ruff(root, *arguments):
    """Run ruff under root with the shipped settings."""
    return subprocess.run(
        tools.ruff(*arguments),
        cwd=root,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )


def lint(root, files):
    """Write the files under root and lint there as a repository would."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return ruff(root, "check", "--output-format", "concise", ".")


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
def test_ruff_leaves_a_named_published_file_unchanged(tmp_path, command):
    published = tmp_path / "pkg" / "publication-data" / "a.py"
    published.parent.mkdir(parents=True)
    published.write_text(UNUSED_IMPORT, encoding="utf-8", newline="\n")
    result = ruff(tmp_path, *command, "pkg/publication-data/a.py")
    assert published.read_text(encoding="utf-8") == UNUSED_IMPORT
    assert result.returncode == 0, result.stdout + result.stderr


def test_ruff_reads_a_windows_launcher(tmp_path):
    result = lint(tmp_path, {"scripts/launch.pyw": UNUSED_IMPORT})
    assert "launch.pyw:2:8: F401" in result.stdout, result.stderr


def test_this_repositorys_exceptions_are_read_from_the_package():
    """The files exempt.yaml names hold the shapes the rules look for."""
    name = "savannainstitute/.github"
    exempt = rules_check.load_exempt(tools.PACKAGE, name)
    assert "src/standards/rules.py" in {path for path, _ in exempt}
    findings = rules_check.run(
        ROOT, repo_name=name, standards_root=tools.PACKAGE
    )
    assert [f for f in findings if (f.path, f.rule) in exempt] == []


# Only Python 3.12 and later read the first, and reuse the quote in the second.
ALIAS = '"""A."""\n\ntype X = int\n'
QUOTES = '"""A."""\n\nB = f"{"c"}"\n'


@pytest.mark.parametrize(
    ("command", "text"),
    [(["check"], ALIAS), (["format", "--check"], QUOTES)],
    ids=["check", "format"],
)
def test_a_python_version_given_to_ruff_wins_over_the_shipped_settings(
    tmp_path, command, text
):
    (tmp_path / "a.py").write_text(text, encoding="utf-8", newline="\n")
    codes = [
        subprocess.run(
            tools.ruff(*command, "a.py", target=target),
            cwd=tmp_path,
            capture_output=True,
            check=False,
        ).returncode
        for target in (None, "py311", "py312")
    ]
    assert codes == [0, 1, 0]


def test_ruff_is_given_a_python_version_only_where_there_is_one():
    given = tools.ruff("check", "a.py", target="py311")
    plain = tools.ruff("check", "a.py", target=None)
    assert "--target-version" not in plain
    assert given == [*plain[:-1], "--target-version", "py311", "a.py"]

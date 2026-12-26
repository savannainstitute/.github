"""The patch of the formatters and the summary, made for the person."""

from itertools import count

import pytest

from standards import checkout, fix, result
from standards.run import Run

MISSED = '"""Hold one value."""\n\nVALUE = [1,2]\n'


@pytest.fixture
def patched(repository, tmp_path):
    """Return a function that gives the patch of the files, or None."""
    places = (tmp_path / f"run-{number}" for number in count(1))

    def make(**options):
        own = next(places)
        source = checkout.at(repository.folder, None)
        content = fix.patch(Run(source, own / "folder", **options))
        if content is None:
            return None
        path = own / "fix.patch"
        path.write_bytes(content)
        return path

    return make


def test_each_file_is_put_back_as_it_was(repository, patched):
    """One has an ending the formatter keeps, and one does not parse."""
    files = {
        "a.py": MISSED,
        "b.md": "* b\r\n",
        "c.R": "x<-1\n",
        "d.py": "def f(:\n",
    }
    repository.commit(files)
    before = {n: (repository.folder / n).read_bytes() for n in files}
    assert patched() is not None
    after = {n: (repository.folder / n).read_bytes() for n in files}
    assert after == before


def test_no_patch_is_left_where_every_file_is_formatted(repository, patched):
    repository.commit({"a.md": "# A\n", "a.txt": "[1,2]\n"})
    assert patched() is None


@pytest.mark.parametrize(
    "files",
    [
        {"a.md": "# A\n\n```python\nvalue = [1,2]\n```\n"},
        {"a.pyi": "value = [1,2]\n"},
        {"a.md": "* a\n", ".markdownlint.json": "{}\n"},
    ],
    ids=["Python in Markdown", "a stub", "Markdown settings"],
)
def test_the_patch_holds_no_format_that_no_step_reads(
    repository, patched, files
):
    """The first two hold no Python file that makes the Python steps run."""
    repository.commit(files)
    assert patched() is None


@pytest.mark.needs("Node 24 and the npm registry")
def test_the_patch_holds_no_javascript_where_no_step_reads_it(
    repository, patched
):
    """The steps on it need a tracked package.json and a run of every step."""
    repository.commit({"a.css": "a{color:red}\n"})
    repository.write({"package.json": "{}\n"})
    assert patched() is None
    repository.commit({})
    assert patched(files_only=True) is None
    assert "color: red" in patched().read_text("utf-8")


@pytest.mark.parametrize(
    ("held", "converts"),
    [("\n", "false"), ("\n", "true"), ("\r\n", "false")],
    ids=["LF", "LF read as CRLF", "CRLF"],
)
def test_a_patch_applies_whatever_ends_the_lines(
    repository, patched, held, converts
):
    """The commit holds one ending, and Git for Windows can write the other."""
    repository.git("config", "core.autocrlf", "false")
    repository.commit({"a.py": MISSED.replace("\n", held)})
    repository.git("config", "core.autocrlf", converts)
    (repository.folder / "a.py").unlink()
    repository.git("checkout", "--", "a.py")
    before = (repository.folder / "a.py").read_bytes()
    assert (b"\r\n" in before) == (converts == "true" or held == "\r\n")
    repository.git("apply", str(patched()))
    text = (repository.folder / "a.py").read_bytes()
    assert text == before.replace(b"[1,2]", b"[1, 2]")
    assert patched() is None


def test_a_file_that_does_not_parse_leaves_the_others_their_patch(
    repository, patched, capsys
):
    repository.commit({"a.py": MISSED, "b.py": "def f(:\n", "c.md": "* c\n"})
    text = patched().read_text("utf-8")
    assert "+VALUE = [1, 2]\n" in text
    assert "+- c\n" in text
    assert "b.py" not in text
    assert "may lack format changes to Python" in capsys.readouterr().out


def test_work_not_committed_is_no_part_of_the_patch(repository, patched):
    """Nor is it staged, and a file git does not track is left alone."""
    repository.commit({"a.py": MISSED, "b.txt": "b\n"})
    repository.write({"b.txt": "mine\n", "new.py": MISSED})
    repository.write({"a.py": f"{MISSED}MINE = 3\n"})
    before = repository.git("status", "--porcelain")
    changed = patched().read_text("utf-8")
    lines = [line for line in changed.splitlines() if line[0] in "+-"]
    assert lines[2:] == ["-VALUE = [1,2]", "+VALUE = [1, 2]"], changed
    assert repository.git("status", "--porcelain") == before
    assert (repository.folder / "new.py").read_text("utf-8") == MISSED


def test_a_file_named_with_a_space_or_an_accent_is_patched(
    repository, patched
):
    names = ["a b.py", "caf\u00e9.py"]
    repository.commit(dict.fromkeys(names, MISSED))
    repository.git("apply", str(patched()))
    for name in names:
        text = (repository.folder / name).read_text("utf-8")
        assert "[1, 2]" in text


def test_a_persons_own_diff_settings_do_not_shape_the_patch(
    repository, patched
):
    repository.commit({"a.py": MISSED})
    for name in ("diff.noprefix", "diff.mnemonicPrefix"):
        repository.git("config", name, "true")
    repository.git("config", "color.diff", "always")
    assert "+++ b/a.py\n" in patched().read_text("utf-8")


def test_the_result_replaces_what_stands_under_its_names(tmp_path):
    """One is a link to another file, and one is a folder."""
    left, other = tmp_path / "result", tmp_path / "other.txt"
    (left / "fix.patch" / "inner").mkdir(parents=True)
    other.write_text("other\n")
    (left / "summary.txt").hardlink_to(other)
    result.leave(left, None, "told")
    assert other.read_text() == "other\n"
    assert [path.name for path in left.iterdir()] == ["summary.txt"]
    assert "told\n" in (left / "summary.txt").read_text("utf-8")


def test_a_step_that_prints_a_fence_does_not_close_the_pages_own():
    page = result.fenced("````\n# A\n````")
    assert page == "`````\n````\n# A\n````\n`````\n"


def test_colors_and_a_repeated_annotation_are_no_part_of_the_summary():
    """The rules number a finding on no line 0, and its annotation 1."""
    printed = (
        "\x1b[1ma.py:1: error: x\x1b[0m\n::error file=a.py,line=1::x\n"
        "tests/:0: error: r: No tests.\n"
        "::error file=tests/,line=1,title=r::No tests.\nlast\n"
    )
    assert result.plain(printed) == (
        "a.py:1: error: x\ntests/:0: error: r: No tests.\nlast"
    )


def test_an_annotation_that_repeats_no_line_is_put_in_words():
    """Two findings in one file can have the same words."""
    printed = (
        "::group::a b.yml\n"
        "::error file=a b.yml,line=1,col=7::too many spaces\n"
        "::warning file=a b.yml,line=2,col=7::too many spaces\n"
        "::endgroup::\n\n::notice::50%25 of%0Aa file\n"
    )
    assert result.plain(printed) == (
        "a b.yml\na b.yml:1:7: error: too many spaces\n"
        "a b.yml:2:7: warning: too many spaces\n\nnotice: 50% of\na file"
    )


def test_the_page_is_cut_at_githubs_limit(tmp_path, monkeypatch):
    page = tmp_path / "page.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(page))
    result.write_page("\u00e9\n" * 600_000, "The log holds it.")
    content = page.read_bytes()
    assert 1_048_000 < len(content) <= 1_048_576
    assert content.decode("utf-8").endswith("The log holds it.\n")


def test_nothing_is_written_where_github_names_no_page(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.chdir(tmp_path)
    result.write_page("text", "")
    assert not list(tmp_path.iterdir())

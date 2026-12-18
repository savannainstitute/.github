"""Bold and capitals for emphasis are reported in prose, with exceptions.

Inline code is not read for bold, and a license text is not read for
capitals.
"""

from standards import rules_check

LICENSE_LINE = "THE SOFTWARE IS PROVIDED, WITHOUT WARRANTY OF ANY KIND, NOT\n"


def findings(text, path="README.md"):
    report = rules_check.Report()
    rules_check.check_markdown_file(report, ".", path, text)
    return [(f.rule, f.line, f.message) for f in report.findings]


def test_license_capitals_are_not_emphasis():
    """The MIT license's warranty clause is written in capitals."""
    assert findings(LICENSE_LINE, "LICENSE.md") == []


def test_license_capitals_still_warn_outside_the_license():
    assert [(f[0], f[1]) for f in findings(LICENSE_LINE)] == [
        ("typography", 1)
    ]


def test_bold_in_the_license_is_reported():
    text = "This is **important** to read.\n"
    assert [(f[0], f[1]) for f in findings(text, "LICENSE.md")] == [
        ("typography", 1)
    ]


def test_a_dunder_name_in_backticks_is_not_bold():
    """`__init__.py` and `__main__.py` are file names, not emphasis."""
    text = "- `src/pkg/__main__.py` is the command; `__init__.py` too.\n"
    assert not [f for f in findings(text) if f[0] == "typography"]


def test_bold_in_prose_is_reported():
    """Two asterisks around a word are emphasis."""
    text = "This is **important** to read.\n"
    assert [(f[0], f[1]) for f in findings(text)] == [("typography", 1)]

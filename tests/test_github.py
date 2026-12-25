"""A call to GitHub goes through gh as it is given."""

import json
import sys

import pytest

from standards import github
from standards.machine import CannotRunError

GH = """import json, sys
arguments = sys.argv[1:]
if arguments[-1] == "repos/gone":
    sys.exit("gh: Not Found (HTTP 404)")
print(json.dumps([arguments, sys.stdin.read()]))
"""


@pytest.fixture
def call(tmp_path):
    """Return the call with a program that says what it was given."""
    script = tmp_path / "gh.py"
    script.write_text(GH, encoding="utf-8")

    def run(*arguments):
        return github.call(*arguments, program=[sys.executable, str(script)])

    return run


def test_a_get_sends_no_body(call):
    assert call("GET", "repos/a/b") == [
        ["api", "--method", "GET", "repos/a/b"],
        "",
    ]


def test_fields_are_sent_as_json(call):
    fields = {"body": "It\u2019s \u00e9\n@file & more"}
    arguments, body = call("POST", "repos/a/b/pulls", fields)
    assert arguments == [
        *("api", "--method", "POST", "repos/a/b/pulls", "--input", "-"),
    ]
    assert json.loads(body) == fields


def test_what_gh_answers_to_a_call_that_failed_is_told(call):
    with pytest.raises(CannotRunError, match="GET repos/gone.*HTTP 404"):
        call("GET", "repos/gone")


def test_a_missing_gh_is_named_with_its_install(tmp_path):
    nowhere = str(tmp_path)
    with pytest.raises(CannotRunError, match="gh is not installed. .*cli"):
        github.find(search=nowhere, place=nowhere)

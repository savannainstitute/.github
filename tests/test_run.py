"""A step's programs run in the checkout, and long lists run in batches."""

import os
import sys

from standards import run


def test_the_batches_hold_every_path_and_fit_a_command_line():
    """5,000 paths of 40 characters are over 200,000 in one line."""
    paths = [f"{n:040d}" for n in range(5000)]
    batches = list(run.batches(paths))
    assert [path for batch in batches for path in batch] == paths
    assert all(len(" ".join(batch)) <= run.BATCH for batch in batches)
    assert len(batches) > 1


def test_no_path_makes_no_batch():
    assert list(run.batches([])) == []


def test_a_programs_two_streams_and_its_exit_code_come_back(tmp_path):
    code = (
        "import os, sys; print(os.getcwd());"
        "print('wrong', file=sys.stderr); sys.exit(3)"
    )
    ended, output = run.call(
        [sys.executable, "-c", code], tmp_path, dict(os.environ)
    )
    assert ended == 3
    assert "wrong" in output
    assert tmp_path.name in output


def test_an_exit_code_becomes_an_outcome():
    assert run.ended(0, "a note for a failure") == run.Outcome("passed")
    assert run.ended(2, "why") == run.Outcome("failed", "why")

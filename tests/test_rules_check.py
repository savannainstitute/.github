"""The rule check reports exactly the planted findings, and nothing else."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from standards import lint_steps, rules_check
from standards.checkout import Checkout
from standards.run import Run

FIXTURES = Path(__file__).parent / "fixtures"
STANDARDS_ROOT = Path(__file__).parents[1]
# Source: "The rule list" of the one-check-and-one-plugin spec.
BLOCKING = {
    "secret-literal",
    "notebook-output",
    "machine-file",
    "machine-path",
    "readme-path",
    "chat-residue",
    "copy-suffix",
    "installer-committed",
    "untested-code",
    "always-true-test",
    "silenced-check",
    "test-removed",
    "binary-outside-lfs",
    "attribution",
}
WARNING = {
    "silent-default",
    "unsourced-constant",
    "swallowed-error",
    "unverified-citation",
    "synthetic-fallback",
    "silent-row-drop",
    "data-unlisted",
}


def git(repo, *args):
    env = dict(
        os.environ,
        # A machine's own commit hook can refuse the planted message.
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@example.org",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@example.org",
    )
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    ).stdout.strip()


def write_tree(repo, tree):
    for path, content in tree.items():
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")


def build(repo, scenario):
    """Build the scenario as a git repo; return (base sha, head sha, body)."""
    git(repo, "init", "-q", "-b", "main")
    write_tree(repo, scenario["base"])
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Base")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "-b", "change")
    for path in scenario["base"]:
        if path not in scenario["head"]:
            (repo / path).unlink()
    write_tree(repo, scenario["head"])
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", scenario["commit_message"])
    head = git(repo, "rev-parse", "HEAD")
    body = repo.parent / "body.txt"
    body.write_text(scenario["pr_body"], encoding="utf-8", newline="\n")
    return base, head, body


def load(name):
    scenario = json.loads(
        (FIXTURES / f"planted_{name}.json").read_text(encoding="ascii")
    )
    expected = {
        tuple(row)
        for row in json.loads((FIXTURES / f"expected_{name}.json").read_text())
    }
    return scenario, expected


def findings_for(tmp_path, scenario, standards_root):
    repo = tmp_path / "repo"
    repo.mkdir()
    base, head, body = build(repo, scenario)
    findings = rules_check.run(
        repo,
        base=base,
        head=head,
        pr_body=body.read_text(encoding="utf-8"),
        repo_name="savannainstitute/planted",
        standards_root=standards_root,
    )
    return {(f.rule, f.path, f.line) for f in findings}


def test_planted_findings(tmp_path):
    scenario, expected = load("a")
    actual = findings_for(tmp_path, scenario, STANDARDS_ROOT)
    assert actual == expected, (
        f"unexpected: {sorted(actual - expected)}\n"
        f"missing: {sorted(expected - actual)}"
    )


def test_the_ids_are_the_lists_that_stay():
    listed = rules_check.rules.RULES
    assert sorted(r.id for r in listed if r.blocks) == sorted(BLOCKING)
    assert sorted(r.id for r in listed if not r.blocks) == sorted(WARNING)


def test_renv_script_is_left_out_and_nothing_beside_it(tmp_path):
    """Each renv/activate.R is skipped; another file under renv/ is not."""
    write_tree(
        tmp_path,
        {
            "renv/activate.R": "x <- 1\n",
            "app/renv/activate.R": "x <- 1\n",
            "renv/mine.R": "x <- 1\n",
        },
    )
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    assert rules_check.tracked_files(tmp_path) == ["renv/mine.R"]


def test_a_path_git_does_not_track_is_no_path_of_the_repository(tmp_path):
    """Each README names a tracked path, and one names three that are not."""
    named = "`scripts/kept.R`\n`scripts/mine.R`\n`results/`\n`out/a.md`\n"
    write_tree(
        tmp_path,
        {
            ".gitignore": "out/\n",
            "README.md": named,
            "scripts/kept.R": "x <- 1\n",
            "scripts/README.md": "`kept.R` is in `../scripts/`\n",
        },
    )
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    write_tree(
        tmp_path,
        {
            "scripts/mine.R": "x <- 1\n",
            "results/a.csv": "a\n",
            "out/a.md": "a\n",
        },
    )
    findings = rules_check.run(tmp_path, repo_name="savannainstitute/planted")
    absent = [(f.path, f.line) for f in findings if f.rule == "readme-path"]
    assert absent == [("README.md", line) for line in (2, 3, 4)]


def test_every_rule_is_planted():
    """Every rule in the list appears in the expected file."""
    planted = {row[0] for row in load("a")[1]}
    assert planted == set(rules_check.rules.BY_ID)


@pytest.mark.parametrize(
    ("path", "found"),
    [
        ("run_20221108.R", True),
        ("scripts/map_2026-08-24.py", True),
        ("2026-08-24_map.py", True),
        ("scripts/20221108-run.R", True),
        ("20221108.R", True),
        ("nb/2026-08-24_map.ipynb", True),
        ("extdata/IA_CRP_SRR_20221110.txt", True),
        ("inst/extdata/SRR/IA_CRP_SRR_20221110.txt", False),
        ("data/2022-11-10_plots.R", False),
        ("2025-01-01-report.Rmd", False),
        ("db/20260824101500_add_plots.js", False),
        ("2026-08-24/map.py", False),
    ],
)
def test_a_date_in_a_filename(path, found):
    """A date first counts in code alone, and dated source data is exempt."""
    report = rules_check.Report()
    rules_check.check_path(report, path)
    assert ("copy-suffix" in {f.rule for f in report.findings}) is found


def test_exempt_entry_removes_only_its_rule_on_its_path(tmp_path):
    """An exempt.yaml entry for README.md drops readme-path there only."""
    scenario, expected = load("a")
    override = tmp_path / "standards" / "overrides" / "planted"
    override.mkdir(parents=True)
    (override / "exempt.yaml").write_text(
        "exempt:\n"
        "  - path: README.md\n"
        "    rules: [readme-path]\n"
        "    reason: the planted README names files on purpose\n",
        encoding="utf-8",
    )
    actual = findings_for(tmp_path, scenario, tmp_path / "standards")
    assert actual == expected - {("readme-path", "README.md", 3)}


def test_exempt_entry_without_reason_is_refused(tmp_path):
    scenario, _ = load("a")
    override = tmp_path / "standards" / "overrides" / "planted"
    override.mkdir(parents=True)
    (override / "exempt.yaml").write_text(
        "exempt:\n  - path: README.md\n    rules: [readme-path]\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="needs a reason"):
        findings_for(tmp_path, scenario, tmp_path / "standards")


CREDIT = "Co-authored-by: Claude <noreply@anthropic.com>"


def empty_commit(repo, message):
    """Commit no change under the message."""
    git(repo, "commit", "-q", "--allow-empty", "-m", message)


def merge(repo, branch, message):
    """Merge the branch with a merge commit that carries the message."""
    git(repo, "merge", "-q", "--no-ff", "-m", message, branch)


def credits(repo, base):
    """Return (place, ordinal) of each attribution finding since the base."""
    findings = rules_check.run(repo, base, "HEAD")
    return [(f.path, f.line) for f in findings if f.rule == "attribution"]


def test_merge_commits_of_the_change_are_counted_and_none_before_it(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    empty_commit(tmp_path, "Start")
    git(tmp_path, "checkout", "-q", "-b", "old")
    empty_commit(tmp_path, "Old work")
    git(tmp_path, "checkout", "-q", "main")
    merge(tmp_path, "old", f"Merge old\n\n{CREDIT}")
    git(tmp_path, "checkout", "-q", "-b", "change")
    empty_commit(tmp_path, "First")
    git(tmp_path, "checkout", "-q", "main")
    empty_commit(tmp_path, "Beside")
    git(tmp_path, "checkout", "-q", "change")
    merge(tmp_path, "main", "Merge main")
    empty_commit(tmp_path, f"Last\n\n{CREDIT}")
    base = git(tmp_path, "merge-base", "main", "HEAD")
    assert credits(tmp_path, base) == [("commits", 3)]


def test_a_credit_in_a_merge_commit_of_a_side_branch_is_reported(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    empty_commit(tmp_path, "Start")
    base = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "checkout", "-q", "-b", "change")
    empty_commit(tmp_path, "First")
    git(tmp_path, "checkout", "-q", "-b", "side")
    empty_commit(tmp_path, "Side")
    git(tmp_path, "checkout", "-q", "-b", "helper")
    empty_commit(tmp_path, "Helper")
    git(tmp_path, "checkout", "-q", "side")
    merge(tmp_path, "helper", f"Merge helper\n\n{CREDIT}")
    git(tmp_path, "checkout", "-q", "change")
    merge(tmp_path, "side", "Merge side")
    empty_commit(tmp_path, "Last")
    assert [place for place, _ in credits(tmp_path, base)] == ["commits"]


def test_a_blocking_finding_fails_the_step_and_is_counted(tmp_path, capsys):
    scenario, expected = load("a")
    repo = tmp_path / "repo"
    repo.mkdir()
    base, head, body = build(repo, scenario)
    name = "savannainstitute/planted"
    run = Run(
        Checkout(repo, head, base, name),
        tmp_path / "run",
        body.read_text(encoding="utf-8"),
    )
    assert lint_steps.rules(run).state == "failed"
    blocking = sum(rule in BLOCKING for rule, _, _ in expected)
    warnings = len(expected) - blocking
    count = f"{blocking} blocking finding(s), {warnings} warning(s)"
    assert count in capsys.readouterr().out

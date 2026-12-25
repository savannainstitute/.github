"""This repository's one workflow installs the command and calls it."""

from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
# Each of these actions checks out or installs, and reads no code.
INSTALLS = {
    "actions/checkout",
    "actions/setup-node",
    "astral-sh/setup-uv",
    "conda-incubator/setup-miniconda",
}


def test_every_step_is_an_install_or_the_one_call():
    assert [p.name for p in WORKFLOWS.iterdir()] == ["checks.yml"]
    workflow = yaml.safe_load((WORKFLOWS / "checks.yml").read_text())
    ((_, job),) = workflow["jobs"].items()
    calls = []
    for step in job["steps"]:
        if "uses" in step:
            assert step["uses"].split("@")[0] in INSTALLS
        elif "standards check" in step["run"]:
            calls.append(step)
        else:
            assert step["name"].startswith("Install ")
    assert calls == [job["steps"][-1]]
    lines = calls[0]["run"].strip().splitlines()
    assert lines[-1].startswith("standards check ")
    assert all(line.startswith("printf ") for line in lines[:-1])


def test_the_whole_history_of_the_pull_requests_own_commit_is_there():
    text = (WORKFLOWS / "checks.yml").read_text()
    checkout = yaml.safe_load(text)["jobs"]["check"]["steps"][0]["with"]
    assert checkout["fetch-depth"] == 0
    assert "pull_request.head.sha" in checkout["ref"]

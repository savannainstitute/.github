"""The JavaScript steps ask Node 24 and use the check's own tools."""

import json

import pytest
from conftest import stand_in

from standards import check, checkout, machine, node_steps, tools
from standards.machine import CannotRunError
from standards.run import Run


@pytest.mark.parametrize("printed", ["v24.0.0\n", "v26.15.1\n"])
def test_node_24_and_newer_run(printed):
    assert node_steps.major_of("node", printed) >= 24


@pytest.mark.parametrize("printed", ["v22.11.0\n", "", "Python 3.13.1"])
def test_an_older_node_or_no_answer_is_refused_by_name(printed):
    with pytest.raises(CannotRunError, match="(?i)node"):
        node_steps.major_of("node", printed)


def test_an_older_node_is_told_the_install_line():
    with pytest.raises(CannotRunError) as error:
        node_steps.major_of("node", "v22.11.0\n")
    assert "v22.11.0" in str(error.value)
    assert machine.INSTALL["node"] in str(error.value)


def test_every_script_the_steps_start_has_a_pinned_package():
    pinned = json.loads(open(tools.config_path("package.json")).read())
    versions = pinned["dependencies"]
    for name in ("eslint", "prettier", "typescript", "vitest"):
        assert versions[name][0].isdigit()
    assert "markdownlint-cli2" not in versions


def test_packages_that_do_not_install_are_told_where_to_read_why(
    repository, tmp_path
):
    repository.commit({"package.json": "{}\n"})
    planted = tmp_path / "planted"
    stand_in(planted, "npm", "raise SystemExit(1)\n")
    run = Run(checkout.at(repository.folder, None), tmp_path / "run")
    # The npm beside this Node is the one the step starts.
    run.node = node_steps.Node(str(planted / "node"), planted, run.env)
    outcome = check.answer(run, node_steps.packages)
    assert outcome.state == "failed"
    assert outcome.note == (
        "The project's Node packages did not install: npm ci failed. This "
        "step's lines say why."
    )


def web_project(repository, files):
    """Commit the files beside a manifest, its lock file and a tsconfig."""
    manifest = {
        "name": "planted",
        "private": True,
        "type": "module",
        "devDependencies": {"typescript": "6.0.3", "vitest": "5.0.4"},
    }
    repository.commit(
        {
            "README.md": "# Planted\n\nA planted project.\n",
            ".gitignore": "node_modules/\n",
            "package.json": json.dumps(manifest, indent=2) + "\n",
            "tsconfig.json": '{ "compilerOptions": { "strict": true, '
            '"module": "nodenext", "noEmit": true }, '
            '"include": ["src", "tests"] }\n',
            **files,
        }
    )
    node = node_steps.find_node()
    lock = [node_steps.npm(node), "install", "--package-lock-only"]
    env = machine.with_program(node, machine.environment())
    assert node_steps.call(lock, repository.folder, env)[0] == 0
    repository.commit({})


@pytest.mark.needs("Node 24 and the npm registry")
def test_a_web_project_is_linted_typed_and_tested(repository, standards):
    """The one test covers 1 of the 2 lines of src/sums.ts that run."""
    web_project(
        repository,
        {
            "src/sums.ts": "export function add(a: number, b: number) {\n"
            "  return a + b;\n}\n",
            "tests/sums.test.ts": 'import { expect, it } from "vitest";\n\n'
            'import { add } from "../src/sums.js";\n\n'
            'it("adds", () => {\n  expect(add(1, 2)).toBe(3);\n});\n',
        },
    )
    result = standards(repository, "check", "--whole")
    rows = {
        line[17:].split(":")[0]: line[2:16].strip()
        for line in result.stdout.splitlines()
        if line.startswith("  passed ")
    }
    for step in ("lint", "format", "tests"):
        assert f"JavaScript and TypeScript {step}" in rows, result.stdout
    assert {"Types", "Coverage"} <= set(rows), result.stdout

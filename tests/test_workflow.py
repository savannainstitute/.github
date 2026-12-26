"""The two workflows: the check of a pull request and the trial of a change."""

import shlex
from pathlib import Path

import yaml

from standards import cli, node_steps, r_steps

WORKFLOWS = Path(__file__).parents[1] / ".github" / "workflows"
BOTH = ("checks.yml", "try.yml")
# As the workflows pin them; rig's sum is the digest GitHub lists for its file.
CHECKOUT = "actions/checkout@v7"
UV = "astral-sh/setup-uv@v10.4.2"
NODE = "actions/setup-node@v7"
CONDA = "conda-incubator/setup-miniconda@v4"
UPLOAD = "actions/upload-artifact@v7"
# The ways a workflow file can name the job's token.
TOKEN = ("github.token", "secrets.", "GITHUB_TOKEN")


def workflow(name):
    """Return one workflow file as YAML reads it."""
    return yaml.safe_load((WORKFLOWS / name).read_text("utf-8"))


def steps(name):
    """Return the steps of a workflow's one job."""
    ((_, job),) = workflow(name)["jobs"].items()
    return job["steps"]


def using(name, action):
    """Return the one step of a workflow that uses the action."""
    __tracebackhide__ = True
    (step,) = [s for s in steps(name) if s.get("uses") == action]
    return step


def running(name, text):
    """Return the one step of a workflow whose script holds the text."""
    __tracebackhide__ = True
    (step,) = [s for s in steps(name) if "run" in s and text in s["run"]]
    return step


def commands(step):
    """Return the commands of a step's script, continued lines joined."""
    __tracebackhide__ = True
    script = step["run"].replace("\\\n", " ")
    return [line.strip() for line in script.splitlines() if line.strip()]


def only_command(step):
    """Return the words of the one command of a step's script."""
    __tracebackhide__ = True
    (command,) = commands(step)
    return shlex.split(command)


def test_each_runs_on_pull_requests_with_read_access_and_cancels_nothing():
    assert sorted(p.name for p in WORKFLOWS.iterdir()) == list(BOTH)
    for name in BOTH:
        whole = workflow(name)
        # YAML 1.1 reads the key "on" as true.
        assert whole[True] == {"pull_request": None}
        assert whole["permissions"] == {"contents": "read"}
        assert "concurrency" not in whole
        for job in whole["jobs"].values():
            assert "concurrency" not in job
            assert "permissions" not in job


def test_each_action_is_named_at_its_version():
    used = {n: [s["uses"] for s in steps(n) if "uses" in s] for n in BOTH}
    assert used["checks.yml"] == [CHECKOUT, UV, NODE, CONDA, UPLOAD]
    assert used["try.yml"] == [UV]


def test_the_check_reads_the_last_commit_with_its_history_and_lfs_files():
    checkout = using("checks.yml", CHECKOUT)
    assert steps("checks.yml")[0] == checkout
    given = checkout["with"]
    assert given["ref"] == "${{ github.event.pull_request.head.sha }}"
    assert given["fetch-depth"] == 0
    assert given["lfs"] is True


def test_the_checkout_leaves_no_token_in_gits_settings():
    given = using("checks.yml", CHECKOUT)["with"]
    assert given["persist-credentials"] is False


def test_node_is_the_commands_version_uncached_and_conda_is_miniforge():
    assert using("checks.yml", NODE)["with"] == {
        "node-version": str(node_steps.NODE),
        "package-manager-cache": False,
    }
    given = using("checks.yml", CONDA)["with"]
    assert given == {"miniforge-version": "latest"}


def test_node_conda_and_rig_install_only_where_a_file_needs_them():
    r_files = ", ".join(f"'**/{pattern}'" for pattern in r_steps.SOURCES)
    node = using("checks.yml", NODE)
    conda = using("checks.yml", CONDA)
    rig = running("checks.yml", "rig-linux")
    assert node["if"] == "hashFiles('package.json') != ''"
    assert conda["if"] == "hashFiles('environment.yml') != ''"
    assert rig["if"] == f"hashFiles({r_files}) != ''"
    conditional = [s for s in steps("checks.yml") if "if" in s]
    assert conditional[:-1] == [node, conda, rig]
    assert conditional[-1] == using("checks.yml", UPLOAD)


def test_every_step_that_can_fail_checks_out_installs_or_calls_the_check():
    all_steps = steps("checks.yml")
    can_fail = [s for s in all_steps if not s.get("continue-on-error")]
    assert all_steps == [*can_fail, using("checks.yml", UPLOAD)]
    used = [s["uses"] for s in can_fail if "uses" in s]
    assert used == [CHECKOUT, UV, NODE, CONDA]
    rig, install, call = [s for s in can_fail if "run" in s]
    fetched, checked, unpacked = commands(rig)
    assert fetched.startswith("curl -sSLf -o rig.tar.gz ")
    assert checked == 'echo "$SHA256  rig.tar.gz" | sha256sum -c -'
    assert unpacked == "sudo tar -xzf rig.tar.gz -C /usr/local"
    (installing,) = commands(install)
    assert installing.startswith("uv tool install ")
    written, calling = commands(call)
    assert written.startswith("printf ")
    assert calling.startswith("standards check ")
    assert call == can_fail[-1]


def test_rig_is_one_release_checked_against_its_sum():
    rig = running("checks.yml", "rig-linux")
    # The archive lands outside the checkout the command reads.
    assert rig["working-directory"] == "${{ runner.temp }}"
    env = rig["env"]
    assert env["VERSION"] == "0.12.1"
    assert env["SHA256"] == (
        "690c8554dbc41c64f7eb9690df9a7cc9280f6e074327e2832ad3961ff18a2c5d"
    )
    assert "rig add" not in (WORKFLOWS / "checks.yml").read_text("utf-8")


def test_the_command_comes_from_the_workflows_own_repository_and_commit():
    install = running("checks.yml", "uv tool install")
    assert install["env"] == {
        "FROM_REPOSITORY": "${{ job.workflow_repository }}",
        "FROM_SHA": "${{ job.workflow_sha }}",
    }
    assert only_command(install) == [
        *("uv", "tool", "install", "--python", "3.13"),
        "git+https://github.com/$FROM_REPOSITORY@$FROM_SHA",
    ]


def test_the_check_is_called_with_the_base_the_text_a_result_and_install_r():
    call = running("checks.yml", "standards check")
    assert call["env"] == {
        "TEXT": "${{ github.event.pull_request.body }}",
        "BASE_SHA": "${{ github.event.pull_request.base.sha }}",
    }
    written, calling = commands(call)
    assert written == """printf '%s' "$TEXT" > "$RUNNER_TEMP/text.txt\""""
    words = shlex.split(calling)
    assert words == [
        *("standards", "check", "--base", "$BASE_SHA"),
        *("--pr-text", "$RUNNER_TEMP/text.txt"),
        *("--result", "$RUNNER_TEMP/result", "--install-r"),
    ]
    assert cli.parser().parse_args(words[1:]).command == "check"


def test_no_script_holds_an_expression():
    for name in BOTH:
        scripts = [s["run"] for s in steps(name) if "run" in s]
        assert scripts
        assert not any("${{" in script for script in scripts)


def test_the_result_is_uploaded_after_a_failure_and_cannot_fail_the_job():
    upload = steps("checks.yml")[-1]
    assert upload["uses"] == UPLOAD
    assert upload["if"] == "always()"
    assert upload["continue-on-error"] is True
    assert upload["with"] == {
        "name": "standards",
        "path": "${{ runner.temp }}/result",
        "retention-days": 7,
    }


def test_no_cache_is_kept_between_runs():
    for name in BOTH:
        assert using(name, UV)["with"] == {"enable-cache": False}
    assert using("checks.yml", NODE)["with"]["package-manager-cache"] is False


def test_the_trials_steps_are_uv_two_installs_the_listing_clones_and_try():
    uv, main, change, listing, cloning, trying = steps("try.yml")
    assert uv == using("try.yml", UV)
    assert main == running("try.yml", '@main"')
    assert change == running("try.yml", '@$GITHUB_SHA"')
    assert listing == running("try.yml", "gh api")
    assert cloning == running("try.yml", "git clone")
    assert only_command(trying)[1] == "try"


def test_the_trial_installs_main_and_the_pull_request_each_in_its_own_folder():
    for folder, commit in (("main", "main"), ("change", "$GITHUB_SHA")):
        install = running("try.yml", f'@{commit}"')
        assert install["env"] == {
            "UV_TOOL_DIR": f"${{{{ runner.temp }}}}/{folder}/tools",
            "UV_TOOL_BIN_DIR": f"${{{{ runner.temp }}}}/{folder}/bin",
        }
        assert only_command(install) == [
            *("uv", "tool", "install", "--python", "3.13"),
            f"git+https://github.com/$GITHUB_REPOSITORY@{commit}",
        ]
        assert not {"if", "continue-on-error"} & set(install)


def test_the_jobs_token_is_given_to_the_listing_step_alone():
    assert not any(t in str(workflow("checks.yml")) for t in TOKEN)
    listing = running("try.yml", "gh api")
    assert listing["env"] == {"GH_TOKEN": "${{ github.token }}"}
    whole = str(workflow("try.yml"))
    assert str(listing) in whole
    rest = whole.replace(str(listing), "")
    assert not any(t in rest for t in TOKEN)


def test_the_listing_asks_for_public_repositories_that_are_not_archived():
    assert only_command(running("try.yml", "gh api")) == [
        *("gh", "api", "--paginate"),
        "orgs/$GITHUB_REPOSITORY_OWNER/repos?type=public",
        *("--jq", ".[] | select(.archived | not) | .name"),
        *(">", "$RUNNER_TEMP/names.txt"),
    ]


def test_each_listed_repository_is_cloned_whole_with_no_sign_in():
    cloning = running("try.yml", "git clone")
    assert "env" not in cloning
    made, loop, clone, end = commands(cloning)
    assert made == 'mkdir "$RUNNER_TEMP/clones"'
    assert loop == "while read -r name; do"
    assert shlex.split(clone) == [
        *("git", "clone", "--quiet"),
        "https://github.com/$GITHUB_REPOSITORY_OWNER/$name.git",
        "$RUNNER_TEMP/clones/$name",
    ]
    assert end == 'done < "$RUNNER_TEMP/names.txt"'


def test_the_trial_ends_with_one_call_of_try_over_the_clones():
    words = only_command(steps("try.yml")[-1])
    new = "$RUNNER_TEMP/change/bin/standards"
    assert words == [
        *(new, "try", "--old", "$RUNNER_TEMP/main/bin/standards"),
        *("--new", new, "$RUNNER_TEMP/clones"),
    ]
    assert cli.parser().parse_args(words[1:]).command == "try"


def test_the_trial_fails_only_as_a_step_does_and_has_no_time_limit():
    ((_, job),) = workflow("try.yml")["jobs"].items()
    assert "timeout-minutes" not in job
    for step in job["steps"]:
        assert not {"if", "continue-on-error", "timeout-minutes"} & set(step)

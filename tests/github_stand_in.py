"""Run the standards command with a GitHub held in one JSON file.

python github_stand_in.py STATE VERSION ARGUMENTS...

STATE is the JSON file: the repository's name and default branch, whether the
person may push, the bare repository that holds its commits, the statuses its
default branch asks for, its pull requests and the statuses posted. VERSION
stands for the commit the command was installed from.
"""

import functools
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from standards import cli
from standards.machine import CannotRunError


class GitHub:
    """Answer the calls the command makes, as GitHub answers them."""

    def __init__(self, path):
        """Read the state the file holds."""
        self.path = Path(path)
        self.state = json.loads(self.path.read_text("utf-8"))

    def commit(self, name):
        """Return the full id of a commit GitHub holds."""
        result = subprocess.run(
            ["git", "-C", self.state["origin"], "rev-parse", "--verify"]
            + ["--quiet", f"{name}^{{commit}}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode:
            raise CannotRunError(f"No commit found for SHA: {name}")
        return result.stdout.strip()

    def shown(self, pull):
        """Return a pull request, its head read from its branch."""
        ref = pull["head"]["ref"]
        sha = pull["head"].get("sha") or self.commit(f"refs/heads/{ref}")
        return pull | {"head": pull["head"] | {"sha": sha}}

    def __call__(self, method, path, fields=None):
        """Answer one call and keep what it changed."""
        for refused in self.state["refuses"]:
            if f"{method} {path}".startswith(refused):
                raise CannotRunError("HTTP 502")
        address = urlsplit(path)
        query = parse_qs(address.query)
        if "calls" in self.state:
            self.state["calls"].append(method)
            self.write()
        if address.path == "orgs/savannainstitute/repos":
            return self.page(self.state["repositories"], query)
        top = f"repos/{self.state['answers_to']}"
        if address.path == top:
            return {
                "full_name": self.state["full_name"],
                "default_branch": self.state["default_branch"],
                "permissions": {"push": self.state["push"]},
            }
        kind, _, rest = address.path.removeprefix(f"{top}/").partition("/")
        answer = getattr(self, f"{method.lower()}_{kind}")(rest, query, fields)
        self.write()
        return answer

    def write(self):
        """Keep the state in its file."""
        self.path.write_text(json.dumps(self.state), encoding="utf-8")

    def page(self, items, query):
        """Return the page of a list the query asks for."""
        size, page = int(query["per_page"][0]), int(query["page"][0])
        return items[size * (page - 1) : size * page]

    def get_commits(self, rest, _query, _fields):
        """Return one commit."""
        return {"sha": self.commit(rest)}

    def get_pulls(self, _rest, query, _fields):
        """Return one page of the open pull requests."""
        assert query["state"] == ["open"]
        shown = [self.shown(pull) for pull in self.state["pulls"]]
        return self.page(shown, query)

    def post_pulls(self, _rest, _query, fields):
        """Open a pull request."""
        self.commit(f"refs/heads/{fields['head']}")
        number = len(self.state["pulls"]) + 1
        pull = {
            "number": number,
            "title": fields["title"],
            "body": fields["body"],
            "head": {
                "ref": fields["head"],
                "repo": {"full_name": self.state["full_name"]},
            },
            "base": {"ref": fields["base"]},
            "html_url": f"https://github.example/pull/{number}",
        }
        self.state["pulls"].append(pull)
        return pull

    def patch_pulls(self, rest, _query, fields):
        """Change a pull request."""
        pull = self.state["pulls"][int(rest) - 1]
        pull.update(fields)
        return pull

    def get_rules(self, rest, query, _fields):
        """Return one page of the rules of the default branch."""
        assert rest == f"branches/{self.state['default_branch']}"
        checks = [{"context": name} for name in self.state["asked"]]
        rules = [
            {"type": "deletion"},
            {
                "type": "required_status_checks",
                "parameters": {"required_status_checks": checks},
            },
        ]
        return self.page(rules, query)

    def post_statuses(self, rest, _query, fields):
        """Post a status on a commit GitHub holds."""
        self.state["statuses"].append({"sha": self.commit(rest), **fields})
        return fields


def updating():
    """Return what cli.main runs ahead of a subcommand.

    That is nothing, so that no run here reaches the real standards
    repository, unless PLANTED_SOURCE gives the address of a planted one.
    PLANTED_OFF then leaves the update as shipped.
    """
    source = os.environ.get("PLANTED_SOURCE")
    if not source:
        return lambda *_: None
    from standards import update

    given = {"source": source}
    if not os.environ.get("PLANTED_OFF"):
        given["on"] = True
    return functools.partial(update.before, **given)


if __name__ == "__main__":
    state, version, *arguments = sys.argv[1:]
    sys.exit(
        cli.main(
            arguments,
            gh=GitHub(state),
            installed=lambda: version,
            before=updating(),
        )
    )

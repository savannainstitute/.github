"""Let each formatter write to the person's own files.

The files are the ones git tracks and the new ones it does not ignore, so a
file is formatted before its first commit. ruff's own fixes are made too, and
the Python code blocks of Markdown are formatted.
"""

import hashlib

from standards import checkout, machine, node_steps, tools


def files(folder, *patterns):
    """Return the tracked and the new paths that match, less the gone ones."""
    out = checkout.git(
        folder,
        *("ls-files", "-z", "--cached", "--others", "--exclude-standard"),
        *("--", *patterns),
    )
    paths = sorted({path for path in out.split("\0") if path})
    return [path for path in paths if (folder / path).is_file()]


def contents(folder, paths):
    """Return each path's hash, to tell which files a formatter changed."""
    return {
        path: hashlib.sha256((folder / path).read_bytes()).digest()
        for path in paths
    }


def formatters(folder, data, env):
    """Yield (name, function) for each language the folder holds."""
    # The Python files ruff 0.17.0 finds by itself (ruff check --show-files).
    python = files(folder, "*.py", "*.pyi", "*.ipynb")
    markdown = files(folder, "*.md")
    if python:
        lint = tools.ruff("check", "--fix-only", "--force-exclude")
        yield "ruff's fixes", lambda: tools.each(lint, python, folder, env)
    # ruff format reads the Python code blocks of Markdown; ruff check does not.
    formatted = python + markdown
    if formatted:
        layout = tools.ruff("format", "--force-exclude")
        yield "Python", lambda: tools.each(layout, formatted, folder, env)
    if markdown:
        rumdl = tools.rumdl("fmt", "--silent")
        yield "Markdown", lambda: tools.each(rumdl, markdown, folder, env)
    r = files(folder, *tools.R_SOURCES)
    if r:
        yield "R", lambda: tools.air(folder, r, env, write=True)[0]
    code = files(folder, *tools.PRETTIER)
    if code and node_steps.has_package(folder):
        node = node_steps.installed(data, env)
        prettier = tools.prettier(node, "--write", "--log-level", "warn")
        yield (
            "JavaScript, TypeScript, CSS and HTML",
            lambda: tools.each(prettier, code, folder, node.env),
        )


def fix(folder, data=None):
    """Format the repository's files; return 1 when a formatter failed."""
    folder = checkout.top(folder)
    env = machine.environment()
    before = contents(folder, files(folder))
    failed = []
    for name, function in formatters(
        folder, data or machine.data_folder(), env
    ):
        print(f"== {name}", flush=True)
        if function():
            failed.append(name)
    after = contents(folder, files(folder))
    changed = sorted(p for p in after if after[p] != before.get(p))
    for path in changed:
        print(f"Changed: {path}")
    if not changed:
        print("Every file was already formatted.")
    if failed:
        print(f"These could not format a file: {', '.join(failed)}")
        return 1
    return 0

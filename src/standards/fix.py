"""Let each formatter write to the files, for good or for a patch alone.

fix() formats the person's own files: the ones git tracks and the new ones it
does not ignore, so a file is formatted before its first commit. It makes
ruff's own fixes too. patch() formats the tracked files, keeps the difference
and puts the files back. Both format the Python code blocks of Markdown, and
neither formats a symbolic link.
"""

import contextlib
import hashlib
import io
import shutil
from pathlib import PurePosixPath

from standards import (
    checkout,
    lint_steps,
    machine,
    node_steps,
    python_steps,
    result,
    tools,
)
from standards.machine import CannotRunError, StepFailedError

PYTHON = "Python"
MARKDOWN = "Markdown"
WEB = "JavaScript, TypeScript, CSS and HTML"


def links(folder):
    """Return the paths git holds as links and has not seen replaced."""
    # Git can check a link out as a text file that names the link's target.
    staged = checkout.paths(checkout.git(folder, "ls-files", "-z", "-s"))
    replaced = checkout.git(
        folder,
        *("diff-files", "-z", "--name-only", "--diff-filter=T"),
        "--ignore-submodules=all",
    )
    held = {
        entry.partition("\t")[2]
        for entry in staged
        if entry.startswith("120000 ")
    }
    return held - set(checkout.paths(replaced))


def unlinked(folder, paths):
    """Return the paths of files that no symbolic link names or leads to."""
    linked = links(folder)
    return [
        path
        for path in paths
        if (folder / path).is_file()
        and path not in linked
        and not any(
            (folder / part).is_symlink()
            for part in (path, *PurePosixPath(path).parents[:-1])
        )
    ]


def known(folder, *patterns):
    """Return the matching tracked and new paths, links and gone ones too."""
    out = checkout.git(
        folder,
        *("ls-files", "-z", "--cached", "--others", "--exclude-standard"),
        *("--", *patterns),
    )
    return sorted(set(checkout.paths(out)))


def files(folder, *patterns):
    """Return the matching tracked and new paths, less gone ones and links."""
    return unlinked(folder, known(folder, *patterns))


def contents(folder, paths):
    """Return each path's hash, to tell which files a formatter changed."""
    return {
        path: hashlib.sha256((folder / path).read_bytes()).digest()
        for path in paths
    }


def formatters(folder, listed, node, env, target):
    """Yield (name, function) for each language the listed files hold.

    listed returns the paths that match some git patterns. node returns the
    check's Node tools, and is called only where the folder needs them. target
    is the Python version ruff reads the code as, or None for its settings'.
    """
    # ruff format reads the Python code blocks of Markdown.
    formatted = listed(*tools.PYTHON) + listed("*.md")
    if formatted:
        layout = tools.ruff("format", target=target)
        yield PYTHON, lambda: tools.each(layout, formatted, folder, env)
    markdown = listed("*.md")
    if markdown:
        rumdl = tools.rumdl("fmt", "--silent")
        yield MARKDOWN, lambda: tools.each(rumdl, markdown, folder, env)
    r = listed(*tools.R_SOURCES)
    if r:
        yield "R", lambda: tools.air(folder, r, env, write=True)[0]
    code = listed(*tools.PRETTIER)
    if code and node_steps.has_package(folder):

        def prettier():
            """Install Prettier and let it write to the files."""
            found = node()
            command = tools.prettier(found, "--write", "--log-level", "warn")
            return tools.each(command, code, folder, found.env)

        yield WEB, prettier


def fix(folder):
    """Format the repository's files; return 1 when a formatter failed."""
    folder = checkout.top(folder)
    before = contents(folder, files(folder))
    failed = []

    def listed(*patterns):
        """Return the paths fix() formats that match the patterns."""
        return files(folder, *patterns)

    with machine.run_folder() as own:
        env = machine.environment(**machine.contained(own))
        python = listed(*tools.PYTHON)
        target, unread = None, None
        if python or listed("*.md"):

            def stated(*patterns):
                """Return the paths that match, a linked pyproject.toml too."""
                return known(folder, *patterns)

            try:
                target = python_steps.ruff_target(folder, stated)
            except StepFailedError as error:
                # The check asks an oldest Python only where there is Python.
                unread = str(error) if python else None
        if unread:
            print(f"== {PYTHON}\n{unread}", flush=True)
            failed.append(PYTHON)
        elif python:
            print("== ruff's fixes", flush=True)
            lint = tools.ruff("check", "--fix-only", target=target)
            if tools.each(lint, python, folder, env):
                failed.append("ruff's fixes")

        def node():
            """Install the check's Node tools."""
            return node_steps.installed(own, env)

        for name, function in formatters(folder, listed, node, env, target):
            if unread and name == PYTHON:
                continue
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


def staged(run):
    """Return git's variables for an index that holds the files as they are.

    The index is the run's own copy, so the person's is left alone.
    """
    source = run.checkout
    index = run.folder / "index"
    own = source.git(
        *("rev-parse", "--path-format=absolute", "--git-path", "index")
    )
    shutil.copyfile(own.strip(), index)
    variables = {"GIT_INDEX_FILE": str(index)}
    source.git("-c", "core.safecrlf=false", "add", "--update", **variables)
    return variables


def compared(run, name):
    """Whether a step of this run compares what the named formatter writes."""
    if name == PYTHON:
        return run.has(*lint_steps.PYTHON)
    if name == MARKDOWN:
        return not run.has(*lint_steps.MARKDOWNLINT)
    if name == WEB:
        return not run.files_only and run.has("package.json")
    return True


def patch(run):
    """Return the bytes of what the formatters change; put the files back.

    Only the tracked files are formatted, each by a formatter whose step runs.
    With no change to one it returns None. A formatter that fails leaves its
    files out of the patch, which the run's summary then says.
    """
    folder = run.checkout.folder
    print(f"Making {result.PATCH}", flush=True)

    def listed(*patterns):
        """Return the tracked files that match, less the links."""
        return unlinked(folder, run.checkout.tracked(*patterns))

    def node():
        """Install the check's Node tools, which the Node steps use too."""
        run.node = node_steps.installed(run.folder, run.env)
        return run.node

    patterns = (*tools.PYTHON, "*.md", *tools.R_SOURCES, *tools.PRETTIER)
    before = {name: (folder / name).read_bytes() for name in listed(*patterns)}
    if not before:
        return None
    variables = staged(run)
    made = run.folder / result.PATCH
    failed = []
    target, unread = None, False
    if compared(run, PYTHON):
        try:
            target = python_steps.ruff_target(folder, run.checkout.tracked)
        except (StepFailedError, OSError):
            unread = True
    try:
        found = formatters(folder, listed, node, run.env, target)
        for name, function in found:
            if not compared(run, name):
                continue
            # The step on each language prints what stops its formatter.
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    stopped = unread and name == PYTHON or function()
                except (CannotRunError, OSError):
                    stopped = True
            if stopped:
                failed.append(name)
        run.checkout.git(
            *("diff", "--binary", "--no-ext-diff", "--no-textconv"),
            *("--no-color", "--src-prefix=a/", "--dst-prefix=b/"),
            *("--ignore-submodules=all", f"--output={made}"),
            **variables,
        )
    finally:
        for name, content in before.items():
            file = folder / name
            if not file.is_file() or file.read_bytes() != content:
                file.write_bytes(content)
    content = made.read_bytes() or None
    for name in failed:
        line = f"{result.PATCH} may lack format changes to {name}."
        if content is None:
            line = f"No patch holds format changes to {name}: "
            line += "its formatter did not finish."
        print(line)
        run.lacking.append(line)
    return content

"""Find each git push of a Bash or PowerShell command line.

pushes() gives the folder and the remote of each push it is certain of, and
stops there. A push is left out where the folder it runs in is not certain:
after pushd, popd, cd -, a folder held in a variable, a script that is
sourced, a cd that may not run, a command sent to the background with &, or
a Git Bash path from the top that names no drive. A push that names no
remote is left out after every git command in the line but the ones in
KEEPS_ALL, and one that names a remote after gh and every git command in
neither KEEPS_ALL nor KEEPS_REMOTES. So is a push where a variable or an
option names another repository. A push inside a string, a script, an
alias, a function or a program that runs another, such as timeout, is not
seen. A line that cannot be read whole, such as one whose quote does not
end, gives none.

These push nothing and are given as pushes: git --help push, the words git
push after a separator in a string nested in another one's $( ) or ${ },
and a push after a separator in a PowerShell block kept in a variable.

A push is given too where an earlier part of a Bash line sends it to another
remote out of sight: in a quoted $( ), through sh -c or a variable that holds
git, or in a heredoc a shell reads.
"""

import os
import re
import shlex
from pathlib import Path

# The end word stands alone on its line, after tabs only where <<- is written.
HEREDOC = re.compile(
    r"(?<!<)<<(?!<)(?P<tabs>-)?[ \t]*"
    r"(?P<quote>['\"]?)\\?(?P<end>[^\s'\"\\;&|()<>]+)(?P=quote)"
    r"(?P<rest>[^\n]*)\n(?:.*?\n)??(?(tabs)\t*)(?P=end)(?=\n|$)",
    re.S,
)
# Any of these names a repository other than the folder's own.
ELSEWHERE = re.compile(r"GIT_(?:DIR|WORK_TREE|CONFIG)")
OTHER_REPOSITORY = {
    *("--git-dir", "--work-tree", "--namespace", "--config-env"),
}
REMOTE_SETTINGS = ("remote.", "branch.", "url.")
# git's own commands that leave the branch, its upstream and the remotes.
KEEPS_ALL = {
    *("add", "commit", "diff", "log", "merge", "mv", "reset", "restore"),
    *("rev-parse", "rm", "show", "status", "tag"),
}
# These can change the branch or its upstream, and leave the remotes.
KEEPS_REMOTES = {
    *("branch", "checkout", "fetch", "pull", "push", "rebase", "stash"),
    "switch",
}
# What follows git remote where it lists the remotes and changes none.
SHOWS = ([], ["-v"])
ASSIGNMENT = re.compile(r"\w+=")
# What can stand ahead of a command's name, and nothing more.
AHEAD = {"!", "time", "env", "exec", "command"}
# After one of these a later cd may run, or not.
CONTROL = {
    *("{", "if", "elif", "then", "else", "while", "until", "do", "for"),
    *("foreach", "case", "switch", "select", "try"),
}
FOLLOWED = {"cd", "chdir", "sl", "set-location"}
MOVES = FOLLOWED | {"pushd", "popd", "push-location", "pop-location"}
SOURCES = {"source", ".", "eval", "iex", "invoke-expression"}
# What a shell would replace, so the word is not the folder's name.
REPLACED = set("$`*?[")
GIT_BASH_DRIVE = re.compile(r"^/([A-Za-z])(?=/|$)")
# git push's own help gives these with a value in the next word.
PUSH_VALUES = {"-o", "--push-option", "--receive-pack", "--exec"}


def scanner(escape, strings, comments):
    """Return the pattern of one token of a shell's command line.

    A redirection and the file it names are skipped, as a comment is.
    """
    mark = re.escape(escape)
    piece = (
        rf"(?:{strings}|'[^']*'|\"(?:{mark}.|[^\"{mark}])*\"|{mark}."
        rf"|[^\s;&|()<>'\"{mark}])"
    )
    return re.compile(
        rf"(?P<skipped>[ \t\r]+|{comments}"
        rf"|(?:&>|[\d*]*[<>])[<>&]*[ \t]*{piece}*)"
        rf"|(?P<separator>&&|\|\||[;&|()\n])|(?P<word>{piece}+)",
        re.S,
    )


BASH = scanner("\\", r"\$'(?:\\.|[^'\\])*'", r"#[^\n]*")
HERE_STRING = r"@'[ \t\r]*\n.*?\n'@|@\"[ \t\r]*\n.*?\n\"@"
POWERSHELL = scanner("`", HERE_STRING, r"<#.*?#>|#[^\n]*")


def plain(word, escape):
    """Return a word as the shell passes it on, without quotes."""
    lexer = shlex.shlex(word, posix=True)
    lexer.whitespace = lexer.commenters = ""
    lexer.whitespace_split = True
    lexer.escape = escape
    return "".join(lexer)


def tokens(command, powershell):
    """Return (whether it is a separator, text) of each token.

    Raises ValueError for a line that cannot be read to its end.
    """
    escape = "`" if powershell else "\\"
    text = command
    if not powershell:
        text = HEREDOC.sub(r"\g<rest>", text)
        if "<<" in text:
            raise ValueError("a heredoc or a here-string is left")
    text = text.replace(f"{escape}\n", " ")
    pattern = POWERSHELL if powershell else BASH
    at, found = 0, []
    while at < len(text):
        token = pattern.match(text, at)
        if token is None:
            raise ValueError("a quote does not end")
        at = token.end()
        word = token["word"]
        if word is None:
            if token["separator"]:
                found.append((True, token["separator"]))
            continue
        # A string's command may hold quotes, or move PowerShell's folder.
        uneven = word.count("(") != word.count(")")
        if "$(" in word and (powershell or uneven):
            raise ValueError("a string holds a command")
        if not powershell and word.count("`") % 2:
            raise ValueError("a string holds a part of a command")
        if powershell:
            word = re.sub(HERE_STRING, "''", word, flags=re.S)
        found.append((False, plain(word, escape)))
    return found


def program_of(name):
    """Return a command's name without its folder and .exe."""
    return re.split(r"[/\\]", name)[-1].lower().removesuffix(".exe")


class Line:
    """Follow one command line: its folder, and each push in it.

    folder is None from where it is no longer certain.
    """

    def __init__(self, powershell, folder):
        """Start in the folder the line runs in."""
        self.powershell = powershell
        self.folder = folder
        self.found = []
        self.outer = []
        # A cd after && holds while the chain of && does.
        self.chained = False
        self.controlled = False
        self.same_branch = True
        self.same_remotes = True

    def follow(self, read):
        """Read the tokens and return the pushes found."""
        words, before = [], ";"
        for separates, text in [*read, (True, ";")]:
            if not separates:
                words.append(text)
                continue
            joined = before in ("&&", "||", "|")
            if text == "\n" and joined and not words:
                continue
            if before == "(" and text == ")" and not words:
                raise ValueError("a function or a method is written")
            if text == "(" and words and words[-1].endswith("="):
                raise ValueError("a list is written")
            self.command(words, before, text)
            # All that & sends to the background may hold a cd.
            if text == "&" and (words or before == ")"):
                self.folder = None
            words, before = [], text
            self.separate(text)
        return self.found

    def separate(self, text):
        """Enter or leave a subshell, or end a chain of &&."""
        if text == "(":
            self.outer.append((self.folder, self.chained))
        elif text == ")":
            if not self.outer:
                raise ValueError("a bracket closes that none opened")
            inner = self.folder
            self.folder, self.chained = self.outer.pop()
            if self.powershell and inner != self.folder:
                self.folder = None
        elif text != "&&" and self.chained:
            self.folder, self.chained = None, False

    def command(self, words, before, after):
        """Read one simple command between two separators."""
        while words and (
            words[0] in AHEAD | CONTROL or ASSIGNMENT.match(words[0])
        ):
            self.controlled |= words[0] in CONTROL
            words = words[1:]
        if self.powershell:
            words = [word for word in words if word != "}"]
        if not words:
            return
        program, arguments = program_of(words[0]), words[1:]
        if program == "function":
            raise ValueError("a function is written")
        if program in SOURCES:
            self.folder = None
        elif program in FOLLOWED:
            self.change_folder(arguments, before, after)
        elif program == "gh":
            self.same_remotes = False
        elif program == "git":
            self.git(arguments)
        else:
            # PowerShell takes a name right after the brace, as {cd a}.
            named = {program_of(word.strip("{}")) for word in words}
            if MOVES & named:
                self.folder = None
            if {"git", "gh"} & named:
                self.same_remotes = False

    def change_folder(self, arguments, before, after):
        """Follow a cd that names one folder and is certain to run."""
        may_not_run = self.controlled or before in ("||", "|")
        if may_not_run or after == "|" or len(arguments) != 1:
            self.folder = None
            return
        self.chained |= before == "&&"
        self.folder = self.moved(self.folder, arguments[0])

    def moved(self, folder, path):
        """Return the folder a path leads to, or None where not certain."""
        if folder is None or REPLACED & set(path) or path[:1] in "-+":
            return None
        path = os.path.expanduser(path)
        if os.name == "nt":
            if not self.powershell:
                path = GIT_BASH_DRIVE.sub(r"\1:/", path)
            if path.startswith("/"):
                return None
        return folder / path

    def git(self, arguments):
        """Keep a push, or what the call changes for a later one."""
        folder, left = self.folder, iter(arguments)
        for word in left:
            if word.partition("=")[0] in OTHER_REPOSITORY:
                self.same_remotes = False
                return
            if word == "-C":
                folder = self.moved(folder, next(left, ""))
            elif word == "-c":
                if next(left, "").lower().startswith(REMOTE_SETTINGS):
                    self.same_remotes = False
                    return
            elif not word.startswith("-"):
                self.subcommand(word, list(left), folder)
                return

    def subcommand(self, name, arguments, folder):
        """Keep a push from this folder, and what stays certain after it."""
        if name == "push" and folder and self.same_remotes:
            certain, remote = named_remote(arguments)
            if certain and (remote or self.same_branch):
                self.found.append((folder, remote))
        if name in KEEPS_ALL or (name == "remote" and arguments in SHOWS):
            return
        self.same_branch = False
        if name not in KEEPS_REMOTES:
            self.same_remotes = False


def named_remote(arguments):
    """Return (whether it is certain, the remote git push's words name)."""
    left = iter(arguments)
    for word in left:
        if word.startswith("--repo"):
            return False, None
        if word in PUSH_VALUES:
            next(left, None)
        elif not word.startswith("-"):
            return True, word
    return True, None


def pushes(command, powershell, folder):
    """Return (folder, remote or None) of each push that is certain.

    folder is where the command line starts.
    """
    if ELSEWHERE.search(command):
        return []
    line = Line(powershell, Path(folder))
    try:
        return line.follow(tokens(command, powershell))
    except ValueError:
        return []

"""Reconstruct an earlier artifact for scoring only. These routines never execute
a command. They assume honest standard shell utilities, trusted Git configuration,
no concurrent writer and no nonstandard side effects. Unknowns are charged.
"""

import re
import shlex

import tree_sitter
import tree_sitter_bash

from guard import PATH, SUBMIT

PARSER = tree_sitter.Parser(tree_sitter.Language(tree_sitter_bash.language()))
SHELL_NODES = frozenset(
    [
        "program",
        "list",
        "if_statement",
        "else_clause",
        "elif_clause",
        "pipeline",
        "subshell",
        "compound_statement",
        "command_substitution",
        "string",
        "string_content",
        "raw_string",
        "concatenation",
        "number",
        "word",
        "command_name",
        "redirected_statement",
        "comment",
        "negated_command",
        "test_command",
        "binary_expression",
        "unary_expression",
        "test_operator",
        "file_descriptor",
        "special_variable_name",
    ]
)
READ = frozenset(
    [
        "cat",
        "grep",
        "head",
        "tail",
        "wc",
        "test",
        "echo",
        "printf",
        "ls",
        "paste",
        "true",
        "false",
        "pwd",
        "nl",
        "cut",
        "tr",
        "stat",
        "exit",
        "[",
    ]
)
FLAGS = frozenset(
    [
        "--check",
        "--no-index",
        "/dev/null",
        "--cached",
        "--numstat",
        "--stat",
        "--name-only",
        "--name-status",
        "--short",
        "--",
        "-s",
        "--staged",
        "--porcelain",
    ]
)


def _ordinary(node):
    raw = node.child_by_field_name("name").text.decode()
    if raw in READ or node.text in (b"set -e", b"set -eu"):
        return True
    try:
        command, *args = shlex.split(node.text.decode())
    except ValueError:
        return False
    if command == "cd":
        return args == ["/app"]
    if command == "sed":
        if len(args) == 1 and re.fullmatch(r"s[|#]\^?\+\+\+ b/[|#][|#]", args[0]):
            return True
        return (
            len(args) >= 3
            and args[0] == "-n"
            and re.fullmatch(r"\d+(?:,(?:\d+|\$))?p", args[1]) is not None
            and all(re.fullmatch(PATH, arg) for arg in args[2:])
        )
    if command == "git":
        if args in (
            ["apply", "--stat", "patch.txt"],
            ["apply", "--check", "patch.txt"],
            ["apply", "--reverse", "--check", "patch.txt"],
            ["apply", "--check", "--reverse", "patch.txt"],
        ):
            return True
        if node.text.startswith(b"git diff --check -- $(") and node.text.endswith(b")"):
            # The nested command is also checked below.
            return True
        return bool(
            args
            and args[0] in ("diff", "status")
            and all(flag in FLAGS or re.fullmatch(PATH, flag) for flag in args[1:])
        )
    return False


def read_only(command):
    """Limited retrospective classifier. This must never authorize execution."""
    root = PARSER.parse(command.encode()).root_node
    if root.has_error:
        return False
    seen = False
    stack = [root]
    while stack:
        node = stack.pop()
        stack.extend(node.named_children)
        if node.type in SHELL_NODES:
            continue
        if node.type == "simple_expansion":
            if node.text != b"$?":
                return False
        elif node.type == "file_redirect":
            if not re.fullmatch(
                rb"(?:[12]?>&[12]|[12]?>\s*/dev/null|<\s*patch\.txt)", node.text
            ):
                return False
        elif node.type == "command":
            seen = True
            if not _ordinary(node):
                return False
        else:
            return False
    return seen


def exact_submit(turn):
    return len(turn["cmds"]) == 1 and turn["cmds"][0]["cmd"] == SUBMIT


def terminal(row):
    return (
        row["exit_ok"]
        and row["exit"] == "Submitted"
        and row["hash_ok"] is not False
        and row["txt"] is not None
        and exact_submit(row["turns"][-1])
    )


def snapshot_after(row, j):
    """Prefer an explicit read. Otherwise use a read-only suffix certificate."""
    for k in range(j + 1, len(row["turns"])):
        turn = row["turns"][k]
        calls = turn["cmds"]
        if not calls and not turn.get("format_error"):
            return None, "unrecognized"
        if (
            len(calls) == 1
            and calls[0]["cmd"].strip() in ("cat patch.txt", "cd /app && cat patch.txt")
            and calls[0].get("rc") == 0
            and calls[0].get("raw") is not None
        ):
            return calls[0]["raw"], "observed"
        if k == len(row["turns"]) - 1 and terminal(row):
            return row["txt"], "read_only"
        if any(not read_only(call["cmd"]) for call in calls):
            return None, "unrecognized"
    return None, "no_submit"

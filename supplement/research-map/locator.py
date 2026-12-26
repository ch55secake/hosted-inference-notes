"""Convert ranked Python source lines into a small list of named ranges.

Use a Python interpreter compatible with the project syntax. The module
requires packet.py from the companion to working paper 37.
"""
import ast

from packet import anchors, words

LIMIT = 384
HEADER = "\nRanked source locations (name, inclusive lines, candidate line)\n"


def ranges(text):
    """Give each line the smallest enclosing named block, or its top-level item."""
    tree = ast.parse(text)
    mapping = {}

    def walk(node, parents):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            parents = (*parents, node.name)
            start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
            end = node.end_lineno
            for n in range(start, end+1):
                mapping[n] = (".".join(parents), start, end)
        for child in ast.iter_child_nodes(node):
            walk(child, parents)

    for item in tree.body:
        start, end = item.lineno, item.end_lineno
        for n in range(start, end+1):
            mapping[n] = ("<module>", start, end)
        walk(item, ())
    return mapping


def locate(text, query, frames=(), bad=None, good=None, budget=LIMIT):
    """Return locations only. The heading also counts against the byte cap."""
    if not 0 <= budget <= LIMIT:
        raise ValueError("invalid byte cap")
    index = ranges(text)
    marked = set()
    tokens = words(query)
    lines = text.splitlines()
    direct = {n for n, raw in enumerate(lines, 1) if tokens & words(raw)}
    direct.update(frames)
    if bad and not bad.overflow:
        direct.update(bad.lines)
    out = HEADER
    for n in anchors(text, query, frames, bad, good):
        if n not in direct:
            continue
        block = index.get(n)
        if block is None or block in marked:
            continue
        marked.add(block)
        name, a, b = block
        row = f"{name} {a}-{b} {n}\n"
        if len((out + row).encode()) <= budget:
            out += row
            if out.count("\n") == 10:  # two header newlines plus eight rows
                break
    return out if out != HEADER else ""

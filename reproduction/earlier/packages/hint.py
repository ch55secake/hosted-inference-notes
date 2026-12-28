"""Print a short list of Python source locations for an issue.

No dependencies, imports of the target module, tests or network calls.
From the project root, give a relative path to a trusted source file.
Supply --frame once per frame in that file, outermost first. Use
--issue - to read the public problem description from standard input.
A successful empty result means that no line qualified.
"""
import argparse
import ast
from collections import Counter
import math
from pathlib import Path
import re
import sys
import tokenize

HEADER = "\nRanked source locations (name, inclusive lines, candidate line)\n"
MAX_BYTES = 384
MAX_ROWS = 8
NAME_TYPES = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def words(text):
    result = set()
    for word in re.findall(r"[a-zA-Z][a-zA-Z0-9_]*", text.lower()):
        result.update(x for x in (word, *word.split("_")) if len(x) >= 3)
    return result


def blocks(source):
    index = {}

    def visit(node, path):
        if isinstance(node, NAME_TYPES):
            path += (node.name,)
            start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
            for n in range(start, node.end_lineno + 1):
                index[n] = (".".join(path), start, node.end_lineno)
        for child in ast.iter_child_nodes(node):
            visit(child, path)

    for item in ast.parse(source).body:
        for n in range(item.lineno, item.end_lineno + 1):
            index[n] = ("<module>", item.lineno, item.end_lineno)
        visit(item, ())
    return index


def hint(source, issue, observed="", expected="", frames=()):
    """Return just the UTF-8 bounded suffix for an existing report."""
    lines = source.splitlines()
    frame_list = list(frames)
    if any(type(n) is not int or not 1 <= n <= len(lines) for n in frame_list):
        raise ValueError("frame line outside this module")
    bonuses = {n: 5 + j / (len(frame_list) + 1)
               for j, n in enumerate(frame_list, 1)}
    terms = words("\n".join((issue, observed, expected)))
    hits = [words(line) & terms for line in lines]
    counts = Counter(t for row in hits for t in row)
    weights = {t: math.log((len(lines) + 1) / (n + 1)) for t, n in counts.items()}
    raw = [sum(weights[t] for t in sorted(row)) / (1 + len(line) / 100)
           for row, line in zip(hits, lines)]
    smooth = [sum(raw[j] / (1 + abs(j - i))
                  for j in range(max(i - 2, 0), min(i + 3, len(lines))))
              for i in range(len(lines))]
    norm = max(max(smooth, default=0), 1)
    sections = blocks(source)
    candidates = []
    for i, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith("#") or i not in sections:
            continue
        if hits[i - 1] or i in bonuses:
            score = smooth[i - 1] / norm * 3 + bonuses.get(i, 0)
            candidates.append((-score, i))
    output = HEADER
    seen = set()
    rows = 0
    for _, n in sorted(candidates):
        section = sections[n]
        if section in seen:
            continue
        seen.add(section)
        name, lo, hi = section
        line = f"{name} {lo}-{hi} {n}\n"
        if len((output + line).encode("utf-8")) <= MAX_BYTES:
            output += line
            rows += 1
            if rows >= MAX_ROWS:
                break
    return output if rows else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path)
    parser.add_argument("--issue", required=True)
    parser.add_argument("--observed", default="")
    parser.add_argument("--expected", default="")
    parser.add_argument("--frame", action="append", type=int, default=[])
    opt = parser.parse_args()
    try:
        target = opt.module.resolve(strict=True)
        if (not target.is_relative_to(Path.cwd().resolve())
                or not target.is_file() or target.suffix != ".py"):
            raise ValueError("choose a .py file inside the current project")
        with tokenize.open(target) as handle:
            source = handle.read()
        issue = sys.stdin.read() if opt.issue == "-" else opt.issue
        result = hint(source, issue, opt.observed, opt.expected, opt.frame)
    except (ValueError, SyntaxError, OSError, RuntimeError, LookupError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(result.encode("utf-8"))


if __name__ == "__main__":
    main()

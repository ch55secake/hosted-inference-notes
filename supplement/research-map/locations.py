"""Give a coding agent up to eight ranked Python source locations.

The default mode parses the chosen file without importing it. A pair of
explicitly requested unittest methods runs locally with full process
permissions. Only use that mode with trusted projects and tests.
"""
import argparse
from pathlib import Path
import sys
import tokenize

import shared  # Load the sibling paper's source ranker.
from locator import LIMIT, locate
from attach import observe


def suggest(path, query, failing=None, passing=None, budget=LIMIT):
    if not 1 <= budget <= LIMIT:
        raise ValueError(f"use a byte limit between 1 and {LIMIT}")
    if bool(failing) != bool(passing):
        raise ValueError("give both --failing and --passing")
    target = Path(path).resolve(strict=True)
    if target.suffix != ".py" or not target.is_relative_to(Path.cwd().resolve()):
        raise ValueError("choose a Python file inside the current project")
    with tokenize.open(target) as f:
        text = f.read()
    if not failing:
        return locate(text, query, budget=budget)
    # Parse before invoking any trusted test code.
    compile(text, str(target), "exec", dont_inherit=True)
    bad, a = observe(failing, str(target))
    if bad.outcome not in {"fail", "error"}:
        raise ValueError("expected one failing test")
    good, b = observe(passing, str(target))
    if good.outcome != "pass":
        raise ValueError("comparison test must pass")
    with tokenize.open(target) as f:
        if f.read() != text:
            raise ValueError("the selected file changed during the tests")
    return locate(text, query, bad.frames, a, b, budget)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("module", help="target .py file under the working directory")
    p.add_argument("--issue", required=True, help="public description, observed and expected behavior")
    p.add_argument("--failing", help="dotted method name of one trusted failing test")
    p.add_argument("--passing", help="dotted method name of one trusted passing test")
    p.add_argument("--budget", type=int, default=LIMIT)
    arg = p.parse_args()
    if arg.failing and arg.passing:
        sys.path.insert(0, str(Path.cwd().resolve()))
    try:
        out = suggest(arg.module, arg.issue, arg.failing, arg.passing, arg.budget)
    except (OSError, ValueError, SyntaxError, RuntimeError) as exc:
        p.error(str(exc))
    if not out:
        p.error("no relevant location fits the budget")
    sys.stdout.buffer.write(out.encode("utf-8"))


if __name__ == "__main__":
    main()

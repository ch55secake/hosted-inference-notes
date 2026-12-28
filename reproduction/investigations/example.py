"""A small local example of all three questions. It does not touch a project."""

from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "study"))
import investigation as inv
import placement as patch


def demonstration():
    if not __debug__:
        raise SystemExit("Enable assertions.")
    name = "price.txt"
    lines = ("default", "rate", "special", "default", "rate")
    source = ("\n".join(lines) + "\n").encode("utf-8")
    files = {name: source}
    version = {name: sha256(source).hexdigest()}
    changes = {name: (patch.Edit(4, 5, ("new rate",)),)}
    first = {(name, 5)}
    # The branch cannot search outside the explicit input.
    branch = inv.query({name: lines}, ["priority;special"], known=first, limit=25)
    assert branch.fallback == 1 and branch.rows == {(name, 3)}
    print("The initial search showed line 5, whose text also occurs on line 2.")
    print("The bounded follow-up took the alternate search and added one line.")
    print(branch.body.rstrip())

    for step, visible in (("Opening", first), ("Extra evidence", first | branch.rows)):
        known = {name: {i - 1: lines[i - 1] for _, i in visible}}
        print("\n" + step)
        for mode in ("bare", "three", "grow", "marker"):
            try:
                body, output, count = patch.compile_patch(files, version, known, changes, mode)
            except patch.Refused:
                assert mode == "grow" or (mode == "marker" and visible == first)
                print(f"  {mode:8} declined")
            else:
                changed = output[name].splitlines().index(b"new rate") + 1
                assert changed == (5 if mode == "marker" else 2)
                print(f"  {mode:8} would change line {changed}")
                if count:
                    print("\nGenerated preview\n" + body)

    changed_source = {name: b"unrelated\n" + source}
    try:
        patch.compile_patch(changed_source, version, known, changes)
    except patch.Refused:
        print("\nThe same request was rejected after a version change.")
    else:
        raise AssertionError("Expected stale snapshot rejection.")


if __name__ == "__main__":
    demonstration()

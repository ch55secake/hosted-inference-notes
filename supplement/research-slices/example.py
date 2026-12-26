"""Run a safe in-memory example. No imports from application code."""
from packet import PathRecorder, packet

EXAMPLE = """\
def label(apples):
    if apples == 0:
        return 'empty'
    if apples > 1:
        return str(apples) + ' apple'
    return str(apples) + ' apple'
"""


def demonstrate():
    filename = "counting.py"
    library = {}
    exec(compile(EXAMPLE, filename, "exec"), library)
    bad = PathRecorder(filename)
    good = PathRecorder(filename)
    with bad:
        observed = library["label"](2)
    with good:
        comparison = library["label"](1)
    assert observed != "2 apples" and comparison == "1 apple"
    description = f"label(2) should produce '2 apples', received {observed!r}"
    excerpt = packet(EXAMPLE, description, (), bad, good, budget=160)
    return description, excerpt


if __name__ == "__main__":
    description, excerpt = demonstrate()
    print(description)
    print(excerpt, end="")

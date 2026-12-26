"""Select a row from exactly one supplied immutable text view. Never writes a file."""

import re
import sys
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-toolrounds"))
from lineview import lines, show

MODES = ("absolute", "relative", "column", "dictionary")
WORDS = (HERE / "labels.txt").read_text().splitlines()
assert len(WORDS) == len(set(WORDS)) == 1447
assert all(re.fullmatch("[A-Z]{2,3}", s) for s in WORDS)


def digest(s):
    return sha256(s.encode("utf-8")).hexdigest()


def column(i):
    if not isinstance(i, int) or i < 1:
        raise ValueError("Expected a positive row")
    parts = []
    while i:
        i, r = divmod(i - 1, 26)
        parts.append(chr(65 + r))
    return "".join(reversed(parts))


def labels(mode, addresses):
    if not addresses or len(set(addresses)) != len(addresses):
        raise ValueError("Use a nonempty view with distinct addresses")
    if mode == "absolute":
        return tuple(map(str, addresses))
    if mode == "relative":
        return tuple(str(i + 1) for i in range(len(addresses)))
    if mode == "column":
        return tuple(column(i + 1) for i in range(len(addresses)))
    if mode == "dictionary":
        if len(addresses) > len(WORDS):
            raise ValueError(
                "Insufficient labels. Use absolute addresses or a shorter view."
            )
        return tuple(WORDS[: len(addresses)])
    raise ValueError("Unknown mode")


@dataclass(frozen=True)
class View:
    path: str
    source_sha: str
    mode: str
    body: str
    names: tuple[str, ...]
    addresses: tuple[int, ...]

    def resolve(self, *, path, current_source, label):
        """The caller routes to this particular object. A label alone has no scope."""
        if path != self.path or digest(current_source) != self.source_sha:
            raise ValueError("Changed path or revision. Request a new view.")
        return self.lookup(label)

    def lookup(self, label):
        # Offline scoring uses the trusted frozen view and verified source.
        if type(label) is not str or label not in self.names:
            raise ValueError("Label outside this view")
        return self.addresses[self.names.index(label)]


def render(path, source, mode):
    """Apply the documented short cut notice for every arm, including absolute."""
    canonical = show(source, compact=True)
    rows = [s.partition("\t") for s in lines(canonical)]
    addresses = tuple(int(n) for n, _, _ in rows if n != "...")
    names = labels(mode, addresses)
    it = iter(names)
    text = []
    for name, sep, row in rows:
        if not sep:
            raise ValueError("Missing tab")
        text.append(("..." if name == "..." else next(it)) + sep + row + "\n")
    return View(path, digest(source), mode, "".join(text), names, addresses)

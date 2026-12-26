"""Local label tables, a pure display transformation and a typed selection example."""

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from string import ascii_uppercase

PATH = Path(__file__).resolve().parent.parent / "labels.txt"
DIGEST = "89af82cc991f4991afa511b598f9fe71d86cedaaa5155a862552fc8f2d8b8d8d"
NOTE = "Labels identify rows in this view only. Copy a label to select its row.\n"
MODE = ("absolute", "local", "spreadsheet", "dictionary")


def read_dictionary(path=PATH):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == DIGEST
    labels = tuple(data.decode("ascii").splitlines())
    assert len(set(labels)) == len(labels) == 1447
    assert sum(len(s) == 2 for s in labels) == 551
    assert all(len(s) in (2, 3) and s.isalpha() and s.isupper() for s in labels)
    assert sorted(labels, key=lambda s: (len(s), s)) == list(labels)
    return labels


@lru_cache(maxsize=32768)
def column(i):
    if type(i) is not int or i < 1:
        raise ValueError("expected a positive row index")
    text = ""
    while i:
        i, r = divmod(i - 1, 26)
        text = ascii_uppercase[r] + text
    return text


def codes(encoding, start, size, dictionary):
    if not (type(start) is int and start > 0 and type(size) is int and size > 0):
        raise ValueError("invalid visible interval")
    if encoding == "dictionary" and size > len(dictionary):
        encoding = "absolute"
    if encoding == "absolute":
        digits = tuple(map(str, range(start, start + size)))
    elif encoding == "local":
        digits = tuple(map(str, range(1, size + 1)))
    elif encoding == "spreadsheet":
        digits = tuple(map(column, range(1, size + 1)))
    elif encoding == "dictionary":
        digits = dictionary[:size]
    else:
        raise ValueError("unknown label mode")
    assert len(set(digits)) == size and all(digits)
    return encoding, digits


def display(view, labels, note=False):
    body = "".join(
        f"{tag}\t{text}\n" for tag, text in zip(labels, view.values, strict=True)
    )
    return view.header + (NOTE if note else "") + body


def restore(content, labels, start, note=False):
    """Rebuild compact absolute output in a historical consecutive view."""
    header, _, body = content.partition("\n")
    if note:
        if not body.startswith(NOTE):
            raise ValueError("missing note")
        body = body[len(NOTE) :]
    if not body.endswith("\n"):
        raise ValueError("missing final newline")
    rows = body[:-1].split("\n")
    restored = [header + "\n"]
    for i, (tag, row) in enumerate(zip(labels, rows, strict=True), start):
        actual, sep, src = row.partition("\t")
        if not sep or actual != tag:
            raise ValueError("incorrect label")
        restored.append(f"{i}\t{src}\n")
    return "".join(restored)


@dataclass(frozen=True)
class Binding:
    """Opaque trusted request metadata, outside the reader's answer text."""

    file_id: str
    revision_id: str
    view_id: str
    encoding: str


@dataclass(frozen=True)
class Selection:
    """The caller attaches the original binding to the response to that request."""

    origin: Binding
    label: str


@dataclass(frozen=True)
class RoutingTable:
    """Pure, single-revision lookup. Construct from a trusted render of that file.

    The caller supplies an absolute source address per visible row, or
    None for a splice, notice or other non-addressable row. Absolute and
    local decimal modes always use distinct bindings, even if text overlaps.
    """

    binding: Binding
    labels: tuple[str, ...]
    addresses: tuple[int | None, ...]

    def __post_init__(self):
        b = self.binding
        if type(b) is not Binding or b.encoding not in MODE:
            raise ValueError("missing or invalid binding")
        if any(
            type(x) is not str or not x for x in (b.file_id, b.revision_id, b.view_id)
        ):
            raise ValueError("missing view, path or revision")
        if type(self.labels) is not tuple or type(self.addresses) is not tuple:
            raise ValueError("immutable mapping required")
        if not self.labels or len(self.labels) != len(self.addresses):
            raise ValueError("incomplete routing table")
        if len(set(self.labels)) != len(self.labels) or any(
            type(x) is not str or not x for x in self.labels
        ):
            raise ValueError("empty or ambiguous label")
        if any(type(n) is not int or n <= 0 for n in self.addresses if n is not None):
            raise ValueError("invalid absolute row")
        if b.encoding == "absolute":
            if any(
                n is not None and tag != str(n)
                for tag, n in zip(self.labels, self.addresses)
            ):
                raise ValueError("an absolute label must name its source row")
        else:
            dictionary = read_dictionary() if b.encoding == "dictionary" else ()
            mode, expected = codes(b.encoding, 1, len(self.labels), dictionary)
            if mode != b.encoding or expected != self.labels:
                raise ValueError("labels do not match the bound representation")

    def resolve(self, reply, current_revision):
        if type(reply) is not Selection or type(reply.label) is not str:
            raise ValueError("expected a typed selection with a literal label")
        if type(reply.origin) is not Binding or reply.origin != self.binding:
            raise ValueError("a selection belongs to its original view")
        if (
            type(current_revision) is not str
            or current_revision != self.binding.revision_id
        ):
            raise ValueError("stale revision")
        index = self.labels.index(reply.label)
        address = self.addresses[index]
        if address is None:
            raise ValueError("row cannot be selected")
        return address

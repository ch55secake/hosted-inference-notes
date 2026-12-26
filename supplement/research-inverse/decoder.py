"""Draft one complete, terminal editor suffix using only earlier observations.

The drafter has no filesystem access and no tool callbacks. Nothing in the
current turn except the emitted token prefix is passed to the search.
"""

import json
from collections import defaultdict
from dataclasses import dataclass
from typing import NamedTuple

EDITOR = "str_replace_editor"
OPEN = "<tool_call>\n<function=str_replace_editor>\n<parameter=path>\n"
CLOSE = "\n</parameter>\n"
NEW = "<parameter=new_str>\n"
OLD = "<parameter=old_str>\n"
STOP = "<|im_end|>"
END = (
    CLOSE
    + "<parameter=command>\nstr_replace"
    + CLOSE
    + "</function>\n</tool_call>"
    + STOP
)
HEADER = "Here's the result of running " + chr(96) + "cat -n" + chr(96) + " on "
CALL_ID = 151657
CLOSER = [522, 16181, 397]
STOP_ID = 151645


def check_vocab(encoder):
    assert encoder.encode("<tool_call>").ids == [CALL_ID]
    assert encoder.encode("</parameter>\n").ids == CLOSER
    assert encoder.encode(STOP).ids == [STOP_ID]


def parse(prefix):
    """Accept even a look-alike inside prose. No structured call test."""
    if not prefix.endswith(CLOSE):
        return None
    _, opened, rest = prefix[: -len(CLOSE)].rpartition(OPEN)
    if opened:
        path, join, new = rest.partition(CLOSE + NEW)
        if join and path and "\n" not in path and CLOSE not in new:
            return path, new
    return None


def trigger(stream, encoder):
    """Consume the stream up to and including the first accepted delimiter."""
    seen = []
    active = False
    for token in stream:
        seen.append(token)
        if token == STOP_ID:
            break
        if token == CALL_ID:
            active = True
        elif active and token == CLOSER[-1] and seen[-3:] == CLOSER:
            hit = parse(encoder.decode(seen, skip_special_tokens=False))
            if hit is not None:
                return len(seen), *hit
    return None


@dataclass(frozen=True)
class Display:
    path: str
    kind: str
    text: str
    first: int = 1


def observation(turn, result):
    """A completed adjacent call/result pair, seen before the new turn."""
    if (
        turn["role"] != "assistant"
        or result["role"] != "tool"
        or result["name"] != EDITOR
    ):
        return None
    calls = turn.get("tool_calls") or []
    if len(calls) != 1:
        return None
    call = calls[0]
    if not call.get("id") or call["id"] != result.get("tool_call_id"):
        return None
    if call["function"]["name"] != EDITOR:
        return None
    try:
        args = json.loads(call["function"]["arguments"])
    except (ValueError, TypeError):
        return None
    if not isinstance(args, dict):
        return None
    path = args.get("path")
    if not isinstance(path, str) or not path or "\n" in path:
        return None
    text = result["content"] or ""
    op = args.get("command")
    if op == "create":
        body = args.get("file_text")
        if (
            isinstance(body, str)
            and body
            and text == "File created successfully at: " + path
        ):
            return Display(path, op, body)
        return None
    if op == "view":
        header = HEADER + path + ":\n"
    elif op == "str_replace":
        header = (
            f"The file {path} has been edited. "
            + HEADER
            + "a snippet of "
            + path
            + ":\n"
        )
    else:
        return None
    if not text.startswith(header):
        return None
    previous = None
    rows = []
    # Only LF-terminated rows, stopping at the first malformed or clipped row.
    for row in text[len(header) :].split("\n")[:-1]:
        label, tab, line = row.partition("\t")
        if (
            not tab
            or len(label) > 12
            or not label.isascii()
            or not label.strip().isdigit()
        ):
            break
        number = int(label)
        if (
            number < 1
            or label != f"{number:6d}"
            or (previous is not None and number != previous + 1)
        ):
            break
        if "<response clipped>" in line:
            break
        previous = number
        rows.append(line)
    if rows:
        return Display(path, op, "\n".join(rows), previous - len(rows) + 1)
    return None


def corpus(history, kinds):
    return tuple(dict.fromkeys(h.text for h in reversed(history) if h.kind in kinds))


def stitch(history):
    """Sensitivity analysis only. File revisions may differ between displays."""
    numbered = {}
    for block in history:
        if block.kind in MAIN:
            numbered.update(enumerate(block.text.split("\n"), block.first))
    spans = []
    previous = -1
    for number in sorted(numbered):
        if number != previous + 1:
            spans.append([])
        spans[-1].append(numbered[number])
        previous = number
    return tuple("\n".join(rows) for rows in spans)


class Span(NamedTuple):
    rank: int
    start: int
    stop: int  # exclusive


def run(a, b, i, j):
    """Length of a common run of whole lines at the two offsets."""
    k = 0
    while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]:
        k += 1
    return k


def retrieve(new, texts):
    """One contiguous span, with ablations on the identical ordered corpus."""
    lines = new.split("\n")
    width = len(lines)
    back = lines[::-1]
    counts = [0]
    for line in lines:
        counts.append(counts[-1] + len(line) + 1)
    sources = [t.split("\n") for t in texts]
    head_score = pair_score = gram_score = ()
    head = pair = gram = None
    for rank, rows in enumerate(sources):
        index = defaultdict(list)
        for j, line in enumerate(rows):
            index[line].append(j)
        rev = rows[::-1]
        ends = [
            (j, run(back, rev, 0, len(rows) - 1 - j)) for j in index.get(lines[-1], ())
        ]
        for i in index.get(lines[0], ()):
            p = run(lines, rows, 0, i)
            score = (p, -rank, -i)
            if score > head_score:
                head_score = score
                head = Span(rank, i, i + p)
            for j, q in ends:
                if j < i:
                    continue
                length = j - i + 1
                score = (
                    min(p + q, length, width),
                    min(p, q, length),
                    -abs(length - width),
                    -rank,
                    -i,
                    -j,
                )
                if score > pair_score:
                    pair_score = score
                    pair = Span(rank, i, j + 1)
        for x, line in enumerate(lines):
            if not line.strip():
                continue
            for y in index.get(line, ()):
                if y < x:
                    continue
                if x and lines[x - 1].strip() and lines[x - 1] == rows[y - 1]:
                    # Earlier aligned nonblank start dominates this shorter run.
                    continue
                k = run(lines, rows, x, y)
                score = (counts[x + k] - counts[x], k, -rank, -y, -x)
                if score > gram_score:
                    gram_score = score
                    gram = Span(rank, y - x, y - x + width)

    def render(span, fixed=False):
        if span is not None:
            rank, i, j = span
            return "\n".join(sources[rank][i : i + width if fixed else j])
        return None

    selected = pair or head or gram
    return {
        "primary": render(selected),
        "ends": render(pair),
        "prefix": render(head),
        "width": render(head, True),
        "ngram": render(gram),
        "fixed": render(selected, True),
    }


MAIN = ("view", "str_replace")
METHODS = (
    "primary",
    "ends",
    "prefix",
    "width",
    "ngram",
    "fixed",
    "copy",
    "reads",
    "creates",
    "stitched",
)


def predict(new, history):
    displays = corpus(history, MAIN)
    out = retrieve(new, displays)
    out["copy"] = new
    out["reads"] = retrieve(new, corpus(history, ("view",)))["primary"]
    out["creates"] = retrieve(new, corpus(history, MAIN + ("create",)))["primary"]
    augmented = tuple(dict.fromkeys(displays + stitch(history)))
    out["stitched"] = retrieve(new, augmented)["primary"]
    assert tuple(out) == METHODS
    return out


def drafts(new, history, encoder):
    """Encode the complete suffix independently of any not-yet-emitted ID."""
    cache = {None: []}
    out = {}
    for method, candidate in predict(new, history).items():
        if candidate not in cache:
            ids = encoder.encode(OLD + candidate + END).ids
            assert ids[-1] == STOP_ID
            cache[candidate] = [] if STOP_ID in ids[:-1] else ids
        out[method] = cache[candidate]
    return out


def propose(stream, memory, encoder):
    """Only a prefix-consuming iterator and previously populated memory enter."""
    hit = trigger(stream, encoder)
    if hit is None:
        return None
    offset, path, new = hit
    regions = memory.get(path, ())
    return offset, path, new, drafts(new, regions, encoder)

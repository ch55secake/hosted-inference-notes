# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "tiktoken==0.14.0"]
# ///
"""Independent byte mapping, packet checks and direct prefix replay on affected issues.

Selection, input data and Qwen rendering are shared with the planned run.
This script also measures two explicitly exploratory controls.
"""

import argparse
import base64
import hashlib
import io
import json
import re
from array import array
from collections import Counter
from pathlib import Path

import codec
import cohort
import compact
from accounting import savings
from measure import get_second, order_key
from policy import choices

import qwen  # isort: skip


def byte_map(raw, text, edits):
    """Translate offsets by walking raw line separators and Unicode characters."""
    with io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", newline=None) as f:
        assert text == f.read()
    positions = {p for _, args, i in edits for p in (i, i + len(args["old_str"]))}
    if b"\r" not in raw:
        return {i: len(text[:i].encode()) for i in positions}
    offsets = {}
    n = 0
    for pos, match in enumerate(re.finditer(r"\r\n|.", raw.decode(), re.DOTALL)):
        if pos in positions:
            offsets[pos] = n
        n += len(match[0].encode())
    assert n == len(raw)
    offsets[len(text)] = n
    return offsets


def recover_range(packet, path, raw, start, end):
    prefix = qwen.HEADER + "edit1 "
    suffix = qwen.END + "\n"
    assert packet.startswith(prefix) and packet.endswith(suffix)
    prose, fields = json.loads(packet[len(prefix) : -len(suffix)])
    label = path.encode()
    hasher = hashlib.sha256()
    for fragment in (b"edit1\x00", len(label).to_bytes(8, "big"), label, raw):
        hasher.update(fragment)
    reference = base64.b64encode(hasher.digest(), altchars=b"-_").decode().rstrip("=")
    assert fields["path"] == path and fields["old_str"] == [reference, start, end]
    with io.TextIOWrapper(
        io.BytesIO(raw[start:end]), encoding="utf-8", newline=None
    ) as f:
        old = f.read()
    fields["old_str"] = old
    plan = fields["new_str"]
    if isinstance(plan, list):
        a, b, middle = plan
        data = old.encode()
        assert 0 <= a <= len(data) - b <= len(data)
        fields["new_str"] = (
            data[:a] + middle.encode() + data[len(data) - b :]
        ).decode()
    return prose, fields


def check_optimum(text, position, old, new, left, right):
    """Check maximal character contraction without the production binary search."""
    prefix = 0
    for a, b in zip(old, new):
        if a != b:
            break
        prefix += 1
    suffix = 0
    for a, b in zip(reversed(old), reversed(new)):
        if a != b:
            break
        suffix += 1
    chosen = left + right
    for k in (chosen, chosen + 1):
        if k >= len(old) or k > len(new):
            continue
        for x in range(max(0, k - suffix), min(k, prefix) + 1):
            y = k - x
            part = old[x : len(old) - y]
            if text.find(part) == text.rfind(part) == position + x:
                assert k == chosen and x <= left
    expected = old[left : len(old) - right]
    assert left <= prefix and right <= suffix and expected
    assert text.find(expected) == text.rfind(expected) == position + left


def ids(q, s):
    data = array("I", q.encoder.encode(s).ids)
    assert data.itemsize == 4
    return data.tobytes()


def overlap(previous, now):
    """Exact common prefix length in token IDs, each a native 32-bit integer."""
    if now.startswith(previous):
        return len(previous) // 4
    low, high = 0, min(len(previous), len(now)) // 4 + 1
    while low + 1 < high:
        mid = (low + high) // 2
        if previous[: 4 * mid] == now[: 4 * mid]:
            low = mid
        else:
            high = mid
    return low


def replay(q, messages, changes):
    """Build actual prompt ID streams, with the edited history retained on schedule."""
    stable = edited = late = b""
    previous = [b""] * 5
    charges = [0] * 5
    traffic = 0
    start = 0
    header = ids(q, qwen.HEADER)
    for i, msg in enumerate(messages):
        if msg["role"] != "assistant":
            continue
        pre = ids(q, "".join(qwen.inputs(messages[start:i], q.tools)))
        native = ids(q, qwen.HEADER + qwen.assistant(msg) + "\n")
        gen = ids(q, qwen.assistant(msg))
        assert native == header + gen + ids(q, "\n")
        alt = ids(q, changes[i]) if i in changes else native
        original = stable + pre + header
        now = edited + pre + header
        later = late + pre + header
        traffic += (len(original) - len(now)) // 4
        for j, prompt in enumerate((original, now, original, now, later)):
            reused = overlap(previous[j], prompt)
            charges[j] += 10 * (len(prompt) // 4) - 9 * reused + 40 * (len(gen) // 4)
            previous[j] = prompt + gen if j in (2, 3) else prompt
        late = edited + pre + native
        stable += pre + native
        edited += pre + alt
        start = i + 1
    return charges, traffic


def review(q, second, messages, ev, event, snap, deltas, offsets):
    i, args, pos = ev
    msg = messages[i]
    old, new = args["old_str"], args["new_str"]
    prose = msg["content"]
    text = snap.text
    a, b = offsets[pos], offsets[pos + len(old)]
    assert text.find(old) == text.rfind(old) == pos
    check_optimum(text, pos, old, new, event[10], event[11])
    calls = msg["tool_calls"]
    serial = calls[0]["function"]["arguments"]
    original = qwen.HEADER + qwen.assistant(msg) + "\n"
    observation = qwen.observation([messages[i + 1]["content"]])
    assert q.count(original + observation) == event[-1][0][2]

    def round_trip(restored):
        before, recovered = restored
        assert prose == before and args == recovered
        assert json.dumps(recovered, ensure_ascii=False) == serial
        r_old, r_new = recovered["old_str"], recovered["new_str"]
        expected = text[:pos] + new + text[pos + len(old) :]
        assert expected.encode() == text.replace(r_old, r_new).encode()
        updated = bytearray(snap.raw)
        updated[a:b] = r_new.encode()
        assert bytes(updated) == snap.raw[:a] + new.encode() + snap.raw[b:]

    packets, _short, _ = codec.prepare(snap, prose, args)
    pick = choices(event[-1], event[13])
    record = packets[pick["range"]]
    deltas[i] = record
    for name in ("span", "span_splice"):
        round_trip(recover_range(packets[name], snap.path, snap.raw, a, b))
    native = event[-1][0]
    free = event[-1][codec.ALL.index(pick["free"])]
    bound = event[-1][codec.ALL.index(pick["range"])]
    assert q.count(record + observation) == bound[2]
    full = compact.aligned(text, pos, pos + len(old))
    aligns = compact.aligned(text, pos + event[10], pos + len(old) - event[11])
    left, right = compact.line_trim(text, pos, old, new)
    assert left + right <= event[10] + event[11]
    lold = old[left : len(old) - right]
    lnew = new[left : len(new) - right]
    assert lold and text.find(lold) == text.rfind(lold) == pos + left
    assert text.replace(lold, lnew) == text.replace(old, new)
    line_raw_mismatch = int(
        snap.mapped_result(lold, lnew) != snap.mapped_result(old, new)
    )
    assert not (left + right) or compact.aligned(
        text, pos + left, pos + len(old) - right
    )
    changed = dict(args, old_str=lold, new_str=lnew)
    call = dict(
        calls[0],
        function={
            "name": cohort.EDITOR,
            "arguments": json.dumps(changed, ensure_ascii=False),
        },
    )
    line_msg = dict(msg, tool_calls=[call])
    line = qwen.HEADER + qwen.assistant(line_msg) + "\n"
    line_tokens = q.count(line + observation)
    line_o = len(second.encode_ordinary(line + observation))
    fallback = int(not compact.supported(prose, args))
    cells = []
    if not fallback:
        for name, data in compact.build(snap, prose, args).items():
            q_ids = q.encoder.encode(data).ids
            o_ids = second.encode_ordinary(data)
            assert data == q.encoder.decode(q_ids, skip_special_tokens=False)
            assert data == second.decode(o_ids)
            round_trip(compact.decode(data, snap if name.startswith("range") else None))
            jq = q.count(data + observation)
            assert jq == len(q_ids) + event[3]
            cells.append([jq, len(second.encode_ordinary(data + observation))])
    return [
        int(full),
        int(aligns),
        left,
        right,
        line_tokens,
        line_o,
        fallback,
        native[2:4],
        free[2:4],
        bound[2:4],
        line_raw_mismatch,
        cells,
    ]


def inspect(root, split, ledger):
    q = qwen.Counter(root)
    second = get_second()
    index, _, _ = cohort.files(root, split)
    keys = sorted(
        (order_key(entry["repo"]), order_key(issue)) for issue, entry in index.items()
    )
    matched = [row for row in ledger if row[7]]
    lookup = dict(zip(keys, matched, strict=True))
    grouped = {}
    for repo, issue, messages, _, evidence in cohort.population(root, split):
        if not evidence or not evidence[2]:
            continue
        raw, text, edits = evidence
        offsets = byte_map(raw, text, edits)
        snap = codec.Snapshot(edits[0][1]["path"], raw)
        key = order_key(repo), order_key(issue)
        row = lookup[key]
        changes = {}
        checks = []
        expected = Counter()
        for edit, event in zip(edits, row[-1], strict=True):
            result = review(q, second, messages, edit, event, snap, changes, offsets)
            checks.append(result)
            chosen = choices(event[-1], event[13])["range"]
            expected.update(
                savings(
                    event[1],
                    event[2],
                    row[6],
                    result[7][0] - result[9][0],
                    event[-1][codec.ALL.index(chosen)][5],
                )
            )
        charges, traffic = replay(q, messages, changes)
        orig, now, gen, both, late = charges
        assert orig == 10 * row[2] + row[3] + 40 * row[4] and gen == orig - 9 * row[5]
        assert expected["traffic"] == traffic
        assert (
            expected["warm10"] == orig - now and expected["generated10"] == gen - both
        )
        assert expected["late10"] == orig - late
        grouped[key] = [row[0], row[1], charges, traffic, checks]
    assert {key for key in keys if lookup[key][-1]} == set(grouped)
    for key in sorted(grouped):
        yield grouped[key]


def main():
    if not __debug__:
        raise RuntimeError("Assertions are required")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("split", choices=["dev", "test"])
    p.add_argument("ledger", type=Path)
    p.add_argument("result", type=Path)
    args = p.parse_args()
    ledger = list(map(json.loads, args.ledger.read_bytes().splitlines()))
    out = list(inspect(args.root, args.split, ledger))
    args.result.write_text(
        "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in out)
    )
    print(args.split, len(out), sum(len(row[-1]) for row in out))


if __name__ == "__main__":
    main()

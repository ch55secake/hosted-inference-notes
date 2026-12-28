"""Controlled local clock visibility experiment. Synthetic client profile only."""

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from previous import activate

PRIOR = activate()

import client


def capture(profile):
    assert profile.parent.parent == Path(
        "/private/tmp"
    ) and profile.parent.name.startswith("hin-wire-")
    (db,) = profile.rglob("opencode.db")
    assert db.resolve() == db and db.is_relative_to(profile)
    c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=1)
    try:
        c.execute("PRAGMA query_only=ON")
        c.execute("PRAGMA trusted_schema=OFF")
        records = c.execute("""SELECT json_extract(m.data,'$.time.created'),json_extract(m.data,'$.time.firstToken'),
            json_extract(m.data,'$.time.streamed'),json_extract(m.data,'$.time.completed'),
            p.time_created,p.time_updated,length(json_extract(p.data,'$.text')),json_extract(p.data,'$.native.phase')
            FROM session_message m LEFT JOIN session_part p ON p.message_id=m.id AND p.session_id=m.session_id AND p.type='text'
            WHERE m.type='assistant' AND m.seq=(SELECT seq FROM session_message WHERE type='assistant' ORDER BY seq LIMIT 1 OFFSET 1)
            ORDER BY p.ordinal""").fetchall()
        if not records:
            return None
        a = records[0][0]
        assert type(a) is int

        def offset(x):
            return None if x is None else x - a

        return dict(
            f=offset(records[0][1]),
            s=offset(records[0][2]),
            e=offset(records[0][3]),
            rows=[
                [offset(t), offset(u), n, client.phase(p)]
                for *_, t, u, n, p in records
                if t is not None
            ],
        )
    finally:
        c.close()


def run(k, b):
    points = []
    native = client.sample

    def take(profile):
        result = native(profile)
        points.append(capture(profile))
        return result

    client.sample = take
    try:
        trial, req = client.trial(k, False, True)
    finally:
        client.sample = native
    assert len(points) == 5
    return dict(
        case=k,
        block=b,
        points=points,
        step=trial["step"],
        stored=trial["stored"],
        queries=len(req),
    )


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("no arguments or smoke")
    for b in range(2):
        for k in list(client.CASES)[:: 1 if b == 0 else -1]:
            if sys.argv[1:] and (b or k not in ("early", "false_end")):
                continue
            print(json.dumps(run(k, b), separators=(",", ":")), flush=True)

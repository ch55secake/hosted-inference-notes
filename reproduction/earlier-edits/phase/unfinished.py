"""Separate barrier control. Read all text rows, even placeholders, in each synthetic profile."""

import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import client


def run(kind, block):
    rows = []
    original = client.sample

    def expanded(profile):
        full = original(profile)
        (db,) = profile.rglob("opencode.db")
        assert db.resolve() == db and db.is_relative_to(profile)
        c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=1)
        try:
            c.execute("PRAGMA query_only=ON")
            c.execute("PRAGMA trusted_schema=OFF")
            query = """SELECT length(json_extract(data,'$.text')),json_extract(data,'$.native.phase')
                        FROM session_part WHERE type='text'"""
            rows.append(
                sorted(
                    (n if n is not None else -1, client.phase(p))
                    for n, p in c.execute(query)
                )
            )
        finally:
            c.close()
        return full

    client.sample = expanded
    try:
        result, bodies = client.trial(kind, False, True)
    finally:
        client.sample = original
    assert len(rows) == 5
    return dict(
        kind=kind, block=block, requests=len(bodies), stored=result["stored"], rows=rows
    )


if __name__ == "__main__":
    for i in range(2):
        for k in list(client.CASES)[:: 1 if i == 0 else -1]:
            print(
                json.dumps(run(k, i), separators=(",", ":"), sort_keys=True), flush=True
            )

"""Calculate every prompt digest and token count before model inference."""

import json
import sys
from pathlib import Path

from mlx_lm.utils import load_tokenizer

from views import (
    PREVIOUS,
    build,
    digest,
    lexical,
    membership,
    order,
    sequence,
    serialize,
    token_ids,
    visible,
)


def run(model, first, second):
    tokenizer = load_tokenizer(model.resolve())
    ids = token_ids(tokenizer)
    catalog = membership()
    records = []
    previous = {
        r["key"]: r for r in json.loads((PREVIOUS / "positions.json").read_text())
    }
    for t in sequence([first, second]):
        k = t["key"]
        cohort, m = catalog[k]
        assert m["path"] == t["path"]
        assert m["question_hash"] == digest(t["question"])
        assert m["source_hash"] == digest(t["source"])
        rows, mapping = visible(t)
        lex = lexical(t["question"], rows)
        if cohort == "earlier":
            assert lex[0] == previous[k]["bm25"]
        record = {
            "key": k,
            "cohort": cohort,
            "full": list(rows),
            "tags": [mapping[n] for n in rows],
            "best": lex[:24],
            "arms": {},
        }
        for mode in order(k):
            frame = build(t, mode)
            group = mode.split("-")[0]
            assert len(frame.numbers) >= 5
            assert group == "full" or len(frame.numbers) <= 72
            assert all(
                mapping[n] == s
                for n, s in zip(frame.numbers, frame.labels, strict=True)
            )
            assert record.setdefault(group, list(frame.numbers)) == list(frame.numbers)
            text = serialize(tokenizer, frame)
            special = tokenizer.bos_token is None or not text.startswith(
                tokenizer.bos_token
            )
            length = len(tokenizer.encode(text, add_special_tokens=special))
            record["arms"][mode] = {"input": length, "prompt_sha": digest(text)}
        records.append(record)
    return {"tokens": ids, "cases": records}


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), separators=(",", ":")))

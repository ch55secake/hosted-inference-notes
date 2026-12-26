"""Verify both prospective plans and reproduce all numerical analyses offline."""

import json
from hashlib import sha256

import extension
import score
import transfer_score
from decoder import METHODS
from score import HERE


def artifact(name):
    return json.loads((HERE / name).read_text())


def ledger(name):
    path = HERE / name
    raw = path.read_bytes()
    assert set(raw) <= set(b"0123456789,[]\n"), "expected unsigned numeric arrays"
    return list(map(json.loads, raw.splitlines()))


def verify_main(split):
    rows = ledger(f"events-{split}.jsonl")
    outcome = score.summarize(rows, split)
    assert outcome == artifact(f"results-{split}.json")
    extra = extension.analysis(rows)
    assert extra == artifact(f"extension-{split}.json")
    assert (
        extra["paired"]["primary_minus_fixed_exact_pp"]
        == outcome["marginal"]["primary_minus_fixed_output_pp"]
    )
    counts = outcome["totals"]
    audit = artifact(f"audit-{split}.json")
    nfc = artifact(f"unicode-{split}.json")
    assert counts["issues"] == audit["issues"]
    assert counts["triggers"] == nfc["triggers"] == audit["structured_triggers"]
    assert not any(
        audit[k]
        for k in (
            "canonical_disagreements",
            "missing_from_structure",
            "missing_from_ledger",
        )
    )
    assert counts["representable"] == nfc["normalized_display_contains_decoded_target"]
    assert (
        nfc["checked_against_locked_record"] + nfc["would_fail_locked_diagnostic"]
        == counts["triggers"]
    )
    assert (
        counts["representable"] - nfc["raw_display_contains_decoded_target"]
        == nfc["presence_changed"] - 2 * nfc["presence_lost"]
    )
    for key in METHODS:
        assert (
            audit[key + "_attempt_differences"]
            == audit[key + "_exact_differences"]
            == 0
        )
        assert (
            audit[key + "_structured_hits"]
            == nfc[key + "_token_hits"]
            == outcome["methods"][key]["exact"]
        )
    for key in ("primary", "fixed"):
        assert (
            extra["groups"]["all"][key + "_u"]
            == outcome["methods"][key]["partial_avoided"]
        )
        assert (
            extra["groups"]["all"][key + "_d"]
            == outcome["methods"][key]["draft_tokens"]
        )
        assert (
            extra["groups"]["all"][key + "_h"]
            == outcome["methods"][key]["matched_tokens"]
        )
    print(
        split,
        counts["triggers"],
        "triggers,",
        counts["primary_exact"],
        "exact,",
        counts["primary_tokens"],
        "matched tokens",
    )


def verify_transfer():
    rows = ledger("transfer.jsonl")
    outcome = transfer_score.summary(rows)
    assert outcome == artifact("transfer.json")
    audit = artifact("transfer-audit.json")
    assert audit["rows"] == len(rows)
    assert audit["issues"] == len({r[2] for r in rows})
    assert audit["repos"] == len({r[1] for r in rows})
    for name in ("openhands", "sweagent"):
        assert audit[name + "_row_differences"] == 0
        records = outcome[name]
        counts = records["command_first"]
        assert (
            counts["triggers"] + records["path_first"]["triggers"]
            == audit[name + "_triggers"]
        )
        print(
            name,
            counts["triggers"],
            "command-first triggers,",
            counts["alternative_hits"],
            "ordered matches",
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to keep checks enabled.")
    for line in (HERE / "release.sha256").read_text().splitlines():
        digest, path = line.split()
        assert sha256((HERE / path).read_bytes()).hexdigest() == digest, path
    score.verify()
    verify_main("dev")
    verify_main("test")
    verify_transfer()
    print("Numeric reproduction complete.")

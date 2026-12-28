"""A file-free demonstration. No OpenCode process, network, live log or compiler."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from plan import CASES
from receipt import Receipt, advisory


def identity(pair):
    return {
        "price": str(pair[0]).encode(),
        "fee": str(pair[1]).encode(),
        "contract": b"price + fee == 20",
    }


def observe(case):
    seen = []
    for index, (rate, fee, memo) in enumerate(case.states()):
        value = rate + fee
        print(
            f"Version {index} has {rate} + {fee} = {value}. It {'passes' if value == 20 else 'fails'}."
        )
        if index == case.first:
            print("  The check reads the price", rate)
            seen.append(rate)
        if index == case.second:
            print("  The check reads the fee", fee)
            seen.append(fee)
    receipt = Receipt.capture(
        "demo", int(sum(seen) != 20), identity(seen), complete=case.trust
    )
    relation = receipt.compare("demo", identity((rate, fee)), complete=True)
    print(f"The process returned {receipt.status} after reading {seen[0]} + {seen[1]}.")
    print(advisory(relation, changed=bool(case.edits)))
    return receipt.status, relation


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scenario", nargs="?", choices=tuple(CASES), default="phantom")
    observe(CASES[p.parse_args().scenario])

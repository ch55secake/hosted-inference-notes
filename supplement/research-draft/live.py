"""Run only the held-out study with its selected serialization and fingerprints."""

import argparse
import sys
from functools import partial
from pathlib import Path

import benchmark
from archive_score import verify
from forms import FINAL, HERE, check, render


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("size", choices=("7", "4"))
    p.add_argument("split", choices=("test",))
    p.add_argument("packets", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--margin", type=float, default=1.0)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    if args.margin != 1.0:
        p.error("Held-out study uses a one-logit threshold")
    verify("pilot.sha256")
    verify("live.sha256")
    form = check()[args.size]["selected"]
    # Apply the separate time allocation only to the 4B transfer.
    if args.size == "4":
        from allocation import prefix, read
        from dialog import tasks

        n = read()
        if not n:
            p.error("Transfer not allocated")
        benchmark.tasks = lambda folder, split: prefix(tasks(folder, split), n)
    # Apply the serializer and prompt fingerprints chosen on development.
    # benchmark.run reads its fingerprint file under benchmark.HERE.
    # It still loads the checkpoints from the shared research-address package.
    benchmark.candidate = partial(render, form=form)
    sys.path.insert(0, str(HERE.parent / "research-address"))
    benchmark.HERE = FINAL
    benchmark.run(args)


if __name__ == "__main__":
    main()

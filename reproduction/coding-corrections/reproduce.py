"""Optional offline aggregate comparison on the pinned public archives."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def replay(target, program, *args):
    # The archived material is inert input. Only the fixed programs in this directory run.
    r = subprocess.run(
        [sys.executable, "-IB", str(ROOT / program), *args], capture_output=True
    )
    if r.returncode:
        raise SystemExit(
            f"{target} failed. Check source pins, installation and layout. No raw records printed."
        )
    want = json.loads((ROOT / "results" / (target + ".json")).read_bytes())
    if json.loads(r.stdout) != want:
        raise SystemExit(f"The {target} aggregate differed.")
    print("Matched", target, flush=True)


def main():
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise SystemExit("Use python -IB with assertions enabled.")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--longtail", type=Path, metavar="PARQUET_DIRECTORY")
    p.add_argument(
        "--terminal", type=Path, nargs=3, metavar=("JOBS", "DETAILS", "CACHE")
    )
    a = p.parse_args()
    if not (a.longtail or a.terminal):
        p.error("Supply one or both sources")
    if a.longtail:
        folder = a.longtail.resolve()
        for fold in ("dev", "test"):
            replay("long-" + fold, "public/split.py", folder, fold)
        replay("landmark", "public/landmark.py", folder)
        replay("diagnostics", "checks/public.py", "longtail", folder)
    if a.terminal:
        replay(
            "terminal",
            "checks/public.py",
            "terminal",
            *(p.resolve() for p in a.terminal),
        )


if __name__ == "__main__":
    main()

"""Run one task per fresh, sealed subprocess. Never save programs in the results."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import time


def run(line, wide=False):
    ident = json.loads(line)["id"]
    before = time.perf_counter()
    cmd = [sys.executable, "-I", "-B", str(Path(__file__).with_name("worker.py"))]
    child = subprocess.run(cmd + (["--wide"] if wide else []),
                           input=line, capture_output=True, timeout=160, env={})
    if child.returncode:
        message = child.stderr.decode().splitlines()
        detail = [s.strip().split('", ')[-1] for s in message if "worker.py" in s or "decoder.py" in s]
        raise RuntimeError((ident, child.returncode, detail, message[-1][:80] if message else ""))
    r = json.loads(child.stdout)
    assert ident == r["id"]
    r["wall_ms"] = 1000 * (time.perf_counter() - before)
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path)
    ap.add_argument("suite", choices=("he", "apps"))
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--wide", action="store_true", help="stress test: exhaust the one-slot grammar")
    opt = ap.parse_args()
    if sys.platform != "darwin" or sys.version_info[:2] != (3, 13):
        raise SystemExit("Requires macOS with sandbox_init and Python 3.13")
    before = time.perf_counter()
    lines = (opt.directory / (opt.suite + ".jsonl")).read_bytes().splitlines()
    with ThreadPoolExecutor(opt.workers) as pool:
        rows = list(pool.map(lambda line: run(line, opt.wide), lines))
    assert len(rows) == len({r["id"] for r in rows}) == {"he": 164, "apps": 175}[opt.suite]
    with Path(opt.suite + ("-wide" if opt.wide else "") + ".jsonl").open("w") as f:
        for row in rows:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
    print(opt.suite, len(rows), "problems,", round(time.perf_counter() - before, 2), "s")

"""Verify offline data, generated artifacts and algorithms without starting a client."""

import argparse
import re
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check_inventory():
    inventory = ROOT / "SHA256SUMS"
    seen = set()
    if not inventory.is_file():
        raise SystemExit(
            "Use the distributed copy with SHA256SUMS, or --no-manifest for a working copy."
        )
    for line in inventory.read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        assert re.fullmatch("[a-f0-9]{64}", expected)
        assert (
            path.resolve().is_relative_to(ROOT)
            and not path.is_symlink()
            and path.is_file()
        )
        assert name not in seen and sha256(path.read_bytes()).hexdigest() == expected, (
            name
        )
        seen.add(name)
    published = {
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("*")
        if p.is_file()
        and p.name != "SHA256SUMS"
        and not p.name.startswith(".")
        and "__pycache__" not in p.parts
        and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)
    }
    assert seen == published, seen ^ published
    print("Verified", len(seen), "file digests", flush=True)


def calculate():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise SystemExit("Run with python3 -ISB")
    for name in ("clock", "observe", "transfer", "pairs", "client"):
        subprocess.run(
            [sys.executable, "-ISB", str(ROOT / ("test_" + name + ".py"))], check=True
        )
    subprocess.run(
        [sys.executable, "-ISB", str(ROOT / "reuse/scripts/test_results.py")],
        check=True,
    )
    for rel in ("preview/test_preview.py", "phase/test_phase.py"):
        subprocess.run([sys.executable, "-ISB", str(ROOT / rel)], check=True)
    for name, target in [("report.py", "RESULTS.md"), ("explorer.py", "explore.html")]:
        data = subprocess.check_output([sys.executable, "-ISB", str(ROOT / name)])
        assert data.replace(b"\r\n", b"\n") == (ROOT / target).read_bytes(), target
        print("Regenerated", target, "from the recorded measurements.")
    print("Offline checks for papers 82–88 passed.")


def main():
    if sys.version_info < (3, 11) or not __debug__:
        raise SystemExit("Use Python 3.11 or later with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-manifest",
        action="store_true",
        help="Omit file digests for an edited copy",
    )
    if not parser.parse_args().no_manifest:
        check_inventory()
    calculate()


if __name__ == "__main__":
    main()

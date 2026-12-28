"""Locate the earlier-edits supplement, either as a sibling or a local dependency."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "earlier-edits"
if not PRIOR.is_dir():
    PRIOR = ROOT / "support" / "earlier-edits"
if not PRIOR.is_dir():
    raise SystemExit("Keep the earlier-edits supplement alongside this one.")


def activate():
    for child in ("phase", "preview", "core", "transfer"):
        entry = str(PRIOR / child)
        if entry not in sys.path:
            sys.path.insert(0, entry)
    return PRIOR

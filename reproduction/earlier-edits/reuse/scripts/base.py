"""Inputs shared by the compiler checks and the local OpenCode experiment."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT.parent / "earlier-edits" / "client"
if not CLIENT.is_dir():
    CLIENT = ROOT.parent / "client"
sys.path.insert(0, str(CLIENT))
import fixture as f

NAMES = ("START", "GOOD", "ERROR", "EXPECT", "ALT")
SCRIPT = {name: getattr(f, name) for name in NAMES}
FORMS = ("global", "module")
LIBS = ("minimal", "default")
VERSIONS = ("7.0.2", "7.1.2", "local", "7.2.0-dev.20261217.1", "6.0.3")


def shape(form):
    """Parameterise the one-line fixture between trials, never while jobs are live."""
    assert form in FORMS
    for i, name in enumerate(NAMES):
        prefix = (
            ""
            if form == "global"
            else ("export " if i < 3 else "import { rates } from './prices'; ")
        )
        setattr(f, name, prefix + SCRIPT[name])
    f.SAFE[f.POLICY] = (f.START, f.GOOD, f.ERROR)
    f.SAFE[f.CONTRACT] = (f.EXPECT, f.ALT)
    f.ORIGINAL.update({f.POLICY: f.START, f.CONTRACT: f.EXPECT})


def inputs(lib, idx=0):
    assert lib in LIBS and idx in range(6)
    r = f.ORIGINAL.copy()
    if lib == "default":
        r[f.CONFIG] = f.DEFAULTS
    r[f.POLICY] = f.SAFE[f.POLICY][idx // 2]
    r[f.CONTRACT] = f.SAFE[f.CONTRACT][idx % 2]
    return f.validator(r)


def transitions(ver):
    if ver in VERSIONS[:2]:
        return [(a, b) for a in range(6) for b in range(6)]
    assert ver in VERSIONS
    return [(2, 4), (4, 2), (3, 5), (5, 3)]

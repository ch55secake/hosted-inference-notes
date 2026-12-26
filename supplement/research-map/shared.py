"""Load only the shared frozen host and examples alongside this supplement."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "research-slices"
sys.path.insert(1, str(PRIOR))
import cases
import work
import packet


def get(name):
    return json.loads((ROOT / name).read_text())


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False)+"\n")


def text_sha(path):
    return sha256(path.read_bytes()).hexdigest()

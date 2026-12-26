"""Retrieve the three Terra Split trajectories using the original fetcher."""

import json
import sys
from pathlib import Path

import fetch

MANIFEST = json.loads(Path(__file__).with_name("split-sources.json").read_text())


def get(directory):
    base = directory / "split_prompt"
    base.mkdir(parents=True, exist_ok=True)
    original = fetch.BASE, fetch.MANIFEST
    try:
        fetch.BASE = fetch.BASE.replace("/single_prompt/", "/split_prompt/")
        fetch.MANIFEST = MANIFEST
        for path in sorted(MANIFEST):
            fetch.retrieve(base / path)
    finally:
        fetch.BASE, fetch.MANIFEST = original


if __name__ == "__main__":
    get(Path(sys.argv[1]))

"""Retrieve only the 12 single-prompt data files. No model or repository code executed."""

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from pathlib import Path

REV = "a5ec6ad8428715a689ee62cf7cef82334773c958"
BASE = f"https://huggingface.co/datasets/JetBrains-Research/SWE-TaskFlow-SWE-Bench-Pro-Trajectories/resolve/{REV}/data/single_prompt/"
MANIFEST = json.loads(Path(__file__).with_name("sources.json").read_text())


def valid(path):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest() == MANIFEST[path.name]


def retrieve(path):
    if valid(path):
        return
    for attempt in range(5):
        tmp = path.with_suffix(".download")
        try:
            with (
                urllib.request.urlopen(BASE + path.name, timeout=150) as response,
                tmp.open("wb") as f,
            ):
                while data := response.read(2**20):
                    f.write(data)
            with tmp.open("rb") as f:
                if file_digest(f, "sha256").hexdigest() != MANIFEST[path.name]:
                    raise ValueError("checksum mismatch on " + path.name)
            tmp.replace(path)
            print("validated", path.name, flush=True)
            return
        except (OSError, ValueError):
            if attempt == 4:
                raise
            time.sleep(2**attempt)


if __name__ == "__main__":
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(
            pool.map(
                retrieve,
                [
                    target / p
                    for p in sorted(
                        MANIFEST,
                        key=lambda s: (
                            not s.startswith("luna"),
                            s.startswith("gemini"),
                            s,
                        ),
                    )
                ],
            )
        )

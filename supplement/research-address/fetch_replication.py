"""Fetch and verify the second model for the paired display experiment."""
from pathlib import Path
import sys

import fetch_model


if __name__ == "__main__":
    fetch_model.MODEL = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
    fetch_model.REV = "50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b"
    fetch_model.MANIFEST = Path(__file__).with_name("replication-model.sha256")
    fetch_model.main(Path(sys.argv[1]))

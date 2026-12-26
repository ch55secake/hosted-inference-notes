# /// script
# requires-python = ">=3.12"
# dependencies = ["tiktoken==0.14.0", "tokenizers==1.0.1"]
# ///
"""Reproduce the label list by enumerating short words in length-lexicographic order."""

import sys
from hashlib import sha256
from itertools import product
from pathlib import Path
from string import ascii_uppercase

import tiktoken
from tokenizers import Tokenizer

DIGEST = "19564a48c4f71a2a1b937cce34c737a1e662b171c5f5d7edf641a15cd896f07d"


def tags(path):
    assert sha256(path.read_bytes()).hexdigest() == DIGEST
    q = Tokenizer.from_file(str(path)).compile()
    o = tiktoken.get_encoding("o200k_base")
    for width in (2, 3):
        for chars in product(ascii_uppercase, repeat=width):
            s = "".join(chars)
            if len(q.encode(s)) == len(o.encode_ordinary(s)) == 1:
                yield s


if __name__ == "__main__":
    labels = list(tags(Path(sys.argv[1])))
    print("\n".join(labels))

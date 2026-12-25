"""Secondary interface sensitivity. Accept one Markdown fence around the array."""
import json
from pathlib import Path
import re
import sys

import score

strict = score.parse


def array_or_fence(answer):
    parsed = strict(answer)
    if parsed is not None:
        return parsed
    m = re.fullmatch(r"```(?:json)?[ \t]*\r?\n([\s\S]+?)\r?\n```", answer.strip())
    return strict(m.group(1)) if m else None


if __name__ == '__main__':
    score.parse = array_or_fence
    path = Path(sys.argv[1]) if len(sys.argv)>1 else score.HERE/'live.jsonl'
    print(json.dumps(score.stats(path),indent=2))

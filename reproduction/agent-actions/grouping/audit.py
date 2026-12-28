"""Offline visible-output audit for completed OpenCode JSONL step records.

Usage: python3 audit.py /path/to/local-o200k_base.tiktoken < events.jsonl
Install tiktoken 0.12.0 separately. This program has no download path.
One invocation accepts a single ordered JSONL stream, possibly with interleaving.
Only aggregate numbers leave the process. Tool actions are data throughout.
"""
from __future__ import annotations
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calls import (estimate, compact_estimate, encode, decode, dump, load, binary,
                   FIELDS, Unsupported, need, _object, _reject)

RANKS = '446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d'
MAX_LINE = 16 << 20
MAX_OPEN = 2048

def tokenizer(path):
    """Bind the public constructor to a verified local file. Never request a URL."""
    import base64
    import tiktoken
    from tiktoken_ext import openai_public
    from unittest.mock import patch
    need(tiktoken.__version__ == '0.12.0')
    with Path(path).open('rb') as file:
        data = file.read(5 << 20)
        need(not file.read(1))
    need(hashlib.sha256(data).hexdigest() == RANKS)
    ranks = {base64.b64decode(pair[0]): int(pair[1]) for pair in
             (line.split() for line in data.splitlines() if line)}
    need(len(ranks) == 199998)
    with patch.object(openai_public, 'load_tiktoken_bpe', return_value=ranks):
        encoding = tiktoken.Encoding(**openai_public.o200k_base())
    return lambda s: len(encoding.encode_ordinary(s))

def same(left, right):
    def canonical(rows):
        return json.dumps(rows, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return canonical(left) == canonical(right)

def score(c, events, tokens, count):
    v, r = tokens.get('output'), tokens.get('reasoning', 0)
    need(all(type(x) is int and 0 <= x <= 2**53 - 1 for x in (v,r)))
    c.update(completed_steps=1, output=v, reasoning=r)
    if not v:
        c['zero'] += 1
        return
    text = 0
    rows = []
    for kind, p in events:
        if kind == 'text':
            s = p['text']
            need(type(s) is str)
            text += count(s)
        elif kind == 'tool_use':
            state = p['state']
            if (state.get('status') != 'completed' or p.get('tool') not in FIELDS
                    or type(state.get('input')) is not dict):
                c['other_actions'] += 1
                return
            rows.append((p['tool'], state['input']))
    if not rows:
        c['no_tools'] += 1
        return
    answer = estimate(rows, count, text, r > 0)
    c.update(eligible=1, observed=v, predicted=answer, absolute_error=abs(v-answer),
             exact=int(v==answer), error_over_two=int(abs(v-answer)>2))
    if len(rows) > 1:
        c['multiple'] += 1
        try:
            packed = encode(rows)
            expanded = decode(load(binary(dump(packed))))
            need(same(rows, expanded))
        except Unsupported:
            c['fallback'] += 1
            return
        c.update(round_trips=1,
                 hypothetical_difference=answer-compact_estimate(packed, count, text, r > 0))
    else:
        c['single'] += 1

def audit(file, count):
    c = Counter()
    active = {}
    seen = set()
    while True:
        line = file.readline(MAX_LINE+1)
        if not line:
            break
        need(len(line) <= MAX_LINE)
        obj = json.loads(line.decode('utf8'), object_pairs_hook=_object, parse_constant=_reject)
        need(type(obj) is dict)
        name = obj['type']
        if name not in ('text', 'tool_use', 'step_start', 'step_finish', 'reasoning'):
            # An unknown event could carry a missing tool or text part.
            raise Unsupported()
        part = obj['part']
        key = (obj['sessionID'], part['messageID'])
        need(all(type(k) is str and k for k in key) and part.get('sessionID', key[0]) == key[0])
        if name == 'step_start':
            need(key not in active and key not in seen and len(active) < MAX_OPEN)
            active[key] = []
        else:
            need(key in active)
            if name == 'step_finish':
                score(c, active.pop(key), part['tokens'], count)
                seen.add(key)
            elif name != 'reasoning':
                # Keep only inputs and text. Large result bodies can be discarded.
                if name == 'tool_use':
                    state = part['state']
                    part = dict(tool=part.get('tool'), state={
                        'status':state.get('status'), 'input':state.get('input')})
                else:
                    part = dict(text=part['text'])
                active[key].append((name,part))
    c['unfinished'] += len(active)
    need(c['completed_steps'] + c['unfinished'] > 0)
    return c

def main():
    try:
        need(len(sys.argv)==2)
        result = audit(sys.stdin.buffer, tokenizer(sys.argv[1]))
    except (Exception,KeyboardInterrupt):
        sys.stderr.write('Cannot score. Check the ranks, tiktoken version, and JSONL event sequence.\n')
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0

if __name__ == '__main__':
    sys.exit(main())

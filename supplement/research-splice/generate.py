"""Run the repair model on prepared public questions. No grading code in this step."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import time

os.environ['HF_HUB_OFFLINE'] = '1'
from mlx_lm import load, stream_generate

SYSTEM = 'You maintain Python 3 code. Follow the requested output format exactly. Do not include explanations or Markdown.'
FORMAT = {
    'rewrite': 'Return only the complete corrected Python program. Preserve existing behavior wherever possible.',
    'range': """Return just one patch. On the first line write the inclusive range of lines to replace as start:end. Then write only the new lines with correct indentation. Do not include the line labels. For example, to change line 4 inside a loop, reply like this:
4:4
    total += value
Keep the patch small. If necessary, use a longer range to include multiple changes.""",
    'search': """Return just one SEARCH/REPLACE block. Quote an exact unique sequence of whole lines, then the new lines. Preserve indentation. For example:
\x3c<<<<<< SEARCH
    total -= value
\x3d======
    total += value
\x3e>>>>>> REPLACE
Keep the patch small. If necessary, use a longer block to include multiple changes.""",
}


def prompt(row, method):
    goal = row['goal'].strip()
    examples = row['examples']
    if row.get('entry'):
        kind = 'function'
        tests = examples
    else:
        kind = 'program (standard input and output)'
        tests = '\n'.join(f'Input:\n{x.rstrip()}\nExpected output:\n{y.rstrip()}' for x,y in examples)
    source = row['source']
    if method == 'range':
        source = '\n'.join(f'{i}|{line}' for i,line in enumerate(source.splitlines(), 1))
    body = f'Repair the Python {kind} below. Keep its interface unchanged. The fix must generalize.\n\nTask:\n{goal}\n'
    if tests:
        body += f'\nExamples:\n{tests}\n'
    body += f'\nBuggy code:\n{source.rstrip()}\n\n{FORMAT[method]}'
    return [dict(role='system', content=SYSTEM), dict(role='user',content=body)]


def digest(s):
    return sha256(s.encode()).hexdigest()


def call(model, tok, messages, cap):
    t0 = time.perf_counter_ns()
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    parts = []
    first = None
    for r in stream_generate(model,tok,text,max_tokens=cap):
        if first is None:
            first = time.perf_counter_ns()
        parts.append(r.text)
    end = time.perf_counter_ns()
    answer = ''.join(parts)
    return dict(input=r.prompt_tokens, output=r.generation_tokens, stop=r.finish_reason,
                first_ms=round((first-t0)/1e6,3), ms=round((end-t0)/1e6,3),
                prompt_sha=digest(text), answer_sha=digest(answer), text=answer)


def run(args):
    rows = [json.loads(l) for l in args.tasks.read_text().splitlines()]
    assert len({r['id'] for r in rows}) == len(rows)
    model,tok = load(str(args.model.resolve()))
    warmup = dict(goal='Print the sum of two integers on one line.',examples=[('1 2','3')],
                  source='a,b=map(int,input().split())\nprint(a-b)\n')
    for _ in range(2):
        print('Warm-up:',call(model,tok,prompt(warmup,'range'),64),flush=True)
    sequence = []
    for row in rows:
        order = args.methods.copy()
        random.Random('placement-v1:'+str(row['id'])).shuffle(order)
        sequence.extend((row,method,prompt(row,method)) for method in order)
    previous = [] if not args.log.exists() else list(map(json.loads, args.log.read_text().splitlines()))
    if previous and not args.resume:
        raise ValueError('Existing output. Use a fresh path or --resume.')
    assert len(previous) <= len(sequence)
    with args.log.open('a') as f:
        for k,(row, method, messages) in enumerate(sequence):
            if k < len(previous):
                old = previous[k]
                assert (old['id'],old['method'],old['cap']) == (row['id'],method,args.limit)
                assert old['prompt_sha'] == digest(tok.apply_chat_template(messages,tokenize=False,add_generation_prompt=True))
                assert old['answer_sha'] == digest(old['text'])
                continue
            answer = call(model, tok, messages,args.limit)
            entry = dict(id=row['id'],method=method,cap=args.limit,**answer)
            print(json.dumps(entry, separators=(',',':')),file=f,flush=True)
            if (k+1)%10==0 or k in (0,len(sequence)-1):
                print(k+1,'of',len(sequence),'answers', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('model',type=Path)
    p.add_argument('tasks',type=Path)
    p.add_argument('log',type=Path)
    p.add_argument('--methods',nargs='+',choices=list(FORMAT),default=list(FORMAT))
    p.add_argument('--limit',type=int,default=512)
    p.add_argument('--resume',action='store_true')
    run(p.parse_args())

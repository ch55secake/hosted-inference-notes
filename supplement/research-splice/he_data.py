# /// script
# requires-python = ">=3.13,<3.14"
# dependencies = ["duckdb==1.4.4"]
# ///
"""Make new HumanEvalFix task packets from paper 11's pinned inputs."""
import json
from pathlib import Path
import sys
import duckdb

root = Path(sys.argv[1])
questions = {int(t.split('/')[-1]):ins for t,ins in duckdb.read_parquet(str(root/'pack')).project('task_id,instruction').fetchall()}
rows = list(map(json.loads,(root/'he.jsonl').read_text().splitlines()))
assert len(rows) == len(questions) == 164
with (root/'tasks.jsonl').open('w') as prompts, (root/'labels.jsonl').open('w') as hidden:
    for r in sorted(rows,key=lambda r:r['id']):
        task = {key:r[key] for key in ['id','entry','source','examples']}
        task['goal'] = questions[r['id']]
        print(json.dumps(task),file=prompts)
        print(json.dumps({k:r[k] for k in ['id','entry','examples','oracle','base','extra','tests','atol']}),file=hidden)

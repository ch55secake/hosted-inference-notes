"""How much recorded serial time could early model generation possibly hide?

Use --chains with a JSON list of chains of [model_ms, preceding_wait_ms].
The optional historical replay reads only timestamps, token counts, model
match and boundary flags for the same fixed window as paper 03.
"""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sqlite3

START = 1797033600000
DAY = 86_400_000
STOP = START + 12*DAY


def load(db):
    sql = """SELECT dense_rank() OVER(ORDER BY m.session_id), m.type, m.time_created,
                    json_extract(m.data,'$.time.streamed'),
                    json_extract(m.data,'$.model.id')='gpt-6.3-astra',
                    json_extract(m.data,'$.tokens')
             FROM session_message m JOIN session_v2 s ON s.id=m.session_id
             WHERE m.time_created>=? AND m.time_created<? ORDER BY m.session_id,m.seq"""
    groups = []
    phase = None
    last_size = 0
    segment = []
    for sid,role,at,end,model,tokens in db.execute(sql,(START,STOP)):
        u = json.loads(tokens or "{}")
        size = u.get("cache",{}).get("read",0) + u.get("input",0)
        if (sid != phase or role == "compaction" or
                role == "assistant" and (not model or u and size < last_size)):
            if segment:
                groups.append(segment)
            segment = []
            first,phase,last_size = True,sid,0
        if role == "user":
            first = True
        if role == "assistant" and model and u:
            assert end >= at
            gap = 0 if first else at-last_end
            segment.append((first, end-at, gap, at))
            first,last_size,last_end = False,size,end
    if segment:
        groups.append(segment)
    return groups


def bursts(groups):
    for segment in groups:
        run = []
        for first,ms,gap,_ in segment:
            if first and run:
                yield run
                run = []
            run.append((ms,max(gap,0)))
        yield run


def duration(run, depth):
    """Keep real observations serial. Guess up to depth as-yet-unseen results.

    Each generation starts after the previous generation ends, subject to
    having at most depth unconfirmed predictions in flight. Actual work
    preceding a generation begins only after its parent commits. No speedup
    to the work itself, no parallel writes, perfect predictions, zero overhead.
    """
    commits = [0]
    finish = 0
    for i,(ms,gap) in enumerate(run,1):
        ready = commits[-1]+gap
        start = ready if not depth else max(finish,commits[max(0,i-depth)])
        finish = start+ms
        commits.append(max(ready,finish))
    return commits[-1]


def summarize(groups, split_at=None):
    runs = []
    for run in bursts(groups):
        piece = []
        for ms,gap in run:
            if split_at and gap >= split_at:
                runs.append(piece)
                gap,piece = 0,[]
            piece.append((ms,gap))
        runs.append(piece)
    return summarize_chains(runs)


def summarize_chains(runs):
    """Aggregate independent chains, each with a zero initial wait."""
    m = sum(ms for r in runs for ms,g in r)
    wait = sum(g for r in runs for ms,g in r)
    simple = sum(min(g,ms) for r in runs for ms,g in r)
    assert sum(duration(r,0) for r in runs) == m+wait
    assert all(duration(r,1) == sum(max(ms,g) for ms,g in r) for r in runs)
    # With unlimited lookahead, any model prefix and the real waits
    # subsequent to its last call form a serial path. The longest is tight.
    for r in runs:
        left,right = 0,sum(g for _,g in r)
        longest = 0
        for ms,gap in r:
            left += ms
            right -= gap
            longest = max(longest,left+right)
        assert longest == duration(r,len(r))
    out = dict(calls=sum(map(len,runs)),chains=len(runs),model_s=m/1000,wait_s=wait/1000,
               one_call_hidden_s=simple/1000,
               one_call_bound_any_subset_pct=round(100*simple/(m+simple),4))
    previous = m+wait
    for d in (1,2,4,8,16,32,None):
        total = sum(duration(r,d or len(r)) for r in runs)
        assert max(m,wait) <= total <= previous
        hidden = m+wait-total
        out[str(d) if d is not None else "unlimited"] = dict(
            seconds=total/1000, savings_pct=round(100*hidden/(m+wait),4),
            bound_excluding_arbitrary_waits_pct=round(100*hidden/(m+hidden),4))
        previous = total
    return out


def parse_chains(raw):
    if not isinstance(raw, list) or not raw:
        raise ValueError("expected a nonempty list of chains")
    for i, chain in enumerate(raw, 1):
        if not isinstance(chain, list) or not chain:
            raise ValueError(f"chain {i} must contain at least one call")
        for j, pair in enumerate(chain, 1):
            if (not isinstance(pair, list) or len(pair) != 2
                    or any(type(x) is not int or x < 0 for x in pair)):
                raise ValueError(f"chain {i}, call {j} needs two nonnegative integer durations")
        if chain[0][1]:
            raise ValueError(f"chain {i} must begin with zero wait")
    if not any(m for chain in raw for m, g in chain):
        raise ValueError("total model time must be positive")
    return raw


def historical(database):
    db = sqlite3.connect(database.resolve().as_uri()+"?mode=ro",uri=True)
    groups = load(db)
    db.close()
    assert len(groups)==309 and sum(map(len,groups))==20121
    later = [s for s in groups if s[0][3] >= START+8*DAY]
    assert len(later)==107
    results = {}
    for name,subset in (("all",groups),("last_four_days",later)):
        results[name] = {str(cut or "none"):summarize(subset,cut*1000) for cut in (0,5,30,60,300)}
        times = [(max(g,0),ms) for s in subset for first,ms,g,_ in s if not first]
        bucket = defaultdict(lambda:dict(n=0,hidden_ms=0))
        for gap,ms in times:
            key = next((k for k in (1,5,10,60,300) if gap < 1000*k),"rest")
            row = bucket[str(key)]
            row["n"] += 1
            row["hidden_ms"] += min(gap,ms)
        results[name]["bins_upper_exclusive_s"] = bucket
        results[name]["negative_gaps"] = sum(g<0 for s in subset for _,_,g,_ in s)
        print(name,results[name]["none"],results[name]["60"])
    here = Path(__file__).with_name("overlap.json")
    here.write_text(json.dumps(results,indent=2,sort_keys=True)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("database", type=Path, nargs="?", help="original session database")
    source.add_argument("--chains", type=argparse.FileType("r"), help="timing JSON file or - for stdin")
    args = parser.parse_args()
    if args.chains:
        try:
            chains = parse_chains(json.load(args.chains))
        except ValueError as exc:
            parser.error(str(exc))
        print(json.dumps(summarize_chains(chains), indent=2))
    else:
        historical(args.database)

"""Stress test the apparent advantage of switching when a cache expires.

All policies use only information known by arrival. Even an abandoned segment
buys its full configured tail of pings unless marked as a sensitivity case.
"""
from collections import Counter
import json
from math import floor
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).parent


def run(groups, mode, budget, *, ttl=300, abandoned=True, spill=0, grace=0, threshold=0):
    count = Counter()
    preceding = []
    for g in groups:
        fable = mode != 'opus' and g[0]['s'] >= threshold
        if threshold < 0:
            fable = g[0]['s'] <= -threshold
        edited = False
        cost = base = 0
        for i,x in enumerate(g):
            s = x['s']
            prev = g[i-1]['s'] if i else 0
            gap = max(0,g[i-1]['ms']/1000+x['gap']) if i else 0
            n = min(budget, floor(gap/270)) if i else 0
            hot = i and gap-270*n < ttl+grace
            # Each refresh replays the previous input only. A missed refresh
            # costs a full write; assume it then makes the prefix hot again.
            old_write = (10 if fable else 5) * (1.6 if ttl==3600 else 1)
            ping = n*prev*(.2+spill*(old_write-.2))
            count['ping_calls'] += n
            count['ping_usd'] += ping/1e6
            change = i and fable and (
                mode=='cold' and not hot or
                mode=='post' and edited and not hot or
                mode=='after' and edited or
                mode=='launch' and x['new'] and not hot or
                mode=='size' and not hot and s>=65536)
            if change:
                preceding.append(sum(v['reason'] for v in g[:i]))
                count['new_turn'] += int(x['new'])
                fable = False
                count['switches'] += 1
                count['hot_switches'] += int(bool(hot))
                hot = False
            hit = prev if hot else 0
            w = (10 if fable else 5) * (1.6 if ttl==3600 else 1)
            cost += ping + hit*.2 + (s-hit)*w + x['o']*(40 if fable else 20)
            base += x['o']
            count['f_output'] += x['o']*fable
            count['f_reason'] += x['reason']*fable
            count['all_reason'] += x['reason']
            count['f_calls'] += int(fable)
            count['f_patches'] += int(fable and x['patch'])
            count['patches'] += int(x['patch'])
            count['calls'] += 1
            edited |= x['patch']
        if abandoned:
            tail = g[-1]['s']*budget*(.2+spill*(w-.2))
            cost += tail
            count['ping_calls'] += budget
            count['ping_usd'] += tail/1e6
            count['tail_usd'] += tail/1e6
        count['usd'] += cost/1e6
        count['output'] += base
    return dict(usd=round(count['usd'],4), pings=count['ping_calls'],
                ping_usd=round(count['ping_usd'],4), tail_usd=round(count['tail_usd'],4),
                 switched=count['switches'], hot=count['hot_switches'],
                 new_turn=count['new_turn'],none_before=preceding.count(0),
                 median_before=median(preceding) if preceding else None,
                generation=round(count['f_output']/count['output'],6),
                reasoning=round(count['f_reason']/count['all_reason'],6),
                edits=round(count['f_patches']/count['patches'],6),
                calls=round(count['f_calls']/count['calls'],6))


def grid(groups, **kw):
    out = {}
    for mode in ['opus','fable','after','post','cold','size','launch']:
        out[mode] = {str(n):run(groups, mode, n, **kw) for n in [0,1,2,3,4,5,6,8,10,12,16]}
        out[mode]['1h'] = run(groups, mode, 0, ttl=3600, **kw)
    return out


def main():
    sample = [g for _,g,_ in json.loads(Path(sys.argv[1]).read_text())]
    early = [g for g in sample if g[0]['day']<8]
    late = [g for g in sample if g[0]['day']>=8]
    results = {'all':grid(sample), 'train':grid(early), 'test':grid(late),
               'known_end':grid(sample,abandoned=False), 'miss1':grid(sample,spill=.01),
               'linger':grid(sample,grace=60)}
    for k, t in results.items():
        for m in ['opus','fable','after','post','cold','size','launch']:
            n = min(t[m],key=lambda n:t[m][n]['usd'])
            print(k,m,n,t[m][n]['usd'],t[m][n]['generation'],t[m][n]['reasoning'])
    train = results['train']['fable']
    n = int(min((k for k in train if k!='1h'), key=lambda k:train[k]['usd']))
    for name, g in [('train',early),('test',late),('all',sample)]:
        results[name]['whole'] = {str(m):run(g,'fable',n,threshold=m) | {'budget':n}
                                 for m in [v*sign for v in (4096,8192,16384,32768,65536,131072)
                                           for sign in (1,-1)]}
    for mode, key in [('fable','F'),('opus','O'),('post','FO-expiry'),('after','FO-edit')]:
        table = json.loads((HERE/'ladder.json').read_text())
        assert abs(results['all'][mode]['0']['usd'] - table['ideal'][key]['usd']) < .001
    (HERE/'leases.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__ == '__main__':
    main()

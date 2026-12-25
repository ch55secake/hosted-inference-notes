# /// script
# requires-python = ">=3.11"
# dependencies = ["tiktoken==0.14.0"]
# ///
"""One-call alternatives, with a strict line-survival test for compact views."""
import argparse
import ast
import json
from pathlib import Path
import re
import warnings

from windows import Index, load, references, hit, HERE


def strip(lines):
    """Keep line offsets. Blank comments, docstring-only lines and whitespace.

    A display projection only: not intended for execution or semantic equivalence.
    If parsing fails, retain the source in full.
    """
    text='\n'.join(lines)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            tree=ast.parse(text)
    except (SyntaxError,ValueError):
        return lines
    out=list(lines)
    literal=set()
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and isinstance(node.value,(str,bytes)):
            literal.update(range(node.lineno-1,node.end_lineno))
        if not isinstance(node,(ast.Module,ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) or not node.body:
            continue
        doc=node.body[0]
        if isinstance(doc,ast.Expr) and isinstance(doc.value,ast.Constant) and isinstance(doc.value.value,str):
            start=doc.lineno-1
            end=doc.end_lineno
            if not lines[start].encode()[:doc.col_offset].strip() and not lines[end-1].encode()[doc.end_col_offset:].strip():
                out[start:end]=['']*(end-start)
    for i,s in enumerate(out):
        if i not in literal and (not s.strip() or s.lstrip().startswith('#')):
            out[i]=''
    return out


def implementation(path):
    parts=path.lower().split('/')
    return not (set(parts[:-1])&{'test','tests','testsuite','examples','docs','benchmarks'}
                or re.search('^test_|_(?:test|tests)\\.py$',parts[-1]))


class Narrow(Index):
    def __init__(self,src):
        self.src={p:strip(lines) for p,lines in src.items()}
        self.weights={}

    def choose(self,rank,cap,filter_paths=True):
        ranking=[b for b in rank if not filter_paths or implementation(b[0])]
        return self.pack(self.units(ranking,'mixed',cap),cap)


def evaluate(cache):
    rows=[]
    data={r['index']:r for r in json.loads((HERE/'outcomes.json').read_text())}
    repos,questions=load(cache)
    for name,(rev,src) in repos.items():
        idx=Index(src)
        slim=Narrow(src)
        for i,q in enumerate(questions):
            if q['ctx_id']!=name or i not in data:
                continue
            assert rev==q['meta']['commit_id']
            refs=references(src,q['gold'])
            rank=idx.rank(q['question'])
            implementation_only=[b for b in rank if implementation(b[0])]
            survived={(p,n) for p,n in refs if slim.src[p][n-1]==src[p][n-1] and src[p][n-1].strip()}
            for k in (4,8,16,32,64):
                cap=k*1024
                order=idx.units(rank,'mixed',cap)
                first,prefix,extra=idx.views(order,cap,.5)
                a=hit(refs,first)==refs
                b=bool(extra) and hit(refs,prefix+extra)==refs
                measurements={}
                def add(arm,view,renderer=idx):
                    valid=survived if renderer is slim else refs
                    ok=hit(valid,view)==refs
                    measurements[arm]=[int(ok),sum(map(renderer.cost,view))]
                add('first',first)
                add('second',prefix+extra if extra else [])
                add('union',first+extra)
                add('long',idx.pack(idx.units(rank,'mixed',cap*3//2),cap*3//2))
                add('runtime',idx.pack(idx.units(implementation_only,'mixed',cap),cap))
                add('strip',slim.choose(rank,cap,False),slim)
                add('compact',slim.choose(rank,cap),slim)
                # A single unmodified view with precisely the combined
                # source allowance of the raw and compact alternatives.
                combined=measurements['first'][1]+measurements['compact'][1]
                add('matched',idx.pack(idx.units(rank,'mixed',combined),combined))
                pair_row=data[i]['arms'][f'mixed-{k}-50']
                assert int(a or b)==pair_row['pair'] and int(a)==pair_row['first']
                assert measurements['union']==[pair_row['joint'],pair_row['unique_tokens']]
                measurements['overlap']=[int(a or b),pair_row['unique_tokens']+pair_row['repeated_tokens']]
                rows.append(dict(index=i,repo=name,k=k,common=pair_row['repeated_tokens'],
                                 arms=measurements))
    assert len(rows)==550
    for k in (4,8,16,32,64):
        group=[r for r in rows if r['k']==k]
        print(k,'first only/second only/both/neither:',
              [sum([r['arms']['first'][0],r['arms']['second'][0]]==v for r in group)
               for v in ([1,0],[0,1],[1,1],[0,0])])
        for arm in group[0]['arms']:
            values=[r['arms'][arm] for r in group]
            print(' ',arm,sum(v[0] for v in values),sum(v[1] for v in values),
                  'vs overlap +',sum(r['arms'][arm][0]>r['arms']['overlap'][0] for r in group),
                  '-',sum(r['arms'][arm][0]<r['arms']['overlap'][0] for r in group))
    (HERE/'narrow.json').write_text(json.dumps(rows,separators=(',',':'))+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path)
    evaluate(parser.parse_args().cache)

"""Choose public source snapshots and directly check the two required addresses."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import ast
import json
import re
import sys
from urllib.parse import quote
from urllib.request import urlopen
import warnings

HERE=Path(__file__).resolve().parent
COUNT=96
RANDOM='editor-replay-20261225-1/'
EXCLUDE=re.compile(r'(?i)(crypt|hashlib|password|cipher|malware|intrusion|exploit|authentication|private.key|keyring|'
                   r'phish|pentest|security|virus|pathogen|payload|penetration|decompil|binwalk|salmonella|'
                   r'subprocess\.(?:run|call|Popen)|\b(?:rsa|ecdsa|encrypt|decrypt|ssh|jwt|auth|AES|tls)\b|<\|)')


def rank(s):
    return sha256((RANDOM+s).encode()).hexdigest()


def read(path):
    # The SDK opens text in universal newline mode.
    return path.read_text(encoding='utf-8')


def targets(source, key):
    if not (16000<len(source)<=500_000) or EXCLUDE.search(source):
        return None
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        try:
            parsed=ast.parse(source)
        except (SyntaxError,ValueError,RecursionError):
            return None
    funcs=[node for node in ast.walk(parsed) if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))]
    names=Counter(n.name for n in funcs)
    # Require the complete declaration and first substantive statement
    # (including any compound suite) in the same preserved fragment.
    head=source.count('\n',0,7875)
    tail=source.count('\n',0,len(source)-7875)+2
    opts=[[],[]]
    for node in funcs:
        if names[node.name]!=1 or not re.fullmatch('[A-Za-z][A-Za-z_0-9]*',node.name):
            continue
        body=node.body
        if ast.get_docstring(node,clean=False) is not None:
            body=body[1:]
        if not body or isinstance(body[0],(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            continue
        stmt=body[0]
        if stmt.lineno==node.lineno:
            continue
        if stmt.end_lineno<=head:
            side=0
        elif node.lineno>=tail:
            side=1
        else:
            continue
        opts[side].append((node.name,node.lineno,stmt.lineno,side))
    if not all(opts):
        return None
    subs=[min(o,key=lambda r:rank(key+'/'+r[0])) for o in opts]
    return sorted(subs,key=lambda r:rank(r[0]+'/'+key))


def url(row):
    return 'https://raw.githubusercontent.com/{}/{}/{}'.format(row['repo'],row['base'],quote(row['path']))


def select(root):
    records=[json.loads(x) for x in (root/'matches-all.jsonl').read_text().splitlines()]
    held=[r for r in records if r['split']=='test']
    candidates={}
    valid=0
    for r in sorted(held,key=lambda r:rank(r['issue'])):
        k=r['key']
        if not r['path'].endswith('.py') or EXCLUDE.search(r['path']+' '+r['repo']):
            continue
        path=root/'source'/k
        src=read(path)
        probes=targets(src,k)
        if not probes:
            continue
        valid+=1
        rec={a:r[a] for a in ['issue','repo','base','path','key']}
        assert sha256(url(r).encode()).hexdigest()==k
        rec.update(sha256=sha256(path.read_bytes()).hexdigest(),targets=probes)
        candidates.setdefault(r['repo'].lower(),rec)
    selected=sorted(candidates.values(),key=lambda r:rank(r['repo'].lower()))[:COUNT]
    assert len(selected)==COUNT
    info=dict(ledger=len(records),held=len(held),eligible=valid,repos=len(candidates),selected=len(selected))
    print(info)
    out=HERE/'files.json'
    if out.exists():
        raise FileExistsError(out)
    out.write_text(json.dumps(dict(info=info,files=selected),indent=2)+'\n')


def fetch(root):
    dest=root/'source'
    dest.mkdir(parents=True,exist_ok=True)
    for row in json.loads((HERE/'files.json').read_text())['files']:
        link=url(row)
        assert sha256(link.encode()).hexdigest()==row['key']
        path=dest/row['key']
        if not path.exists():
            data=urlopen(link,timeout=45).read(10*1024*1024+1)
            if sha256(data).hexdigest()!=row['sha256']:
                raise ValueError('Source changed')
            path.write_bytes(data)
        assert sha256(path.read_bytes()).hexdigest()==row['sha256']
        assert [list(x) for x in targets(read(path),row['key'])]==row['targets']
    print('All files and targets verified')


if __name__=='__main__':
    {'select':select,'fetch':fetch}[sys.argv[1]](Path(sys.argv[2]))

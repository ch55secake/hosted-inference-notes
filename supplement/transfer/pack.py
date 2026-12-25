# /// script
# requires-python = ">=3.11"
# dependencies = ["tiktoken==0.14.0"]
# ///
"""Reconstruct the eight >100k reviews and optionally export one blind fixture."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'canopy-next'))
from harvest import URL, BINARY, fetch, length, table


def payloads(meta,pool):
    url = meta['fork_pr_url']
    diff = fetch(url+'.diff').decode(errors='replace')
    base = url.replace('github.com','raw.githubusercontent.com').replace('/pull/','/refs/pull/')+'/head/'
    def read(part):
        p = part.splitlines()[0].split(' b/',1)[1]
        source = ''
        if not re.search(r'(?m)^deleted file mode|^[-+]Subproject commit ',part) and not p.lower().endswith(BINARY):
            blob = fetch(base+quote(p))
            oid = re.search(r'(?m)^index [a-f0-9]+\.\.([a-f0-9]+)',part)
            if oid:
                assert sha1(b'blob %d\0'%len(blob)+blob).hexdigest().startswith(oid[1])
            source = blob.decode(errors='replace')
        return p,('diff --git '+part)[:40000],source
    parts = list(pool.map(read,re.split('(?m)^diff --git ',diff)[1:]))
    remaining = 500000
    selected = set()
    for p,_,text in sorted(parts,key=lambda x:len(x[2])):
        if 0<len(text)<=min(60000,remaining):
            remaining -= len(text)
            selected.add(p)
    return [(p,d,s if p in selected else '') for p,d,s in parts]


def fused(d,s):
    """An equivalent whole-file diff, or the conservative full+patch fallback.

    Copy the exact preamble and all edit lines. Fill holes between unified
    hunks from the post-image. Check that the resulting plus and context lines
    project back onto every source line, in order, before using its size.
    """
    hunk = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@')
    src = s.split('\n')
    if src[-1]=='':
        src.pop()
    lines = d.split('\n')
    if lines[-1]=='':
        lines.pop()
    out = []
    head = []
    end = None
    for line in lines:
        if m:=hunk.match(line):
            if end is not None and len(head)!=end:
                return
            if end is None:
                out.append('@@ full file, old and new start at 1 @@')
            n = int(m[2] or '1')
            a = int(m[1])-(n>0)
            if not len(head)<=a<=len(src):
                return
            out.extend(' '+v for v in src[len(head):a])
            head.extend(src[len(head):a])
            end = a+n
            continue
        out.append(line)
        if end is not None and line.startswith((' ','+')):
            head.append(line[1:])
    if end is None or len(head)!=end or head!=src[:end]:
        return
    out.extend(' '+v for v in src[end:])
    # Check exact line content (no assertion about newline-at-EOF metadata).
    marker = out.index('@@ full file, old and new start at 1 @@')
    assert [v[1:] for v in out[marker+1:] if v.startswith((' ','+'))]==src
    return '\n'.join(out)


def sizes(p,d,s):
    if not s:
        return [length(d)+16,0,0,0,0,0]
    lines = s.split('\n')
    width = len(str(len(lines)))
    numbered = '\n'.join(f'{i:>{width}} | {v}' for i,v in enumerate(lines,1))
    sparse = '\n'.join((f'{i} | ' if i%20==1 else '')+v for i,v in enumerate(lines,1))
    full = fused(d,s)
    return [length(d)+16,*[length(p)+8+length(v) for v in (numbered,sparse,s)],
            length(full)+16 if full else 0,len(lines)]


def split(sizes,n):
    parts = [[] for _ in range(n)]
    for i in sorted(range(len(sizes)),key=lambda i:-sizes[i]):
        dest = min(parts,key=lambda v:sum(sizes[j] for j in v))
        dest.append(i)
    return [sorted(v) for v in parts]


def fixture(parts,blocks,directory):
    directory.mkdir(parents=True,exist_ok=True)
    (directory/'changes.diff').write_text(''.join(d for _,d,_ in parts))
    for i,(p,_,s) in enumerate(parts):
        assert s and len(s.splitlines())<2000
        (directory/f'{i}.txt').write_text(s)
    (directory/'paths.txt').write_text(''.join(f'{i}.txt = {p}\n' for i,(p,_,_) in enumerate(parts)))
    print('case',blocks,[len(s.splitlines()) for _,_,s in parts])


def main():
    meta = {m['id']:m for m in json.loads(fetch(URL+'data/sets/full.json'))}
    runs = [r for r in table('runs') if r['model']=='claude-haiku-5.5' and r['tier']=='low']
    assert len(runs)==150 and all(r['status']=='ok' and r['calls']=='1' for r in runs)
    small = [r for r in runs if int(r['prompt_tokens'])<=100000]
    result = dict(small_usd=sum(float(r['cost_uncached']) for r in small)/3,
                  small=len(small)//3,large=[])
    large = sorted({r['pr'] for r in runs if r not in small})
    assert len(large)==8 and len(small)==126
    with ThreadPoolExecutor(5) as pool:
        for pr in large:
            parts = payloads(meta[pr],pool)
            cells = [r for r in runs if r['pr']==pr]
            seq = [sizes(*part) for part in parts]
            n, = {int(r['prompt_tokens']) for r in cells}
            outputs = [int(r['output']) for r in cells]
            total = sum(float(r['cost_uncached']) for r in cells)/3
            assert abs(total-(n*.5+sum(outputs)/3*2.5)/1e6)<.00001
            row = dict(pr=pr,input=n,output=outputs,cost=total,parts=seq)
            result['large'].append(row)
            blocks = split([v[1] for v in seq],3)
            print(pr,n,len(seq),sum(v[1] for v in seq),sum(v[3] for v in seq),
                  sum(bool(v[4]) for v in seq),sum(v[4] or (v[0]+v[3]) for v in seq))
            if pr=='cal.com__7232' and len(sys.argv)>1:
                fixture(parts,blocks,Path(sys.argv[1]))
    (HERE/'pack.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()

"""Data-only action arrays for two other clients. All field values are retained."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from calls import need,dump,binary,load,Unsupported,MAX_CALLS,LIMIT,representation
from collections import Counter

ANTHROPIC={
 'Bash':('b','command','description','timeout','run_in_background'),
 'Read':('r','file_path','offset','limit','pages'),
 'Edit':('e','file_path','old_string','new_string','replace_all'),
 'Write':('w','file_path','content')}
CODEX={
 'exec_command':('e','cmd','yield_time_ms','workdir','max_output_tokens','tty','login','shell','sandbox_permissions','justification','prefix_rule'),
 'write_stdin':('w','session_id','chars','yield_time_ms','max_output_tokens'),
 'view_image':('v','path')}
def encode_other(rows,cl):
    spec=ANTHROPIC if cl else CODEX
    need(2<=len(rows)<=MAX_CALLS)
    a=[]
    for key,d in rows:
        need(type(key)is str and key in spec and type(d)is dict)
        tag,*fields=spec[key]
        need(fields[0]in d and d.keys()<=set(fields) and all(type(v)in (str,int,bool) for v in d.values()))
        z=[tag]+[d.get(k)for k in fields]
        while z[-1]is None:z.pop()
        a.append(z)
    need(len(binary(dump(rows)))<=LIMIT)
    return {'q':a}

def decode_other(doc,cl):
    spec=ANTHROPIC if cl else CODEX
    inverse={v[0]:(k,v[1:]) for k,v in spec.items()}
    need(type(doc)is dict and type(doc.get('q'))is list and set(doc)=={'q'})
    rows=[]
    for v in doc['q']:
        need(type(v)is list and v and type(v[0])is str and v[0]in inverse)
        key,fields=inverse[v[0]]
        rows.append((key,{k:x for k,x in zip(fields,v[1:])if x is not None}))
    need(dump(encode_other(rows,cl))==dump(doc))
    return rows

def typed(rows):
    return [(key,[(k,type(v),v)for k,v in sorted(obj.items())])for key,obj in rows]

def score(rows,cl,count):
    raw=sum(count(dump(x))for _,x in rows)
    base=sum(len(binary(dump(x)))for _,x in rows)
    c=Counter(all_tokens=raw,all_bytes=base)
    if len(rows)<2:return c
    c.update(multi=1,multi_calls=len(rows),excess=len(rows)-1,multi_tokens=raw,multi_bytes=base)
    try:
        alt=encode_other(rows,cl)
        buf=binary(dump(alt));back=decode_other(load(buf),cl)
    except Unsupported:c.update(fallback=1);return c
    assert typed(back)==typed(rows)
    named={'calls':[{'tool':k,'parameters':v}for k,v in rows]}
    wrapped=representation(rows)
    need(len(buf)<=LIMIT)
    c.update(supported=1,supported_calls=len(rows),supported_excess=len(rows)-1,
             arg_tokens=raw,arg_bytes=base)
    for label,a in [('new',alt),('named',named),('wrapped',wrapped)]:
        s=dump(a);c[label+'_tokens']=count(s);c[label+'_bytes']=len(binary(s))
    for label in ('arg','named','wrapped'):
        c[label+'_delta']=c[label+'_tokens']-c['new_tokens']
        c[label+'_delta_bytes']=c[label+'_bytes']-c['new_bytes']
        c[label+'_negative']=c[label+'_delta']<0
    return c

def controls():
    from itertools import product
    z=Counter()
    for cl,spec in [(False,CODEX),(True,ANTHROPIC)]:
        for k,(_,first,*rest) in spec.items():
            for combo in product([0,1],repeat=len(rest)):
                obj={first:'literal one\nline two'}
                for j,(flag,field)in enumerate(zip(combo,rest)):
                    if flag:obj[field]=['',False,10][j%3]
                r=[(k,obj),(k,{first:1})]
                assert typed(r)==typed(decode_other(encode_other(r,cl),cl))
                z['paired']+=1
            for obj in [{first:None},{first:['value']},{first:'a','extra':False},{}]:
                try:encode_other([(k,obj)]*2,cl)
                except Unsupported:z['declined']+=1
                else:raise AssertionError()
    return z
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(controls(),sort_keys=True))

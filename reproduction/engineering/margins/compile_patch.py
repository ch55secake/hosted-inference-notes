"""Read-only bounded positional-to-exact compiler. Writes only a JSON result on stdout.

The caller must supply a trusted original snapshot digest. Successful output contains
source excerpts and proposed changes. This program never opens a supplied file label.
"""
import hashlib,json,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'advisor')]
import core,budgets,advisor as guard

def require(value,why='invalid_input'):
    if not value:raise guard.Abstain(why)
def digest(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()
def unique(pairs):
    obj={}
    for k,v in pairs:
        require(k not in obj)
        obj[k]=v
    return obj
def parse_int(s):
    require(len(s)<=9)
    return int(s)
def unpack(data):
    require(len(data)<=guard.MAX_INPUT,'size_limit')
    obj=json.loads(data.decode('utf-8'),object_pairs_hook=unique,parse_int=parse_int,
                   parse_constant=lambda _:require(False),parse_float=lambda _:require(False))
    fields={'path','source','source_sha256','edits'}
    require(type(obj)is dict and set(obj)in (fields,fields|{'cap'}))
    label=obj['path'];text=obj['source'];pin=obj['source_sha256'];ls=obj['edits'];cap=obj.get('cap',8)
    require(all(type(x)is str for x in (label,text,pin)))
    require(0<len(label)<=guard.MAX_LABEL and all(guard.COMPONENT.fullmatch(x)for x in label.split('/')),'unsupported_label')
    require(re.fullmatch('[a-f0-9]{64}',pin),'invalid_digest')
    require(pin==digest(text),'snapshot_mismatch')
    require(not guard.FORBIDDEN.search(text)and (not text or text.endswith('\n')),'unsupported_text')
    rows=guard.split_rows(text,guard.MAX_SOURCE_ROWS)
    require(type(cap)is int and 0<=cap<=16,'invalid_cap')
    require(type(ls)is list and 0<len(ls)<=512,'invalid_edits')
    edits=[];last=-1;end=0
    for v in ls:
        require(type(v)is dict and set(v)=={'start','delete','lines'},'invalid_edits')
        i,m,w=v['start'],v['delete'],v['lines']
        require(type(i)is type(m)is int and i>last and end<=i<=i+m<=len(rows),'invalid_range')
        require(type(w)is list and len(w)<=guard.MAX_PATCH_ROWS and (m or w),'invalid_edits')
        for row in w:
            require(type(row)is str and '\n'not in row and not guard.FORBIDDEN.search(row),'unsupported_text')
            require(len(row.encode('utf-8'))<guard.MAX_ROW_BYTES,'size_limit')
        require(tuple(w)!=rows[i:i+m],'no_change')
        edits.append((i,m,tuple(w)))
        last=i;end=i+m
    return label,text,rows,edits,cap

def build(data):
    label,text,rows,edits,cap=unpack(data)
    # Direct splice from the trusted coordinates defines the only acceptable output.
    expected=[];cursor=0
    for i,m,w in edits:
        expected.extend(rows[cursor:i]);expected.extend(w);cursor=i+m
    expected.extend(rows[cursor:])
    require(tuple(expected)!=rows,'no_change')
    blocks=core.group(rows,edits)
    require(len(blocks)<=guard.MAX_HUNKS,'size_limit')
    result=core.optimize(rows,blocks,cap=cap)
    require(result is not None,'no_unique_layout')
    patch=core.serialize(rows,blocks,result.padding,label)
    # Cross-check the actual wire bytes rather than the pre-serialization plan.
    if not budgets.fits(label,text,patch,guard):
        try:result=budgets.constrained(label,text,rows,blocks,cap,guard)
        except budgets.SearchLimit:raise guard.Abstain('search_limit')
        require(result is not None,'size_limit')
        patch=core.serialize(rows,blocks,result.padding,label)
        require(budgets.fits(label,text,patch,guard),'check_failed')
    response=guard.examine(text,patch,label)
    require(response=={'status':'unique_result','body_starts_unique':True},'check_failed')
    parts=guard.parse(patch,label)
    left,right=guard.limits(rows,parts)
    require(left==right==[block.start-b for block,(b,a)in zip(blocks,result.padding,strict=True)],'check_failed')
    cursor=0;actual=[]
    for j,part in zip(left,parts,strict=True):
        require(cursor<=j and rows[j:j+len(part.old)]==part.old,'check_failed')
        actual.extend(rows[cursor:j]);actual.extend(part.new);cursor=j+len(part.old)
    actual.extend(rows[cursor:])
    require(actual==expected,'check_failed')
    return {'status':'compiled','patch':patch,'source_sha256':digest(text),
            'result_sha256':digest(''.join(row+'\n'for row in actual)),
            'patch_bytes':len(patch.encode()),'groups':len(parts),'context_rows':result.length,
            'context_bytes':result.price}
def compile_data(data):
    try:return build(data)
    except guard.Abstain as e:return {'status':'abstain','reason':e.args[0]}
    except (ValueError,UnicodeError,RecursionError):return {'status':'abstain','reason':'invalid_input'}
    except Exception:return {'status':'abstain','reason':'internal_error'}
def main():
    if len(sys.argv)!=1:out={'status':'abstain','reason':'arguments'}
    else:
        try:out=compile_data(sys.stdin.buffer.read(guard.MAX_INPUT+1))
        except OSError:out={'status':'abstain','reason':'input_error'}
    print(json.dumps(out,ensure_ascii=True,separators=(',',':')))
    return 0 if out['status']=='compiled'else 2
if __name__=='__main__':raise SystemExit(main())

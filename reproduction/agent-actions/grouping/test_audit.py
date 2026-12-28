"""No downloads. Pass a pinned local ranks path to include real token lengths."""
from pathlib import Path
import io,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import audit,tokenizer,same,Unsupported
from calls import dump,estimate,encode,compact_estimate

def rec(key,kind,**attrs):
    return dict(type=kind,sessionID="demo",part=dict(sessionID="demo",messageID=key,**attrs))
def tool(key,action,d,status="completed"):
    return rec(key,"tool_use",tool=action,state=dict(input=d,output="Result excluded from counts.",status=status))
def close(key,v,r=0):
    return rec(key,"step_finish",tokens=dict(output=v,reasoning=r))
def show(records):
    return (''.join(dump(r)+'\n' for r in records)).encode()
def stream(rows):
    return io.BytesIO(show(rows))
def fixture():
    return [rec("one","step_start"),tool("one","read",dict(path="src/a.go",offset=2,limit=5)),
            tool("one","read",dict(path="src/b.go")),close("one",58),
            rec("two","step_start"),tool("two","read",dict(path="src/a.go",offset=2,limit=5)),
            close("two",27)]
def suite(path=None):
    base=fixture()
    assert (Path(__file__).resolve().parent/"example.jsonl").read_bytes()==show(base)
    if path:
        count=tokenizer(path)
        z=audit(stream(base),count)
        assert z['observed']==z['predicted']==85 and z['exact']==2 and z['hypothetical_difference']==29
    else:
        count=len
    rows=[('read',dict(path='src/a.go',offset=2,limit=5)),('read',dict(path='src/b.go'))]
    records=base[:3]+[rec('trial','step_start'),rec("one","reasoning",text="ignored"),
        rec("one","text",text="Yes"),close("one",estimate(rows,count,count("Yes"),True),5),
        tool("trial","grep",dict(pattern="with")),close("trial",estimate([("grep",dict(pattern="with"))],count)),
        rec("no","step_start"),tool("no","read",dict(path="a"),"error"),close("no",10),
        rec("none","step_start"),close("none",0),rec("answer","step_start"),close("answer",5),
        rec("other","step_start"),tool("other","other",{}),close("other",11),
        rec("end","step_start")]
    stats=audit(stream(records),count)
    assert stats['completed_steps']==6 and stats['exact']==stats['eligible']==2
    assert stats['unfinished']==1 and stats['other_actions']==2 and stats['no_tools']==1 and stats['zero']==1
    assert stats['round_trips']==1 and stats['absolute_error']==0
    assert stats['hypothetical_difference']==estimate(rows,count)-compact_estimate(encode(rows),count)
    assert not same([('read',{'offset':True})],[('read',{'offset':1})])
    invalid=[b'',b'null\n',b'{"a":3,"a":3}\n',b'not json\n',b'\xff',show(base+base),
             show(base[1:]),show([rec('a','step_start'),close('a',-1)]),show([rec('a','other')]),
             show([rec('a','step_start'),close('a',1,True)]),show([rec('a','step_start')]*2)]
    for line in invalid:
        try:audit(io.BytesIO(line),count)
        except (ValueError,KeyError):continue
        raise AssertionError()
    return dict(malformed=len(invalid),interleaved=True,local_tokenizer=bool(path))

if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(sys.argv[1] if len(sys.argv)==2 else None),sort_keys=True))

"""Fixed arithmetic, stream guards, counter cancellation and unsupported domains."""
from pathlib import Path
from copy import deepcopy
import io,json,random,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forecast import Counts,Forecast,compare,compare_rule,cli,bulletin,tokenizer,fresh_guess
from test_audit import stream,show,rec,tool
def finish(k,f,c,v,r=0,w=0):
    return rec(k,"step_finish",tokens=dict(input=f,cache=dict(read=c,write=w),output=v,reasoning=r))
def fixture():
    first=tool("one","read",dict(path="example.txt"))
    search=tool("one","grep",dict(pattern="value"))
    first['part']['state']['output']='a'
    search['part']['state']['output']='b'
    return [rec("one","step_start"),first,search,finish("one",1000,0,33,7),
            rec("two","step_start"),rec("two","text",text="Complete."),finish("two",64,997,3)]
def test(path=None):
    base=fixture()
    assert (Path(__file__).resolve().parent/'forecast-example.jsonl').read_bytes()==show(base)
    count=tokenizer(path)if path else len
    alerts=[];z=cli(stream(base),count,alerts.append)
    want=dict(next_prompt=1061,increment=61,results=2,previous_generation=40,framing=19,standard_fresh=64,conditional_fresh=64)
    assert alerts==[want] and z['forecasts']==z['checked']==z['growth_exact']==z['conditional_exact']==z['standard_exact']==1
    assert z['completed_steps']==2 and not z['unfinished']
    assert cli(stream(base[:-1]),count)['unfinished']==1
    assert cli(stream(base[:4]),count)['checked']==0
    # The same fresh count can coexist with a wrong total and cache read.
    z=cli(stream(base[:-1]+[finish('two',64,912,3)]),count)
    assert z['growth_absolute']==85 and z['standard_exact']==1 and z['standard_absolute']==0
    for pos,key,val in [(1,'status','error'),(2,'status','pending'),(1,'output',None)]:
        a=deepcopy(base);a[pos]['part']['state'][key]=val
        assert cli(stream(a),count)['forecasts']==0
    for replacement in [finish('one',0,0,1),finish('one',1,1,0),finish('one',1,1,1,0,1)]:
        assert cli(stream(base[:3]+[replacement]+base[4:]),count)['forecasts']==0
    assert cli(stream(base[:1]+[tool('one','other',{})]+base[2:]),count)['checked']==0
    broken=[b'',b'null\n',b'{"a":3,"a":3}\n',b'not json\n',b'\xff',show(base+base),show(base[1:]),
            show(base[:1]+base[4:]),show([rec('one','step_start'),rec('one','unknown')]),
            show(base[:3]+[finish('one',False,0,1)]),show(base[:3]+[finish('one',1,0,-1)]),
            show(base).replace(b'"demo"',b'"different"',1),
            show(base).replace(b'"a"',b'"\\ud800"',1),
            show(base).replace(b'"cache":{',b'"cache":false,"unused":{',1)]
    for raw in broken:
        try:cli(io.BytesIO(raw),count)
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError('invalid stream accepted')
    q=Forecast(Counts(100,128,250,4),1,0,1000)
    assert fresh_guess(q,'simple')==1267 and fresh_guess(q,'split')==1236
    assert fresh_guess(q,'two')==1267 and fresh_guess(q,'two',q.previous)==1236
    rng=random.Random(4689)
    for _ in range(10000):
        calls=rng.randint(1,40)
        a=Counts(rng.randint(1,5000),rng.randint(0,1024)*128,rng.randint(1,500),rng.randint(0,200))
        f=Forecast(a,calls,rng.randint(0,calls),rng.randint(0,20000))
        c=Counts(rng.randint(1,25000),rng.randint(0,155000),1,1)
        r=compare(f,c)
        assert r['growth_full_error']-r['cache_error']==r['fresh_full_error']==bulletin(f)['standard_fresh']-c.fresh
        assert fresh_guess(f,'split')>=f.result+f.frame
        b=compare_rule(f,c)
        for level in (4096,8192,16384):
            for name in ('last','simple','split','text'):
                assert sum(b[f'{name}_{level}_{k}']for k in ('tp','fp','tn','fn'))==1
    return dict(arithmetic=10000,malformed=len(broken),local_tokenizer=bool(path))
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(test(sys.argv[1] if len(sys.argv)==2 else None),sort_keys=True))

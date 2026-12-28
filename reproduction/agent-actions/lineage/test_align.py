"""Independent quadratic and exhaustive checks for ordered insertion/deletion matches."""
from itertools import combinations,product
from collections import Counter
from pathlib import Path
import json,random,sys,subprocess,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from correspond import align,parse_text,Refusal,process

def allpairs(x,y):
    for length in range(min(len(x),len(y)),-1,-1):
        seen=[]
        for p in combinations(range(len(x)),length):
            w=tuple(x[i]for i in p)
            for q in combinations(range(len(y)),length):
                if w==tuple(y[j]for j in q):seen.append(tuple(zip(p,q)))
        if seen:return seen

def bounds(seq):
    return min(seq),max(seq)
def enumerated(x,y):
    ways=allpairs(x,y)
    shared=set(ways[0]).intersection(*map(set,ways[1:]))
    e=tuple((*bounds([p[0]for p in z]),*bounds([p[1]for p in z])) for z in zip(*ways))
    edits=[]
    for index,size in [(0,len(x)),(1,len(y))]:
        windows=[]
        for way in ways:
            used={pair[index]for pair in way}
            before=[i for i in range(size)if i not in used]
            windows.append([i-a for a,i in enumerate(before)])
        edits.append(tuple(bounds(list(col))for col in zip(*windows)))
    return len(ways),shared,e,edits

def table(x,y):
    M=[[0]*(len(y)+1)for _ in range(len(x)+1)]
    for i,u in enumerate(x,1):
        for j,v in enumerate(y,1):
            M[i][j]=M[i-1][j-1]+1 if u==v else max(M[i-1][j],M[i][j-1])
    return M
def dense(x,y):
    n=len(x);m=len(y)
    f=table(x,y);r=table(x[::-1],y[::-1])
    ell=f[n][m]
    opt=[[]for _ in range(ell)]
    for i,u in enumerate(x):
        for j,v in enumerate(y):
            if u==v and f[i][j]+1+r[n-i-1][m-j-1]==ell:opt[f[i][j]].append((i,j))
    return tuple((*bounds([i for i,j in w]),*bounds([j for i,j in w])) for w in opt)
def trace(x,y):
    n=len(x);m=len(y);r=table(x[::-1],y[::-1])
    def extreme(order):
        i=j=0;path=[]
        while i<n or j<m:
            want=r[n-i][m-j]
            for kind in order:
                if kind=='D'and i<n and r[n-i-1][m-j]==want:i+=1;break
                if kind=='I'and j<m and r[n-i][m-j-1]==want:j+=1;break
                if kind=='M'and i<n and j<m and x[i]==y[j]and r[n-i-1][m-j-1]+1==want:
                    path.append((i,j));i+=1;j+=1;break
            else:raise AssertionError()
        return path
    p=extreme('DMI');q=extreme('IMD')
    return tuple((ii,i,j,jj)for (i,j),(ii,jj)in zip(p,q,strict=True))

def trial(x,y,full=False):
    z=align(x,y);e=tuple(z.envelope())
    assert e==dense(x,y)==trace(x,y),(x,y,e)
    assert z.cells==(len(x)-z.matches+1)*(len(y)-z.matches+1)
    assert z.probes<=2*(len(x)+len(y)+1)*(len(x)+len(y)+1)
    out=Counter(examples=1,rows=len(x),matches=z.matches,forced=z.forced,states=z.cells)
    s={(a,c)for a,b,c,d in e if a==b and c==d}
    assert z.forced==len(s)and set(z.pairs().items())==s
    assert all(x[a]==y[b]for a,b in s)
    assert all(x+size<i or y+size<j for (x,y,size),(i,j,_)in zip(z.runs,z.runs[1:]))
    if full:
        ways,pairs,ranks,(d,ins)=enumerated(x,y)
        assert e==ranks and d==z.deletions and ins==z.insertions and pairs==s,(x,y,ways)
        out.update(embeddings=ways,ambiguous=int(ways>1))
    return out
def cli_objects():
    def prepare(old,new,queries):
        return dict(old=old,new=new,old_sha256=hashlib.sha256(old.encode()).hexdigest(),
                     new_sha256=hashlib.sha256(new.encode()).hexdigest(),queries=queries)
    valid=prepare('header\nitem\nitem\ntail\n','intro\nheader\nitem\ntail\n',[[1,1],[2,2],[3,3],[4,4],[1,4]])
    return valid,[valid|{'queries':[]},valid|{'queries':[[0,1]]},valid|{'queries':[[True,3]]},
                  valid|{'old_sha256':'a'*64},valid|{'new':'edited\n'},valid|{'path':'fake'},
                  valid|{'queries':[[3,2]]},valid|{'queries':[[1,5]]},valid|{'queries':[[1,1]]*1025},
                  *[prepare(t,'a\n',[[1,1]])for t in ['a\r\n','\ufeffa\n','a\0b\n','z\n'*100001,'a'*2097153]]]
def cli():
    base,bad=cli_objects()
    def run(d):
        b=d if type(d)is bytes else json.dumps(d,ensure_ascii=False).encode()
        c=subprocess.run([sys.executable,'-ISB',str(ROOT/'correspond.py')],input=b,capture_output=True,timeout=20)
        assert not c.stderr
        return c.returncode,json.loads(c.stdout)
    code,got=run(base)
    assert code==0 and got['forced']==2 and [x.get('new')for x in got['queries']]==[[2,2],None,None,[4,4],None]
    assert got==process(json.dumps(base).encode())
    bad.extend([b'',b'{',b'{"x":3,"x":4}',b'{"x":NaN}',b'[]',b'"\xff"',b'{}'+b' '*(6*1024*1024)])
    for request in bad:
        code,z=run(request)
        assert code==2 and z['status']=='declined' and len(z)==2
    for x,y,opts in [('abc','abb',dict(max_states=3)),('abc','abc',dict(max_probes=5)),('x'*610,'y'*610,dict())]:
        try:align(x,y,**opts)
        except Refusal:pass
        else:raise AssertionError()
    return dict(accepted=1,declined=len(bad),limits=3)
def suite():
    result={'cli':cli()}
    for letters,stop in [(2,6),(3,4)]:
        w=[a for n in range(stop+1)for a in product(range(letters),repeat=n)]
        c=Counter()
        for x,y in product(w,repeat=2):c.update(trial(x,y,True))
        result['alphabet_'+str(letters)]=c
    rng=random.Random(2812202602)
    c=Counter()
    for i in range(4200):
        a=rng.choice([1,2,4,8,35,200])
        x=[rng.randrange(a)for _ in range(rng.randrange(0,84))]
        if i%2:
            y=x[:]
            for j in range(rng.randrange(1,15)):
                k=rng.randint(0,len(y))
                y[k:k+rng.randrange(4)]=[rng.randrange(a)for _ in range(rng.randrange(4))]
        else:y=[rng.randrange(a)for _ in range(rng.randrange(84))]
        c.update(trial(x,y))
    result['random']=c
    c=Counter()
    for s,t in [('x\n','x'),('x','x\n'),('','\n'),('\n\n','\n'),('😀\na\n','😀\n😀\na\n'),('e\u0301\n','é\n'),('x\u2028a\n','x\na\n')]:
        c.update(trial(parse_text(s),parse_text(t),True))
    result['terminators']=c
    tests=[(['x']*99999,['x']*100000,0),(['a']*99200+['z'],['z'],1),
           ([],['z']*100000,0),([0]*100000,[0]*100000,100000),
           (list(range(99999)),[-1]+list(range(99999)),99999)]
    for x,y,n in tests:assert align(x,y).forced==n
    result['large']=len(tests)
    return result
if __name__=='__main__':
    assert __debug__
    print(json.dumps(suite(),sort_keys=True,indent=2))

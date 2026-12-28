"""Synthetic receiver, exhaustive independent occurrence products and standalone CLI tests."""
from collections import Counter
from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import advisor as tool
sys.path.pop(0)
LABEL = "src/weekly.py"
START = "*** Begin Patch\n*** Update File: " + LABEL + "\n"
STOP = "\n*** End Patch"


def must(ok, where):
    if not ok:
        raise AssertionError(where)


def encode(source, patch, path=LABEL):
    data = {"source":source,"patch":patch}
    if path is not None:
        data["path"] = path
    return json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()


@dataclass(frozen=True)
class Shape:
    body: str
    old: tuple
    new: tuple
    marker: str = "@@"
    hint: str = ""


# Describe each of the selected bodies independently in source and wire form.
MENU = (
    Shape("-a",("a",),()), Shape("-a\n+b",("a",),("b",)),
    Shape("-b\n+a\n+b",("b",),("a","b")), Shape("-a\n-a\n+a",("a","a"),("a",)),
    Shape("+a",(),("a",)), Shape("-b",("b",),(),"@@ a","a"),
    Shape("-a\n+a",("a",),("a",)), Shape("+",(),("",),"@@ b","b"),
    Shape("-\n+a",("",),("a",),"@@ "), Shape("\n-a\n+b",("","a"),("","b")),
    Shape(" a\n-b\n+",("a","b"),("a","")), Shape(" \n+a",("",),("","a")),
)


def brute(source, chunks, suffix):
    """Independent search over a Cartesian product, with no shared matching helpers."""
    blocks, tests, appends = [], [], []
    for h,c in enumerate(chunks,1):
        if c.hint:
            blocks.append((None,(c.hint,),(c.hint,),False))
        if c.old:
            blocks.append((h,c.old,c.new,suffix and h==len(chunks)))
        else:
            appends.extend(c.new)
    for h,old,new,end in blocks:
        n=len(source)-len(old)
        tests.append([x for x in range(n+1) if (not end or x==n) and source[x:x+len(old)]==old])
    plans={}
    for coords in product(*tests):
        if any(coords[i]+len(blocks[i][1])>coords[i+1] for i in range(len(coords)-1)):
            continue
        result=list(source)
        for start,(_,old,new,_) in reversed(list(zip(coords,blocks))):
            result[start:start+len(old)]=new
        plans[coords]=tuple(result+appends)
    return blocks,plans


def oracle_case(source,chunks,suffix,tally):
    blocks,plans=brute(source,chunks,suffix)
    wire=START+"\n".join(c.marker+"\n"+c.body for c in chunks)
    wire+=("\n*** End of File" if suffix else "")+STOP
    verdict=tool.consult(encode("".join(line+"\n" for line in source),wire))
    tally["requests"]+=1
    tally["vectors"]+=len(plans)
    if not plans:
        must(verdict=={"status":"abstain","reason":"no_exact_placement"},"infeasible")
        tally["no_exact_placement"]+=1
    elif len(set(plans.values()))==1:
        stable=len({tuple(x for x,b in zip(v,blocks) if b[0]) for v in plans})==1
        must(verdict=={"status":"unique_result","body_starts_unique":stable},"one result")
        tally["unique_result"]+=1
        tally["mobile_single_output"]+=not stable
    else:
        must(verdict["status"]=="ambiguous","distinct outputs")
        w=verdict["witness"]
        h=w["hunk"]
        k=next(i for i,b in enumerate(blocks) if b[0]==h)
        lo,hi=min(plans),max(plans)
        i,j=w["starts"]
        a=lo[:k]+(i-1,)+hi[k+1:]
        b=lo[:k]+(j-1,)+hi[k+1:]
        must(i<j and a in plans and b in plans,"legal single-coordinate pair")
        must(plans[a]==plans[lo] and plans[b]!=plans[lo],"greedy and distinct")
        tally["ambiguous"]+=1
        tally["first_vector_not_greedy"]+=a!=lo


def exhaust():
    tally=Counter()
    for alphabet,max_n,max_k,menu in [(("a","b",""),4,2,MENU), (("a","b"),5,3,MENU[:8])]:
        for n in range(max_n+1):
            for source in product(alphabet,repeat=n):
                # The two grids are disjoint in hunk count.
                for k in ((1,2) if max_k==2 else (3,)):
                    for chunks in product(menu,repeat=k):
                        oracle_case(source,chunks,False,tally)
                        if chunks[-1].old:
                            oracle_case(source,chunks,True,tally)
    return tally


def special():
    tally=Counter()
    def exercise(source,body,status,starts=None,hunk=1,terminal=""):
        out=tool.consult(encode(source,START+body+STOP+terminal,None))
        must(out["status"]==status, "targeted acceptance")
        if starts is not None:
            must(out["witness"]=={"hunk":hunk,"starts":starts},"specific starts")
        tally[status]+=1
    exercise("a\nb\na\nb\n","@@\n-a\n@@\n-b","ambiguous",[2,4],2)
    exercise("a\na\nb\na","@@\n-a\n+a\n+a\n+b\n+a","ambiguous",[1,2])
    exercise("a\na","@@\n-a","unique_result")
    exercise("a\na\na","@@\n-a\n-a\n+b","ambiguous",[1,2])
    exercise("a\na","@@\n-a\n+b\n*** End of File","unique_result")
    exercise("a\na","@@\n-a\n+b\n@@\n-a","unique_result")
    exercise("a\na\na","@@ a\n-a\n+b","ambiguous",[2,3])
    exercise("a\na\nb","@@ a\n-b\n+c","unique_result")
    exercise("a\n    key\na\n","@@     key \t\n-a\n+c","unique_result")
    exercise("a\na\n","@@  \t\n-a\n+z","ambiguous",[1,2])
    exercise("a\n","","abstain")
    exercise("\n\n","@@\n-\n+x","ambiguous",[1,2])
    exercise("a\n\n","@@\n-a\n+b\n","unique_result",terminal="\n")
    exercise("","@@\n+\n@@\n+end","unique_result")
    exercise("a\n","@@\n+end\n@@\n-a\n+x","unique_result")
    exercise("a\na","@@ a\n+end\n@@\n-a\n+b","unique_result")
    exercise("é\ne\u0301","@@\n-é\n+🙂","unique_result")
    exercise(" a\na\n","@@\n-a\n+z","unique_result")
    exercise("x\n*** End Patch\nx","@@\n *** End Patch\n-x","unique_result")
    exercise("ab\n","@@\n-ab\n+*** Update File: other","unique_result")
    exercise("🌊\n\n🌊\n","@@\n-🌊\n+🌙","ambiguous",[1,3])
    # Force deferred range queries whose sum exceeds four times the file length.
    repeated="\n".join(["@@\n-a"]*tool.MAX_HUNKS)
    exercise("a\n"*tool.MAX_SOURCE_ROWS,repeated,"unique_result")
    exercise("a\n"*500+"z\n"+"a\n"*500,repeated,"ambiguous",[128,1001],128)
    # The maximal source, old/new row, and hunk limits are inclusive.
    exercise("w"*tool.MAX_ROW_BYTES,"@@\n+line","unique_result")
    exercise("🍐"*(tool.MAX_ROW_BYTES//4),"@@\n+line","unique_result")
    exercise("","@@\n"+"\n".join(["+x"]*(tool.MAX_PATCH_ROWS-4)),"unique_result")
    exact=encode("a",START+"@@\n-a"+STOP)
    label="a"*tool.MAX_LABEL
    for data in (exact + b" "*(tool.MAX_INPUT-len(exact)),
                 encode("a",(START+"@@\n-a"+STOP).replace(LABEL,label),label)):
        out=tool.consult(data)
        must(out=={"status":"unique_result","body_starts_unique":True},"inclusive bound")
        tally["unique_result"]+=1
    return tally


def reject_cases():
    cases=[]
    def reject(source,body,reason):
        cases.append((encode(source,START+body+STOP),reason))
    for src,body in [(" a","@@\n-a\n+b"), ("a ","@@\n-a\n+b"),
                     ("a","@@\n-a\n+b\n"), ("a","@@ missing\n+tail"),
                     ("","@@\n-"), ("a","@@\n-a\n@@\n-a"),
                     ("a\nb","@@\n-a\n+b\n*** End of File"),
                     ("e\u0301","@@\n-é\n+b"), ("“q”","@@\n-\"q\"\n+z")]:
        reject(src,body,"no_exact_placement")
    for body in ["@@", "+x","@@\n a","@@ a\n@@\n-a","@@ -1 +1 @@\n-a\n+b",
                 "@@\n-a\n*** Move to: b", "@@\n+a\n*** End of File",
                 "@@\n-a\n*** End of File\n@@\n+b", "@@\n-a\n*** End of File\n*** End of File",
                 "@@\n-a\n*** Update File: b\n@@\n+b","@@\n-abc\n*** Delete File: z",
                 "@@\n-a\n*** Add File: z\n+z","*** Move to: b\n@@\n-a"]:
        reject("a",body,"unsupported_patch")
    for source in ("\ufeffa","a\r\n","a\x00","a\u2028","a\u0085"):
        reject(source,"@@\n-a","unsupported_text")
    for source,body in [("a\n"*(tool.MAX_SOURCE_ROWS+1),"@@\n-a"),
                        ("🍐"*(tool.MAX_ROW_BYTES//4+1),"@@\n+more"),
                        ("z"*(tool.MAX_ROW_BYTES+1),"@@\n+more"),
                        ("a","\n".join(["@@\n+a"]*(tool.MAX_HUNKS+1))),
                        ("a","@@\n"+"+x\n"*tool.MAX_PATCH_ROWS+"+y")]:
        reject(source,body,"size_limit")
    proper=START+"@@\n-a\n+b"+STOP
    for label in ("a"*(tool.MAX_LABEL+1),"../weekly.py","/tmp/file","C:\\home","./x","a//b","folder/.x","lib /q","https://host",""):
        cases.append((encode("a",proper.replace(LABEL,label),None),"unsupported_label"))
    cases.append((encode("a",proper,"other"),"label_mismatch"))
    for s in ("{}","[]",'{"source":"","source":"a","patch":"x"}','{"source":[],"patch":"x"}',
              '{"source":"a","patch":"x","more":0}', '{"source":"a","patch":"x"} {}',
              '{"source":"a","patch":"x","path":null}', '{"source":"\\ud800","patch":"x"}',
              '{"source":"a","patch":"x",}',"[" * 10000, '["redacted"]'):
        cases.append((s.encode(),"invalid_input"))
    cases.extend([(b'\xff',"invalid_input"),(b'x'*(tool.MAX_INPUT+1),"size_limit")])
    kinds=Counter()
    for raw,reason in cases:
        must(tool.consult(raw)=={"status":"abstain","reason":reason},"strict rejection "+reason)
        kinds[reason]+=1
    return kinds


def standalone():
    sentinel = "sensitive_placeholder"
    unique = encode(sentinel + "\n" + sentinel, START+"@@\n-"+sentinel+STOP)
    both = encode(sentinel + "\n" + sentinel, START+"@@\n-"+sentinel+"\n+replacement"+STOP)
    rejected = encode(sentinel, START+"@@\n-no_match"+STOP)
    inputs = [(unique, (), 0, "unique_result"), (both, (), 1, "ambiguous"),
              (rejected, (), 2, "abstain"), (both, ("rejected_cli_token",), 2, "abstain"),
              (b"x"*(tool.MAX_INPUT+1), (), 2, "abstain")]
    with TemporaryDirectory(dir=ROOT) as d:
        base=Path(d)
        (base/"advisor.py").write_bytes((ROOT/"advisor.py").read_bytes())
        for data,options,code,status in inputs:
            run=subprocess.run([sys.executable,"-ISB","advisor.py",*options],cwd=base,env={},input=data,
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,check=False)
            must(run.returncode==code and not run.stderr,"process boundary")
            must(json.loads(run.stdout)["status"]==status and len(run.stdout)<165,"standalone")
            must(all(v.encode() not in run.stdout for v in [sentinel,LABEL,"replacement","no_match","rejected_cli_token"]),"echo")
            must(tuple(p.name for p in base.iterdir())==("advisor.py",),"no project writes")
    return len(inputs)


def main():
    active=False
    touched=[]
    def audit(event,args):
        if active and (event=="open" or event.startswith(("socket.","subprocess.","os.system","os.exec"))):
            touched.append(event)
            raise RuntimeError("unexpected side effect")
    sys.addaudithook(audit)
    active=True
    accepted=special()
    rejections=reject_cases()
    grid=exhaust()
    active=False
    must(not touched,"I/O while consulting")
    result={"exhaustive":grid,"targeted":accepted,"abstentions":rejections,
            "unexpected_io":len(touched),"standalone_processes":standalone()}
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main()

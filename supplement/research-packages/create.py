"""Rebuild the frozen reports and references from trusted example code."""
import argparse
import importlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import common
from common import BASE,NAMES,SLICES,work,write
import locator


def check_python():
    if sys.version_info[:3]!=(3,15,3):
        raise RuntimeError("use CPython 3.15.3 for the example runner")


def observe(name,k,source):
    check_python()
    p=subprocess.run([sys.executable,"-E","-s","-S","-B",str(BASE/"create.py"),
                      "--observe",name,k],input=source,text=True,cwd=BASE,
                     env={"LANG":"C","LC_ALL":"C","TZ":"UTC"},
                     capture_output=True,timeout=25)
    if p.returncode:
        raise RuntimeError("failed observation "+k+" "+p.stderr[-800:])
    out=json.loads(p.stdout)
    if not isinstance(out,list) or len(out)!=12:
        raise RuntimeError("expected twelve observations")
    return out


def generate():
    check_python()
    result={}
    for name in NAMES:
        module=importlib.import_module(name)
        for k,item in sorted(module.CASES.items()):
            assert k not in result and re.fullmatch(r"[a-z][a-z_0-9]+",k)
            original,corrected=module.source(k,False),module.source(k,True)
            assert original!=corrected and isinstance(original,str)
            a,b=observe(name,k,original),observe(name,k,corrected)
            assert a[0]["output"]!=b[0]["output"] and a[1]["output"]==b[1]["output"],k
            for v in a+b:
                assert set(v)=={"output","frames"} and isinstance(v["output"],str)
                assert isinstance(v["frames"],list) and all(type(n) is int and n>0 for n in v["frames"])
                assert not re.search(r" at 0x[a-fA-F0-9]{7,}",v["output"]),k
            m=dict(project=name,file=item["file"],source=original,
                   source_sha256=work.digest(original),reference_sha256=work.digest(corrected),
                   issue_text=item["issue_text"],original=a,reference=b)
            _,q=common.plain(m)
            m["locations"]=locator.locate(original,q,a[0]["frames"])
            assert len(m["locations"].encode())<=384
            result[k]=m
    return result


def freeze(data,dest):
    assert dest.exists() is False and not (BASE/"basis.json").exists()
    with ZipFile(BASE/"inputs.zip","x") as z:
        z.writestr(ZipInfo("MODIFICATIONS.txt",(2026,12,26,0,0,0)),
                   "Each .py file at the archive root is an experimental starting module. "
                   "The accompanying project notes and JSON detail the applicable change "
                   "from the unmodified release. All upstream rights and license notices remain.\n")
        for k in sorted(data):
            z.writestr(ZipInfo(k+".py",(2026,12,26,0,0,0)),data[k]["source"].encode(),
                       compress_type=ZIP_DEFLATED)
        for name in NAMES:
            with ZipFile(BASE/(name+".zip")) as pkg:
                notes=[f for f in pkg.namelist() if "license" in f.lower() or "copying" in f.lower()]
                assert notes,name
                for f in notes:
                    assert ".." not in f and not f.startswith("/")
                    z.writestr(ZipInfo(name+"/"+f,(2026,12,26,0,0,0)),pkg.read(f),
                               compress_type=ZIP_DEFLATED)
    write("basis.json",{k:{f:v for f,v in d.items() if f!="source"} for k,d in data.items()})
    assert common.cases()==data
    plan=common.schedule(data)
    write("schedule.json",plan)
    for row in plan:
        p=dest/row["id"]
        p.mkdir(parents=True,exist_ok=False)
        case=data[row["task"]]
        (p/"task.txt").write_text(case["source"])
        (p/"issue.txt").write_text(common.ticket(row,case))
        shutil.copyfile(SLICES/"work.py",p/"work.py")
    print("Issued",len(plan),"unique tickets")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--init",type=Path)
    mode.add_argument("--observe",nargs=2,help=argparse.SUPPRESS)
    options=cli.parse_args()
    if not __debug__:
        cli.error("enable assertions")
    if options.observe:
        check_python()
        name,k=options.observe
        assert name in NAMES
        module=importlib.import_module(name)
        print(json.dumps(module.observe(k,sys.stdin.read())))
    elif options.init:
        one=generate()
        assert one==generate()
        freeze(one,options.init)
    else:
        data=generate()
        assert data==common.cases()
        assert common.schedule(data)==common.read("schedule.json")
        print(len(data),"cases regenerated")

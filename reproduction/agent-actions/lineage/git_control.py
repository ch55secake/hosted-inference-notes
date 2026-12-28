"""Optional ordinary three-way merge controls in a fresh isolated directory."""
import os,sys,json,subprocess,shutil,tempfile
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pending import replay
from metrics import tracked_pairs

def encode(s):return ''.join(t+'\n'for t in s).encode('utf-8')
def merge_report(files):
    git=shutil.which('git')
    assert git and Path(git).is_absolute()
    options=['default','minimal','patience','histogram']
    result=defaultdict(lambda:defaultdict(Counter)); version=None
    os.umask(0o077)
    with tempfile.TemporaryDirectory()as tmp:
        dest=Path(tmp).resolve()
        env=dict(PATH='/usr/bin:/bin',HOME=str(dest),XDG_CONFIG_HOME=str(dest),
                 LANG='C',LC_ALL='C',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,
                 GIT_CEILING_DIRECTORIES=str(dest.parent),GIT_ATTR_NOSYSTEM='1',
                 GIT_TERMINAL_PROMPT='0')
        def invoke(*args):
            return subprocess.run([git,*args],cwd=dest,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
        assert invoke('rev-parse','--is-inside-work-tree').returncode!=0
        version=invoke('--version').stdout.decode().strip()
        for (stage,lang,group,task),x,pieces,z in files:
            if len(pieces)<2:continue
            (dest/'base').write_bytes(encode(x))
            expected=encode(z)
            for d,(a,k,added)in enumerate(pieces):
                y,_=tracked_pairs(x,pieces[:d]+pieces[d+1:])
                ours=encode(y);theirs=encode(x[:a]+added+x[a+k:])
                (dest/'current').write_bytes(ours)
                (dest/'pending').write_bytes(theirs)
                labels=['all',stage,lang,'body'if k else 'insertions']
                for mode in options:
                    extra=[]if mode=='default'else['--diff-algorithm='+mode]
                    p=invoke('merge-file','-p','-q',*extra,'current','base','pending')
                    rc=p.returncode
                    assert 0<=rc<=127 and not p.stderr
                    good=p.stdout==expected
                    v=Counter(cases=1,conflict=rc>0,clean=rc==0,correct=rc==0 and good,
                       different=rc==0 and not good,conflict_regions=rc)
                    for key in labels:result[key][mode].update(v)
                assert (dest/'current').read_bytes()==ours and (dest/'pending').read_bytes()==theirs
    for by in result.values():
        for row in by.values():assert row['cases']==row['conflict']+row['correct']+row['different']
    assert result['all']['default']['cases']==602
    return dict(version=version,summary=result)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(merge_report(replay()),sort_keys=True,indent=2))

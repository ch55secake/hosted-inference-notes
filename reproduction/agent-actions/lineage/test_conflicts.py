"""Confirm the ordinary Git control reports conflicts on overlapping text."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile

def test():
    git = shutil.which("git")
    assert git and Path(git).is_absolute()
    trials = [
        (b"top\nold\nend\n", b"top\nfirst\nend\n", b"top\nsecond\nend\n"),
        (b"a\nb\nc\n", b"a\nc\n", b"a\nnew\nc\n"),
        (b"A\nB\n", b"A\nx\nB\n", b"A\ny\nB\n")
    ]
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        env = dict(PATH="/usr/bin:/bin", HOME=str(base), XDG_CONFIG_HOME=str(base),
                   LANG="C", LC_ALL="C", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_CEILING_DIRECTORIES=str(base.parent), GIT_ATTR_NOSYSTEM="1",
                   GIT_TERMINAL_PROMPT="0")
        for orig, before, after in trials:
            for name, content in zip(("base","current","change"),(orig,before,after)):
                (base/name).write_bytes(content)
            for mode in ("default","minimal","patience","histogram"):
                extra=[] if mode=="default" else ["--diff-algorithm="+mode]
                r = subprocess.run([git,"merge-file","-p","-q",*extra,"current","base","change"],
                                   cwd=base, env=env, capture_output=True, timeout=10,
                                   stdin=subprocess.DEVNULL)
                assert r.returncode==1 and not r.stderr and b"<<<<<<<" in r.stdout
            assert (base/"current").read_bytes()==before
    return {"conflicts":len(trials)*4, "examples":len(trials)}

if __name__=="__main__":
    if not __debug__:raise SystemExit(2)
    print(json.dumps(test(),sort_keys=True))

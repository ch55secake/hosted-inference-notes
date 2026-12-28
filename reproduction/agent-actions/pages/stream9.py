"""Symmetric level-9 stream comparisons. One chronological private response domain."""
from pathlib import Path
import sys
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from transport import Window,Stream,apply

class LevelNine:
    def __init__(self):
        self.left=Window();self.right=Window()
        self.standard=Stream(9)
        self.repeats=Stream(9)
        self.c=Counter()
    def add(self,path,text):
        prior=self.left.get(path)
        packet=b'=' if prior==text else b'0'+text
        n,z=self.standard.pass_block(text)
        assert z==text
        m,y=self.repeats.pass_block(packet)
        decoded=apply(y,self.right.get(path))
        assert decoded==text
        self.c.update(items=1,stream9=n,repeat_stream9=m)
        self.left.put(path,text);self.right.put(path,decoded)
    def finish(self):
        self.c.update(streams=1,stream9=self.standard.close(),repeat_stream9=self.repeats.close())
        return self.c

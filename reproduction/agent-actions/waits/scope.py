"""Bounded lexical screen for two command shapes. This module never runs a command."""
from dataclasses import dataclass
import re

WORD=re.compile(r'\bwatch\b')
RUN=re.compile(r'(?:^|\s|[;|&])(?:/[-_./A-Za-z0-9]+/)?gh\s+(?:run\s+watch\b|pr\s+checks\b[^\n]*?--watch\b)')
SAFE=re.compile(r'[A-Za-z0-9_./%:+@=-]+')
PREFIX=re.compile(r'\A\s*(?:/(?:[A-Za-z0-9_.-]+/)+)?gh\s+')
CONTROL={'-R','--repo','-C','--dir'}
INT=re.compile(r'[0-9]{1,6}')
@dataclass(frozen=True,slots=True)
class Window:
    mode:str
    seconds:int
    explicit:bool
    pipeline:bool

def screen(text):
    """Require plain arguments. A pipeline is a separate sensitivity."""
    if type(text)is not str or len(text)>65536 or not PREFIX.match(text):return
    if any(c in text for c in '\n\r\t;\x60&$<>\\(){}[]!?*\0'):return
    parts=text.strip().split('|')
    if len(parts)>8 or any(not q.strip()for q in parts):return
    if len(parts)>1 and not all(q.split()[0]in ('head','tail','sed','grep','rg','cut','awk','cat','tr','sort','uniq')for q in parts[1:]):return
    words=parts[0].split()[1:]
    if not words or not all(SAFE.fullmatch(w)for w in words):return
    k=0;seen=False
    while k<len(words):
        w=words[k]
        if w in CONTROL:
            if k+1>=len(words) or words[k+1].startswith('-'):return
            k+=2
        elif w.startswith(('--repo=','--dir='))and not w.endswith('='):k+=1
        else:break
    if words[k:k+2]==['run','watch']:
        mode='run';default=3;options={'--compact','--exit-status'};seen=True
    elif words[k:k+2]==['pr','checks']:
        mode='checks';default=10;options={'--watch','--required','--fail-fast'}
    else:return
    k+=2;interval=None;positional=0
    while k<len(words):
        w=words[k];k+=1
        if w in ('-R','--repo'):
            if k==len(words)or words[k].startswith('-'):return
            k+=1
        elif w.startswith('--repo=')and not w.endswith('='):continue
        elif w in options:
            if w=='--watch':seen=True
        elif w.startswith(('--interval=','-i'))or w=='--interval':
            if interval is not None:return
            if w in ('-i','--interval'):
                if k==len(words):return
                num=words[k];k+=1
            elif w.startswith('--interval='):num=w.partition('=')[2]
            else:num=w[2:].removeprefix('=')
            if not INT.fullmatch(num) or not int(num):return
            interval=int(num)
        elif w.startswith('-'):return
        else:
            if mode=='run'and not w.isdecimal():return
            positional+=1
            if positional>1:return
    if not seen or (mode=='run'and not positional):return
    return Window(mode,interval or default,interval is not None,len(parts)>1)

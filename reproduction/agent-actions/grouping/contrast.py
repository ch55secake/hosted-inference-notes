"""Compare numerical tool warnings on six-column rows.

Each row holds previous generation, client framing (including the extra three),
result bytes, split lower bound, ordinary result count and next fresh input.
"""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scale import optimum,predict
from panels import warning
LIMIT=8192

def valid(row):
    return (type(row) in (tuple,list)and len(row)==6 and all(type(v)is int and v>=0 for v in row)
        and row[3]<=row[4]<=row[2] and row[1]>=3)
def fit(data):
    out={}
    for name in ('piece','gap','byte'):
        samples=[]
        for row in data:
            if not valid(row):raise ValueError('invalid count')
            g,k,b,l,u,y=row
            fixed,x={'piece':(g+k+l,l),'gap':(g+k+l,b-l),'byte':(g,b)}[name]
            # A piece-scale prediction cannot exceed the upper bound.
            if name!='byte' and g+k+b<LIMIT:x=0
            samples.append((fixed,x,y))
        a=optimum(samples,LIMIT)
        if name=='piece':a+=1
        if name=='gap':a=min(F(1),a)
        out[name]=a
    return out

def decisions(row,scales):
    if not valid(row):raise ValueError('invalid count')
    g,k,b,l,u,y=row
    return dict(quarter=g+(b+2)//4,byte=predict(scales['byte'],g,b),
                split=g+k+l,full=g+k+u,
                piece=g+k+min(b,max(l,predict(scales['piece'],0,l))),
                gap=g+k+min(b,max(l,predict(scales['gap'],l,b-l))))
def compare(rows,scales):
    out={}
    for row in rows:
        d=decisions(row,scales)
        for name,c in d.items():
            a=out.setdefault(name,Counter())
            a.update(warning(c,row[-1],LIMIT))
            a.update(n=1,above_formula=int(c>=LIMIT>d['full']),below_formula=int(c<LIMIT<=d['full']))
    return out

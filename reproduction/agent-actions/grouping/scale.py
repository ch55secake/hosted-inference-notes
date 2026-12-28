"""Exact positive-threshold calibration on numeric feature tuples only."""
from collections import Counter,defaultdict
from fractions import Fraction
from panels import warning

def optimum(points,threshold):
    """Triples (additive, feature, target). Predict additive + scale * feature."""
    if type(threshold)is not int or threshold<=0:raise ValueError('threshold')
    bins=defaultdict(Counter)
    actual=tp=fp=0
    for y,x,z in points:
        if not all(type(v)is int and v>=0 for v in (y,x,z)):raise ValueError('value')
        pos=z>=threshold
        actual+=pos
        if y>=threshold:
            tp+=pos;fp+=not pos
        elif x:bins[Fraction(threshold-y,x)][pos]+=1
    def key(value):
        return (Fraction(2*tp,max(1,actual+tp+fp)),-fp,-value)
    best=key(Fraction(0))
    for scale,c in sorted(bins.items()):
        tp+=c[True];fp+=c[False]
        best=max(best,key(scale))
    return -best[-1]
def predict(scale,y,x):
    return y+(x*scale.numerator)//scale.denominator
def features(item):
    y,byte,length,z=item
    return dict(bytes_only=(0,byte,z),tokens_only=(0,length,z),
                bytes_plus=(y,byte,z),tokens_plus=(y,length,z))
def fit(rows,threshold=8192):
    records=[features(item)for item in rows]
    return {name:optimum((v[name]for v in records),threshold)for name in features((0,0,0,0))}
def tally(rows,options):
    result=defaultdict(Counter)
    for item in rows:
        for name,(y,x,z) in features(item).items():
            guess=predict(options[name],y,x)
            for t in (4096,8192,16384):
                out=result[name+'_'+str(t)]
                out['n']+=1;out.update(warning(guess,z,t))
    return result

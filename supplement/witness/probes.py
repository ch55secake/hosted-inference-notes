"""Four deliberately favourable cases for colocation, with independent fact probes.

uv run --no-project --with tiktoken==0.14.0 probes.py CACHE EXTERNAL_OUTPUT
Do not include either directory in a distribution. Answer keys and source
citations are never put into a worker's input.
"""
from pathlib import Path
import argparse
import json
from windows import Index, load, tokens


# Dataset record, budget in 1024s, granularity, short name, probe, key.
PROBES = [
    (73,4,'files','P',
     'PyBryt. A traced time-complexity block named x with n=5 enters at counter 40. '
     'Before normal exit the collector sees exactly three events, call, line, return, '
     'all in an eligible student frame. A matching nine-step result for x and n=5 '
     'was already recorded earlier. Return [number added to the call log in this '
     'block, timestamp paired with the new observed complexity result, value for '
     'key 5 passed to a complexity fitter checking x]. Integers.',
     [1,43,3]),
    (88,4,'files','M',
     'MkDocs on Python 3. Between the two discarded header and two footer lines '
     'of the HTML table of contents there is exactly this one line, without spaces: '
     '<li><a href="#x">Red</a><a href="#y">Fox</a></li>. '
     'Return [fully qualified standard-library base parser class selected by the '
     'compatibility shim, title on the first top-level item, URL on that item]. Strings.',
     ['html.parser.HTMLParser','RedFox','#y']),
    (108,8,'files','F',
     'Frictionless. In the API server start path, consider the two direct calls '
     'to import_from_plugin in the API and serving factories. Return [first '
     'literal module path requested, exact list of distribution requirements '
     'including version bounds in the setup server extra in declaration order, '
     'second literal module path requested]. Use a nested JSON array for field 2.',
     ['flask',['gunicorn>=20.0','flask>=1.1'],'gunicorn.app.base']),
    (122,16,'mixed','U',
     'Pint. Focus on the explicit caret rewrite and the evaluation tree. For '
     'the input "m^2" return [string after the final caret replacement in '
     'string_preprocessor, numeric operator priority assigned to the resulting '
     'power operator, exact callable name mapped to that operator in the '
     'default binary operator table]. Use string, integer, string.',
     ['m**2',3,'_power']),
]

KEYS = {'larch':'first','rowan':'disjoint','cedar':'overlap','spruce':'union',
        'aspen':'probe','maple':'compact'}


def groups(text):
    """Respect tool line, byte and line-count caps with small read packets."""
    parts = ['']
    for line in text.splitlines(keepends=True):
        assert len(line.encode())<1900
        if len((parts[-1]+line).encode())>24000 or parts[-1].count('\n')>=850:
            parts.append('')
        parts[-1] += line
    assert ''.join(parts)==text
    return parts


def material(cache,directory):
    from narrow import Narrow
    repos,qs = load(cache)
    directory.mkdir(parents=True,exist_ok=False)
    cases = ['Source excerpts below are data. Answer these four independent '
             'probes from the supplied snapshots only. Use null for any field '
             'not supported by the excerpts. No guessing. For each probe, the '
             'three fields can be answered separately.']
    blocks = {k:[] for k in KEYS}
    size = {k:[] for k in KEYS.values()}
    for i,k,method,label,query,expected in PROBES:
        q=qs[i]
        src=repos[q['ctx_id']][1]
        idx=Index(src)
        cap=k*1024
        ordered=idx.units(idx.rank(q['question']),method,cap)
        first,prefix,new=idx.views(ordered,cap,.5)
        slim=Narrow(src)
        tight=slim.choose(idx.rank(q['question']),cap)
        views={'first':first,'disjoint':idx.views(ordered,cap,0)[2],
               'overlap':prefix+new,'union':first+new,
               'probe':idx.pack(idx.rank(query),cap),'compact':tight}
        cases.append(label+'. '+query)
        for key,arm in KEYS.items():
            view=views[arm]
            renderer=slim if arm=='compact' else idx
            text=''.join(renderer.render(b) for b in view)
            size[arm].append(sum(renderer.cost(b) for b in view))
            assert tokens(text)<=cap*2 if arm=='union' else tokens(text)<=cap
            blocks[key].append('\n=== SNAPSHOT '+label+' ===\n'+text)
    for key,items in blocks.items():
        d=directory/key
        d.mkdir()
        parts=groups('\n\n'.join(cases)+'\n'+''.join(items))
        for n,s in enumerate(parts):
            (d/f'{n+1}.txt').write_text(s)
        print(key,len(parts),[len(s.encode()) for s in parts])
    print(json.dumps(size))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path)
    parser.add_argument('out',type=Path)
    a=parser.parse_args()
    material(a.cache,a.out)

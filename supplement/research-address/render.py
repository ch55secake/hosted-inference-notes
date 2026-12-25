"""Run either checkout of the actual FileEditor on unchanged, inert public text."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import tempfile

from select_files import HERE, read, targets

VERSION = {
    'before': 'a1d735d4406ebc9984f4ea002d994b629ecdd85719878df401dfbb18e22cc833',
    'after': '69703b97ef865fc9d61c29118ec564f98f12d96712814b127716859e6998e1ba'
}


def table(text):
    lines = text.split('\n')
    if lines[-1] == '':
        lines.pop()
    return lines


def render(mode, checkout, root, out):
    os.environ['OPENHANDS_SUPPRESS_BANNER']='1'
    sys.path[:0]=[str(checkout.resolve()/package) for package in ('openhands-tools','openhands-sdk')]
    from openhands.tools.file_editor import editor
    from openhands.tools.file_editor.utils.constants import TEXT_FILE_CONTENT_TRUNCATED_NOTICE as notice
    actual = Path(editor.__file__).resolve()
    assert actual.is_relative_to(checkout.resolve()),actual
    assert sha256(actual.read_bytes()).hexdigest()==VERSION[mode]
    assert len(notice)==250 and '\n' not in notice
    ed=editor.FileEditor()
    folder=out/mode
    folder.mkdir(parents=True,exist_ok=True)
    audit=[]
    files=json.loads((HERE/'files.json').read_text())['files']
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'module.py'
        for rec in files:
            key=rec['key']
            origin=root/'source'/key
            assert sha256(origin.read_bytes()).hexdigest()==rec['sha256']
            src=read(origin)
            assert [list(t) for t in targets(src,key)]==rec['targets']
            view=ed._make_output(src,'/workspace/module.py')
            # Independent calculation of the numbers in both renderers.
            first=src[:7875]
            last=src[-7875:]
            omitted=src[7875:-7875].count('\n')
            seam=first.count('\n')+1
            rows=table(first+notice+last)
            actual_lines=table(view)[1:]
            assert len(rows)==len(actual_lines)
            for i,(s,observed) in enumerate(zip(rows,actual_lines),1):
                num=i+omitted if mode=='after' and i>seam else i
                prefix='   ...' if mode=='after' and i==seam else f'{num:6}'
                assert observed==prefix+'\t'+s
            (folder/key).write_text(view)
            addresses=[]
            for name,definition,expected,side in rec['targets']:
                position=expected-(omitted if side else 0)
                label,s=actual_lines[position-1].split('\t',1)
                assert table(src)[expected-1]==s
                number=int(label)
                # Execute the public view + insert path on a temporary copy.
                # Never import or run the source file.
                path.write_text(src)
                readback=ed(command='view',path=str(path),view_range=[number,number])
                assert not readback.is_error
                back=readback.text.split('\n')[1].split('\t',1)[1]
                marker='# verification marker'
                result=ed(command='insert',path=str(path),insert_line=number,new_str=marker)
                assert not result.is_error
                target=table(src)
                target.insert(expected,marker)
                landed=table(read(path))==target
                assert landed==(number==expected)
                addresses.append(dict(number=number,line=expected,side=side,content=(back==s),landed=landed))
            audit.append(dict(key=key,addresses=addresses,omitted=omitted,seam=seam,
                              view_hash=sha256(view.encode()).hexdigest(),chars=len(view)))
    (out/(mode+'.json')).write_text(json.dumps(audit,indent=1)+'\n')
    print(mode,len(files),sum(d['landed'] for a in audit for d in a['addresses']),'correct inserts')


if __name__=='__main__':
    render(sys.argv[1],*map(Path,sys.argv[2:]))

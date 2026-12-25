# /// script
# requires-python = ">=3.11"
# dependencies = ["tiktoken==0.14.0", "tokenizers==0.23.3"]
# ///
"""Reprice the graph context control. Read only public, pinned artifacts.

The optional positional parameter points to the already downloaded archive.
No model, repository checkout or test execution is required.
"""
from collections import defaultdict
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tarfile
from urllib.request import urlopen

import tiktoken
from tokenizers import Tokenizer

from paired import SRC, fetch, compare


MODEL='deepseek-ai/DeepSeek-V4-Flash'
REVISION='60d8d70770c6776ff598c94bb586a859a38244f1'
DIGEST='fa6e6770f97d85ee9303a726edb8df066b19effac13e6a52308a31b4c97b4bac'
ARMS={'oracle_locations':'O','graph_evidence':'G','filler':'F','other_issue_evidence':'W'}
START=b'--- BEGIN EXTRA CONTEXT (KGCompass) ---'
END=b'--- END EXTRA CONTEXT (KGCompass) ---\nIMPORTANT: Follow the output format instructions below.\n\n'


def read():
    if len(sys.argv)>1:
        data=Path(sys.argv[1]).read_bytes()
    else:
        url='https://media.githubusercontent.com/media/'+SRC+'archives/system_runs_deepseek.tar.gz'
        data=urlopen(url,timeout=150).read()
    assert sha256(data).hexdigest()==DIGEST
    tree=defaultdict(lambda:defaultdict(dict))
    with tarfile.open(fileobj=io.BytesIO(data),mode='r|gz') as archive:
        for m in archive:
            if not (m.isfile() and m.name.startswith('agentless/')):
                continue
            _,arm,task,file=m.name.split('/')
            if arm in ARMS and file in ('prompt.txt','response.txt','patch.diff','report.json'):
                tree[task][ARMS[arm]][file]=archive.extractfile(m).read()
    return {i:v for i,v in tree.items() if 'G' in v}


def cases():
    labels=defaultdict(dict)
    for line in fetch('data/system/single_run/deepseek_final_t0.csv'):
        if (line['system'],line['config'])==('Agentless','oracle'):
            labels[line['instance_id']]['O']=line
    for line in fetch('data/system/single_run/deepseek_evidence_t0.csv'):
        arm={'added_kgcompass':'G','filler_kgcompass':'F','wrong_kgcompass':'W'}[line['condition']]
        labels[line['instance_id']][arm]=line
    data=read()
    assert len(data)==411
    for task in sorted(data):
        row={'repo':task.rsplit('-',1)[0]}
        for arm in 'OGFW':
            record=data[task][arm]
            prompt=record['prompt.txt']
            if arm!='O':
                assert prompt.count(START)==prompt.count(END)==1
                assert prompt.split(START)[0]+prompt.split(END)[1]==data[task]['O']['prompt.txt']
            patch=record['patch.diff']
            assert bool(patch)==('report.json' in record)==(labels[task][arm]['has_patch']=='True')
            passed,seconds=False,0
            if patch:
                report=json.loads(record['report.json'])
                assert report['instance_id']==task and report['patch_sha256']==sha256(patch).hexdigest()
                assert report['process_exit']==0
                if report['status']=='official_test_timeout':
                    assert arm=='F' and report['wall_seconds']>=600
                else:
                    assert report['status']=='scored'
                    tests=report['report'][task]['tests_status']
                    passed=bool(tests['FAIL_TO_PASS']['success']) and not (
                        tests['FAIL_TO_PASS']['failure'] or tests['PASS_TO_PASS']['failure'])
                    assert passed==report['resolved']==report['report'][task]['resolved']
                seconds=report['wall_seconds']
            assert passed==(labels[task][arm]['resolved']=='True')
            row[arm]=dict(text=(prompt.decode(),record['response.txt'].decode()),
                          passed=passed,patch=bool(patch),seconds=seconds)
        yield row


def totals(data,arm,encoder):
    inp,out=map(sum,zip(*(r[arm][encoder] for r in data)))
    solved=sum(r[arm]['passed'] for r in data)
    return dict(n=len(data),solved=solved,input=inp,output=out,
                tests=round(sum(r[arm]['seconds'] for r in data),2),
                tested=sum(r[arm]['patch'] for r in data),
                unit_cost_at_4x=(inp+4*out)/solved if solved else None)


def retry(data,start,arm,encoder):
    """Keep the first extracted edit; buy extra context only after an empty edit."""
    empty=[row for row in data if not row[start]['patch']]
    first=totals(data,start,encoder)
    extra=totals(empty,arm,encoder)
    fields=('solved','input','output','tested','tests')
    out={k:first[k]+extra[k] for k in fields}
    out['tests']=round(out['tests'],2)
    out['calls']=len(data)+len(empty)
    out['n']=len(data)
    out['graph_calls']=len(data) if start=='G' else len(empty) if arm=='G' else 0
    out['rescued']=extra['solved']
    out['unit_cost_at_4x']=(out['input']+4*out['output'])/out['solved']
    return out


def value(data,encoder):
    result={k:totals(data,k,encoder) for k in 'OGFW'}
    base,extra=result['O'],result['G']
    f=extra['solved']/base['solved']
    result['ratio']=extra['unit_cost_at_4x']/base['unit_cost_at_4x']
    result['break_even_output_weight']=(extra['input']-f*base['input'])/(f*base['output']-extra['output'])
    # Equalize cost per pass by discounting only the additional graph text.
    result['max_marginal_rate']=(f*(base['input']+4*base['output'])-base['input']-4*extra['output'])/(extra['input']-base['input'])
    result['after_empty']={a+'>'+b:retry(data,a,b,encoder) for a,b in ['OG','OF','OW','GO']}
    return result


def main():
    data=list(cases())
    raw=urlopen(f'https://huggingface.co/{MODEL}/resolve/{REVISION}/tokenizer.json',timeout=60).read()
    flash=Tokenizer.from_str(raw.decode())
    other=tiktoken.get_encoding('o200k_base')
    for r in data:
        for k in 'OGFW':
            entry=r[k]
            strings=entry.pop('text')
            entry['flash']=[len(flash.encode(s,add_special_tokens=False).ids) for s in strings]
            entry['o200k']=[len(other.encode_ordinary(s)) for s in strings]
    empty=[r for r in data if not r['O']['patch']]
    out=dict(archive=DIGEST,tokenizer=MODEL,revision=REVISION,tokenizer_sha256=sha256(raw).hexdigest(),
             empty_first_contrasts={k:compare(empty,k,'G') for k in 'FW'},
             contrasts={k:compare(data,k,'G') for k in 'OFW'},repos=len({r['repo'] for r in data}),
             flash=value(data,'flash'),o200k=value(data,'o200k'))
    assert [out['flash'][k]['solved'] for k in 'OGFW']==[227,253,226,225]
    print(out['flash']['after_empty'],out['empty_first_contrasts'],out['o200k']['ratio'])
    Path(__file__).with_name('evidence.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':
    main()

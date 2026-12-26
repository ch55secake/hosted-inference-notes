"""A second full rewrite requested only after a failed first rewrite."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from experiment import rows,run,save
from generate import call,digest,load,prompt

ASK = ("\nPlease try again. Recheck the reasoning against the task and all given examples. "
       "Keep the original interface unchanged. Return only the complete corrected Python code.")


def prompts(root):
    attempted={a['id']:a for a in rows(root/'answers.jsonl') if a['method']=='rewrite'}
    out=[]
    for task,chosen in zip(rows(root/'tasks.jsonl'),rows(root/'chosen.jsonl'),strict=True):
        k=task['id']
        assert chosen['id']==k
        if chosen['meta']['rewrite']['green']:
            continue
        answer=attempted[k]
        assert digest(answer['text'])==chosen['calls']['rewrite']['answer_sha']
        note=run('feedback',task,chosen['picks']['rewrite'])['note']
        msgs=prompt(task,'rewrite')+[dict(role='assistant',content=answer['text']),
                                    dict(role='user',content=note+ASK)]
        out.append(dict(id=k,messages=msgs))
    save(root/'feedback.jsonl',out)
    print(len(out),'retries requested')


def generate(root,model_path,resume):
    model,tok=load(str(model_path.resolve()))
    messages=rows(root/'feedback.jsonl')
    warmup=[dict(role='user',content='Reply with just the Python expression for the sum of 1 and 2.')]
    for _ in range(2):
        print('warmup',call(model,tok,warmup,64),flush=True)
    path=root/'retries.jsonl'
    done=rows(path) if path.exists() else []
    if done and not resume:
        raise FileExistsError(path)
    assert len(done)<=len(messages)
    with path.open('a') as out:
        for i,r in enumerate(messages):
            if i<len(done):
                assert r['id']==done[i]['id']
                text=tok.apply_chat_template(r['messages'],tokenize=False,add_generation_prompt=True)
                assert done[i]['prompt_sha']==digest(text)
                assert done[i]['answer_sha']==digest(done[i]['text'])
                continue
            answer=call(model,tok,r['messages'],512)
            print(json.dumps(dict(id=r['id'],cap=512,**answer),separators=(',',':')),file=out,flush=True)
            if i%10==9 or i+1==len(messages):
                print(i+1,'of',len(messages),'retries',flush=True)


def decide(root,pool):
    tasks={t['id']:t for t in rows(root/'tasks.jsonl')}
    calls=rows(root/'retries.jsonl')
    assert [t['id'] for t in rows(root/'feedback.jsonl')]==[t['id'] for t in calls]
    def choose(r):
        text=r.pop('text')
        assert digest(text)==r['answer_sha']
        result=run('select',tasks[r['id']],dict(rewrite=text))
        return dict(id=r.pop('id'),text=result['picks']['rewrite'],meta=result['meta']['rewrite'],call=r)
    save(root/'second.jsonl',list(pool.map(choose,calls)))


def score(root,pool):
    labels={r['id']:r for r in rows(root/'labels.jsonl')}
    def check(r):
        code=r.pop('text')
        assert digest(code)==r['meta']['sha']
        r['meta'].update(run('audit',labels[r['id']],dict(rewrite=code))['outcomes']['rewrite'])
        return r
    save(root/'second-ledger.jsonl',list(pool.map(check,rows(root/'second.jsonl'))))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('op',choices=['prompts','generate','decide','score'])
    ap.add_argument('root',type=Path)
    ap.add_argument('--model',type=Path)
    ap.add_argument('--workers',type=int,default=3)
    ap.add_argument('--resume',action='store_true')
    args=ap.parse_args()
    if args.op=='prompts':
        prompts(args.root)
    elif args.op=='generate':
        generate(args.root,args.model,args.resume)
    else:
        with ThreadPoolExecutor(args.workers) as pool:
            (decide if args.op=='decide' else score)(args.root,pool)

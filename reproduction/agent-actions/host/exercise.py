"""Local controlled edit exercises. Only the generated invoice is eligible."""
from pathlib import Path
import re,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import run,tags,pack,ensure,SEED
F='invoice.py'
def prepare(cfg,work,profile):
    cfg['model']='lab/gpt-6.3-astra'
    cfg['providers']['lab']['models']['gpt-6.3-astra']={'name':'gpt-6.3-astra'}
    folder=profile/'plugin'
    if folder.exists():
        (folder/'fixture.json').write_bytes(pack({'root':str(work),'paths':[F,'rates.py'],'isolated':True}))

def handle(doc):
    zz=[x['content']for x in doc['messages']if x['role']=='tool']
    hits=re.findall(r'R([1-9][0-9]{5})\nRead file invoice\.py,',str(zz[0]))
    ensure(len(hits)==1,'reading the view marker')
    return hits[0]
def patch(old,path=F,new='    return units * price'):
    return '*** Begin Patch\n*** Update File: '+path+'\n@@\n'+old+'\n+'+new+'\n*** End Patch'
def revise(doc):
    return [('revise',dict(patchText=patch('#-'+handle(doc)+'/2')))]
if __name__=='__main__':
    q=[[('read',dict(path=F))],revise]
    requests,tools,stored=run(q,custom=prepare)
    print(tags(requests[0]),len(requests))
    print([(z['tool'],z['state']['status'],str(z['state'].get('error',''))[:180])for z in tools])
    print([str(m['content'])[:220]for m in requests[-1]['messages']if m['role']=='tool'])
    print('applied',stored[F]==SEED[F].replace('units + price','units * price'))

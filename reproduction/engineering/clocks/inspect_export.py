"""Aggregate the durable timestamps of a single OpenCode session exported to stdin.
Requires adjacent core.py. No file argument, networking, execution or raw content output.
"""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import Census,tool,readclock,TAGS
LIMIT=128*1024*1024
def require(condition):
    if not condition:raise ValueError()
def strict(pairs):
    result={}
    for k,v in pairs:
        require(k not in result)
        result[k]=v
    return result
def read(data):
    require(0<len(data)<=LIMIT)
    doc=json.loads(data.decode('utf-8'),object_pairs_hook=strict,parse_constant=lambda _:require(False))
    require(type(doc)is dict and type(doc.get('info'))is dict and type(doc.get('messages'))is list)
    result=Census()
    ids=set()
    for m in doc['messages']:
        require(type(m)is dict and type(m['type'])is str)
        if m['type']!='assistant':continue
        ident=m['id']
        require(type(ident)is str and len(ident)>0 and ident not in ids)
        ids.add(ident)
        require(type(m['content'])is list)
        items=[]
        for part in m['content']:
            require(type(part)is dict and type(part['type'])is str)
            if part['type']!='tool':continue
            require(type(part.get('name'))is str and type(part.get('state'))is dict)
            items.append(tool(part))
        x=readclock(m)
        if x:require(x[-1]<=2**53-1)
        result.add(x,items)
    require(ids)
    return result.report()
def summarize(report):
    flow=report['flow']
    out={"unit":"ms","decisions":flow['decisions'],"timed_decisions":flow['timed'],
         "tool_events":flow['tool_events'],"included":flow['accepted'],
         "omitted_incomplete":flow['not_completed'],"omitted_clock":flow['invalid_part']+flow['missing_message'],
         "phases":{}}
    if flow['tool_events'] and not flow['accepted']:raise ValueError()
    for tag in TAGS:
        k='all_'+tag
        if k not in report['phases']:continue
        totals=report['phases'][k]
        dist=report['quantiles']['tool_'+k]
        out['phases'][tag]={
            'n':totals['n'],'before_call_ms':totals['input_ms'],
            'call_to_end_ms':totals['called_ms'],'combined_ms':totals['combined_ms'],
            'median_before_call_ms':dist['input_ms']['p50'],
            'median_call_to_end_ms':dist['called_ms']['p50'],
            'median_combined_ms':dist['combined_ms']['p50'],
            'over_1s_from_input':totals['combined_gt_1000'],
            'over_1s_from_call':totals['called_gt_1000']}
    multi=report['batches'].get('all_multi',{})
    out['multi_tool']={k:multi.get(k,0)for k in ('n','tools','message_ms','tail_ms','overlap_ms')}
    out['multi_tool']['ideal_advance_ms']=multi.get('first_ms',0)
    return out
def main():
    try:
        require(sys.argv[1:]==[])
        result=summarize(read(sys.stdin.buffer.read(LIMIT+1)))
        print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
        return 0
    except (Exception,KeyboardInterrupt):
        print('No report. Expected one UTF-8 session export on stdin with durable clocks (128 MiB limit).',file=sys.stderr)
        return 2
if __name__=='__main__':raise SystemExit(main())

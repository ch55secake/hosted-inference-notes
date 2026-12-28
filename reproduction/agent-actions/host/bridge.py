"""Test-only, data-only adapter over completely synthetic requests.

The real client sees separate attributed tool calls. This adapter never runs a
command, touches source, sends traffic, alters credentials or grants authority.
Only the probe's fixed fictional requests enter the controlled client.
"""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'grouping'))
from calls import load,dump,binary,encode,decode,need,Unsupported

def ref(i,j):
    return 'call_lab_'+str(i)+'_'+str(j)

def accept(group, offered):
    calls=decode(load(group))
    need(all(k in offered for k,v in calls))
    return calls

def same(x,y):
    def canonical(z):
        return json.dumps(z,ensure_ascii=False,allow_nan=False,sort_keys=True)
    return canonical(x)==canonical(y)

def fold(history,groups):
    """Bind each group to a complete ordered list of calls AND the corresponding replies.

    Transmission order here is request order. Terminal event completion order is free.
    No parser assumes that a tool's text is an authenticated status field.
    """
    need(type(history)is list and type(groups)is list and 1<=len(groups)<=5)
    pos=0;z=[]
    for i,g in enumerate(groups):
        calls=decode(load(g))
        need(pos<len(history))
        head=history[pos];pos+=1
        need(type(head)is dict and set(head)<={'role','content','tool_calls'} and
             head.get('role')=='assistant' and head.get('content') in (None,''))
        raw=head.get('tool_calls')
        need(type(raw)is list and len(raw)==len(calls))
        for j,(row,(k,v)) in enumerate(zip(raw,calls,strict=True)):
            need(type(row)is dict and set(row)=={'id','type','function'} and
                 row['id']==ref(i,j) and row['type']=='function')
            f=row['function']
            need(type(f)is dict and set(f)=={'name','arguments'} and f['name']==k and
                 same(v,load(binary(f['arguments']))))
        packets=[]
        for j in range(len(calls)):
            need(pos<len(history))
            msg=history[pos];pos+=1
            need(type(msg)is dict and set(msg)=={'role','tool_call_id','content'} and
                 msg['role']=='tool' and msg['tool_call_id']==ref(i,j)
                 and type(msg['content'])is str)
            packets.append(msg['content'])
        gid='unit_'+str(i)
        z.extend([{'role':'assistant','tool_calls':[{'id':gid,'type':'function',
               'function':{'name':'inspect_many','arguments':g.decode('utf8')}}]},
               {'role':'tool','tool_call_id':gid,'content':dump(packets)}])
    need(pos==len(history))
    return z

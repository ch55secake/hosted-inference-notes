// Functional tests for the selection and rewrite contract, using fabricated requests.
import { strict as assert } from "node:assert"
import { prepare, rewrite, hash, keyFor } from "../plugin/checkpoint.mjs"
import { localName, parseRead, choose, signals, evidence, stock } from "../plugin/excerpt.mjs"

let checks=0
function test(value,msg) { assert.ok(value,msg); ++checks }
function eq(a,b) { assert.deepStrictEqual(a,b); ++checks }
function raw(name,count,fn) {
  const rows=Array.from({length:count},(_,j)=>String(j+1)+": "+fn(j+1))
  return "Read file "+name+", lines 1-"+count+"\n"+rows.join("\n")
}
const path="demo.ts",root="/approved",sessionID="session_test"
const cfg={root,enable:true,files:[path],store:"memory"}
const body=raw(path,140,i=>"case_"+i+" = "+("B".repeat(28))+";")
const v=parseRead(path,body,root)
test(v && v.rows.length===140)
const selected=choose(v,new Set([42])), vanilla=choose(v)
test(selected.lo<=42 && selected.hi>=42)
test(vanilla.lo>42)
test(!selected.text.includes("case_1 = "))
test(Buffer.byteLength(selected.text)<=Buffer.byteLength(stock(body)))
test(selected.text.endsWith("[truncated]"))
eq(choose(parseRead(path,raw(path,3,i=>"default_"+i))),null)
eq(stock("α".repeat(1249)+"🫐x"),"α".repeat(1249)+"🫐\n[truncated]")
eq(stock("🫐".repeat(1250)),"🫐".repeat(1250))
eq(choose(parseRead(path,raw(path,2,()=>("X".repeat(2000))))),null)
for (const name of [".","..","../demo.ts","x/../../demo","x//demo","/elsewhere/demo","bad\nname","a/.env","demo/credentials.json","q/privATE-key","auth.json","src/a.pem","foo/./x"]) eq(localName(name,root),null)
eq(parseRead(path,body.replace("\n92: ","\n91: ")),null)
eq(parseRead(path,body.replace("demo.ts","other.ts")),null)
eq(parseRead(path,body+"\n[bad data]"),null)
eq(parseRead(path,body+"\n[Output truncated. Continue reading with offset: 142]"),null)
test(parseRead(path,body+"\n[Output truncated. Continue reading with offset: 141]"))
eq(localName("/approved/demo.ts",root),path)

const hit="Found 1 matches\ndemo.ts:\n  Line 42: "+v.rows[41]
eq([...signals(v,[evidence(hit)])],[42])
eq([...signals(v,[evidence(hit+"! ")])],[])
eq([...signals(v,[evidence(hit),...Array(9).fill([])])],[])
const tool=(name,input,txt)=>({type:"tool",name,state:{input,status:"completed",content:[{type:"text",text:txt}]}})
const grepped=tool("grep",{path:".",pattern:"case_42"},hit)
const read=tool("read",{path},body)
const before=[
 {id:"u", type:"user", text:"Repair the demo."},
 {id:"a", type:"assistant",content:[{type:"reasoning",text:"ignored"},grepped,read]},
 {id:"c", type:"compaction", status:"running"}]
const evt={sessionID,messages:[{role:"tool",content:[{type:"tool-result",name:"read",result:{type:"text",value:body}}]}]}
const printed=p=>"[Assistant tool call]: "+p.name+"("+JSON.stringify(p.state.input)+")\n[Tool result]: "+stock(p.state.content[0].text)
const recent="[User]: "+before[0].text+"\n\n"+printed(grepped)+"\n"+printed(read)
const plan=prepare(before,evt,cfg)
test(plan && plan.records[1].spans.length===1)
test(!JSON.stringify(plan).includes("Repair the demo"))
test(!JSON.stringify(plan).includes(v.rows.at(-1)))
const wrapper=(recentText)=>"<conversation-checkpoint>\nnotice\n\n<summary>\nSafe summary\n</summary>\n\n<recent-context>\n"+recentText+"\n</recent-context>\n</conversation-checkpoint>"
const checkpoint=(id,recentText)=>({id:"c",role:"user",metadata:{keepID:id,recent:recentText},content:[{type:"text",text:wrapper(recentText)}]})
const messages=[checkpoint("u",recent),{role:"user",id:"u2",content:[{type:"text",text:"Continue."}]}]
const stored={id:"c",type:"compaction",summary:"Safe summary",metadata:structuredClone(messages[0].metadata),status:"completed"}
const prior=structuredClone(messages)
const apply=(m=messages,h=stored,b=plan,s=sessionID,q=cfg)=>rewrite(m,h,b,s,q)
const next=apply()
test(!!next)
eq(messages,prior)
eq(next[0].content[0].text,wrapper(recent.replace(stock(body),selected.text)))
test(next[0]!==messages[0] && next[0].content!==messages[0].content && next[0].content[0]!==messages[0].content[0])
eq(next[0].metadata,messages[0].metadata)
eq(next[1],messages[1])
eq(apply(),next)
eq(apply(next),null)
eq(apply(undefined,undefined,undefined,"session_x"),null)
eq(apply(undefined,undefined,undefined,sessionID,{...cfg,root:"/moved"}),null)
eq(apply(undefined,{...stored,native:{messages:[]}}),null)
eq(apply(undefined,{...stored,type:"user"}),null)
eq(apply(undefined,{...stored,id:"different"}),null)
eq(apply(undefined,{...stored,status:"running"}),null)
eq(apply(undefined,{...stored,summary:"wrong"}),null)
eq(apply([{...messages[0],role:"developer"}]),null)
eq(apply([{...messages[0],metadata:undefined}]),null)
eq(apply([{...messages[0],content:[messages[0].content[0],messages[0].content[0]]}]),null)
eq(apply([checkpoint("u",recent+"extra")]),null)
const invalid=structuredClone(plan)
invalid.records[1].spans[0].value="arbitrary"
eq(apply(undefined,undefined,invalid),null)
const wrong=checkpoint("u",recent+"extra")
eq(apply([wrong],{...stored,metadata:wrong.metadata}),null)
const duplicate=checkpoint("u",recent)
duplicate.content[0].text=wrapper(recent)+"\n"+wrapper(recent)
eq(apply([duplicate]),null)
const shorter=checkpoint("a",printed(grepped)+"\n"+printed(read))
test(!!apply([shorter],{...stored,metadata:shorter.metadata}))
eq(prepare(before,{...evt,messages:[]},cfg),null)
eq(prepare(before,evt,{...cfg,files:[]}),null)
eq(prepare(before,evt,{...cfg,files:["*"]}),null)
eq(prepare(before.slice(0,-1),evt,cfg),null)
eq(prepare(before,{...evt,result:{}},cfg),null)
test(keyFor(root,"a")!==keyFor(root,"b") && keyFor(root,"a")!==keyFor("/else","a"))
test(/^[0-9a-f]{64}$/.test(hash("abc")))
console.log(JSON.stringify({checks,status:"pass"}))

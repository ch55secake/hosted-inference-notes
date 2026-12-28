import assert from "node:assert/strict"
import {readFileSync} from "node:fs"
import {ordinary} from "./o200k.mjs"
import {nextInput} from "./next-input.mjs"
import {observePrevious} from "./observer.mjs"

const count=process.argv[2]?ordinary(readFileSync(process.argv[2])):s=>s.length
const model={id:"demo",providerID:"lab"}
const request={kind:"primary",sessionID:"s",model,agent:"build"}
const result=(name,text)=>({type:"tool",name,state:{status:"completed",content:[{type:"text",text}]}})
const msg={type:"assistant",model,agent:"build",
  tokens:{input:1000,cache:{read:0,write:0},output:33,reasoning:7},
  content:[result("read","a"),{type:"text",text:"ignore"},result("grep","b")]}
const expect={next_prompt:1061,increment:61,results:2,previous_generation:40,framing:19,standard_fresh:64,conditional_fresh:64}
const historyOf=messages=>({sessionID:"s",messages})
const frozen=JSON.stringify(msg)
assert.deepEqual(observePrevious(historyOf([msg]),request,model,count),expect)
assert.deepEqual(nextInput(msg,count),expect)
assert.equal(JSON.stringify(msg),frozen)
const second={...msg,tokens:{input:100,cache:{read:128},output:250,reasoning:4},content:[result("glob","x")]}
const a=nextInput(second,()=>1000)
assert.equal(a.standard_fresh,1267)
assert.equal(a.conditional_fresh,1236)
let rejected=0
for(const change of [
  x=>x.type="user",x=>x.type="compaction",x=>x.error={},x=>x.retry={},x=>x.tokens=null,
  x=>x.tokens.input=-1,x=>x.tokens.reasoning=false,x=>x.tokens.output=0,
  x=>x.tokens.cache.write=1,x=>x.tokens.cache.read=NaN,x=>x.tokens.input=0,
  x=>x.content=[],x=>x.content[0].name="unrecognized",x=>x.content[2].state.status="error",
  x=>x.content[0].state.content[0].type="media",x=>x.content[0].state.content[0].text={},
  x=>x.content[2].state.content.push({type:"text",text:"a"}),
  x=>x.content[0].state.content[0].text="X".repeat(2**21),
  x=>x.content=Array(129).fill(result("patch","a"))
]){
  const x=structuredClone(msg); change(x)
  assert.equal(nextInput(x,count),undefined);rejected++
}
for(const patch of [{kind:"title"},{kind:"generate"},{kind:"compaction"},{model:{}},{sessionID:"t"},{agent:"other"},
  {model:{...model,variant:"new"}},{model:{...model,providerID:"test"}}]){
  assert.equal(observePrevious(historyOf([msg]),{...request,...patch},model,count),undefined);rejected++
}
for(const history of [[],[msg,{type:"compaction"}],[msg,{type:"user"}],[msg,{type:"synthetic"}],[msg,{type:"idle"}]]){
  assert.equal(observePrevious(historyOf(history),request,model,count),undefined);rejected++
}
for(const invalid of [()=>NaN,()=>-1,()=>false,()=>{throw Error()}]){
  assert.equal(nextInput(msg,invalid),undefined);rejected++
}
assert.throws(()=>ordinary(Buffer.from("wrong ranks")))
if(process.argv[2]){
  assert.equal(count(""),0)
  assert.throws(()=>count("\udfff"))
  assert.throws(()=>count("~".repeat(65537)))
}
console.log(JSON.stringify({rejected,local_tokenizer:!!process.argv[2]}))

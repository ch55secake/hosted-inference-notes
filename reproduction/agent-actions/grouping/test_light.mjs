/** Synthetic Unicode, refusal, boundary and export tests for the small observer. */
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { spawnSync } from "node:child_process"
import { fileURLToPath } from "node:url"
import { Buffer } from "node:buffer"
import { ordinary,minimumPieces } from "./o200k.mjs"
import { toolReason,withoutRanks } from "./light.mjs"
import { auditExport } from "./report.mjs"
import { nextInput } from "./next-input.mjs"
const root=s=>fileURLToPath(new URL(s,import.meta.url))
const item=(text,output=1)=>({type:"assistant",tokens:{input:9300,output},
  content:[{type:"tool",name:"read",state:{status:"completed",content:[{type:"text",text}]}}]})
const sample=JSON.parse(readFileSync(root("preview-example.json")))
const count=process.argv[2]?ordinary(readFileSync(process.argv[2])):undefined
let seed=119829
const rnd=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed}
const fragments=[" ", "  ","hi", "λ","您好","έ","𠮷","☁","🙂","’s"," 'RE","９", ".","23","☘️","\n","\t","\r\n","🌃","\0","<|endoftext|>","_".repeat(79)]
let total=0,comparisons=0
function prove(x){
  const small=minimumPieces(x),b=Buffer.byteLength(x)
  assert(small<=b&&small>=Math.ceil(b/128))
  const output=1+rnd()%10000
  const msg=item(x,output)
  const lo=small+output+13
  assert.equal(withoutRanks(msg,lo),true)
  assert.equal(withoutRanks(msg,b+output+14),false)
  const estimate=lo+Math.floor(211*(b-small)/9862)
  assert.equal(toolReason(msg),lo>=8192?1:undefined)
  assert.equal(toolReason(msg,true),lo>=8192?1:estimate>=8192?5:undefined)
  const tests=[lo,lo+1,8192,16384,1,output+13+b,output+14+b]
  if(count){
    const exact=count(x)
    assert(small<=exact&&exact<=b)
    assert.equal(nextInput(msg,count).standard_fresh,exact+output+13)
    for(const threshold of tests){
      const got=withoutRanks(msg,threshold)
      if(got!==undefined)assert.equal(got,exact+output+13>=threshold)
    }
  }
  comparisons+=tests.length;total++
}
for(let i=0;i<700;i++)prove(Array.from({length:rnd()%180},()=>fragments[rnd()%fragments.length]).join(""))
for(const c of ["0","─","x"," ","İ","\u0308"])for(const n of [1,2,3,127,128,129,512])prove(c.repeat(n))
prove("x ".repeat(34000))
for(const x of [null,1,"\ud800","\udfff","!".repeat(65537),"x".repeat(2**21+1)]) {
  assert.throws(()=>minimumPieces(x))
  assert.equal(withoutRanks(item(x)),undefined)
  assert.equal(toolReason(item(x),true),undefined)
}
const cases=[
  {...sample,messages:[...sample.messages,sample.messages[0]]},
  {...sample,info:{}},{...sample,messages:[]},{...sample,messages:[{type:"assistant",id:"a",content:[]}]},
  {...sample,messages:[{...sample.messages[1],sessionID:"other"}]}
]
for(const doc of cases)assert.throws(()=>auditExport(doc))
const result=auditExport(sample)
assert.equal(result.strict.tp,3);assert.equal(result.strict.fp,0)
assert.equal(result.with_system.tp,3);assert.equal(result.with_system.fp,1)
const sentinel="SHOULD_NOT_BE_PRINTED_1283702"
sample.messages[0].text=sentinel
const body=JSON.stringify(sample)
const commands=[[],["--approximate"]]
if(count)commands.push([process.argv[2]])
for(const args of commands){
  for(const bad of [false,true]){
    const run=spawnSync(process.execPath,[root("report.mjs"),...args],{input:bad?body+sentinel:body,encoding:"utf8",timeout:10000})
    assert.equal(run.status,bad?2:0)
    assert(!(run.stdout+run.stderr).includes(sentinel))
    if(bad){assert(!run.stdout);assert.match(run.stderr,/^No report/)}
    else assert.deepEqual(JSON.parse(run.stdout).results,result)
  }
}
console.log(JSON.stringify({strings:total,thresholds:comparisons,bad_exports:cases.length,local_tokenizer:!!count}))

import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { ordinary } from "./o200k.mjs"
import { nextInput } from "./next-input.mjs"
import { atLeast } from "./threshold.mjs"
const main=(rows)=>({type:"assistant",tokens:{input:512,output:1,reasoning:0,cache:{read:0}},
  content:rows.map(text=>({type:"tool",name:"read",state:{status:"completed",content:[{type:"text",text}]}}))})
const q=main(["x"]) // 1 + 2 + 8 + 3 + 1 = 15
const bad=()=>{throw new Error("no vocabulary")}
assert.equal(atLeast(q,15,bad),true)
assert.equal(atLeast(q,16,bad),false)
assert.equal(atLeast(main([""]),14,bad),true)
assert.equal(atLeast(main([""]),15,bad),false)
assert.equal(atLeast(main(["one"]),16),undefined)
assert.equal(atLeast(main(["one"]),16,bad),undefined)
for(const item of [null,{},main([]),{...q,error:{}},main(["\ud800"]),main(["\udfff"]),main([" ".repeat(65537)]),
   main(["\u2002".repeat(23000)]),main(["x".repeat(2**21+1)])]){
  assert.equal(atLeast(item,8192,bad),undefined)
}
for(const invalid of [NaN,0,-1,"1",1.5])assert.equal(atLeast(q,invalid,bad),undefined)
let seed=860934
const rnd=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed}
const unicode=["hello","☘️","a"," '","1"," ",">","ü","\u0000","한","設計","\r\n","A".repeat(80)]
const count=process.argv[2]?ordinary(readFileSync(process.argv[2])):s=>Buffer.byteLength(s)
let matches=0
for(let j=0;j<1000;j++){
  const rows=Array.from({length:1+rnd()%5},()=>Array.from({length:rnd()%28},()=>unicode[rnd()%unicode.length]).join(""))
  const m=main(rows)
  m.content[0].name="grep"
  m.tokens.output=1+rnd()%12000
  m.tokens.reasoning=rnd()%500
  const full=nextInput(m,count).standard_fresh
  for(const t of [1,4096,8192,16384,full-1,full,full+1,2**30]){
    assert.equal(atLeast(m,t,()=>count),full>=t);matches++
  }
}
if(process.argv[2]){
  assert.equal(atLeast(main(["!".repeat(65537)]),1,()=>count),undefined)
  assert.equal(atLeast(main(["x ".repeat(65537)]),1,()=>count),true)
}
console.log(JSON.stringify({matches,local_tokenizer:!!process.argv[2]}))

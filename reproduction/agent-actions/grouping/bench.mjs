/** Compare threshold checks on in-memory assistant messages. Counts only.
 * A local ranks file is the only required file. Default cases are generated.
 * --stream accepts JSONL events {"start":true} or {"message":<assistant>}.
 * Only use trusted, bounded material in one process per source.
 */
import { readFileSync } from "node:fs"
import { createInterface } from "node:readline"
import { performance } from "node:perf_hooks"
import { atLeast } from "./threshold.mjs"
import { ordinary } from "./o200k.mjs"
import { nextInput } from "./next-input.mjs"
function check(ok){if(!ok)throw Error("unsupported")}
function* example(){
  for(let run=0;run<8;run++){
    yield {start:true}
    for(let i=0;i<20;i++){
      const rows=Array.from({length:1+i%5},(_,j)=>Array.from(
        {length:((i+1)*13*(run+1)+11*j)%240+1},(_,t)=>String(t+1)+": const active = true\n").join(""))
      yield {message:{type:"assistant",tokens:{input:7500+i,output:33+i,reasoning:7,cache:{read:2497}},
        content:rows.map(text=>({type:"tool",name:"read",state:{status:"completed",content:[{type:"text",text}]}}))}}
    }
  }
}
async function* stream(){
  for await(const line of createInterface({input:process.stdin,crlfDelay:Infinity})){
    check(line.length<32*1024*1024)
    yield JSON.parse(line)
  }
}
async function run(){
  check(process.argv.length===3 || (process.argv.length===4 && process.argv[3]==="--stream"))
  const data=readFileSync(process.argv[2])
  const start=performance.now()
  const count=ordinary(data)
  const startup_us=Math.round((performance.now()-start)*1000)
  const levels=[8192,4096,16384]
  const summary=Object.fromEntries(levels.map(t=>[t,{unknown:0,full:0,above:0,matches:0,sessions:0,loaded:0}]))
  const runs=3
  const timing={full:Array(runs).fill(0),bounded:Array(runs).fill(0)}
  let cases=0,group=-1,block=0,working=[],seen=new Map()
  const report=()=> {
    if(working.length===0)return
    // Warm-up, independent control and per-session load inventory.
    const expected=[]
    for(const [id,m] of working){
      const q=nextInput(m,count)
      expected.push(q===undefined?undefined:q.standard_fresh>=8192)
      for(const t of levels){
        const z=summary[t]
        if(!seen.has(t)||seen.get(t).id!==id){seen.set(t,{id,loaded:false});z.sessions++}
        let paid=false
        const v=atLeast(m,t,()=>{paid=true;return count})
        if(paid){z.full++;if(!seen.get(t).loaded){seen.get(t).loaded=true;z.loaded++}}
        if(v===undefined)z.unknown++
        check(v===(q===undefined?undefined:q.standard_fresh>=t))
        if(v===true)z.above++
        z.matches++
      }
    }
    const quick=m=>atLeast(m,8192,()=>count)
    const slow=m=>{const a=nextInput(m,count);return a===undefined?undefined:a.standard_fresh>=8192}
    for(let r=0;r<runs;r++){
      for(const [label,fn] of (block+r)%2===0?[["full",slow],["bounded",quick]]:[["bounded",quick],["full",slow]]){
        const responses=new Array(working.length)
        const a=performance.now()
        for(let j=0;j<working.length;j++)responses[j]=fn(working[j][1])
        timing[label][r]+=(performance.now()-a)
        check(responses.every((v,i)=>v===expected[i]))
      }
    }
    block++;working=[]
  }
  for await(const event of process.argv[3]?stream():example()){
    if(event.start){group++;continue}
    check(event.message&&group>=0)
    working.push([group,event.message]);cases++
    if(working.length>=128)report()
  }
  report()
  check(cases>0)
  const totals_us=Object.fromEntries(Object.entries(timing).map(([k,v])=>[k,v.map(x=>Math.round(x*1000))]))
  console.log(JSON.stringify({cases,summary,blocks:block,startup_us,totals_us}))
}
try{await run()}catch{
  process.stderr.write("Cannot compare. Check the pinned ranks and input format.\n")
  process.exitCode=2
}

/** Warm in-memory classification cost. Same --stream format as bench.mjs.
 * Cases without --stream use generated labels. No command is dispatched.
 */
import { readFileSync } from "node:fs"
import { performance } from "node:perf_hooks"
import { createInterface } from "node:readline"
import { ordinary } from "./o200k.mjs"
import { atLeast } from "./threshold.mjs"
import { withoutRanks,toolReason } from "./light.mjs"
import { nextInput } from "./next-input.mjs"
const check=b=>{if(!b)throw Error("unsupported")}
async function* inputs(){
  if(process.argv[3]==="--stream"){
    for await(const line of createInterface({input:process.stdin,crlfDelay:Infinity})){
      check(line.length<32*1024*1024)
      const row=JSON.parse(line)
      if(row.start===true)continue
      check(row.message)
      yield row.message
    }
  }else{
    for(let i=1;i<=256;i++){
      const text=Array.from({length:(i*71)%2500+1},(_,j)=>String(j+1)+": let n = 42\n").join("")
      yield {type:"assistant",tokens:{input:9300,output:31},content:[{type:"tool",name:"read",
        state:{status:"completed",content:[{type:"text",text}]}}]}
    }
  }
}
async function run(){
  check(process.argv.length===3||(process.argv.length===4&&process.argv[3]==="--stream"))
  const ranks=readFileSync(process.argv[2])
  const start=performance.now(),count=ordinary(ranks)
  const load_us=Math.round((performance.now()-start)*1000)
  function full(message){
    const d=nextInput(message,count)
    check(d)
    return d.standard_fresh>=8192
  }
  const methods={full,byte:m=>atLeast(m,8192,()=>count),
    hybrid:m=>withoutRanks(m)??full(m),split:m=>withoutRanks(m)===true,
    estimate:m=>toolReason(m,true)!==undefined}
  const tags=Object.keys(methods),size=tags.length
  const totals=Object.fromEntries(tags.map(k=>[k,{alerts:0,higher:0,lower:0,
    elapsed_us:Array(size).fill(0),cpu_us:Array(size).fill(0)}]))
  const panel={cases:0,blocks:0,load_us,bytes:ranks.length,full_after_byte:0,full_after_split:0,totals}
  let rows=[]
  function report(){
    if(!rows.length)return
    const expected=rows.map(full)
    const refs={}
    for(const k of tags){
      const got=rows.map(methods[k])
      refs[k]=got
      for(let j=0;j<rows.length;j++){
        const y=got[j]
        check(typeof y==="boolean")
        if(k==="full"||k==="hybrid"||k==="byte")check(y===expected[j])
        if(k==="split"&&y)check(expected[j])
        const z=totals[k]
        z.alerts+=Number(y)
        z.higher+=Number(y&&!expected[j])
        z.lower+=Number(!y&&expected[j])
      }
    }
    for(const m of rows){
      if(atLeast(m,8192)===undefined)panel.full_after_byte++
      if(withoutRanks(m)===undefined)panel.full_after_split++
    }
    for(let r=0;r<size;r++)for(let step=0;step<size;step++){
      const k=tags[(step+r+panel.blocks)%size],fn=methods[k],output=new Array(rows.length)
      const before=process.cpuUsage(),a=performance.now()
      for(let j=0;j<rows.length;j++)output[j]=fn(rows[j])
      const b=performance.now(),spent=process.cpuUsage(before)
      totals[k].elapsed_us[r]+=1000*(b-a)
      totals[k].cpu_us[r]+=spent.user+spent.system
      check(output.every((v,i)=>v===refs[k][i]))
    }
    panel.cases+=rows.length
    rows=[]
    panel.blocks++
  }
  for await(const m of inputs()){rows.push(m);if(rows.length===128)report()}
  report()
  check(panel.cases>0)
  for(const v of Object.values(totals))v.elapsed_us=v.elapsed_us.map(Math.round)
  console.log(JSON.stringify(panel))
}
try{await run()}catch{
  process.stderr.write("No timing report. Supply a supported local ranks file and trusted input.\n")
  process.exitCode=2
}

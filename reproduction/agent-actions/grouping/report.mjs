/** Passive retrospective replay for one trusted OpenCode v2 export.
 * Each observed primary route is evaluated as if approved separately.
 * The live adapter instead requires an explicit route. No implicit install.
 */
import { readFileSync } from "node:fs"
import { pathToFileURL } from "node:url"
import { ordinary } from "./o200k.mjs"
import { warning } from "./boundary.mjs"
const need=b=>{if(!b)throw Error("unsupported export")}
const word=x=>typeof x==="string" && x.length>0
export function decision(history,request,route,getCount,approximate=false){
  const hit=warning(history,request,route,getCount,false,approximate)
  if(hit)return hit.reason===5?1:hit.reason
  // A system record cannot affect a prediction for a directly adjacent tool.
  const end=history.messages.at(-1)
  if(end?.type==="user" || end?.type==="synthetic"){
    const extra=warning(history,request,route,getCount,true)
    if(extra?.reason===3)return 4
  }
  return 0
}

export function table(){
  const row=()=>({n:0,large:0,volume:0,flagged:0,tp:0,fp:0,fn:0,tn:0,captured:0})
  const summary={tool:row(),after_compaction:row(),resumed:row(),extra_system:row(),strict:row(),with_system:row()}
  const tally=(r,alert,y)=>{
    const high=y>=8192
    r.n++
    if(high){r.large++;r.volume+=y}
    if(alert)r.flagged++
    if(alert&&high)r.captured+=y
    r[alert?(high?"tp":"fp"):(high?"fn":"tn")]++
    need(Number.isSafeInteger(r.volume))
  }
  function add(reason,input){
    need(Number.isSafeInteger(input) && input>=0 && input<=1000000000)
    need(Number.isSafeInteger(reason) && reason>=0 && reason<=4)
    tally(summary.tool,reason===1,input)
    tally(summary.after_compaction,reason===2,input)
    tally(summary.resumed,reason===3,input)
    tally(summary.extra_system,reason===4,input)
    tally(summary.strict,reason>0&&reason<=3,input)
    tally(summary.with_system,reason>0,input)
  }
  return {summary,add}
}

export function auditExport(doc,getCount,approximate=false){
  const sessionID=doc?.info?.id
  need(word(sessionID)&&Array.isArray(doc.messages))
  const history={sessionID,messages:[]}
  const totals=table(),seen=new Set()
  for(const message of doc.messages){
    need(word(message?.type)&&word(message.id)&&!seen.has(message.id))
    seen.add(message.id)
    need(message.sessionID===undefined||message.sessionID===sessionID)
    if(message.type==="assistant"){
      const route=message.model
      need(word(route?.id)&&word(route.providerID)&&word(message.agent)&&Array.isArray(message.content))
      const request={sessionID,agent:message.agent,model:route,kind:"primary"}
      const reason=decision(history,request,route,getCount,approximate)
      // Score only after making the prediction. Missing input counts as zero.
      totals.add(reason,message.tokens?.input??0)
    }
    history.messages.push(message)
    if(history.messages.length>65)history.messages.shift()
  }
  need(totals.summary.strict.n>0)
  return totals.summary
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  try{
    need([2,3].includes(process.argv.length))
    let count
    const approximate=process.argv[2]==="--approximate"
    if(!approximate&&process.argv[2])count=ordinary(readFileSync(process.argv[2]))
    const pieces=[]
    let n=0
    for await(const data of process.stdin){
      n+=data.length
      need(n<=128*1024*1024)
      pieces.push(data)
    }
    const doc=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(Buffer.concat(pieces)))
    const results=auditExport(doc,count?()=>count:undefined,approximate)
    console.log(JSON.stringify({vocabulary:!!count,approximate,results},null,2))
  }catch{
    console.error("No report. Use one trusted v2 export on stdin and optionally --approximate or a pinned local ranks file.")
    process.exitCode=2
  }
}

/** Data-only lab extension. No file reads, subprocesses or provider requests here. */
import { quotations } from "./quotation.ts"
import { Plugin, Tool } from "@opencode/plugin/effect"
import { Effect } from "effect"

const read = (s: unknown) => {
  if (typeof s !== "string" || s.length > 1150) return
  const found = /^r(?:(?:([1-9][0-9]{0,7}):([1-9][0-9]{0,7})?)|([1-9][0-9]{0,7}))? ([A-Za-z0-9_-][A-Za-z0-9._+-]*(?:\/[A-Za-z0-9_-][A-Za-z0-9._+-]*)*)$/.exec(s)
  if (!found || found[0] !== s) return
  const offset = Number(found[1] || 1)
  const limit = Number(found[2] || found[3] || 1)
  if (limit > 2000) return
  return {path:found[4], ...(found[1] ? {offset} : {}), ...(found[2] || found[3] ? {limit} : {})}
}

export default Plugin.define({
  id:"hin-read-groups",
  effect:ctx=>Effect.gen(function*(){
    yield* quotations(ctx)
    yield* ctx.tool.transform(editor=>{
      editor.add({
        name:"reads",
        description:"Request 2–12 independent native reads. Each q item is 'r path', 'rLIMIT path' or 'rOFFSET:LIMIT path'. Use relative paths and positive decimal line counts.",
        input:{type:"object",properties:{q:{type:"array",minItems:2,maxItems:12,items:{type:"string"}}},required:["q"],additionalProperties:false},
        options:{codemode:false,permission:"read"},
        execute:(input:any,call)=>Effect.gen(function*(){
          const requests = Array.isArray(input?.q) ? input.q.map(read) : []
          if (call.codemode || call.automation || requests.length<2 || requests.length>12 ||
              requests.some((p:any)=>!p) || Object.keys(input).length!==1) {
            return yield* new Tool.Error({message:"Request rejected before reading. Use the individual native tools."})
          }
          const got = yield* Effect.forEach(requests, (args:any,index:number)=>
            call.tool.call("read",args).pipe(Effect.match({
              onFailure: (e:any) => ({ok:false, index, parts:[], message:(e?.message || "Read failed").slice(0,512)}),
              onSuccess: (result:any) => ({ok:true,index,message:"",parts:typeof result.content==="string"?
                [{type:"text",text:result.content}]:result.content})
            })),{concurrency:4})
          const content:any[]=[]
          for (const rec of got) {
            content.push({type:"text",text:"Read "+(rec.index+1)+(rec.ok?"\n":" failed. "+rec.message+"\n")})
            if(rec.ok && Array.isArray(rec.parts)) content.push(...rec.parts)
          }
          if(!got.some((x:any)=>x.ok)) return yield* new Tool.Error({message:content.map(x=>x.text).join("")})
          return {content,metadata:{outcomes:got.map((r:any)=>r.ok?"ok":"error")}}
        })
      })
    })
  })
})

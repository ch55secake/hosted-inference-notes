/** Timing-only extension for the disposable fixture. Never edits the request. */
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFileSync, readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { ordinary } from "./o200k.mjs"
import { nextInput } from "./next-input.mjs"
export default Plugin.define({
  id:"hin-instrument",
  effect:ctx=>Effect.gen(function*(){
    const file=fileURLToPath(import.meta.url)
    if(!/^\/private\/tmp\/hin-wire-[a-zA-Z0-9_-]+\/profile\/meter\/server\.ts$/.test(file))return
    const base=file.slice(0,-"meter/server.ts".length)
    const now=()=>performance.now()
    const record=(x:object)=>appendFileSync(base+"early",JSON.stringify(x)+"\n")
    const begin=now()
    const count=ordinary(readFileSync(base+"ranks"))
    record({type:"load",ms:now()-begin})
    let ready=0,contexts=0
    yield* ctx.session.hook("context",(ev:any)=>Effect.gen(function*(){
      const id=contexts++
      const a=now()
      const history:any=yield* ctx.session.context({sessionID:ev.sessionID})
      const b=now()
      const selected=history.at(-1)
      const estimate=nextInput(selected,count)
      const c=now()
      if(estimate)ready++
      record({type:"context",index:id,number:history.length,is_assistant:selected?.type==="assistant",
         has_usage:!!selected?.tokens,first:history[0]?.type==="user",ready,estimate,context:b-a,count:c-b,ms:c-a})
    }).pipe(Effect.catchCause(()=>Effect.sync(()=>record({type:"problem"})))))
    for(const key of ["model.request","http.request"] as const){
      let n=0
      yield* ctx.session.hook(key,(e:any)=>Effect.sync(()=>{
        if(e.kind==="primary")record({type:key,index:n++,contexts,ready})
      }))
    }
  })
})

/** Inert model and temporary fixture only. */
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFileSync, readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { ordinary } from "./o200k.mjs"
import { attachMeter } from "./meter.ts"

export default Plugin.define({
  id:"hin-guarded-fixture",
  effect:ctx=>Effect.gen(function*(){
    const file=fileURLToPath(import.meta.url)
    if(!/^\/private\/tmp\/hin-wire-[a-zA-Z0-9_-]+\/profile\/meter\/server\.ts$/.test(file))return
    const base=file.slice(0,-"meter/server.ts".length)
    const count=ordinary(readFileSync(base+"ranks"))
    const mode=readFileSync(base+"test","utf8")
    const note=(row:object)=>appendFileSync(base+"early",JSON.stringify(row)+"\n")
    const route={providerID:"lab",variant:mode==="variant"?"different":"default",id:mode==="wrong"?"different":"solve"}
    let hits=0
    yield* attachMeter(ctx,route,count,(estimate)=>{
      note({estimate,index:hits++})
      if(mode==="throw")throw Error("synthetic")
    })
    yield* ctx.session.hook("http.request",(event:any)=>Effect.sync(()=>{
      if(event.kind==="primary")note({seen:hits})
    }))
  })
})

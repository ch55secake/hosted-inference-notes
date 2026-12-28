/** Temporary marker for an inert, disposable test profile only. */
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFileSync,readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { ordinary } from "./o200k.mjs"
import { attachWarning } from "./warn.ts"

export default Plugin.define({
  id:"hin-boundary-test",
  effect:ctx=>Effect.gen(function*(){
    const file=fileURLToPath(import.meta.url)
    if (!/^\/private\/tmp\/hin-wire-[a-zA-Z0-9_-]+\/profile\/meter\/server\.ts$/.test(file))return
    const base=file.slice(0,-"meter/server.ts".length)
    const mode=readFileSync(base+"mode","utf8")
    const note=(v:object)=>appendFileSync(base+"records",JSON.stringify(v)+"\n")
    const route={providerID:"lab",id:mode==="wrong"?"other":"solve",variant:mode==="variant"?"other":"default"}
    const count=["light","estimate"].includes(mode)?undefined:ordinary(readFileSync(base+"ranks"))
    let seen=0
    yield* attachWarning(ctx,route,count?()=>count:undefined,(signal)=>{
      if(!Object.isFrozen(signal))throw Error("mutable")
      seen++
      note({signal})
      if(mode==="throw")throw Error("deliberate callback failure")
    },{allowSystem:mode==="system",approximate:mode==="estimate"})
    yield* ctx.session.hook("http.request",(e:any)=>Effect.sync(()=>{
      note({seen,primary:e.kind==="primary"})
    }))
  })
})

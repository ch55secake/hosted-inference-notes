/** Synthetic notification timing only, for disposable lab profiles. */
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { existsSync, appendFileSync } from "node:fs"
import { fileURLToPath } from "node:url"

export default Plugin.define({
  id:"hin-clock-receiver",
  effect:ctx=>Effect.gen(function*(){
    const file=fileURLToPath(import.meta.url)
    if (!/^\/private\/tmp\/hin-wire-[a-zA-Z0-9_-]+\/profile\/meter\/server\.ts$/.test(file)) return
    const base=file.slice(0,-"meter/server.ts".length)
    for (const hook of ["model.request","http.request"] as const) {
      let seen=0
      yield* ctx.session.hook(hook,(e:any)=>Effect.sync(()=>{
        if (e.kind!=="primary") return
        const ready=existsSync(base+"ready-"+seen)
        appendFileSync(base+"marks",JSON.stringify([hook,seen,ready])+"\n")
        seen++
      }))
    }
  })
})

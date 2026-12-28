/** OpenCode 2.6.7 adapter for one explicit, compatible primary route.
 * The callback must be synchronous, local and bounded. Use undefined for a
 * vocabulary-free warning or a getter for a preloaded ordinary counter. No installed settings or storage.
 */
import { Effect } from "effect"
import { warning } from "./boundary.mjs"

type Route = {id:string,providerID:string,variant?:string}
type Signal = Readonly<{reason:number,threshold:number}>

export function attachWarning(ctx:any, route:Route, getCount:undefined|(()=>((s:string)=>number)),
                              report:(signal:Signal)=>void, options:{allowSystem?:boolean,approximate?:boolean}={}) {
  const expected = Object.freeze({...route})
  const system=options.allowSystem===true, approximate=options.approximate===true
  return ctx.session.hook("model.request",(event:any)=>Effect.gen(function*(){
    if (event.kind !== "primary" || event.model?.providerID !== expected.providerID ||
        event.model?.id !== expected.id || event.model?.variant !== expected.variant ||
        !event.sessionID || event.retry || event.error) return
    const sessionID = event.sessionID
    const messages = yield* ctx.session.context({sessionID})
    const signal = warning({sessionID,messages},event,expected,getCount,system,approximate)
    if (signal) {
      try {report(signal)} catch {}
    }
  }).pipe(Effect.catch(()=>Effect.void)))
}

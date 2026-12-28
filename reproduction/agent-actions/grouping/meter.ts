/** Example for a compatible OpenCode 2.6.7 effect extension.
 * Pass a pinned, preloaded counter, an explicit route and a synchronous
 * local reporting function. No automatic registration, I/O or settings.
 * The observer cannot know about unrecorded changes to the prompt.
 */
import { Effect } from "effect"
import { observePrevious } from "./observer.mjs"

type Route = { id:string, providerID:string, variant?:string }
type Numbers = Readonly<Record<string,number>>

export function attachMeter(ctx:any, route:Route, count:(s:string)=>number,
                            report:(numeric:Numbers)=>void){
  const expected=Object.freeze({...route})
  return ctx.session.hook("model.request",(event:any)=>Effect.gen(function*(){
    if(event.kind!=="primary" || event.model?.id!==expected.id ||
        event.model.providerID!==expected.providerID || event.model.variant!==expected.variant)return
    const sessionID=event.sessionID
    const messages=yield* ctx.session.context({sessionID})
    const value=observePrevious({sessionID,messages},event,expected,count)
    // A broken local display should not cause a retry or a second dispatch.
    if(value)try{report(Object.freeze(value))}catch{}
  }).pipe(Effect.catch(()=>Effect.void)))
}

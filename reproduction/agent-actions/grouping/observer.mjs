/** A passive pre-request observer. Use in one known, compatible route.
 * An outer adapter must supply the session's current chronological context,
 * including any intervening events. It must invalidate on compaction, model
 * changes or retry, and pass a primary request. A successful result contains
 * only numeric fields. No prompt is written or request dispatched here.
 */
import { nextInput } from "./next-input.mjs"
export function observePrevious(history, request, expected, count){
  try{
    const messages=history?.messages
    if(!Array.isArray(messages)||!messages.length||request.kind!=="primary")return
    const last=messages.at(-1)
    if(!last || last.type!=="assistant" || history.sessionID!==request.sessionID)return
    if(last.sessionID!==undefined && request.sessionID!==last.sessionID)return
    const {id,providerID,variant}=expected
    const required=[id,providerID,request.sessionID]
    if(!required.every(s=>typeof s==="string"&&s.length>0))return
    if(variant!==undefined && (typeof variant!=="string"||!variant))return
    if(![request.model,last.model].every(x=>x?.id===id && x.providerID===providerID && x.variant===variant))return
    if(last.agent!==request.agent||typeof last.agent!=="string"||!last.agent)return
    return nextInput(last,count)
  }catch{return}
}

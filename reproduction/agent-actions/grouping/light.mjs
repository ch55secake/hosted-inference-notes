/** Three-valued threshold check without token ranks.
 * true and false refer to the local ordinary-count formula only.
 * undefined includes every ambiguous or unsupported case.
 */
import { Buffer } from "node:buffer"
import { nextInput } from "./next-input.mjs"
import { atLeast } from "./threshold.mjs"
import { minimumPieces } from "./o200k.mjs"

function evaluate(message,level,approximate){
  if(!Number.isSafeInteger(level)||level<=0)return
  // If byte bounds decide the comparison no regular-expression pass is needed.
  const coarse=atLeast(message,level)
  if(coarse!==undefined)return coarse
  let octets=0
  const lower=nextInput(message,text=>{
    octets+=Buffer.byteLength(text,"utf8")
    return minimumPieces(text)
  })
  if(!lower)return
  if(lower.standard_fresh>=level)return true
  if(lower.standard_fresh+octets-lower.results<level)return false
  // A fit on 2,377 earlier pairs. This path is explicitly opt-in and
  // distinct from a decision implied by the lower bound.
  if(approximate && level===8192 &&
      lower.standard_fresh+Math.floor((octets-lower.results)*211/9862)>=level)
    return "estimate"
}

export function withoutRanks(message,level=8192){
  return evaluate(message,level,false)
}

export function toolReason(message,approximate=false){
  const result=evaluate(message,8192,approximate===true)
  if(result===true)return 1
  if(result==="estimate")return 5
}

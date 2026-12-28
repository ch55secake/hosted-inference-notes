/** Same standard fresh-input alert as nextInput(...).standard_fresh >= level.
 * A result is true, false or undefined (no supported estimate). The callback,
 * if supplied, must return the memoized ordinary counter from o200k.mjs.
 * A caller needing the exact numeric estimate should use nextInput directly.
 * Use only within the same route and adjacency guard as the numeric rule.
 */
import { Buffer } from "node:buffer"
import { nextInput } from "./next-input.mjs"
const malformed=/[\p{Cs}]/u

export function atLeast(message, level, getCount){
  if(!Number.isSafeInteger(level)||level<=0)return
  let low=0,high=0,check=false
  const base=nextInput(message,text=>{
    if(malformed.test(text))throw new Error("unsupported text")
    const bytes=Buffer.byteLength(text,"utf8")
    // The ordinary implementation refuses a split piece over 65,536
    // bytes. A longer whole result may contain such a piece.
    if(bytes>65536)check=true
    low+=Math.ceil(bytes/128)
    high+=bytes
    return 0
  })
  if(!base)return
  if(!check){
    if(base.standard_fresh+low>=level)return true
    if(base.standard_fresh+high<level)return false
  }
  if(typeof getCount!=="function")return
  try{
    const estimate=nextInput(message,getCount())
    if(estimate)return estimate.standard_fresh>=level
  }catch{return}
}

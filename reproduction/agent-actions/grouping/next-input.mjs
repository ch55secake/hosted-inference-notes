/** Forecast an adjacent primary step. Input is one completed assistant message.
 * The caller must confirm adjacency, the same session/model and supported client.
 * Returns numeric counts or undefined. No settings, dispatch or network access.
 */
const supported=new Set(["read","shell","glob","grep","patch"])
const valid=v=>Number.isSafeInteger(v) && v>=0 && v<=1000000000
export function nextInput(message,count){
  try{
    if(message?.type!=="assistant"||message.error||message.retry||!Array.isArray(message.content))return
    const data=message.tokens
    const c=data?.cache?.read??0
    const v=data?.output
    const r=data?.reasoning??0
    const f=data?.input
    if(![f,v,r,c].every(valid)||!v||!(c+f)||(data.cache?.write??0)!==0)return
    const items=message.content.filter(x=>x.type==="tool")
    if(!items.length||items.length>128)return
    let results=0,size=0,framing=2
    for(const item of items){
      if(!supported.has(item.name)||item.state?.status!=="completed")return
      const rows=item.state.content
      if(!Array.isArray(rows)||rows.length!==1||rows[0].type!=="text"||typeof rows[0].text!=="string")return
      size+=rows[0].text.length
      if(size>2097152)return
      const units=count(rows[0].text)
      if(!valid(units))return
      results+=units
      framing+=8+(item.name==="grep"?1:0)
    }
    const increment=v+r+results+framing
    const next_prompt=c+f+increment
    const standard_fresh=increment+3
    const conditional_fresh=c>0&&c%128===0
      ? next_prompt-128*(Math.floor((c+f)/128)+Math.floor((v+r)/128))
      : standard_fresh
    return {next_prompt,increment,results,previous_generation:v+r,framing,standard_fresh,conditional_fresh}
  }catch{return}
}

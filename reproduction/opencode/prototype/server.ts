// OpenCode v2 research plugin. It is inert without an explicit trusted file list.
// A change to any allowed source makes this particular list stale.
import { Plugin } from "@opencode/plugin"
import { readFileSync, realpathSync, lstatSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import { pathToFileURL } from "node:url"
import { createHash } from "node:crypto"
import { select } from "./selector.mjs"
const digest=(text:any)=>createHash("sha256").update(text).digest("hex")
const policyURL=new URL("./policy.json",import.meta.url)
const resultURL=new URL("./measurement.json",import.meta.url)
export default Plugin.define({
  id:"hin-ranges",
  async setup(ctx){
    const directory=ctx.location.directory
    let policy
    try { policy=JSON.parse(readFileSync(policyURL,'utf8')) } catch { return }
    if (!directory || directory!==policy.root || realpathSync(directory)!==directory) return
    if (!["addresses","excerpts"].includes(policy.mode) || !Array.isArray(policy.files) ||
      policy.files.length>512 || policy.files.length===0) return
    const record=(data:unknown)=>{
      if(policy.measure===true)try{writeFileSync(resultURL,JSON.stringify(data),{mode:0o600})}catch{}
    }
    await ctx.session.hook("prompt",async event=>{
      try {
        const msg=event.prompt
        if(!msg.text.trim()||msg.files?.length||msg.skills?.length||msg.agents?.length)return
        if(policy.request && digest(msg.text)!==policy.request)return
        const session=await ctx.session.get({sessionID:event.sessionID})
        if(session.parentID || session.location?.directory!==directory)return
        const start=performance.now()
        const files=[]
        let bytes=0
        for(const {path,sha256} of policy.files){
          if(typeof path!=="string" || !/^[A-Za-z0-9_/-][A-Za-z0-9_./-]*\.(py|js)$/.test(path) ||
            path.split('/').some(p=>!p || p.startsWith('.') || p==="node_modules" || p==="vendor"))return
          const absolute=join(directory,path)
          if(realpathSync(absolute)!==absolute)return
          const stat=lstatSync(absolute)
          bytes+=stat.size
          if(!stat.isFile()||stat.nlink!==1||stat.size>1048576||bytes>4194304)return
          const data=readFileSync(absolute)
          if(digest(data)!==sha256||data.includes(0))return
          const source=data.toString("utf8")
          if(!Buffer.from(source).equals(data))return
          files.push({path,source})
        }
        const regions=select(files,msg.text)
        const manifest=regions.map(({text,...m})=>({...m,sha256:digest(text)}))
        if(regions.length){
          if(policy.mode==="addresses"){
            msg.text+="\nSource ranges (inclusive)\n"+regions.map(r=>r.name).join("\n")+"\n"
          }else{
            msg.files??=[]
            for(const r of regions){
              const url=pathToFileURL(join(directory,r.path))
              url.search="?start="+r.start+"&end="+r.end
              msg.files.push({uri:url.href,name:r.name})
            }
          }
        }
        record({mode:policy.mode,ms:performance.now()-start,manifest,bytes})
      }catch{record({mode:policy.mode,error:true})}
    })
  }
})

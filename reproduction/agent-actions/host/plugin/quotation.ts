/** Single-file lab guard. Active only in an isolated fixture with a trusted policy.
 * No file in the target tree is opened here. Both reads and writes use OpenCode.
 */
import { Tool } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { readFileSync, lstatSync, realpathSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { randomInt } from "node:crypto"

const parsePath = (path: string) => typeof path==="string" && path.length<=200 &&
  /^[A-Za-z0-9_-][A-Za-z0-9._+-]*(?:\/[A-Za-z0-9_-][A-Za-z0-9._+-]*)*$/.test(path) && !/[\r\n]/.test(path)

type Evidence = { path:string, id:string, lines:string[], key:string, message:string }
const marker = /^R([1-9][0-9]{5})\n/
const single = (r:any) => typeof r?.content==="string" ? r.content :
  Array.isArray(r?.content) && r.content.length===1 && r.content[0].type==="text" ? r.content[0].text : undefined

export function complete(value: unknown, path: string) {
  if (typeof value!=="string" || value.length>64000 || /[\0\r\uFEFF]/.test(value) || !parsePath(path)) return
  const [header,...xs]=value.split("\n")
  if (!xs.length || xs.length>500 || header!=="Read file "+path+", lines 1-"+xs.length) return
  const lines:string[]=[]
  for (let i=0;i<xs.length;i++) {
    const prefix=String(i+1)+": "
    if (!xs[i].startsWith(prefix) || xs[i].length>1000) return
    lines.push(xs[i].slice(prefix.length))
  }
  return lines
}

export function materialize(text:unknown, key:string, message:string, records:Map<string,Evidence>) {
  if (typeof text!=="string" || text.length>64000 || /[\0\r\uFEFF]/.test(text)) return
  const lines=text.split("\n")
  if (lines.at(-1)==="") lines.pop()
  if (lines.length<5 || lines[0]!=="*** Begin Patch" || !lines[1].startsWith("*** Update File: ") ||
      lines[2]!=="@@" || lines.at(-1)!=="*** End Patch") return
  const path=lines[1].slice("*** Update File: ".length)
  if (!parsePath(path)) return
  let previous=0
  let first=0
  let ref: Evidence | undefined
  let minus=0
  const old:string[]=[]
  const patch=lines.slice(0,3)
  for (const segment of lines.slice(3,-1)) {
    if (segment.startsWith("+")) {patch.push(segment);continue}
    const m=/^#([ -])([1-9][0-9]{5})\/([1-9][0-9]{0,2})(?:-([1-9][0-9]{0,2}))?$/.exec(segment)
    if (!m) return
    const [,role,id,start,last]=m
    const lo=Number(start),hi=Number(last||start)
    const current=records.get(id)
    if (!current || current.key!==key || current.message===message || current.path!==path ||
        (ref && ref.id!==current.id) || hi<lo || hi>current.lines.length || (previous && lo!==previous+1)) return
    ref=current
    if (!first) first=lo
    for (let i=lo;i<=hi;i++) {
      old.push(current.lines[i-1])
      patch.push(role+current.lines[i-1])
      if (role==="-") minus++
    }
    previous=hi
  }
  if (!ref || !minus || !old.some(v=>v.trim())) return
  let hits=0
  for (let i=0;i+old.length<=ref.lines.length;i++) {
    if (old.every((v,k)=>ref!.lines[i+k]===v)) {
      if (i+1!==first) return
      hits++
    }
  }
  if (hits!==1) return
  patch.push("*** End Patch")
  return {ref,body:patch.join("\n")}
}

function enabled(root?:string): Set<string> | undefined {
  // The lab runner creates a policy next to this file, outside its disposable task.
  // A missing policy leaves all edit behavior and read text untouched.
  try {
    if (!root || realpathSync(root)!==root || !/^\/private\/tmp\/hin-wire-[a-zA-Z0-9_-]+\/work$/.test(root)) return
    const path=fileURLToPath(new URL("./fixture.json",import.meta.url))
    const info=lstatSync(path)
    if (!info.isFile() || info.nlink!==1 || info.size>2048 || realpathSync(path)!==path ||
        path!==root.slice(0,-4)+"profile/plugin/fixture.json") return
    const cfg=JSON.parse(readFileSync(path,"utf-8"))
    if (cfg.root!==root || cfg.isolated!==true || !Array.isArray(cfg.paths) ||
        !cfg.paths.length || cfg.paths.length>32 || !cfg.paths.every(parsePath)) return
    return new Set(cfg.paths)
  } catch { return }
}

export function quotations(ctx:any) {
  return Effect.gen(function*() {
    const allow=enabled(ctx.location?.directory)
    if (!allow) return
    const records=new Map<string,Evidence>()
    const used=new Set<string>()
    const scope=(x:any)=>JSON.stringify([x.sessionID,x.agent])
    const fail=(message:string)=>new Tool.Error({message})
    yield* ctx.tool.hook("execute.after", (e:any)=>Effect.sync(()=>{
      if(e.codemode || e.tool!=="read" || e.status!=="completed" || !allow.has(e.input?.path) ||
         e.input.offset!==undefined || e.input.limit!==undefined || used.size>=1024) return
      const path=e.input.path,text=single(e.result),lines=complete(text,path)
      if (!lines) return
      let id=String(randomInt(100000,1000000))
      while (used.has(id)) id=String(randomInt(100000,1000000))
      used.add(id)
      if (records.size>=128) records.delete(records.keys().next().value!)
      records.set(id,{id,path,lines,key:scope(e),message:e.messageID})
      const body="R"+id+"\n"+text
      e.result={...e.result,content:typeof e.result.content==="string" ? body : [{type:"text",text:body}]}
    }))
    yield* ctx.tool.transform((editor:any)=>{
      const native = editor.get("patch")
      if (!native?.output) return
      editor.add({
        name:"revise",
        description:"One native patch on a single fully read file. Use one @@ hunk. Quote exact removed rows as #-ID/START-END, context as # ID/START-END, with the six digits after R. Use + for new lines.",
        input:{type:"object",properties:{patchText:{type:"string"}},required:["patchText"],additionalProperties:false},
        freeform:{type:"text",field:"patchText"},
        output:native.output,
        options:{codemode:false,permission:"edit"},
        execute:(input:any,call:any)=>Effect.gen(function*() {
          if (call.codemode || call.automation || !input || Object.keys(input).length!==1) return yield* fail("Unsupported request.")
          const k=scope(call)
          const action=materialize(input.patchText,k,call.messageID,records)
          if (!action) return yield* fail("No unique, matching quotation. Read again or use the native patch.")
          const {ref,body}=action
          records.delete(ref.id)
          const fresh=yield* call.tool.call("read",{path:ref.path})
          const lines=complete(single(fresh)?.replace(marker,""),ref.path)
          if (!lines || lines.length!==ref.lines.length || lines.some((v,i)=>v!==ref.lines[i]))
            return yield* fail("The displayed version changed. Read again.")
          // This check and native application are separate operations.
          return yield* call.tool.call("patch",{patchText:body})
        })
      })
    })
  })
}

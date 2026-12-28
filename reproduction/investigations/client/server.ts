/** Test tool for generated fixtures only. All source access is through native reads. */
import { Plugin, Tool } from "@opencode/plugin/effect"
import { Effect } from "effect"

function validPath(p: unknown): p is string {
  return typeof p === "string" && p.length <= 60 && /^[A-Za-z0-9_-]+\.(?:txt|py)$/.test(p)
    && !/[\r\n]/.test(p)
}
function single(r: any) {
  if (typeof r?.content === "string") return r.content
  const c = r?.content
  return Array.isArray(c) && c.length === 1 && c[0]?.type === "text" ? c[0].text : undefined
}
function valid(s: any) {
  if (!s || Object.keys(s).length !== 2 || !validPath(s.config) || !Array.isArray(s.cases)
      || s.cases.length < 2 || s.cases.length > 8) return false
  const keys = new Set<string>()
  const paths = new Set<string>([s.config])
  for (const entry of s.cases) {
    if (!entry || Object.keys(entry).length !== 2 || typeof entry.key !== "string" ||
        !/^[a-z][a-z0-9]{0,15}$/.test(entry.key) || /[\r\n]/.test(entry.key) ||
        !validPath(entry.path) || keys.has(entry.key) || paths.has(entry.path)) return false
    keys.add(entry.key)
    paths.add(entry.path)
  }
  return true
}
const bad = (message:string)=>new Tool.Error({message})

export default Plugin.define({
  id: "hin-conditional-reads",
  effect: ctx => Effect.gen(function*(){
    yield* ctx.tool.transform(editor=>{
      editor.add({
        name: "read_case",
        description: "Read one configuration containing exactly 'route = KEY', then read the file paired with KEY. Supply 2 to 8 distinct local filenames and keys.",
        input: {type:"object", properties:{
          config:{type:"string"}, cases:{type:"array",minItems:2,maxItems:8,items:{
            type:"object",properties:{key:{type:"string"},path:{type:"string"}},
            required:["key","path"],additionalProperties:false}}}, required:["config","cases"],additionalProperties:false},
        options: {codemode:false,permission:"read"},
        execute:(s:any,call)=>Effect.gen(function*(){
          if (call.codemode || call.automation || !valid(s)) return yield* bad("Invalid case map")
          const first=single(yield* call.tool.call("read",{path:s.config}))
          const header="Read file "+s.config+", lines 1-1\n1: route = "
          const selected=s.cases.find((v:any)=>first === header+v.key)
          if (!selected) return yield* bad("No complete selector match")
          const second=single(yield* call.tool.call("read",{path:selected.path}))
          if (typeof second!=="string" || !second.startsWith("Read file "+selected.path+", lines "))
            return yield* bad("Selected read is unavailable")
          return {content:[{type:"text",text:first+"\n\n"+second}]}
        })
      })
    })
  })
})

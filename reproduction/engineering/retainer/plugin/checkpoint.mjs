// Bind changes to the original message, its place in the checkpoint and this session.
import { createHash } from "node:crypto"
import { Buffer } from "node:buffer"
import { choose, evidence, parseRead, signals, stock, localName } from "./excerpt.mjs"

const MAX_PLAN = 196608
const MAX_SUFFIX = 196608
const MAX_PARTS = 256
const shortID = x => typeof x === "string" && /^[a-zA-Z0-9_-]{1,200}$/u.test(x)
const ambiguous = /<\/?(?:recent-context|summary|conversation-checkpoint)>/u
const bytes = x => Buffer.byteLength(x,"utf8")
export const hash = x => createHash("sha256").update(x,"utf8").digest("hex")
export const keyFor = (root, session) => "source-excerpts-v1-" + hash(JSON.stringify([root,session]))
const digestOf = plan => hash(JSON.stringify([plan.id,plan.sid,plan.policy,plan.records]))

function plainTool(p) {
  if (p.type!=="tool" || p.state?.status!=="completed") return null
  const content=p.state.content
  if (content?.length!==1 || content[0].type!=="text") return null
  return typeof content[0].text==="string" ? content[0].text : null
}

export function eligible(cfg, read) {
  if (!read || !Array.isArray(cfg.files) || cfg.files.length>2048) return false
  return cfg.files.includes(read.name) && localName(read.name)===read.name && !ambiguous.test(read.text)
}

function record(message, batches, shown, cfg) {
  const spans=[]
  let text=""
  if (!shortID(message.id)) return null
  if (message.type==="assistant") {
    if (!Array.isArray(message.content) || message.content.length>MAX_PARTS) return null
    const hits=[]
    for (const p of message.content) {
      if (p.name!=="grep") continue
      const source=plainTool(p)
      if (source) hits.push(...evidence(source,cfg.root))
    }
    batches.push(hits)
    if (batches.length>9) batches.shift()
    const append=s=>{text+=(text?"\n":"")+s}
    for (const p of message.content) {
      if (p.type==="reasoning") continue
      if (p.type==="text") { append("[Assistant]: "+p.text); continue }
      if (p.type!=="tool" || !shortID(p.name)) return null
      const state=p.state
      const input=typeof state.input==="string" ? state.input : JSON.stringify(state.input)
      append("[Assistant tool call]: "+p.name+"("+input+")")
      if (state.status==="error") { append("[Tool error]: "+state.error.message); continue }
      if (state.status!=="completed" || !Array.isArray(state.content)) return null
      const raw=state.content.map(z=>{
        if (z.type==="text") return z.text
        return "[Attached "+z.mime+(z.name===undefined?"":": "+z.name)+"]"
      }).join("\n")
      const clipped=stock(raw)
      append("[Tool result]: "+clipped)
      if (p.name!=="read" || clipped===raw || !shown.has(hash(raw)) || plainTool(p)!==raw) continue
      const r=parseRead(state.input?.path,raw,cfg.root)
      if (!eligible(cfg,r)) continue
      const proposed=choose(r,signals(r,batches))
      if (!proposed) continue
      spans.push({begin:text.length-clipped.length,end:text.length,value:proposed.text,source:hash(clipped)})
    }
  } else if (message.type==="user") {
    if (message.skills?.length || message.files?.length || typeof message.text!=="string") return null
    text="[User]: "+message.text
  } else if (message.type==="synthetic") {
    if (typeof message.text!=="string") return null
    text="[Synthetic context]: "+message.text
  } else if (!["idle","agent-switched","model-switched","system"].includes(message.type)) return null
  if (text.length>MAX_SUFFIX || ambiguous.test(text)) return null
  return {id:message.id,size:text.length,digest:hash(text),spans}
}

export function prepare(history, ev, cfg) {
  const last=history.at(-1)
  if (last?.type!=="compaction" || last.status!=="running" || !shortID(last.id) ||
      !shortID(ev.sessionID) || !Array.isArray(ev.messages) || ev.result) return null
  const shown=new Set()
  for (const m of ev.messages) if (m.role==="tool" && Array.isArray(m.content)) {
    for (const p of m.content) if (p.type==="tool-result" && p.name==="read" && p.result?.type==="text" &&
       typeof p.result.value==="string") shown.add(hash(p.result.value))
  }
  if (shown.size===0) return null
  const records=[], batches=[]
  for (const m of history.slice(-MAX_PARTS-1,-1)) {
    const r=record(m,batches,shown,cfg)
    if (!r) { records.length=batches.length=0; continue }
    records.push(r)
  }
  if (!records.some(r=>r.spans.length>0)) return null
  const plan={id:last.id,sid:ev.sessionID,policy:hash(JSON.stringify(cfg)),records}
  const digest=digestOf(plan)
  if (bytes(JSON.stringify(plan))+128>MAX_PLAN) return null
  return {...plan,digest}
}

function rebuild(recent, records, cfg) {
  const changes=[]
  let offset=0
  for (const x of records) {
    if (!Number.isSafeInteger(x.size) || x.size<0 || !Array.isArray(x.spans)) return null
    if (!x.size) continue
    if (offset) {
      if (recent.slice(offset,offset+2)!=="\n\n") return null
      offset+=2
    }
    const part=recent.slice(offset,offset+x.size)
    if (part.length!==x.size || hash(part)!==x.digest) return null
    let end=0
    for (const span of x.spans) {
      const a=span.begin,b=span.end,val=span.value
      if (!Number.isSafeInteger(a)||!Number.isSafeInteger(b)||a<end||a>=b||b>part.length||typeof val!=="string") return null
      const raw=part.slice(a,b)
      if (hash(raw)!==span.source || !raw.endsWith("\n[truncated]") || ambiguous.test(val) ||
          bytes(val)>bytes(raw) || Array.from(val).length>Array.from(raw).length) return null
      const m=/^Read file (.+), lines [1-9]\d*-[1-9]\d* \(excerpt\)\n/u.exec(val)
      if (!m || !cfg.files.includes(localName(m[1],cfg.root)) || !raw.startsWith("Read file "+m[1]+", lines ")) return null
      changes.push({start:offset+a,end:offset+b,text:val})
      end=b
    }
    offset+=x.size
  }
  if (offset!==recent.length || !changes.length) return null
  let out="", pos=0
  for (const m of changes) {
    out+=recent.slice(pos,m.start)+m.text
    pos=m.end
  }
  return out+recent.slice(pos)
}

// The event and independently loaded stored checkpoint must refer to the same summary.
// Match a single real block rather than scanning the prompt for user-supplied tags.
export function rewrite(messages,stored,plan,sessionID,cfg) {
  if (!plan || plan.sid!==sessionID || plan.policy!==hash(JSON.stringify(cfg)) ||
      !Array.isArray(plan.records) || plan.records.length>MAX_PARTS || plan.digest!==digestOf(plan)) return null
  const first=messages[0], id=first?.id
  if (!shortID(id) || id!==plan.id || first.role!=="user" || !Array.isArray(first.content) || first.content.length!==1 ||
      first.content[0].type!=="text" || !first.metadata?.keepID) return null
  if (stored?.type!=="compaction" || stored.id!==id || stored.status!=="completed" || stored.native ||
      stored.metadata?.keepID!==first.metadata.keepID || typeof stored.summary!=="string") return null
  const recent=first.metadata.recent
  if (typeof recent!=="string" || !recent || recent.length>MAX_SUFFIX || stored.metadata?.recent!==recent || ambiguous.test(recent)) return null
  const body=first.content[0].text
  const block="<recent-context>\n"+recent+"\n</recent-context>"
  const mark=body.indexOf(block)
  if (!body.startsWith("<conversation-checkpoint>\n") || !body.endsWith("\n</conversation-checkpoint>") ||
      mark<0 || mark!==body.lastIndexOf(block) || mark!==body.lastIndexOf("<recent-context>") ||
      mark!==body.indexOf("<recent-context>") ||
      !body.slice(0,mark).endsWith("<summary>\n"+stored.summary+"\n</summary>\n\n")) return null
  const ix=plan.records.findIndex(x=>x.id===first.metadata.keepID)
  if (ix<0 || ix!==plan.records.findLastIndex(x=>x.id===first.metadata.keepID)) return null
  const newRecent=rebuild(recent,plan.records.slice(ix),cfg)
  if (!newRecent) return null
  const index=mark+"<recent-context>\n".length
  const text=body.slice(0,index)+newRecent+body.slice(index+recent.length)
  if (bytes(text)>bytes(body)) return null
  return [{...first,content:[{...first.content[0],text}]},...messages.slice(1)]
}

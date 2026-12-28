// Render an earlier, already delivered OpenCode read. Never opens a file.
import { Buffer } from "node:buffer"

export const LIMIT = 1250
const tail = "\n[truncated]"
const chars = s => Array.from(s).length
const bytes = s => Buffer.byteLength(s, "utf8")

export function stock(s) {
  if (s.length <= LIMIT) return s
  let end = 0
  let count = 0
  for (const c of s) {
    end += c.length
    if (++count === LIMIT) break
  }
  return end === s.length ? s : s.slice(0, end) + tail
}

export function localName(input, root = "") {
  if (typeof input !== "string" || input.length > 1024) return null
  const trimmed = root && input.startsWith(root + "/") ? input.slice(root.length+1) : input
  const s = trimmed.replace(/^\.\//, "")
  if (/[^a-zA-Z0-9_/+@.() =-]/u.test(s) || !/^[a-zA-Z0-9_-]/u.test(s)) return null
  if (s.split("/").some(x => !x || x === "." || x === "..")) return null
  if (/(?:^|\/)(?:[^/]*(?:secret|credential|passwd|password|keychain|token[_.-]?store|private[_.-]?key)[^/]*|\.env(?:[.].*)?|\.ssh|\.git|auth\.(?:json|ini|toml)|id_(?:ed25519|rsa)|[^/]*\.(?:pem|p12|key|der|jks|pfx))(?:\/|$)/i.test(s)) return null
  return s
}

export function parseRead(path, text, root = "") {
  const name = localName(path,root)
  if (!name || typeof text !== "string" || text.length > 262144 || text.includes("\0")) return null
  if (typeof text.isWellFormed === "function" && !text.isWellFormed()) return null
  const stream = text.split("\n")
  const head = stream.shift()
  const m = /^Read file (.+), lines ([1-9]\d{0,8})-([1-9]\d{0,8})(?: \(offset [1-9]\d* is past the end; the file has [1-9]\d* lines?\))?$/u.exec(head)
  if (!m || m[1] !== path) return null
  const lo = Number(m[2]), hi = Number(m[3])
  const notice = /^\[Output truncated\. Continue reading with offset: ([1-9]\d{0,8})\]$/u.exec(stream.at(-1) || "")
  if (notice && Number(notice[1]) === hi+1) stream.pop()
  if (hi < lo || hi-lo+1 !== stream.length || stream.length > 4096) return null
  const rows = []
  for (const line of stream) {
    const prefix = String(lo+rows.length) + ": "
    if (!line.startsWith(prefix)) return null
    rows.push(line.slice(prefix.length))
  }
  return {name,path,lo,hi,text,rows,labels:stream}
}

export function evidence(text, root = "") {
  const hits = []
  if (typeof text !== "string" || text.length > 262144) return hits
  let name = null
  for (const line of text.split("\n")) {
    if (line && !/^\s/u.test(line) && line.endsWith(":")) name = localName(line.slice(0,-1),root)
    else if (name) {
      const m = /^  Line ([0-9]{1,9})(?: \(.{1,60}\))?: (.*)$/u.exec(line)
      if (m) hits.push({name, row:Number(m[1]), value:m[2].trim()})
    }
  }
  return hits
}
export function signals(read, batches) {
  const anchors = new Set()
  for (const batch of batches.slice(-9)) {
    for (const h of batch) {
      if (h.name === read.name && read.lo <= h.row && h.row <= read.hi &&
          read.rows[h.row - read.lo].trim() === h.value) anchors.add(h.row)
    }
  }
  return anchors
}

export function choose(read, anchors = new Set()) {
  if (!read) return null
  const original = stock(read.text)
  if (original === read.text) return null
  const stem = "Read file " + read.path + ", lines "
  const base = stem + "- (excerpt)" + tail
  const room = chars(original) - chars(base)
  const bytesRoom = bytes(original) - bytes(base)
  const n = read.rows.length
  const D = 5*n*n
  const marked = x => anchors.has(x)
  const unit = [0], raw = [0], mass = [0]
  for (let k=0; k<n; k++) {
    const point = read.lo+k
    const word = /[\p{L}\p{N}]/u.test(read.rows[k])
    const close = marked(point-2) || marked(point-1) || marked(point+1) || marked(point+2)
    const bonus = (marked(point) ? 4 : 0) + (close ? 1 : 0)
    const weight = (word?25:3)*(D-4*(2*k+1-n)**2)+bonus*25*D
    unit.push(unit[k]+chars(read.labels[k])+1)
    raw.push(raw[k]+bytes(read.labels[k])+1)
    mass.push(mass[k]+weight)
  }
  let best = null, j = 0
  for (let i=0; i<n; i++) {
    if (j < i) j=i
    const left = String(read.lo+i).length
    while (j<n) {
      const extra = left+String(read.lo+j).length
      if (unit[j+1]-unit[i]+extra > room || raw[j+1]-raw[i]+extra > bytesRoom) break
      j++
    }
    if (j===i) continue
    const weight = mass[j]-mass[i], distance = Math.abs(i+j-n)
    if (!best || weight > best.weight || (weight===best.weight && distance<best.distance))
      best={i,j,weight,distance}
  }
  if (!best) return null
  const lo=read.lo+best.i, hi=read.lo+best.j-1
  const text=stem+lo+"-"+hi+" (excerpt)\n"+read.labels.slice(best.i,best.j).join("\n")+tail
  if (chars(text)>chars(original) || bytes(text)>bytes(original)) return null
  return {lo,hi,text}
}

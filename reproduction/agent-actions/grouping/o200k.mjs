/** Local ordinary-token counter. The split expression follows OpenAI tiktoken
 * 0.12.0, copyright 2022 OpenAI, Shantanu Jain. See LICENSE-tiktoken.txt.
 * A bounded measurement, no network, training, command or decoding interface.
 */
import { createHash } from "node:crypto"
import { Buffer } from "node:buffer"
const PIN="446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
const need=(v)=>{if(!v)throw new Error("outside supported domain")}
const letters=String.raw
const first=letters`[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]*[\p{Ll}\p{Lm}\p{Lo}\p{M}]+`
const second=letters`[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]+[\p{Ll}\p{Lm}\p{Lo}\p{M}]*`
const contract="(?:'(?:[sSſ]|[tT]|[rR][eE]|[vV][eE]|[mM]|[lL][lL]|[dD]))?"
const groups=[first+contract,second+contract,
  "\\p{N}{1,3}"," ?[^\\p{White_Space}\\p{L}\\p{N}]+[\\r\\n/]*",
  "\\p{White_Space}*[\\r\\n]","\\p{White_Space}+(?!\\P{White_Space})","\\p{White_Space}+"]

// A linked list stores current token spans. Candidate pairs are ordered by
// rank, then by starting byte. Obsolete pairs are discarded lazily.
function pieces(s,table){
  if(table.has(s))return 1
  let n=s.length
  need(n>0 && n<=65536)
  const next=new Int32Array(n+1),prior=new Int32Array(n+1),heap=[]
  for(let i=0;i<=n;i++){next[i]=i+1;prior[i]=i-1}
  function candidate(a){
    if(a<0 || next[a]>=n)return
    const b=next[a],c=next[b]
    if(c-a>128)return
    const rank=table.get(s.slice(a,c))
    if(rank===undefined)return
    const pair=[rank*65537+a,a,b,c]
    let u=heap.length
    heap.push(pair)
    while(u){
      const v=(u-1)>>1
      if(heap[v][0]<=pair[0])break
      heap[u]=heap[v];u=v
    }
    heap[u]=pair
  }
  function take(){
    const result=heap[0],last=heap.pop()
    if(heap.length){
      let i=0
      for(;;){
        let child=2*i+1
        if(child>=heap.length)break
        if(child+1<heap.length&&heap[child+1][0]<heap[child][0])child++
        if(last[0]<=heap[child][0])break
        heap[i]=heap[child];i=child
      }
      heap[i]=last
    }
    return result
  }
  for(let i=0;i<n-1;i++)candidate(i)
  let left=n
  while(heap.length){
    const [,a,b,c]=take()
    if(next[a]!==b||next[b]!==c)continue
    next[a]=c;prior[c]=a;next[b]=-1;prior[b]=-1
    left--
    candidate(prior[a]);candidate(a)
  }
  return left
}

export function ordinary(ranks){
  need(Buffer.isBuffer(ranks)&&ranks.length<5*1024*1024)
  need(createHash("sha256").update(ranks).digest("hex")===PIN)
  const table=new Map()
  for(const row of ranks.toString("ascii").trimEnd().split("\n")){
    const space=row.indexOf(" ")
    const token=Buffer.from(row.slice(0,space),"base64").toString("latin1")
    need(token.length<=128)
    table.set(token,Number(row.slice(space+1)))
  }
  need(table.size===199998)
  const rule=new RegExp(groups.join("|"),"uy")
  return text=>{
    need(typeof text==="string"&&text.length<=2**21&&!/[\p{Cs}]/u.test(text))
    let total=0,p=0
    // Repeated fragments stay only for the duration of this invocation.
    const cache=new Map()
    while(p<text.length){
      rule.lastIndex=p
      const m=rule.exec(text)
      need(m&&rule.lastIndex>p)
      p=rule.lastIndex
      const value=m[0]
      let cost=cache.get(value)
      if(cost===undefined){
        const bytes=/^[\x00-\x7f]+$/.test(value)?value:Buffer.from(value,"utf8").toString("latin1")
        cost=pieces(bytes,table)
        if(cache.size<8192&&value.length<=128)cache.set(value,cost)
      }
      total+=cost
    }
    return total
  }
}

/** Vocabulary-free lower bound for this split rule and the pinned 128-byte
 * maximum token length. A partial piece never crosses a split boundary.
 */
export function minimumPieces(text){
  need(typeof text==="string" && text.length<=2**21 && !/[\p{Cs}]/u.test(text))
  const rule=new RegExp(groups.join("|"),"uy")
  let total=0,p=0
  while(p<text.length){
    rule.lastIndex=p
    const m=rule.exec(text)
    need(m && rule.lastIndex>p)
    p=rule.lastIndex
    const bytes=Buffer.byteLength(m[0],"utf8")
    need(bytes<=65536)
    total+=Math.ceil(bytes/128)
  }
  return total
}

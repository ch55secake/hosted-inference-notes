// Pure static selector. Nothing from a subject package is imported or executed.
// Points and ranges are one-based inclusive. Count UTF-8 bytes including labels.
const STOP=new Set(('the and for from this that with when where what which has have had was were are '+
  'then should into all any not only but can our one each would could being instead these '+
  'its given other file files without than same code before after must output expected using '+
  'new line error example returns should still use keep result input also does through '+
  'def elif else return if while try except true false none import class assert function '+
  'const let var string number default here like following should there will while about '+
  'see below want issue please working work does show new now just got request existing '+
  'python javascript project version fix bug behavior observed change currently test tests '+
  'edit contact edits run cases want needs need description source working preserve public '+
  'reported focus focused current use report run files example something their first find '+
  'description remove value copy services separately available shell commands applying '+
  'search tools submission short unless requires interface intact').split(/\s+/))
const byteLength=s=>Buffer.byteLength(s,'utf8')
const tokenRE=/[A-Za-z_][A-Za-z0-9_]*/g
const camel=/(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|_+/
function terms(s,full=false){
  const out=new Set()
  for(const term of s.match(tokenRE)||[]){
    const words=full?[term]:[term,...term.split(camel)]
    for(const word of words){
      const w=word.toLowerCase()
      if(w.length>=3 && w.length<=100 && !STOP.has(w))out.add(w)
    }
  }
  return out
}
function definition(s){
  let m=s.match(/^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:def|function\*?|class)\s+([A-Za-z_$][\w$]*)/)
  if(!m) m=s.match(/^\s*(?:export\s+)?(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=/)
  if(!m) m=s.match(/^\s*(?:[\w$]+\.)+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?function/)
  if(!m) m=s.match(/^\s*(?:(?:async|static|get|set)\s+)?([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{/)
  return m?m[1].toLowerCase():''
}
function indexFiles(files){
  return files.map(({path,source})=>{
    const lines=source.split('\n')
    if(lines.at(-1)==='')lines.pop()
    const prefix=[0]
    for(const line of lines) prefix.push(prefix.at(-1)+byteLength(line)+1)
    const spans=[]
    // Indentation boundaries offer an inexpensive hint to complete short routines.
    // Never assume a selected span is a complete syntactic unit.
    const stack=[]
    for(let i=0;i<lines.length;i++){
      const line=lines[i]
      if(!line.trim())continue
      const depth=(line.match(/^\s*/)[0]).replace(/\t/g,'    ').length
      while(stack.length && stack.at(-1).depth>=depth){
        const span=stack.pop()
        span.end=i-1+Number(/^\s*}/.test(line))
      }
      const name=definition(line)
      if(name){
        const span={start:i,end:lines.length-1,depth,name}
        spans.push(span)
        stack.push(span)
      }
    }
    return {path,lines,prefix,spans}
  }).sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0)
}
function rank(files,text,rare){
  const query=terms(text,rare)
  const whole=terms(text,true)
  const calls=new Set(Array.from(text.matchAll(/([A-Za-z_]\w*)\s*\(/g),m=>m[1].toLowerCase()))
  const freq=new Map()
  let count=0
  for(const file of files){
    file.hits=file.lines.map(line=>{
      count++
      const hits=[]
      if(line.length<=8192 && (rare || !/^\s*(?:#|\/\/|\/\*|\*\s)/.test(line))){
        for(const w of terms(line,rare)) if(query.has(w)){
          hits.push(w)
          freq.set(w,(freq.get(w)||0)+1)
        }
      }
      return hits
    })
  }
  const weight=w=>Math.log((count+1)/((freq.get(w)||0)+1))
  const points=[]
  for(const file of files){
    const {lines,hits,spans}=file
    const defs=new Map(spans.map(s=>[s.start,s]))
    const pathBoost=text.includes(file.path)||text.includes(file.path.split('/').at(-1))?1.28:1
    const worth=hits.map((h,i)=>h.reduce((s,w)=>s+weight(w),0)/(1+lines[i].length/150))
    let active=[]
    for(let i=0;i<lines.length;i++){
      while(active.length && active.at(-1).end<i)active.pop()
      const decl=defs.get(i)
      if(decl)active.push(decl)
      const span=active.at(-1)
      if(!hits[i].length)continue
      if(rare){
        points.push({file,i,span:null,score:Math.max(...hits[i].map(w=>1/freq.get(w)))})
        continue
      }
      let score=worth[i]
      for(const delta of [-2,-1,1,2])score+=(worth[i+delta]||0)/(1+Math.abs(delta))
      if(decl){
        if(whole.has(decl.name))score+=24
        if(calls.has(decl.name))score+=18
        score+=hits[i].filter(w=>decl.name.includes(w)).reduce((a,w)=>a+weight(w),0)
      }
      if(span && whole.has(span.name))score+=5
      if(score>0)points.push({file,i,span,score:score*pathBoost})
    }
  }
  points.sort((a,b)=>b.score-a.score)
  return points
}
function label(file,lo,hi){return file.path+':L'+(lo+1)+'-L'+(hi+1)}
function cost(file,lo,hi){return 64+byteLength(label(file,lo,hi))+file.prefix[hi+1]-file.prefix[lo]-1}
function region(point,budget,used,head=false){
  const {file,i,span}=point
  if(!file.lines.length || cost(file,i,i)>budget) return null
  let start=0, end=file.lines.length-1
  for(const r of used){
    if(r.file!==file)continue
    if(i>=r.lo&&i<=r.hi)return null
    if(i<r.lo)end=Math.min(end,r.lo-1)
    if(i>r.hi)start=Math.max(start,r.hi+1)
  }
  let lo=i,hi=i
  if(span && span.start>=start && span.end<=end && cost(file,span.start,span.end)<=budget){
    lo=span.start;hi=span.end
  }
  for(;;){
    const left=!head&&lo>start&&cost(file,lo-1,hi)<=budget
    const right=hi<end&&cost(file,lo,hi+1)<=budget
    if(!left&&!right)break
    // A definition generally continues below its name.
    const ratio=span&&i===span.start ? 3 : 1
    if(right&&(!left || hi-i<=(i-lo)*ratio))hi++
    else lo--
  }
  return {file,lo,hi,point,cost:cost(file,lo,hi)}
}
function format(rs){
  return rs.map(({file,lo,hi,cost,point})=>({
    path:file.path,start:lo+1,end:hi+1,point:point.i+1,bytes:cost,
    name:label(file,lo,hi),text:file.lines.slice(lo,hi+1).join('\n')
  }))
}
export function select(input,query,budget=8192,policy='ranges'){
  if(!['ranges','single','head','rare'].includes(policy))throw Error('unknown policy')
  if(!Number.isInteger(budget)||budget<100||budget>8192)throw Error('budget')
  if(input.length>512 || query.length>64000 || !input.length)return []
  const files=indexFiles(input)
  if(policy==='head')return format([region({file:files[0],i:0},budget,[],true)].filter(Boolean))
  const points=rank(files,query,policy==='rare')
  if(!points.length)return []
  if(policy!=='ranges')return format([region(points[0],budget,[])].filter(Boolean))
  const chosen=[]
  for(const p of points){
    if(p.score<points[0].score*.12)break
    if(chosen.some(c=>c.file===p.file && (Math.abs(p.i-c.i)<24 ||
      (p.span && p.span===c.span && p.span.end-p.span.start<110))))continue
    chosen.push(p)
    if(chosen.length===3)break
  }
  const weights=[[1],[.6,.4],[.48,.30,.22]][chosen.length-1]
  const rs=[]
  for(const [i,p] of chosen.entries()){
    const item=region(p,Math.floor(budget*weights[i]),rs)
    if(item)rs.push(item)
  }
  if(!rs.length) return format([region(points[0],budget,[])].filter(Boolean))
  // Redistribute unused bytes without including any line twice.
  for(let j=0;j<rs.length;j++){
    const others=rs.filter((_,i)=>j!==i)
    const left=budget-others.reduce((s,r)=>s+r.cost,0)
    rs[j]=region(rs[j].point,left,others)
  }
  return format(rs)
}

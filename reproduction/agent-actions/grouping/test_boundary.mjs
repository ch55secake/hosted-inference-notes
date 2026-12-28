/** Fictitious event traces. Nothing is loaded from a client or service. */
import assert from "node:assert/strict"
import { warning } from "./boundary.mjs"
const model={id:"m",providerID:"p",variant:"default"}
const sessionID="here", agent="build"
const request={sessionID,model,agent,kind:"primary"}
const day=28800000
const user={type:"user",time:{created:55+day+1}}
const comp={type:"compaction",status:"completed"}
const past={type:"assistant",model,sessionID,agent,tokens:{input:8191,cache:{read:1,write:0},output:1},
  time:{streamed:55},content:[]}
const idle={type:"idle"}
const blocked={type:"system",get text(){throw Error("system text was read")}}
const no=()=>{throw Error("counter is unnecessary here")}
let checked=0
function check(messages,want,options={}) {
  const before=Object.getOwnPropertyNames(request).join(",")
  const h={sessionID,messages,...(options.history??{})}
  const got=warning(h,{...request,...options.request},options.route??model,options.counter??no,options.permit)
  if(want) {
    assert.deepEqual(got,{threshold:8192,reason:want})
    assert(Object.isFrozen(got))
  } else assert.equal(got,undefined)
  assert.equal(before,Object.getOwnPropertyNames(request).join(","))
  ++checked
}
const clock=(n,object)=>object?{epochMilliseconds:n}:n
for(const left of [true,false])for(const right of [true,false]){
  for(const offset of [-1,0,1])for(const delta of [-1,0,1])for(const type of ["user","synthetic"]){
    const a={...past,time:{streamed:clock(55,left)},tokens:{input:1,cache:{read:8191+offset}}}
    const b={type,time:{created:clock(day+55+delta,right)}}
    check([a,idle,b],offset>=0 && delta>0?3:0)
    check([a,idle,blocked,b],0)
    check([a,idle,blocked,b],offset>=0 && delta>0?3:0,{permit:true})
  }
}
const boundaries=checked
for (const bad of [null,undefined,0,-1,1.5,"55",true,{},NaN,Infinity,
     {epochMilliseconds:"55"},{epochMillis:55},Object.create({epochMilliseconds:55}),
     {get epochMilliseconds(){throw Error("malformed")}}]){
  check([{...past,time:{streamed:bad}},user],0)
  check([past,{...user,time:{created:bad}}],0)
}
check([past,...Array(63).fill(idle),user],3)
check([past,...Array(64).fill(idle),user],0)
check([past,idle,{type:"user",time:{created:99}},user],3)
check([past,user,idle],0)
check([past,user,{...user,time:{created:59}}],0)
check([past,blocked,user],0,{permit:"true"})
check([{...past,tokens:{input:9999,cache:{write:3}}},user],0)
check([{...past,tokens:{input:9999,cache:{read:-1}}},user],0)
check([{...past,time:{streamed:day+100}},user],0)
check([comp],2)
check([comp,user],0)
check([past,comp],2)
check([past,{...comp,status:"running"}],0)
check([past,{...comp,status:"failed"}],0)
for (const kind of ["tool","compaction","retry","location-switched","model-switched","agent-switched","unknown","error"]){
  check([past,idle,{type:kind},user],0,{permit:true})
  check([past,idle,blocked,{type:kind},user],0,{permit:true})
}
for(const item of [{sessionID:"wrong"},{retry:true},{error:true},{agent:"other"},
                    {model:{...model,variant:undefined}},{model:{...model,providerID:"d"}}]){
  check([{...past,...item},user],0)
}
for(const events of [[comp],[past,user]]){
  for(const wrong of [{sessionID:"wrong"},{sessionID:""},{kind:"compaction"},{agent:""},
          {retry:true},{error:true},{model:{...model,variant:"other"}},{model:{...model,providerID:"x"}}]){
    check(events,0,{request:wrong})
  }
  check(events,0,{history:{sessionID:"wrong"}})
  check(events,0,{route:{...model,id:"other"}})
}
check([past,{...idle,sessionID:"elsewhere"},user],0)
check([past,{...user,sessionID:"elsewhere"}],0)
check([{...comp,sessionID:"elsewhere"}],0)
const guards=checked-boundaries
const message={...past,content:[{type:"tool",name:"read",state:{status:"completed",
  content:[{type:"text",text:"alpha".repeat(4000)}]}}]}
check([message],0)
check([message],1,{counter:()=>()=>8192})
check([message,idle],0,{counter:()=>()=>8192})
const tiny={...message,content:[{type:"tool",name:"read",state:{status:"completed",content:[{type:"text",text:"x"}]}}]}
for(const output of [8177,8178,8179]){
  check([{...tiny,tokens:{...tiny.tokens,output}}],output+13+1>=8192?1:0,{counter:()=>()=>1})
}
check([{...message,retry:true}],0,{counter:()=>()=>8192})
check([{...message,agent:"wrong"}],0,{counter:()=>()=>8192})
const cut=checked
const mix=["idle","user","synthetic","system","model-switched","compaction","location-switched"]
for(let length=0;length<=4;length++)for(let i=0;i<mix.length**length;i++){
  const types=Array.from({length},(_,j)=>mix[Math.floor(i/mix.length**j)%mix.length])
  const events=[past,...types.map(type=>({type})),user]
  for(const permit of [true,false]){
    const allowed=permit?mix.slice(0,4):mix.slice(0,3)
    check(events,types.every(t=>allowed.includes(t))?3:0,{permit})
  }
}
console.log(JSON.stringify({boundaries,guards,tools:cut-boundaries-guards,orders:checked-cut,checked}))

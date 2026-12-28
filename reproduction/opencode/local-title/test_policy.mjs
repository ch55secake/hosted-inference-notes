import assert from "node:assert/strict"
import { resolve } from "node:path"
import { localTitle, enabled, nameSession } from "./policy.mjs"

const directory=resolve("fixture")
const location={directory, project:{id:"p"}}
const options={directory, localTitle:true}
const sessionID="abc"
const sample={id:sessionID, projectID:"p", location:{directory}}
const expected="Local ba7816bf8f"
assert.equal(enabled(options,directory),true)
assert.equal(localTitle(sessionID),expected)
for (const bad of [null,undefined,1,"","a/b","a b"," ".repeat(257),"a".repeat(257)]) {
  assert.equal(localTitle(bad),undefined)
}
let checks=0
async function trial({update={},info=sample,ev={},where=location,opts=options,intervene,expect}={}) {
  let sessionReads=0
  const e={sessionID,...ev}
  for (const field of ["messages","model","system","options"]) {
    Object.defineProperty(e,field,{get(){assert.fail("accessed private request content")}})
  }
  await nameSession(e, async data => {
    sessionReads++
    assert.deepEqual(data,{sessionID})
    if(intervene)await intervene(e)
    return info===null?null:{...info,...update}
  },where,opts)
  assert.equal(e.result,expect)
  assert.ok(sessionReads<=1)
  checks++
  return sessionReads
}
assert.equal(await trial({expect:expected}),1)
assert.equal(await trial({ev:{result:"Existing"},expect:"Existing"}),0)
assert.equal(await trial({ev:{result:""},expect:""}),0)
for(const update of [{id:"different"},{title:"kept"},{title:""},{parentID:"another"},
    {fork:{}},{title:null},{projectID:"p2"},{location:{directory:"/other"}},
    {location:{directory,workspaceID:"w2"}},{location:undefined}])await trial({update})
await trial({info:null})
for (const opts of [null,{}, {localTitle:1,directory},{...options,localTitle:false},
    {...options,directory:directory+"/x"}])assert.equal(await trial({opts}),0)
await trial({intervene:e=>{e.result="another plugin"},expect:"another plugin"})
await trial({intervene:e=>{e.sessionID="changed"}})
await trial({intervene:()=>{throw Error("missing session")}})
const scoped={...location,workspaceID:"w"}
await trial({where:scoped})
await trial({where:scoped,update:{location:{directory,workspaceID:"w"}},expect:expected})
console.log(checks,"plugin cases passed, plus scope and identifier checks")

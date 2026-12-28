import assert from 'node:assert/strict'
import {linkSync,mkdtempSync,realpathSync,rmSync,writeFileSync,symlinkSync,unlinkSync} from 'node:fs'
import {join} from 'node:path'
import {tmpdir} from 'node:os'
import {createHash} from 'node:crypto'
import {addition} from './gate.mjs'
const hash=s=>createHash("sha256").update(s).digest("hex")
const root=realpathSync(mkdtempSync(join(tmpdir(),'gate-fixture-')))
const target=join(root,'a.go')
const header='\nSource candidates (path, inclusive lines, name, possible line)\n'
const text='Please look at Example'
const content='package test\nfunc Example(){}\n'
const record={path:'a.go',sha256:hash(content)}
const policy={root,files:[record],request:hash(text),appendix:header+'a.go:2-2 Example 2\n'}
const location={directory:root,project:{id:'p'}}
const info={location:{directory:root},projectID:'p'}
let trials=0
function evalGate(p={},s={},m={},l={}) {
  trials++
  return addition({...policy,...p},{...location,...l},{...info,...s},{text,...m})
}
try {
  writeFileSync(target,content)
  assert.equal(evalGate(),policy.appendix)
  for(const p of [{root:root+'x'},{files:[record,record]},{files:[]},{files:[{...record,path:'../a.go'}]},
      {files:[{...record,sha256:'wrong'}]}, {files:[{...record,path:'unknown.rs'}]}])
    assert.equal(evalGate(p),'')
  for(const s of [{parentID:'q'},{fork:{}},{location:{directory:root,workspaceID:'xx'}},
                  {projectID:'xx'},{location:{directory:'other'}}])assert.equal(evalGate({},s),'')
  for(const m of [{text:text+' '},{files:[{}]},{agents:['x']},{skills:['y']}])assert.equal(evalGate({},{},m),'')
  for(const bad of ['a.go:2-1 Example 2','a.go:1-2 Example 3','a.go:1-4 Example 2','b.go:1-2 Example 2',
      'a.go:1-2 fake name 1','a.go:1-2 Example 2\n\n','a.go:1-2 Example 2\n    ', 'foo'.repeat(200)])
    assert.equal(evalGate({appendix:header+bad+'\n'}),'')
  writeFileSync(target,content+'// Different\n')
  assert.equal(evalGate(),'')
  writeFileSync(target,content)
  const second=join(root,'second.go')
  linkSync(target,second)
  assert.equal(evalGate(),'')
  unlinkSync(target)
  symlinkSync(second,target)
  assert.equal(evalGate(),'')
  console.log(trials,'pointer gate checks passed')
} finally {rmSync(root,{recursive:true,force:true})}

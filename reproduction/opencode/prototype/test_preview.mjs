import {prepare} from './preview.mjs'
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,realpathSync,readdirSync,rmSync,symlinkSync,linkSync} from 'node:fs'
import {join} from 'node:path'
import {tmpdir} from 'node:os'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const tmp=realpathSync(mkdtempSync(join(tmpdir(),'opencode-local-check-')))
try{
  const directory=join(tmp,'source')
  const request='Please change counterAction(n) so it handles the zero case.\n'
  const allowed=['src/count.js','other.py']
  const base={directory,request,allowed}
  mkdirSync(join(directory,'src'),{recursive:true})
  const js='export function counterAction(n) {\n  return n + 1\n}\n'
  writeFileSync(join(directory,allowed[0]),js)
  writeFileSync(join(directory,allowed[1]),'def other(x):\n    return x\n')
  const before=readdirSync(tmp)
  const first=prepare(base)
  const second=prepare({...base,mode:'excerpts'})
  assert.equal(first.mode,'addresses')
  assert.equal(first.ranges.length,1)
  assert.deepEqual(first.ranges,second.ranges)
  assert.ok(second.payloadBytes<=8192)
  assert.ok(!JSON.stringify(first).includes('return n'))
  assert.deepEqual(readdirSync(tmp),before)
  assert.deepEqual(prepare({...base,request:'unrelatedVocabulary'}).ranges,[])
  for(const path of ['.env.py','../outside.js','/tmp/x.js','src/../x.py','src/.hidden/file.js','nested//x.py','node_modules/x.js','vendor/x.js','a.ts','not\nthere.py']){
    assert.throws(()=>prepare({...base,allowed:[path]}))
  }
  assert.throws(()=>prepare({...base,allowed:[...allowed,...allowed]}))
  assert.throws(()=>prepare({...base,mode:'bad'}))
  assert.throws(()=>prepare({...base,stage:join(directory,'new')}))
  symlinkSync(join(directory,allowed[0]),join(directory,'link.js'))
  assert.throws(()=>prepare({...base,allowed:['link.js']}))
  symlinkSync(join(directory,'src'),join(directory,'forward'))
  assert.throws(()=>prepare({...base,allowed:['forward/count.js']}))
  writeFileSync(join(directory,'binary.js'),Buffer.from([255,1]))
  assert.throws(()=>prepare({...base,allowed:['binary.js']}))
  writeFileSync(join(directory,'binary.js'),Buffer.alloc(1024*1024+1,65))
  assert.throws(()=>prepare({...base,allowed:['binary.js']}))
  const stage=join(tmp,'staged')
  assert.ok(prepare({...base,stage}).staged)
  assert.deepEqual(readdirSync(stage).sort(),['policy.json','selector.mjs','server.ts'])
  const policy=JSON.parse(readFileSync(join(stage,'policy.json')))
  assert.equal(policy.request,createHash('sha256').update(request).digest('hex'))
  assert.equal(policy.measure,false)
  assert.ok(!JSON.stringify(policy).includes('counterAction'))
  assert.throws(()=>prepare({...base,stage}))
  linkSync(join(directory,allowed[0]),join(directory,'second.js'))
  assert.throws(()=>prepare({...base,allowed:['second.js']}))
  console.log('Preview, abstention, exact request, staging, no overwrite, encoding, size and path checks passed')
}finally{rmSync(tmp,{recursive:true})}

import {select} from "./selector.mjs"
import assert from 'node:assert/strict'

const file=(path,source)=>({path,source})
const sample=[file('src/common.py','def unique_method(n):\n    return n\n'),file('other.py','def rare_again():\n    pass\n')]
const js=[file('src/lib.js','export function tickCounter(i) {\n  return 1\n}\n')]
function check(fs,q,b,policy){
  const aa=select(fs,q,b,policy)
  assert.deepEqual(aa,select([...fs].reverse(),q,b,policy))
  assert(aa.length<=(policy==='ranges'?3:1))
  assert(aa.reduce((s,i)=>s+i.bytes,0)<=b)
  const seen=new Set()
  for(const i of aa){
    const src=fs.find(v=>v.path===i.path).source.split('\n')
    assert(i.start<=i.point&&i.point<=i.end&&i.end<=src.length)
    assert.equal(i.text,src.slice(i.start-1,i.end).join('\n'))
    assert.equal(i.name,i.path+':L'+i.start+'-L'+i.end)
    assert.equal(i.bytes,64+Buffer.byteLength(i.text)+Buffer.byteLength(i.name))
    for(let n=i.start;n<=i.end;n++){
      const key=i.path+'#'+n
      assert(!seen.has(key));seen.add(key)
    }
  }
  return aa
}
assert.equal(check(sample,'unique_method(1)',8192,'ranges')[0].name,'src/common.py:L1-L2')
assert.equal(check(js,'tickCounter(6)',8192,'ranges')[0].name,'src/lib.js:L1-L3')
assert.deepEqual(select(sample,'quokka'),[])
assert.deepEqual(select(sample,'the file should work and the bug is here'),[])
assert.deepEqual(select(sample,'v'.repeat(64001)),[])
assert.equal(select(sample,'unique_method rare_again').length,2)
let state=123456
function rng(){state=(1664525*state+1013904223)>>>0;return state/4294967296}
let n=0
for(const budget of [192,512,2048,4096,8192]){
  for(let v=0;v<14;v++){
    const sources=[file('test/foo.py',Array.from({length:340},(_,i)=>i%30===0?'def focal_record(n):':'    return n + '+i+' # '+('🎂'.repeat(Math.floor(rng()*32)))).join(v%2?'\n':'\r\n')),file('src/more.js',Array.from({length:62},(_,i)=>'let customName'+i+' = "abc"').join('\n'))]
    for(const policy of ['single','head','rare','ranges']){
      check(sources,'focal_record customName22',budget,policy)
      n++
    }
  }
}
const long=[file('long.py','q'.repeat(65536)+'\nnext_something = 22\n')]
check(long,'next_something',8192,'ranges')
check(long,'next_something',8192,'head')
assert.throws(()=>select(js,'test',9000))
console.log(n,'randomized size, reconstruction, order and uniqueness checks passed')

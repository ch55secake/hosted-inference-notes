#!/usr/bin/env node
// One-request, offline preparation. No dependency installation, project edits or API calls.
import {select} from './selector.mjs'
import {dirname,join,resolve,relative,isAbsolute,sep} from 'node:path'
import {realpathSync,lstatSync,readFileSync,mkdirSync,writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {fileURLToPath} from 'node:url'
const digest=data=>createHash('sha256').update(data).digest('hex')
const home=dirname(fileURLToPath(import.meta.url))
function requireValue(ok,message){if(!ok)throw new Error(message)}
function plain(path,limit){
  const info=lstatSync(path)
  requireValue(info.isFile()&&info.nlink===1&&info.size<=limit&&realpathSync(path)===path,'unsupported file')
  const data=readFileSync(path)
  requireValue(data.length===info.size&&!data.includes(0)&&Buffer.from(data.toString('utf8')).equals(data),'unsupported content')
  return data
}
function outside(root,dir){
  const rel=relative(root,dir)
  return rel==='..'||rel.startsWith('..'+sep)||isAbsolute(rel)
}
export function prepare({directory,allowed,request,mode='addresses',stage}){
  requireValue(mode==='addresses'||mode==='excerpts','unknown mode')
  const root=realpathSync(directory)
  requireValue(lstatSync(root).isDirectory(),'expected a directory')
  requireValue(Array.isArray(allowed)&&allowed.length>0&&allowed.length<=512&&new Set(allowed).size===allowed.length,'invalid list')
  requireValue(typeof request==='string'&&request.trim()&&request.length<=64000,'invalid request')
  const files=[],index=[]
  let bytes=0
  for(const path of [...allowed].sort()){
    requireValue(typeof path==='string'&&/^[A-Za-z0-9_/-][A-Za-z0-9_./-]*\.(py|js)$/.test(path)&&
      !path.split('/').some(x=>!x||x.startsWith('.')||x==='vendor'||x==='node_modules'),'invalid path')
    const data=plain(join(root,path),1048576)
    bytes+=data.length
    requireValue(bytes<=4194304,'aggregate limit')
    files.push({path,sha256:digest(data)})
    index.push({path,source:data.toString('utf8')})
  }
  const selected=select(index,request)
  const ranges=selected.map(x=>x.name)
  const pointers=ranges.length?'\nSource ranges (inclusive)\n'+ranges.join('\n')+'\n':''
  const shown=mode==='addresses'?Buffer.byteLength(pointers):selected.reduce((n,x)=>n+Buffer.byteLength(x.name)+Buffer.byteLength(x.text),0)
  if(stage){
    const dest=resolve(stage)
    requireValue(outside(root,dest)&&outside(dest,root)&&realpathSync(dirname(dest))===dirname(dest),'use a separate, new directory')
    requireValue(ranges.length>0,'no selection')
    const scripts=['server.ts','selector.mjs'].map(name=>[name,readFileSync(join(home,name))])
    mkdirSync(dest,{mode:0o700})
    for(const [name,content] of scripts)writeFileSync(join(dest,name),content,{mode:0o600,flag:'wx'})
    const policy={root,mode,request:digest(request),measure:false,files}
    writeFileSync(join(dest,'policy.json'),JSON.stringify(policy,null,2)+'\n',{mode:0o600,flag:'wx'})
  }
  return {mode,files:files.length,sourceBytes:bytes,ranges,payloadBytes:shown,staged:Boolean(stage)}
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [directory,list,request,mode,stage,...extra]=process.argv.slice(2)
  if(!directory||!list||!request||extra.length){
    console.error('Usage: node preview.mjs ROOT FILES.json REQUEST.txt [addresses|excerpts] [NEW_PLUGIN_DIRECTORY]')
    process.exitCode=2
  }else{
    try{
      const options={directory,allowed:JSON.parse(plain(resolve(list),262144).toString('utf8')),
                     request:plain(resolve(request),256000).toString('utf8'),mode,stage}
      console.log(JSON.stringify(prepare(options),null,2))
    }catch{
      console.error('Preview failed. Check the file list, size limits, mode, text encoding and output location.')
      process.exitCode=2
    }
  }
}

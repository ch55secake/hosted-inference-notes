// Compare the staged policy to the current source. Only the pointer string can be emitted.
import { createHash } from 'node:crypto'
import { readFileSync, lstatSync, realpathSync } from 'node:fs'
import { join, isAbsolute } from 'node:path'

const hash = bytes => createHash('sha256').update(bytes).digest('hex')
const heading = '\nSource candidates (path, inclusive lines, name, possible line)\n'
const excluded = new Set(['build','target','node_modules','vendor'])
const clean = path => typeof path==='string' && /^[A-Za-z0-9_./-]+\.(go|rs)$/.test(path)
  && !path.endsWith('_test.go') && !path.split('/').some(p=>!p || p.startsWith('.') || excluded.has(p))

export function addition(policy,location,info,msg) {
  try {
    const root=location.directory
    if(!isAbsolute(root) || root!==policy.root || realpathSync(root)!==root) return ''
    if(!info || info.parentID!==undefined || info.fork!==undefined || !location.project?.id ||
       info.projectID!==location.project.id || info.location?.directory!==root ||
       info.location.workspaceID!==location.workspaceID) return ''
    if(typeof msg.text!=='string' || !msg.text.trim() || msg.files?.length ||
       msg.skills?.length || msg.agents?.length || hash(msg.text)!==policy.request) return ''
    const {files,appendix}=policy
    if(!Array.isArray(files)||!files.length||files.length>128 || typeof appendix!=='string' ||
       Buffer.byteLength(appendix)>384 || !appendix.startsWith(heading) || !appendix.endsWith('\n'))return ''
    const rows=appendix.slice(heading.length,-1).split('\n')
    if(!rows.length || rows.length>3 || new Set(rows).size!==rows.length)return ''
    const lineCounts=new Map()
    let total=0
    for(const {path,sha256} of files) {
      if(!clean(path)||lineCounts.has(path))return ''
      const file=join(root,path)
      if(file!==realpathSync(file))return ''
      const stat=lstatSync(file)
      if(!stat.isFile()||stat.nlink!==1||stat.size>262144||(total+=stat.size)>1048576)return ''
      const bytes=readFileSync(file)
      if(bytes.length!==stat.size || hash(bytes)!==sha256) return ''
      lineCounts.set(path,bytes.toString('utf8').split('\n').length)
    }
    for(const row of rows) {
      const m=/^([A-Za-z0-9_./-]+):([1-9]\d*)-([1-9]\d*) ([A-Za-z_][A-Za-z0-9_]{0,96}) ([1-9]\d*)$/.exec(row)
      if(!m || !lineCounts.has(m[1]) || !(+m[2]<=+m[5] && +m[5]<=+m[3] && +m[3]<=lineCounts.get(m[1])))return ''
    }
    return appendix
  } catch {
    return ''
  }
}

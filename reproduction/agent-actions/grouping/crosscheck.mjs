/** stdin rows hold [expected length, string]. stdout holds totals only. */
import { createInterface } from "node:readline"
import { readFileSync } from "node:fs"
import { ordinary } from "./o200k.mjs"
let records=0,different=0,absolute=0,refused=0,tokens=0
try{
  const count=ordinary(readFileSync(process.argv[2]))
  for await (const line of createInterface({ input:process.stdin,crlfDelay:Infinity })){
    const [expected,text]=JSON.parse(line)
    records++;tokens+=expected
    try{
      const z=count(text)
      if(z!==expected){different++;absolute+=Math.abs(z-expected)}
    }catch{refused++}
  }
  process.stdout.write(JSON.stringify({records,different,absolute,refused,tokens})+"\n")
  if(different||refused) process.exitCode=1
}catch{
  process.stderr.write("Cannot check local token lengths.\n")
  process.exitCode=2
}

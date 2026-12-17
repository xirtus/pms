import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const [project,site,out,...choice]=process.argv.slice(2)
globalThis.fetch=async path=>new Response(readFileSync(join(project,path)))
const load=name=>import(pathToFileURL(resolve(project,name+'.js')))
const {perform}=await load('phrasing'),{compose,pre}=await load('lyrics')
const read=name=>readFileSync(join(site,name))
const {instance:{exports:engine}}=await WebAssembly.instantiate(read('singer.wasm'))
const head=read('head.bin')
const {voices}=JSON.parse(read('scores.json'))
const lines=['soft sparks drift past bright stars while street lights shine on silver streams',
             'take me home through the blue mist']
const results=[]
mkdirSync(out,{recursive:true})
for (const voice of voices.filter(s=>!choice.length||choice.includes(s))){
 const extra=read('banks/'+voice+'.motion'),bank=read('banks/'+voice+'.bank')
 const batches=[]
 function render(batch){
  const score=batch.map(u=>[u.c,u.v,u.note,u.duration/1000].join(' ')).join('\n')
  const text=Buffer.from(score)
  const size=bank.length+head.length+text.length+extra.length
  const start=engine.space(size)
  const mem=new Uint8Array(engine.memory.buffer,start,size)
  mem.set(bank);mem.set(head,bank.length);mem.set(text,bank.length+head.length);mem.set(extra,size-extra.length)
  const n=engine.sing_joined(bank.length,head.length,.09,.28,10,extra.length)
  assert.equal(n,240*(32+batch.reduce((a,b)=>a+Math.round(b.duration/5),0)))
  const y=new Float32Array(engine.memory.buffer,engine.samples(),n).slice()
  batches.push({score,carriers:batch[0].start===undefined,frames:n})
  return y
 }
 for (const [num,text] of lines.entries()){
   const units=compose(text.split(' ').map(word=>({word}))).flatMap(n=>n.parts)
   const y=await perform(units,render,()=>true)
   assert.equal(y.length,48*(units.at(-1).start+units.at(-1).duration))
   assert(y.every(Number.isFinite));assert(y.some(u=>Math.abs(u)>.08))
   const key=voice+'-'+num
   const buffer=Buffer.from(y.buffer);writeFileSync(join(out,key+'.f32'),buffer)
   const sha=createHash('sha256').update(buffer).digest('hex')
   results.push({voice,num,text,key,units,sha,frames:y.length,batches:batches.splice(0)})
   writeFileSync(join(out,'notes.json'),JSON.stringify(results,null,1))
 }
 console.log('validated',voice,results.at(-1).frames)
}

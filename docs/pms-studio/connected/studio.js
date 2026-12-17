import {boundaries,excerpt,repeat,rate} from './join.js'
import {compareView} from './inspect.js?contour=11'
const engine=12
let joins=[],selected=0
const votes=[]
const el=id=>document.getElementById(id)
const {voices,phrases,names}=await (await fetch('scores.json')).json()
const voice=el('voice'),phrase=el('phrase'),score=el('score'),status=el('status')
const worker=new Worker('worker.js?contour=25')
const pending=new Map(), cache=new Map()
let id=0, ctx, player, generation=0, order, heard, candidate, preparingPair=false
voices.forEach((key,i)=>voice.add(new Option(names[i],key)))
for(const [key,p] of Object.entries(phrases))phrase.add(new Option(p.text+'  ·  '+key.split('-').at(-1),key))
const query=new URLSearchParams(location.search)
if(voices.includes(query.get('voice')))voice.value=query.get('voice')
phrase.value=Object.hasOwn(phrases,query.get('phrase'))?query.get('phrase'):'mid'
function restore(){
  const p=phrases[phrase.value]
  selected=0
  score.value=p.score
  el('tension').value=p.tension
  el('vibrato').value=p.vibrato
  reset()
}
function stop(){generation++;player?.stop();player=null;el('title').textContent='Ready to sing'}
const rowsOf=text=>text.trim().split('\n').map(l=>l.trim().split(/\s+/))
function melody(){
  const p=phrases[phrase.value]
  const rows=rowsOf(score.value), source=rowsOf(p.score)
  const matched=rows.length===source.length&&rows.every(([c,v,k,d,...more],i)=>
    !more.length&&c===source[i][0]&&v===source[i][1]&&+d===+source[i][3]&&/^\d\d$/.test(k)&&k>=48&&k<=72)
  const changes=matched?rows.map((row,i)=>row[2]-source[i][2]):[]
  const uniform=matched&&changes.every(s=>s===changes[0])&&Math.abs(changes[0])<=3
  const canFollow=matched&&changes.every(s=>Math.abs(s)<=5)&&+el('tension').value===p.tension&&+el('vibrato').value===p.vibrato
  return {rows,matched,canFollow,changed:changes.some(s=>s!==0),key:uniform?String(changes[0]):'custom'}
}
function selection({rows,matched}){
  const p=phrases[phrase.value]
  joins=rows.length<=12&&rows.every(r=>r.length===4&&+r[3]>=.25&&+r[3]<=1.5)?
    boundaries(rows,matched?p.text:null):[]
  if(selected>joins.length)selected=0
  el('joins').replaceChildren(...['Full phrase',...joins.map(j=>j.label)].map((label,i)=>{
    const button=document.createElement('button')
    button.textContent=label
    button.setAttribute('aria-pressed',i===selected)
    button.onclick=()=>{selected=i;reset();el('joins').children[i].focus()}
    return button
  }))
  el('short').hidden=!selected
}
function reset(comparing=false){
  stop()
  preparingPair=false
  status.textContent=''
  order=null
  el('vote').hidden=true
  el('blind').textContent='Blind vs original take'
  el('compare').hidden=false
  el('listen').innerHTML=original
  const state=melody()
  const {key,canFollow,changed}=state
  el('key').value=key
  el('key').disabled=key==='custom'
  el('keyGuide').hidden=!changed||!canFollow
  el('keyGuide').textContent='The original plays in its recorded key. Pitch differences include your note changes.'
  el('blind').hidden=changed||!canFollow
  el('listen').querySelector('[data-mode="4"]').hidden=!canFollow
  el('assisted').hidden=!canFollow
  el('assisted').textContent=changed?'Blind · Follow take vs Contour':'Blind · Follow take vs original'
  el('listen').querySelector('[data-mode="11"]').hidden=!canFollow
  selection(state)
  inspector.reset(!canFollow||comparing===true)
  draw([])
}
function draw(y){
  const c=el('scope'),g=c.getContext('2d')
  g.clearRect(0,0,c.width,c.height)
  const length=(32+score.value.trim().split('\n').reduce((s,l)=>s+Math.round(+l.trim().split(/\s+/)[3]*200),0))*240
  if(selected&&length>0){
    const beat=joins[selected-1].sample
    g.fillStyle='#244139'
    g.fillRect((beat-15840)*c.width/length,0,28800*c.width/length,c.height)
  }
  g.fillStyle='#94dec9'
  for(let i=0;i<c.width;i+=4){
    let a=0
    for(let j=Math.floor(i*y.length/c.width);j<(i+4)*y.length/c.width;j++)a=Math.max(a,Math.abs(y[j]))
    const h=Math.min(118,2+250*a)
    g.fillRect(i,120-h,2,2*h)
  }
  joins.forEach(({sample},i)=>{
    g.fillStyle=selected===i+1?'#ffcf88':'#658582'
    g.fillRect(sample*c.width/length,0,3,c.height)
  })
}
worker.onmessage=({data:{id,y,error}})=>{
  const p=pending.get(id)
  pending.delete(id)
  if(error)p.reject(Error(error))
  else p.resolve(y)
}
async function request(mode){
  const rows=rowsOf(score.value)
  if(rows.length>12||rows.some(([c,v,k,d,...extra])=>extra.length||!'m n r l s sh f hh p t k b d g w y v dh'.split(' ').includes(c)||!'aa ae ah eh iy ow uw ey ih er'.split(' ').includes(v)||!/^\d\d$/.test(k)||k<48||k>72||!(+d>=.25&&+d<=1.5)))throw Error('Check your score against the phonemes, pitch and duration above.')
  const params={voice:voice.value,score:rows.map(([c,v,k,d])=>[c,v,k,+d].join(' ')).join('\n'),mode,tension:+el('tension').value,vibrato:+el('vibrato').value}
  if(mode===11)params.phrase=phrase.value
  const key=JSON.stringify([params,mode===4?phrase.value:null])
  if(!cache.has(key)){
    if(cache.size>=12)cache.delete(cache.keys().next().value)
    cache.set(key,mode===4?fetch('audio/float/'+voice.value+'-'+phrase.value+'.f32',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error('Missing comparison take');return r.arrayBuffer()}).then(b=>new Float32Array(b)):new Promise((resolve,reject)=>{
      pending.set(++id,{resolve,reject})
      worker.postMessage({...params,id})
    }))
  }
  try{return await cache.get(key)}catch(e){cache.delete(key);throw e}
}
const original=el('listen').innerHTML
const inspector=compareView(async mode=>{
  ctx??=new AudioContext({sampleRate:rate})
  return Promise.all([request(4),request(mode)])
},()=>({zero:selected?joins[selected-1].sample/240:0,beats:joins.map(j=>j.sample/240),edited:melody().changed}))
el('listen').onclick=async e=>{
  const b=e.target.closest('button')
  if(!b)return
  stop()
  const token=generation
  try{
    ctx??=new AudioContext({sampleRate:48000})
    await ctx.resume()
    status.textContent='Preparing audio…'
    const mode=order?order[b.dataset.mode]:+b.dataset.mode
    const y=await request(mode)
    if(token!==generation)return
    status.textContent=''
    el('title').textContent=b.textContent
    if(!order)draw(y)
    const clip=excerpt(y,joins[selected-1]?.sample)
    const audio=repeat(clip,selected&&el('repeat').checked?3:1)
    const buffer=ctx.createBuffer(1,audio.length,rate)
    buffer.copyToChannel(audio,0)
    player=ctx.createBufferSource()
    player.buffer=buffer
    player.connect(ctx.destination)
    player.onended=()=>{
      if(token!==generation)return
      if(order){heard.add(b.dataset.mode);el('vote').hidden=heard.size<2}
      player=null
      el('title').textContent='Ready to sing'
    }
    player.start()
  }catch(err){status.textContent=err.message}
}
async function blind(other,subject=engine){
  if(order)return reset()
  reset(true)
  preparingPair=true
  const token=generation
  try{
    ctx??=new AudioContext({sampleRate:rate})
    await ctx.resume()
    if(token!==generation)return
    status.textContent='Preparing both takes…'
    await Promise.all([request(subject),request(other)])
  }catch(e){
    if(token===generation){reset();status.textContent=e.message}
    return
  }
  if(token!==generation)return
  preparingPair=false
  candidate=subject
  order=crypto.getRandomValues(new Uint8Array(1))[0]&1?{A:subject,B:other}:{A:other,B:subject}
  heard=new Set()
  el('listen').innerHTML='<button data-mode="A">▶ A</button><button data-mode="B">▶ B</button>'
  el('compare').hidden=true
  el('assisted').hidden=true
  el('blind').hidden=false
  el('blind').textContent='Leave comparison'
  status.textContent='Listen to both through the end. Which sounds more natural?'
}
el('blind').onclick=()=>blind(4)
el('compare').onclick=()=>blind(3)
el('assisted').onclick=()=>blind(melody().changed?engine:4,11)
el('vote').onclick=e=>{
  const pick=e.target.dataset.pick
  if(!pick)return
  const answer=order.A===candidate?'A':'B'
  const name=candidate===11?'Follow take':'Contour'
  votes.push({voice:voice.value,phrase:phrase.value,score:score.value,tension:+el('tension').value,
    vibrato:+el('vibrato').value,focus:joins[selected-1]??null,repeated:!!selected&&el('repeat').checked,
    order,pick,assisted:candidate===11,preferredMode:order[pick]??null})
  el('archive').hidden=false
  el('archive').textContent='Download listening results ('+votes.length+')'
  reset()
  status.textContent='Your choice was '+pick+'. '+name+' was '+answer+'.'
}
el('archive').onclick=()=>{
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([JSON.stringify({schema:'moan-vox/listening/1',rate,
    modes:{10:'Previous',12:'Contour',11:'Follow take',3:'Phrase Legato',4:'Original take'},votes},null,2)],{type:'application/json'}))
  link.download='moan-vox-listening.json'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
el('repeat').onchange=reset
el('stop').onclick=()=>preparingPair?reset():stop()
el('key').onchange=()=>{
  const steps=+el('key').value
  score.value=rowsOf(phrases[phrase.value].score).map(([c,v,k,d])=>[c,v,+k+steps,d].join(' ')).join('\n')
  reset()
}
el('reset').onclick=phrase.onchange=restore
score.oninput=()=>{selected=0;reset()}
voice.onchange=el('tension').oninput=el('vibrato').oninput=reset
restore()

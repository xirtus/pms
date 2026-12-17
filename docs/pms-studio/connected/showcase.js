import {boundaries, excerpt, rate, repeat} from './join.js'

const byId=id=>document.getElementById(id)
const message=byId('message'), picker=byId('song'), cursor=byId('cursor')
const root=new URL('./',import.meta.url)
const options=[...document.querySelectorAll('.roster a')]
const buttons=['sing','original','follow','previous'].map(byId)
const votes=[], pending=new Map(), audio=new Map()
const engine=12
let voice=0, selection=0, generation=0, seq=0, pair, heard
let context, source, worker, scores, rows, joins

function stop(){
  generation++
  if(source){source.onended=null;source.stop();source.disconnect();source=null}
  cursor.hidden=true
  for(const button of buttons)button.classList.remove('playing')
  byId('halt').disabled=true
}

function draw(){
  const canvas=byId('preview'), g=canvas.getContext('2d')
  const dpr=Math.max(1,devicePixelRatio)
  const w=canvas.clientWidth,h=canvas.clientHeight
  canvas.width=Math.ceil(w*dpr)
  canvas.height=Math.ceil(h*dpr)
  g.scale(dpr,dpr)
  const words=scores.phrases[picker.value].text.split(' ')
  const keys=rows.map(r=>Number(r[2]))
  const low=Math.min(...keys),span=Math.max(5,Math.max(...keys)-low)
  const duration=.16+rows.reduce((t,r)=>t+Number(r[3]),0)
  const x=t=>w*t/duration
  let at=.16
  g.font='13px system-ui'
  g.textAlign='center'
  for(let j=0;j<rows.length;j++){
    const end=at+Number(rows[j][3])
    const active=!selection||j===selection-1||j===selection
    const y=h-39-(h-58)*(keys[j]-low)/span
    g.fillStyle=active?'#a2efd6':'#486362'
    g.beginPath()
    g.roundRect(x(at),y-6,Math.max(2,x(end-at)-4),12,5)
    g.fill()
    g.fillStyle=active?'#e8f0ee':'#98b1b2'
    g.fillText(words[j],x((at+end)/2)-2,h-9,Math.max(12,x(end-at)-2))
    if(j>0){
      g.fillStyle=j===selection?'#ffdc9e':'#354a4c'
      g.fillRect(x(at)-2,3,1,h-6)
    }
    at=end
  }
}

function configure(){
  stop()
  pair=null
  byId('ballot').hidden=true
  byId('trial').textContent='Blind comparison'
  byId('sing').textContent='▶ Contour'
  byId('previous').textContent='▶ Previous'
  byId('follow').hidden=false
  const p=scores.phrases[picker.value]
  rows=p.score.split('\n').map(line=>line.trim().split(/\s+/))
  joins=boundaries(rows,p.text)
  const alternate=engine!==10
  byId('previous').hidden=!alternate
  byId('trialBar').hidden=!alternate&&!votes.length
  byId('trial').hidden=!alternate
  byId('current').textContent=scores.names[voice]
  options.forEach((a,i)=>a.setAttribute('aria-current',String(voice===i)))
  const params=new URLSearchParams({voice:scores.voices[voice],phrase:picker.value})
  byId('studioLink').href=root+'?'+params
  history.replaceState(null,'','?'+params)
  byId('focus').replaceChildren(...['Full phrase',...joins.map(j=>j.label)].map((label,i)=>{
    const el=document.createElement('button')
    el.textContent=label
    el.setAttribute('aria-pressed',String(i===selection))
    el.onclick=()=>{
      selection=i
      configure()
      byId('focus').children[i].focus()
    }
    return el
  }))
  draw()
  message.textContent=selection?'Repeats the selected join three times.':'Choose a take to play.'
}

function synth(mode, key, singer){
  if(!worker){
    worker=new Worker(new URL('worker.js?showcase=25',root))
    worker.onmessage=({data})=>{
      const promise=pending.get(data.id)
      if(!promise)return
      pending.delete(data.id)
      if(data.error)promise.reject(Error(data.error))
      else promise.resolve(data.y)
    }
    worker.onerror=()=>{
      worker.terminate()
      worker=null
      for(const request of pending.values())request.reject(Error('Singer could not start. Please retry.'))
      pending.clear()
    }
  }
  return new Promise((resolve,reject)=>{
    pending.set(++seq,{resolve,reject})
    worker.postMessage({...scores.phrases[key],voice:singer,mode,id:seq,phrase:mode===11?key:undefined})
  })
}

async function load(mode){
  const singer=scores.voices[voice], key=picker.value
  const name=[singer,key,mode].join('-')
  if(!audio.has(name)){
    if(audio.size>=12)audio.delete(audio.keys().next().value)
    const result=mode===4?fetch(new URL('audio/float/'+singer+'-'+key+'.f32',root),{cache:'no-cache'})
      .then(r=>{if(!r.ok)throw Error('Original take unavailable.');return r.arrayBuffer()})
      .then(b=>new Float32Array(b)):synth(mode,key,singer)
    const frames=32+rows.reduce((t,r)=>t+Math.round(Number(r[3])*200),0)
    audio.set(name,result.then(y=>{
      if(y.length!==frames*240||!y.every(Number.isFinite))throw Error('Invalid take')
      return y
    }))
  }
  try{return await audio.get(name)}catch(e){audio.delete(name);throw e}
}

async function play(button,mode){
  stop()
  document.querySelectorAll('audio').forEach(a=>a.pause())
  const token=generation
  message.textContent='Preparing audio…'
  byId('halt').disabled=false
  try{
    context??=new AudioContext({sampleRate:rate})
    await context.resume()
    if(token!==generation)return
    const full=await load(mode)
    if(token!==generation)return
    const beat=joins[selection-1]?.sample
    const cut=excerpt(full,beat)
    const y=selection?repeat(cut,3):cut
    const buffer=context.createBuffer(1,y.length,rate)
    buffer.copyToChannel(y,0)
    source=context.createBufferSource()
    source.buffer=buffer
    source.connect(context.destination)
    button.classList.add('playing')
    message.textContent=scores.names[voice]+' · '+button.textContent.slice(2)
    const begin=context.currentTime
    source.onended=()=>{
      if(token!==generation)return
      source.disconnect()
      source=null
      stop()
      if(pair&&mode!==4)heard.add(mode)
      byId('ballot').hidden=!pair||heard.size<2
      message.textContent=pair?'Which is closer to the original?':'Ready to replay.'
    }
    source.start(begin)
    function animate(){
      if(token!==generation)return
      const elapsed=Math.max(0,context.currentTime-begin)*rate
      const local=beat?elapsed%(cut.length+.18*rate):elapsed
      cursor.hidden=local>=cut.length
      cursor.style.left=(100*((beat?Math.max(0,beat-15840):0)+local)/full.length)+'%'
      requestAnimationFrame(animate)
    }
    animate()
  }catch(e){
    if(token===generation){stop();message.textContent=e.message}
  }
}

byId('halt').onclick=()=>{stop();message.textContent='Stopped.'}
document.addEventListener('play',stop,true)
window.addEventListener('pagehide',stop)
byId('sing').onclick=e=>play(e.currentTarget,pair?.A??engine)
byId('previous').onclick=e=>play(e.currentTarget,pair?.B??10)
byId('original').onclick=e=>play(e.currentTarget,4)
byId('follow').onclick=e=>play(e.currentTarget,11)
byId('trial').onclick=async()=>{
  if(pair)return configure()
  stop()
  const token=generation
  byId('trial').disabled=true
  message.textContent='Preparing both score renders…'
  try{
    await Promise.all([load(engine),load(10)])
    if(token!==generation)return
    stop()
    pair=crypto.getRandomValues(new Uint8Array(1))[0]&1?{A:engine,B:10}:{A:10,B:engine}
    heard=new Set()
    byId('follow').hidden=true
    byId('sing').textContent='▶ A'
    byId('previous').textContent='▶ B'
    byId('trial').textContent='Leave comparison'
    message.textContent='Hear A and B through the end, then vote.'
  }catch(e){if(token===generation)message.textContent=e.message}
  finally{byId('trial').disabled=false}
}
byId('ballot').onclick=e=>{
  const choice=e.target.dataset.choice
  if(!choice||!pair||heard.size!==2)return
  votes.push({voice:scores.voices[voice],phrase:picker.value,join:selection,order:pair,
              choice,preferredMode:pair[choice]??null})
  configure()
  byId('save').hidden=false
  byId('save').textContent='Save votes ('+votes.length+')'
  message.textContent='Vote recorded on this page.'
}
byId('save').onclick=()=>{
  const a=document.createElement('a')
  const result={schema:'moan-vox/showcase/1',reference:4,previous:10,candidate:engine,votes}
  a.href=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}))
  a.download='moan-vox-showcase.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}

try{
  scores=await (await fetch(new URL('scores.json',root),{cache:'no-cache'})).json()
  if(scores.voices.length!==options.length||options.some((a,i)=>a.textContent!==scores.names[i]))
    throw Error('Singer lists differ. Reload the studio.')
  const params=new URLSearchParams(location.search)
  voice=Math.max(0,scores.voices.indexOf(params.get('voice')))
  for(const [key,p] of Object.entries(scores.phrases)){
    picker.add(new Option(p.text+'  ·  '+key.split('-').at(-1),key))
  }
  picker.value=Object.hasOwn(scores.phrases,params.get('phrase'))?params.get('phrase'):'low'
  picker.onchange=()=>{selection=0;configure()}
  options.forEach((a,i)=>a.onclick=e=>{
    if(e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return
    e.preventDefault()
    voice=i
    configure()
  })
  configure()
  new ResizeObserver(draw).observe(byId('preview'))
  picker.disabled=false
  buttons.forEach(b=>b.disabled=false)
}catch(e){message.textContent=e.message}

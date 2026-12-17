// Render off the audio thread. Only the explicit performance-transfer
// request can load a guide. AIRPER11 is an explicit recording codec.
let engine, classic, expanded, current, bytes, joins, motion, voices, registry, model
async function get(path,optional=false){
  const r=await fetch(path,{cache:'no-cache'})
  if(optional&&r.status===404)return null
  if(!r.ok)throw Error('Missing local file '+path)
  return new Uint8Array(await r.arrayBuffer())
}
async function render({voice,score,tension,vibrato,mode,id,phrase}){
  try{
    if(!/^[a-z0-9_]+$/.test(voice))throw Error('Unknown singer')
    if(mode===11&&!/^[a-z0-9-]+$/.test(phrase||''))throw Error('Choose a preset to follow')
    if(!engine)engine=(await WebAssembly.instantiate(await get('singer.wasm'))).instance.exports
    const text=new TextEncoder().encode(score)
    let guide=new Uint8Array(0)
    if(mode===11){
      const file=voice+'-'+phrase+'.gesture'
      guide=await get('audio/studio21/'+file,true)??await get('audio/'+file)
    }
    if(mode===11&&new TextDecoder().decode(guide.subarray(0,8))==='AIRPER11'){
      voices??=JSON.parse(new TextDecoder().decode(await get('scores.json'))).voices
      const singer=voices.indexOf(voice)
      if(singer<0)throw Error('Unknown singer')
      const size=text.length+guide.length
      const ptr=engine.space(size)
      const input=new Uint8Array(engine.memory.buffer,ptr,size)
      input.set(text)
      input.set(guide,text.length)
      return deliver(id,engine.sing_studio(singer,guide.length),true)
    }
    const dedicated=mode===12||mode===1
    if(dedicated){
      expanded??=await get('head25.bin')
      registry??=JSON.parse(new TextDecoder().decode(await get('register.json')))
    }else classic??=await get('head.bin')
    const head=dedicated?expanded:classic
    if(current!==voice){
      bytes=await get('banks/'+voice+'.bank')
      current=voice
      joins=motion=model=undefined
    }
    const index=new DataView(bytes.buffer).getUint32(8,true)
    if(dedicated&&!model){
      const {dedicatedModel}=await import('./units.mjs?register=12')
      model=await dedicatedModel(voice,index,registry,get)
    }
    let extra=new Uint8Array(0)
    if(mode===10||mode===11||mode===12){
      if(!motion){
        const {unitLibrary}=await import('./units.mjs?register=12')
        motion=unitLibrary(voice,index,get)
      }
      if(mode===12)extra=await motion(score,registry[voice].units)
      else try{extra=await motion(score)}catch{extra=joins??=await get('banks/'+voice+'.joins').catch(()=>new Uint8Array(0))}
    }
    if(mode===3||mode===9)extra=joins??=await get('banks/'+voice+'.joins').catch(()=>new Uint8Array(0))
    const size=bytes.length+head.length+text.length+extra.length+guide.length
    const ptr=engine.space(size)
    const buffer=new Uint8Array(engine.memory.buffer,ptr,size)
    buffer.set(bytes)
    // Overlay only in transient WASM memory. The previous mode shares the cache.
    if(dedicated)buffer.set(model,16)
    buffer.set(head,bytes.length)
    buffer.set(text,bytes.length+head.length)
    buffer.set(extra,size-extra.length-guide.length)
    buffer.set(guide,size-guide.length)
    const n=mode===11?
      engine.sing_performance(bytes.length,head.length,tension,vibrato,extra.length,guide.length):
      engine.sing_joined(bytes.length,head.length,tension,vibrato,mode,extra.length)
    deliver(id,n,mode===11)
  }catch(e){postMessage({id,error:String(e)})}
}
function deliver(id,n,guided){
  if(!n&&guided)throw Error('The performance guide and score do not match.')
  const y=new Float32Array(engine.memory.buffer,engine.samples(),n).slice()
  if(!n||!y.every(Number.isFinite))throw Error('Invalid audio')
  postMessage({id,y},[y.buffer])
}
// Simultaneous blind requests share one WebAssembly memory and a singer cache.
let ready=Promise.resolve()
onmessage=({data})=>{ready=ready.then(()=>render(data))}

// A selection changes playback only. Both A/B renders keep all phrase context.
export const rate=48000
export function boundaries(rows,lyrics){
  const words=lyrics?.split(' ')
  const label=i=>words?.length===rows.length?words[i]:rows[i].slice(0,2).join(' ')
  let centre=32
  return rows.slice(1).map((_,i)=>{
    centre+=Math.round(+rows[i][3]*200)
    return {sample:centre*240,label:label(i)+' → '+label(i+1)}
  })
}
export function excerpt(y,centre){
  if(!centre)return y
  // Include the consonant pickup and the vowel on either side of the beat.
  const out=y.slice(Math.max(0,centre-15840),centre+12960)
  const edge=Math.min(384,Math.floor(out.length/2))
  for(let i=0;i<edge;i++){
    const gain=.5-.5*Math.cos(Math.PI*i/edge)
    out[i]*=gain
    out[out.length-i-1]*=gain
  }
  return out
}
export function repeat(y,count){
  if(count===1)return y
  const hop=y.length+Math.round(.18*rate)
  const out=new Float32Array(hop*(count-1)+y.length)
  for(let j=0;j<count;j++)out.set(y,j*hop)
  return out
}

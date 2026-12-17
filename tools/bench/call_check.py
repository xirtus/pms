"""Measure sustained drone plus each performance key, against the original takes."""
import csv
import sys
import tempfile
from pathlib import Path
import numpy as np
from call_modes import recording, TAKES, NAMES, KEYS, FS
from listen import render
from tone_distance import profile

SETUP = [['set','recorded',1],['set','breath_pattern',0],['set','falsetto_pitch',.5],['pb',9175]]


def clips(exe, k, file, full=False, seed=2026):
    takes = [t for t in TAKES if t[1]==k]
    if not k:
        takes = [(0,0,550,2.052)] if full else [(1,0,249,2.052),(2,0,249,4.452)]
    if full:
        takes = [max(takes,key=lambda t:t[2])]
    cursor = 100
    ev = [[0,'on',42 if k else 37,100]]
    key = KEYS[k] if full else KEYS[k]-12
    for _,_,n,_ in takes:
        ev.extend([[cursor/100,'on',key,95],[(cursor+n)/100,'off',key]])
        cursor += n+40
    signal = render(exe,'didgeridoo',dict(dur=cursor/100,events=ev),SETUP,str(file),seed=seed).mean(1)
    cursor = FS
    for i,_,n,_ in takes:
        yield i, signal[cursor:cursor+n*480]
        cursor += (n+40)*480


def original(take,x):
    _,_,n,t = take
    return x[round(t*FS):round(t*FS)+n*480]


def compare(before,after,dest):
    dest = Path(dest)
    dest.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp, (dest/'calls.csv').open('w') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['call','template','key','offset','seconds','before','after','peak'])
        for k,name in enumerate(NAMES):
            x = recording(k)
            takes = [t for t in TAKES if t[1]==k] if k else [(0,0,550,2.052)]
            for full in [True,False]:
                if k == 0 and not full:
                    takes = [(1,0,249,2.052),(2,0,249,4.452)]
                a,z = [dict(clips(engine,k,Path(tmp)/'render.wav',full)) for engine in (before,after)]
                scores = []
                for take in takes:
                    i,_,n,t = take
                    if i not in a: continue
                    ref = original(take,x)
                    values = [round(float(abs(profile(v)-profile(ref)).sum()/2),6) for v in (a[i],z[i])]
                    scores.append(values)
                    writer.writerow([name,i,KEYS[k] if full else KEYS[k]-12,t,n/100,*values,round(float(abs(z[i]).max()),5)])
                    if full:
                        parts = []
                        for signal in (ref,a[i],z[i]):
                            signal = signal.copy()
                            signal[:240] *= np.linspace(0,1,240)
                            signal[-240:] *= np.linspace(1,0,240)
                            signal *= min(.82/abs(signal).max(),.095/np.sqrt(np.mean(signal**2)))
                            parts.extend([signal,np.zeros(FS//2)])
                        import wave
                        with wave.open(str(dest/(name+".wav")),"wb") as audio:
                            audio.setparams((1,2,FS,0,"NONE",""))
                            audio.writeframes((np.concatenate(parts)*32767).astype("<i2").tobytes())
                print(name,'full' if full else 'cycle',np.mean(scores,axis=0),flush=True)


if __name__=='__main__':
    compare(*sys.argv[1:])

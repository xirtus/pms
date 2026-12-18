#!/usr/bin/env python3
"""Attack autopsy for plucked instruments: for every single-note reference clip, compare the
10-40 ms after the onset band by band (relative to 500-1000 Hz) against a fresh PMS render.
This is where a too-bright soft pluck shows (pp was 7-13 dB hot above 6 kHz before the
velocity-dependent nail release).
Usage: attack_autopsy.py [instrument ...]   (default: classical_guitar guitar_arpeggios)"""
import sys, os, json, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bench as B
bands=[(100,500),(500,1000),(1000,1800),(1800,3200),(3200,6000),(6000,12000)]

def onset(m,t0):
    i0=int(t0*48000); e=np.abs(m[i0:i0+24000]); thr=e.max()*0.1; return i0+int(np.argmax(e>thr))
def bandE(x):
    X=np.abs(np.fft.rfft(x*np.hanning(len(x)),8192))**2; f=np.fft.rfftfreq(8192,1/48000)
    return np.array([10*np.log10(X[(f>=a)&(f<b)].sum()+1e-30) for a,b in bands])

d=json.load(open(os.path.join(B.MANDIR, 'plucked.json')))
tmp=B.scratch()
print('clip'.ljust(23), '10-40 ms after onset, dB vs ref relative to 500-1000 Hz: 1-1.8k 1.8-3.2k 3.2-6k 6-12k')
tot=[]
for inst in (sys.argv[1:] or ["classical_guitar", "guitar_arpeggios"]):
  for name,c in d[inst].items():
    if c.get('kind')=='phrase': continue
    p=f"{tmp}/{name}.wav"; txt="\n".join([f"clip {inst} {c['dur']} {p}"]+[f"{e[0]} "+" ".join(map(str,e[1:])) for e in c['events']])+"\n"
    subprocess.run([os.path.join(B.ROOT, 'target', 'release', 'pms_bench')],input=txt,text=True,capture_output=True,check=True)
    r=B.load(os.path.join(B.REF, c['ref'])).mean(1); s=B.load(p).mean(1)
    t=[e[0] for e in c['events'] if e[1]=='on'][0]
    orr=onset(r,max(0,t-0.03)); os_=onset(s,max(0,t-0.03))
    dd=bandE(s[os_+480:os_+1920])-bandE(r[orr+480:orr+1920]); dd-=dd[1]; tot.append(dd[2:])
    print(name[:22].ljust(23), " ".join(f"{x:+5.1f}" for x in dd[2:]))
print("mean |10-40ms HF err| over all notes: %.2f dB, mean %s"%(np.abs(tot).mean(), np.round(np.mean(tot,0),1)))

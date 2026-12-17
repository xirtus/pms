"""Fit smooth, bounded radiation corrections from note spectra.

Usage: uv run --with numpy python tools/bench/body_fit.py PREVIOUS CACHE
Use an empty cache for a new baseline. All note takes are calibration data.
"""
import csv
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
import bench as b
from collection import ROOT
from tone_distance import profile

CENTRES = np.array([63,100,158,250,397,632,1000,1581,2510,3969,6325,10000,15000])
# Approximate sensitivity of each band to a dB change at each resonator.
# A longer window resolves bass partials. Convolve the measurement bands
# with the shorter analysis window before sampling the long transform.
f = np.fft.rfftfreq(8192,1/b.FS)
w = 2*np.pi*CENTRES/b.FS
z = np.exp(-2j*np.pi*f[:,None]/b.FS)
a = np.sin(w)/3.5
response = abs(a*(1-z*z)/(1+a-2*np.cos(w)*z+(1-a)*z*z))**2
kernel = abs(np.fft.fftshift(np.fft.fft(b.HANN,8192))[4064:4129])**2
bands = np.zeros((48,len(f)))
bands[:,::4] = b.MEL
bands = np.array([np.convolve(row,kernel,'same') for row in bands])


def solve(x, target, limit, basis=response):
    frames = np.lib.stride_tricks.sliding_window_view(x,8192,axis=0)[::4096]
    power = (abs(np.fft.rfft(frames*np.hanning(8192)))**2).sum((0,1))
    power /= power.max()
    keep = power > 1e-6
    r = basis[keep]
    matrix = bands[:,keep] * power[keep]
    gains = np.zeros(r.shape[1])
    # Penalize broad loudness changes and avoid fitting mic noise.
    for _ in range(6):
        p = matrix * 10**((r@gains)*.1)
        p /= p.sum()
        observed = p.sum(1)
        error = target-observed
        jac = p@r
        jac = .23026*(jac-observed[:,None]*jac.sum(0))
        weight = 1/(.005+np.abs(error))
        A = jac.T * weight
        reg = .00036
        change = np.linalg.solve(A@jac+reg*np.eye(len(gains)),A@error-reg*gains)
        gains = np.clip(gains+.82*change,-limit,limit)
    level = 10*np.log10((matrix*10**((r@gains)*.1)).sum()/matrix.sum())
    if abs(level) > 1:
        gains *= 1/abs(level)
    return gains


def main(exe, cache, harmonic=False):
    cache = Path(cache)
    cache.mkdir(parents=True,exist_ok=True)
    catalog = list(csv.DictReader((ROOT/'docs/measurements/pms-collection.csv').open()))
    manifest = b.manifests()
    jobs = []
    clips = {}
    for row in catalog:
        i = row['id']
        if i not in manifest or row['family']=='drums': continue
        if harmonic and (row['family'] not in ('strings','brass','reeds','flutes','plucked','historic_keys','world_winds','organs','mallets') or row['comparison'] != 'catalog match'):
            continue
        if harmonic and i in ('xylophone','glockenspiel','timpani','congas','bongos','tubular_bells'):
            continue
        m = manifest[i]
        for k,c in m.items():
            if k=='_setup' or c['kind']!='note' or not c['events']: continue
            ev = c['events']
            ons = [e for e in ev if e[1]=='on']
            if len(ons)!=1: continue
            _,_,note,vel = ons[0]
            dyn = next((e[3] for e in ev if e[1:3]==['cc',11]),vel)
            path = cache/f'{i}@{k}.wav'
            if not path.exists():
                jobs.append(f"clip {i} {c['dur']} {path} 2026")
                jobs.extend('0 '+' '.join(map(str,e)) for e in m.get('_setup',{}).get('events',[]))
                jobs.extend(' '.join(map(str,e)) for e in ev)
            clips.setdefault((i,note,dyn),[]).append((path,c,row))
    if jobs:
        subprocess.run([exe],input='\n'.join(jobs),text=True,check=True,
                       env={**os.environ,'PMS_THREADS':'4'},stdout=subprocess.DEVNULL)
    result = {}
    for key,entries in sorted(clips.items()):
        values = []
        for path,c,row in entries:
            x = b.load(str(path))
            target = profile(b.load(Path(b.REF)/c['ref']))
            distance = abs(profile(x)-target).sum()/2
            if harmonic:
                frequency = 440*2**((key[1]-69)/12)
                delta = np.minimum(abs(f[:,None]/frequency-np.arange(1,17)),1)
                delta[f<frequency,0] = 0
                basis = 1-delta**2*(3-2*delta)
                values.append(solve(x,target,6.5 if distance > .09 else 3.5,basis) if .012 < distance < .65 else np.zeros(16))
                continue
            if distance > .70 or distance < .009:
                values.append(np.zeros(13))
                continue
            limit = 2 if row['comparison']=='proxy' else 4
            values.append(solve(x,target,limit))
        result[key] = np.rint(np.mean(values,axis=0)*16).astype(int).tolist()
    with (cache/'gains.csv').open('w') as out:
        writer = csv.writer(out)
        for key,value in result.items():
            writer.writerow([*key,*value])





def export(cache, harmonic=False):
    names = {}
    for i,n,d,*values in csv.reader((Path(cache)/'gains.csv').open()):
        if i in {'concert_grand','honky_tonk','fretless','imperial6','j_bass','p_bass','upright','violin_bass',
                 'harmonica','bandoneon','reed_organ'}:
            continue
        # The middle flute register already meets the target. Preserve
        # its measured sweep balance and only correct surrounding notes.
        if i == 'variflute' and int(n) == 72:
            values = [0]*len(values)
        names.setdefault(i,[]).append((int(n),int(d),list(map(int,values))))
    name = 'partial_balance' if harmonic else 'body_radiation'
    size = 16 if harmonic else 13
    with (ROOT/f'src/{name}.rs').open('w') as out:
        print('// Generated by tools/bench/body_fit.py. Gains in sixteenths of a dB.',file=out)
        print('pub(super) fn curve(id: &str) -> &\'static [(u8, u8, [i8; 13])] {\n    match id {'.replace('i8; 13',f'i8; {size}'),file=out)
        for i,rows in names.items():
            if not any(any(g) for _,_,g in rows): continue
            print(f'        "{i}" => &[',file=out)
            for row in rows: print(f'            {row},',file=out)
            print('        ],',file=out)
        print('        _ => &[],\n    }\n}',file=out)


if __name__=='__main__':
    harmonic = '--harmonic' in sys.argv
    main(sys.argv[1],sys.argv[2],harmonic)
    export(sys.argv[2],harmonic)

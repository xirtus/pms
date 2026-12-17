"""Total variation of time-integrated stereo mel power, one row per recording.

Supply a pms_bench executable and an output CSV. The optional --profiles path
retains the two normalized spectra for fitting training clips only.
"""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import tempfile
import numpy as np
import bench as b
from collection import ROOT, EXTRA, SEEK, BEND


def profile(a):
    if not np.isfinite(a).all() or len(a) < 2048 or np.max(abs(a)) < 1e-7:
        raise ValueError('Invalid or silent signal')
    power = (10**(b.melgram(a) / 10)).sum(0)
    return power / power.sum()


def run(args):
    manifest = b.manifests()
    rows, spectra = [], {}
    catalog = list(csv.DictReader((ROOT/'docs/measurements/pms-collection.csv').open()))
    with tempfile.TemporaryDirectory() as tmp:
        for row in catalog:
            i = row['id']
            if args.ids and i not in args.ids:
                continue
            m = manifest.get(i, {})
            cs = {k:c for k,c in m.items() if k!='_setup' and c['events']}
            test = b.held_out(i,cs) if cs else set()
            clips = [(k,c,'held' if k in test else 'train',row['comparison'])
                     for k,c in cs.items() if c['kind']=='note']
            if i in ('xylophone', 'glockenspiel'):
                # Preserve the original score and add a transposed diagnostic.
                # The SFZ recordings sound an octave above their MIDI labels.
                clips += [(k+'+12',c,part,'octave diagnostic') for k,c,part,_ in clips]
            if i in EXTRA:
                file, n = EXTRA[i]
                ev = ([[0,'pb',BEND[i]]] if i in BEND else []) + [[0.02,'on',n,90],[0.9,'off',n]]
                clips.append(('extra',dict(dur=1.6,ref=file,events=ev),'extra','approximate'))
            if not clips:
                continue
            script = []
            for j,(k,c,part,source) in enumerate(clips):
                script.append(f"clip {i} {c['dur']} {tmp}/{j}.wav 2026")
                if source=='octave diagnostic':
                    script.extend(['0 cc 101 0','0 cc 100 2','0 cc 6 76'])
                if part!='extra':
                    script.extend('0 '+' '.join(map(str,e)) for e in m.get('_setup',{}).get('events',[]))
                script.extend(' '.join(map(str,e)) for e in c['events'])
            subprocess.run([args.binary],input='\n'.join(script),text=True,check=True,
                           env={**os.environ,'PMS_THREADS':'3'},stdout=subprocess.DEVNULL)
            for j,(k,c,part,source) in enumerate(clips):
                ref = Path(b.REF)/c['ref']
                y = b.load(f'{tmp}/{j}.wav')
                if part == 'extra':
                    dest = Path(tmp)/'ref.wav'
                    subprocess.run(['ffmpeg','-loglevel','error','-y','-ss',str(SEEK.get(i,0)),
                        '-i',str(ref),'-t','0.45' if i=='banjo' else '10','-ar','48000',
                        '-ac','2','-c:a','pcm_f32le',str(dest)],check=True)
                    def active(x):
                        a = np.argmax(abs(x).max(1)>np.max(abs(x))*.03)
                        return x[a:a+(21600 if i=='banjo' else 48000)]
                    x,y = active(b.load(dest)),active(y)
                else:
                    x = b.load(ref)
                a,v = profile(x),profile(y)
                if args.profiles:
                    spectra[i+'/'+k] = np.stack([a,v])
                rows.append([i,row['family'],k,part,source,round(float(abs(a-v).sum()/2),6)])
            print(i,len(clips),flush=True)
    if args.profiles:
        np.savez(args.profiles,**spectra)
    header = ['id','family','clip','split','source']
    if args.baseline:
        with open(args.baseline, newline='') as f:
            prev = {tuple(row[k] for k in header): float(row['distance'])
                    for row in csv.DictReader(f)}
        if set(prev) != {tuple(row[:-1]) for row in rows}:
            raise ValueError('Baseline and current clip keys differ. Use the same manifests and --ids.')
        rows = [[*r[:-1], prev[tuple(r[:-1])], r[-1], int(r[-1] < .02)] for r in rows]
        header.extend(['before','after','under_0.02'])
    else:
        header.append('distance')
    with open(args.csv,'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('binary')
    p.add_argument('csv')
    p.add_argument('--baseline', help='previous single-build CSV with the same clips')
    p.add_argument('--profiles')
    p.add_argument('--ids',nargs='+')
    run(p.parse_args())

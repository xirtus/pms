"""Bounded working-point search against real free-reed and plucked recordings.

Unscripted field performances have unknown velocity. Scores compare only
their first active second (450 ms for banjo). Keep them out of the note bench.
"""
from pathlib import Path
import re, tempfile, subprocess, sys, os
import numpy as np
import bench as b
from tone_distance import profile
from collection import EXTRA, SEEK, BEND

NAMES = ['accordion','harmonica','reed_organ','oud','steel_guitar','twelve_string_guitar',
         'sitar','banjo','koto','guzheng','mandolin','celesta','steelpan']


def sources(i):
    if i in ('celesta','steelpan'):
        for f in sorted((Path(b.REF)/'mallets'/i).glob('*grid*.wav')):
            yield f,[int(re.search(r'_m(\d+)',f.stem)[1])],0.
    elif i in NAMES[:3]:
        pat = ['button_accordion_hn_*','*Normal*','harmonium*'][NAMES.index(i)]
        for f in sorted((Path(b.REF)/'freereeds'/i).glob(pat+'.wav')):
            m = re.search(r'([A-G])(s?)(\d)$',f.stem)
            n = 12*(int(m[3])+1) + 'C D EF G A B'.index(m[1]) + bool(m[2])
            yield f, [n + (12 if i == 'harmonica' else 0)], 0.
    elif i == 'mandolin':
        yield Path(b.REF)/'world_plucked/mandolin/mandolin_g_chord.wav',[62,67,71,79],.05
    else:
        file,n = EXTRA[i]
        yield Path(b.REF)/file,[n],SEEK.get(i,0)
        if i == 'oud':
            for a,n in [('g2',43),('c3',48)]:
                yield Path(b.REF)/f'world_plucked/oud/oud_{a}.wav',[n],.04
        if i == 'steel_guitar':
            yield Path(b.REF)/'world_plucked/steel_guitar/steel_pluck_single.wav',[40],.09


def search(i,tmp):
    clips = list(sources(i))
    def active(x):
        j=np.argmax(abs(x).max(1)>.03*np.max(abs(x)))
        return profile(x[j:j+(21600 if i=='banjo' else 48000)])
    refs=[]
    for file,notes,t in clips:
        y = subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(file),
            '-t','4','-ac','2','-ar','48000','-f','f32le','-'])
        refs.append(active(np.frombuffer(y,'<f4').reshape(-1,2)))
    def score(settings):
        lines=[]
        for j,(_,notes,_) in enumerate(clips):
            lines.append(f'clip {i} 1.1 {tmp}/{j}.wav 2026')
            if i in BEND:
                lines.append(f'0 pb {BEND[i]}')
            lines.extend(f'0 set {k} {v}' for k,v in settings.items())
            lines.extend(f'0.02 on {n} 90' for n in notes)
            lines.extend(f'0.9 off {n}' for n in notes)
        subprocess.run([sys.argv[1]],input='\n'.join(lines),text=True,
            env={**os.environ,'PMS_THREADS':'3'},stdout=subprocess.DEVNULL,check=True)
        return np.array([abs(a-active(b.load(f'{tmp}/{j}.wav'))).sum()/2 for j,a in enumerate(refs)])
    # Every third free-reed or mallet note is reserved for checking the chosen settings.
    def loss(x):
        return np.mean(x[np.arange(len(x))%3 != 2]) if i in NAMES[:3]+NAMES[-2:] else np.mean(x)
    best = {}
    initial = z = score({})
    knobs = dict(register=[.33,.45,.55,.68,.80,.92,1.0],brightness=[.4,.55,.82,.95],
                 hand_wah=[.32,.48,.72,.85],reed_stiffness=[.3,.7,.82],
                 musette=[.25,.48,.6,.80]) if i in NAMES[:3] else dict(
                 pluck_pos=[.12,.18,.22,.27,.32,.38],pick_hardness=[.3,.48,.62,.82],
                 body_res=[.32,.5,.8,.92],brightness=[.25,.45,.65,.85],
                 damping=[.15,.35,.55,.72])
    if i in ('celesta','steelpan'):
        knobs=dict(strike_pos=[.2,.3,.4,.5,.6,.7,.8],mallet_hardness=[.2,.35,.6,.8],
                   resonator=[.3,.5,.75,.95],damping=[.12,.35,.6],bloom=[.1,.5,.8])
    for k,values in knobs.items():
        for v in values:
            y=score({**best,k:v})
            if loss(y) < loss(z)-.002:
                best[k]=v
                z=y
    print(i, best, initial.round(3),z.round(3),flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        for i in sys.argv[2:] or NAMES:
            search(i,tmp)

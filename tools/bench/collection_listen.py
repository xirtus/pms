"""Build a local-only audition desk. Pass a previous pms_bench binary as argv[1]."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

import numpy as np
import bench as b
from collection import BIN, BEND, EXTRA, OUT, ROOT, SEEK
from listen import render


def save(path, x):
    # Common active-frame RMS target, capped per file for safe peak headroom.
    x = x[:8*b.FS].copy()
    assert np.isfinite(x).all()
    peak = np.abs(x).max()
    if peak < 1e-7:
        raise ValueError(f'Silent audition {path}')
    power = np.mean(x[:len(x)//480*480].reshape(-1,480,2)**2, axis=(1,2))
    gain = min(0.85/peak, 0.085/np.sqrt(power[power>power.max()*1e-4].mean()))
    n = min(1440,len(x))
    x[-n:] *= np.linspace(1,0,n)[:,None]
    with wave.open(str(path),'wb') as f:
        f.setparams((2,2,b.FS,0,'NONE',''))
        f.writeframes((x*gain*32767).astype('<i2').tobytes())


def build(old, tmp):
    desk = ROOT/'out'/'studio-pass'/'listen'
    desk.mkdir(exist_ok=True, parents=True)
    rows = list(csv.DictReader((OUT/'pms-collection.csv').open()))
    scores = OUT/'calls-programs.csv'
    if not scores.exists():
        scores = OUT/'resonance-programs.csv'
    if scores.exists():
        for entry in csv.DictReader(scores.open()):
            if entry['source'] != 'catalog match':
                continue
            row = next(r for r in rows if r['id']==entry['id'])
            row['score'] = (f"Note calibration · {entry['under_0.02']} of {entry['takes']} below 0.02"
                            f" · Mean distance {float(entry['before']):.4f} → {float(entry['after']):.4f}"
                            f" · Largest error {float(entry['max_error']):.4f} on {entry['worst_clip']}")
    man = b.manifests()
    names = {x.split()[1]:' '.join(x.split()[2:-3]) for x in
             subprocess.check_output([BIN/'pms-edu','list'], text=True).splitlines()}
    for row in rows:
        i = row['id']
        row['name'] = names[i]
        setup = []
        src = None
        if i == 'didgeridoo':
            source = Path.home()/'Music/Audio Hijack/didgeridoo.mp3'
            if not source.exists():
                source = ROOT/'docs/pms-studio/didge_calls_clips/didgeridoo_orig.wav'
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(source),'-ss','2.052',
                            '-t','5.55','-ar','48000','-ac','2','-c:a','pcm_f32le',str(tmp)],check=True)
            src = b.load(tmp)
            row.update(label='Calibration take', take='Warble · C6 over C♯2 · 2.052–7.602 s in the first call recording')
            setup = [['set','recorded',1],['set','breath_pattern',0],
                     ['set','falsetto_pitch',0.5],['pb',9175]]
            c = dict(dur=6.55,events=[[0,'on',37,100],[1,'on',84,95]])
        elif i in EXTRA:
            file, n = EXTRA[i]
            subprocess.run(['ffmpeg','-loglevel','error','-y','-ss',str(SEEK.get(i,0)),
                            '-i',str(Path(b.REF)/file),'-t','0.45' if i=='banjo' else '3',
                            '-ar','48000','-ac','2','-c:a','pcm_f32le',str(tmp)],check=True)
            src = b.load(tmp)
            row.update(label='Approximate performance', take=file)
            if i in BEND:
                setup = [['pb',BEND[i]]]
            c = dict(dur=3,events=[[0,'on',n,90],[0.9,'off',n]])
        elif i in man:
            cs = {k:v for k,v in man[i].items() if k!='_setup' and v['events']}
            held = b.held_out(i,cs)
            # Prefer a representative held-out note over a best-scoring clip.
            mid = int(row['notes'].split('/')[1])
            featured = {'variflute':'c4','tenor_sax':'dyn-ff'}.get(i)
            for k in sorted(cs,key=lambda k:(k != featured,k not in held,cs[k]['kind']!='note',
                                  abs((cs[k].get('note') or mid)-mid),k)):
                c = cs[k]
                src = b.load(str(Path(b.REF)/c['ref']))
                if np.max(abs(src)) > 1e-5:
                    break
            setup = man[i].get('_setup',{}).get('events',[])
            row.update(label=row['comparison'].capitalize(),take=c['ref']+' · '+row['source'])
        else:
            n = int(row['notes'].split('/')[1])
            c = dict(dur=3, events=[[0,'on',n,90],[1.2,'off',n]])
            row.update(label='Model only',take=f'MIDI {n} · no matching recording')
        if i in ('glockenspiel','xylophone'):
            setup = [['cc',101,0],['cc',100,2],['cc',6,76]] + setup
            row.update(label='Octave diagnostic',take=c['ref']+' · both models transposed +12 to match the sounding register')
        if src is not None:
            save(desk/f'{i}-ref.wav',src)
        for tag,exe in [('before',old),('now',BIN/'pms_bench')]:
            audio = render(str(exe),i,c,setup,str(tmp))
            save(desk/f'{i}-{tag}.wav',audio[b.FS:] if i == 'didgeridoo' else audio)
        if src is not None and i in ('didgeridoo','variflute','tenor_sax','p_bass','fretless','harmonica',
                                     'honky_tonk','steel_guitar','rhodes','pianet_t','accordion','mandolin'):
            parts = []
            for tag in ('ref','before','now'):
                with wave.open(str(desk/f'{i}-{tag}.wav')) as source:
                    samples = np.frombuffer(source.readframes(source.getnframes()),'<i2').reshape(-1,2).copy()
                    samples[:240] = samples[:240]*np.linspace(0,1,240)[:,None]
                    parts.extend([samples,np.zeros((b.FS//2,2),dtype='<i2')])
            with wave.open(str(desk/f'{i}-compare.wav'),'wb') as dest:
                dest.setparams((2,2,b.FS,0,'NONE',''))
                dest.writeframes(np.concatenate(parts).tobytes())
        row['changed'] = (desk/f'{i}-before.wav').read_bytes() != (desk/f'{i}-now.wav').read_bytes()
    page = Path(__file__).with_name('collection_listen.html').read_text()
    (desk/'index.html').write_text(page.replace('/*DATA*/',json.dumps(rows).replace('</','<\\/')))
    print(len(rows),'programs,',sum(r['changed'] for r in rows),'changed auditions')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        build(sys.argv[1],Path(tmp)/'clip.wav')

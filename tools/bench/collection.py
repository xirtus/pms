"""Audit every PMS program. Run after cargo build --release, with NumPy.
The main scores use existing manifests. Extra field recordings are descriptive
comparisons only. They never enter the training or holdout sets.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
import bench as b

ROOT = Path(b.ROOT)
BIN = ROOT / 'target/release'
OUT = ROOT / 'docs/measurements'
PROXIES = set('bandoneon banjo celesta clavinet dream_ep fortepiano guzheng handpan koto pan_flute reed_organ shakuhachi sitar steelpan tonewheel_organ'.split())
# Approximate audition choices for field recordings. No claim of identical players,
# articulations, mics, pitches or velocities. Keep the chosen file name in the CSV.
EXTRA = {
    'accordion': ('freereeds/accordion/button_accordion_hn_A4.wav', 69),
    'bagpipes': ('world_winds/bagpipes/A4_31.wav', 69),
    'djembe': ('world_winds/djembe/djembe_lo_2.wav', 40),
    'tabla': ('world_winds/tabla/tabla_da_03.wav', 60),
    'oud': ('world_plucked/oud/oud_a2.wav', 45),
    'steel_guitar': ('world_plucked/steel_guitar/steel_g_pluck.wav', 55),
    'twelve_string_guitar': ('world_plucked/twelve_string/12str_eb.wav', 40),
    'mandolin': ('world_plucked/mandolin/mandolin_tremolo.wav', 71),
    'handpan': ('historic_keys/handpan/A3_01.wav', 57),
    'pan_flute': ('world_winds/pan_flute/zanka_note_D.wav', 50),
    'shakuhachi': ('world_winds/shakuhachi/shakuhachi_blow_11.wav', 65),
    'koto': ('world_plucked/koto/koto_c2_c6.wav', 48),
    'sitar': ('world_plucked/sitar/sitar_01.wav', 52),
    'banjo': ('world_plucked/banjo/banjo_notes.wav', 63),
    'guzheng': ('world_plucked/guzheng/guzheng_single_note.wav', 57),
    'reed_organ': ('freereeds/reed_organ/harmonium_C3.wav', 48),
    'bandoneon': ('freereeds/bandoneon/catfox_bandoneon.wav', 60),
    'tonewheel_organ': ('organs/tonewheel_organ/Drawbar_C4.wav', 60),
    'didgeridoo': ('didgeridoo/yidaki_172m_a.wav', 32),
    'mago_didgeridoo': ('didgeridoo/rob_jouke_drone.wav', 40),
    'acid_didgeridoo': ('didgeridoo/yogis_trip_drone.wav', 36),
    'rhodes': ('piano/mkiii/04_grid_C4_m60_v90.wav', 60),
    'pianet_t': ('piano/pianet_t_orion/04_grid_C4_m60_v90.wav', 60),
    'clavinet': ('piano/clavinet_autowah/07_grid_C6_m84_v90.wav', 84),
    'celesta': ('mallets/celesta/01_grid_C4_m60_v90.wav', 60),
    'steelpan': ('mallets/steelpan/01_grid_C4_m60_v90.wav', 60),
}


# Approximate reconstructions documented in docs/measurements/strings.md.
SEEK = {'koto': 48, 'banjo': 0.40, 'oud': 0.04, 'twelve_string_guitar': 0.16,
        'guzheng': 0.06, 'sitar': 0.05}
BEND = {'twelve_string_guitar': 4096, 'sitar': 10035}


def catalog():
    listing = subprocess.check_output([BIN / 'pms-edu', 'list'], text=True)
    for line in listing.splitlines():
        parts = line.split()
        yield parts[1], parts[-3], *map(int, parts[-1].split('-'))


def score(folder, ids):
    folder.mkdir(parents=True, exist_ok=True)
    selected = b.select(b.manifests(), ids, None)
    for i in ids:
        if i in selected:
            result = b.run([i], jobs=3, strict_holdout=True)[i]
            (folder / (i + '.json')).write_text(json.dumps(result, default=float))
            print(i, result['summary'], flush=True)


def shape(a):
    # First active second, stereo energy, normalized into octave-like bands.
    peak = np.max(np.abs(a))
    if peak < 1e-7:
        raise ValueError('silent recording')
    onset = np.argmax(np.max(np.abs(a), axis=1) > peak * 0.03)
    x = a[onset:onset + b.FS]
    x = np.pad(x, ((0, max(0, 2048-len(x))), (0, 0)))
    frames = np.lib.stride_tricks.sliding_window_view(x, 2048, axis=0)[::512]
    power = (abs(np.fft.rfft(frames * np.hanning(2048))) ** 2).sum(axis=(0, 1))
    freq = np.fft.rfftfreq(2048, 1 / b.FS)
    bands = np.histogram(freq, [30, 125, 250, 500, 1000, 2000, 4000, 8000, 16000], weights=power)[0]
    return np.maximum(-60, 10*np.log10(np.maximum(1e-12, bands/bands.sum())))


def audit(folder):
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, family, lo, hi in catalog():
            notes = [lo, (lo+hi)//2, hi] if family != 'drums' else [36, 38, 42]
            cases = [(n,v) for n in notes for v in (35, 85, 122)]
            if i in EXTRA:
                cases.append((EXTRA[i][1],90))
            lines = []
            for j,(n,v) in enumerate(cases):
                lines.append(f'clip {i} 1.6 {tmp}/{j}.wav 2026')
                if j == 9 and i in BEND:
                    lines.append(f'0 pb {BEND[i]}')
                lines.extend([f'0.02 on {n} {v}', f'0.9 off {n}'])
            subprocess.run([BIN/'pms_bench'],input='\n'.join(lines),text=True,check=True,
                           stdout=subprocess.DEVNULL,env={**os.environ,'PMS_THREADS':'3'})
            clips = [b.load(f'{tmp}/{j}.wav') for j in range(len(cases))]
            peaks = [float(np.abs(a).max()) for a in clips[:9]]
            row = dict(id=i, family=family, notes='/'.join(map(str,notes)),
                       quiet_cases=' '.join(f'{n}@{v}' for (n,v),a in zip(cases[:9],clips)
                                            if np.mean(a[:24000]**2)<1e-8),
                       peak=round(max(peaks),5), nonfinite=sum(int((~np.isfinite(a)).sum()) for a in clips[:9]),
                       comparison='no manifest', source='', clips=0, holdouts=0,
                       spec_ho='', harm_ho='', env='', atk='', performance='', excess_clicks='',
                       extra_file='', audition_midi='', band_distance_db='')
            file = folder/(i+'.json')
            if file.exists():
                run = json.loads(file.read_text())
                s = run['summary']
                row.update(comparison='proxy' if i in PROXIES else 'catalog match',
                           clips=len(run['clips']),holdouts=sum(c['ho'] for c in run['clips'].values()),
                           spec_ho=s.get('spec_ho',''),harm_ho=s.get('harm_ho',''),
                           env=s.get('env',''),atk=s.get('atk',''),performance=s.get('perf',''),excess_clicks=s['clk'])
                source = Path(b.REF)/i/'SOURCES.md'
                sfz = re.search(r'SFZ File:.. `([^`]+)',source.read_text()) if source.exists() else None
                row['source'] = sfz[1] if sfz else 'capture manifest'
                if i in ('sec_violin','sec_cello','concert_grand','felt_upright'):
                    row['comparison']='condition mismatch'
            if i in EXTRA:
                file,n = EXTRA[i]
                # Some source samples use 44.1 kHz. Decode into scratch without
                # modifying source material or the strict 48 kHz bench.
                dest = Path(tmp)/'extra.wav'
                subprocess.run(['ffmpeg','-loglevel','error','-y','-ss',str(SEEK.get(i,0)),'-i',str(Path(b.REF)/file),
                                '-t','0.45' if i == 'banjo' else '10','-ar','48000','-ac','2','-c:a','pcm_f32le',str(dest)],check=True)
                a = b.load(str(dest))
                row.update(extra_file=file,audition_midi=n,
                           band_distance_db=round(float(np.mean(abs(shape(a)-shape(clips[-1][:int(0.47*b.FS)] if i == 'banjo' else clips[-1])))),2))
            rows.append(row)
            print(i,row['quiet_cases'],flush=True)
    with (OUT/'pms-collection.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path,help='directory for per-program bench results')
    p.add_argument('--score',nargs='*',help='refresh all or selected manifest scores before the playback audit')
    args = p.parse_args()
    if args.score is not None:
        score(args.folder, args.score or [i for i,*_ in catalog()])
    audit(args.folder)

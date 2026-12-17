"""Fit playable drone settings to first halves, test on second halves with a fresh seed.

uv run --with numpy python tools/bench/archive_drones.py /tmp/flow
Append --calls to compare with the six local Audio Hijack MP3s (requires ffmpeg).
This is a static tone test, not a transcription of rhythm, calls or multiple players.
Output WAVs alternate reference then model for the first 3s of the test portion.
"""
import csv
import json
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import bench
from listen import render
from tone_distance import profile

ROOT = Path(__file__).resolve().parents[2]
FS = 48000
DEST = ROOT / 'out/didge-review/archive'
ENGINES = ['didgeridoo', 'mago_didgeridoo', 'acid_didgeridoo']


def fundamental(x):
    """Strongest low drone ridge, median across active 500ms windows."""
    frames = np.lib.stride_tricks.sliding_window_view(x.mean(1), FS//2)[::FS//4]
    frames = frames[frames.std(1) > frames.std(1).max() * .1]
    spec = abs(np.fft.rfft(frames*np.hanning(FS//2), n=FS*4))[:, 42*4:100*4]
    return float(np.median(spec.argmax(1)/4 + 42))


def write_audio(name, *clips):
    parts = []
    for a in clips:
        a = a.copy()
        a[:480] *= np.linspace(0, 1, 480)[:, None]
        a[-480:] *= np.linspace(1, 0, 480)[:, None]
        a *= min(.9/abs(a).max(), .085/np.sqrt((a*a).mean()))
        parts.extend((a, np.zeros((FS//2, 2))))
    with wave.open(str(DEST/(name+'.wav')), 'wb') as w:
        w.setparams((2, 2, FS, 0, 'NONE', ''))
        w.writeframes((np.concatenate(parts)*32767).astype('<i2').tobytes())


def check(path):
    x = bench.load(path)
    # Three percussive attacks precede the sustained pair of drones.
    offset = 4*FS if path.stem == 'rob_jouke_drone' else 0
    mid = (len(x)+offset)//2
    train, test = x[offset:mid], x[mid:]
    hz = fundamental(train)
    key = 69 + 12*np.log2(hz/440)
    note = round(key)
    bend = round(8192+4096*(key-note))
    target = profile(train)
    with tempfile.TemporaryDirectory() as tmp:
        def synth(inst, controls, seconds=1.1, seed=2026):
            setup = [['pb', bend], ['cc', 86, 0]]
            setup.extend(['cc', c, v] for c,v in controls.items())
            return render(sys.argv[1], inst, dict(dur=seconds+.35,
                          events=[[0,'on',note,100]]), setup, tmp+'/tone.wav', seed)[16800:]

        def loss(inst, controls):
            return float(abs(profile(synth(inst, controls))-target).sum()/2)

        # Field, dry and phone recording character on each bore, followed by
        # bounded coordinate search over pressure, articulation and bore shape.
        candidates = [(loss(i, {92:r}), i, {92:r}) for i in ENGINES for r in (64,0,127)]
        score, inst, controls = min(candidates, key=lambda a:a[0])
        for c in (11,23,24,25,27,28,29,15,92):
            for v in ((65,105,122) if c == 11 else (10,65,114)):
                trial = {**controls, c:v}
                value = loss(inst, trial)
                if value < score:
                    score, controls = value, trial
        # Balance the drone in the lower register, including quiet
        # overtones that contribute little to integrated mel distance.
        def harmonic_db(x):
            frames = np.lib.stride_tricks.sliding_window_view(x.mean(1), 8192)[::2048]
            power = np.mean(abs(np.fft.rfft(frames*np.hanning(8192)))**2,axis=0)
            bins = np.fft.rfftfreq(8192, 1/FS)
            return 10*np.log10(np.array([power[abs(bins-i*hz)<hz*.38].sum()
                for i in (1,2,3,5)])/power.sum()+1e-6)
        desired = harmonic_db(train)
        def fit_cost(y):
            db = np.mean(abs(harmonic_db(y)-desired))
            return float(abs(profile(y)-target).sum()/2) + .014*db
        first = controls.copy()
        best = fit_cost(synth(inst, controls))
        for step in (32,16,8,4):
            for c in (40,41,42,43):
                center = controls.get(c,64)
                for sign in (-1,1):
                    trial = {**controls, c:max(0,min(127,center+sign*step))}
                    value = fit_cost(synth(inst, trial))
                    if value < best:
                        best, controls = value, trial
        score = loss(inst, controls)
        previous = synth(inst, first, 3, 2027)
        ref = profile(test)
        baseline = synth(ENGINES[0], {}, 3, 2027)
        model = synth(inst, controls, 3, 2027)
        def distance(y):
            return round(float(abs(profile(y)-ref).sum()/2), 6)
        write_audio(path.stem, test[:3*FS], model)
        write_audio(path.stem+'-bass', test[:3*FS], previous, model)
        holdout = harmonic_db(test)
        bass_error = lambda y: round(float(np.mean(abs(harmonic_db(y)-holdout))),3)
        row = dict(name=path.stem, test_start_s=round(mid/FS,3), train_hz=hz,
                   note=note, bend=bend, engine=inst, cc=json.dumps({86:0, **controls}),
                   train_tv=round(score,6), test_default_tv=distance(baseline),
                   test_fit_tv=distance(model), previous_tv=distance(previous), previous_bass_db=bass_error(previous), bass_db=bass_error(model), test_hz=fundamental(test), model_hz=fundamental(model))
        print(row, flush=True)
        return row


def review(paths):
    # Distinct gestures seen in the spectrogram. These are inspection
    # excerpts, not labels claiming any specific vocal technique.
    excerpts = {
        'rob_jouke_drone': [(1.8, 4.1)],
        'user_didge_ref': [(16.8, 18.4), (51, 52.6)],
        'yidaki_172m_b': [(3, 7.5)],
        'yogis_trip_rhythm': [(0, 3.2)],
    }
    for path in paths:
        if path.stem in excerpts:
            x = bench.load(path)
            write_audio(path.stem+'-gestures',
                        *(x[round(a*FS):round(b*FS)] for a,b in excerpts[path.stem]))
    if '--calls' in sys.argv:
        from call_modes import NAMES, recording
        calls = [profile(recording(k)) for k in range(len(NAMES))]
        with (DEST/'vs_calls.csv').open('w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['archive', *NAMES])
            for path in paths:
                # Compare complete recordings as mono, with no tuning correction.
                p = profile(bench.load(path).mean(1))
                w.writerow([path.stem, *(round(float(abs(p-c).sum()/2), 6) for c in calls)])


if __name__ == '__main__':
    DEST.mkdir(parents=True, exist_ok=True)
    paths = sorted((ROOT/'ref/didgeridoo').glob('*.wav'))
    review(paths)
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(check, paths))
    with (DEST/'drones.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

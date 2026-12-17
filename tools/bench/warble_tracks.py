"""Extract independent falsetto partials from the first Audio Hijack take.

Run with uv run --with numpy python tools/bench/warble_tracks.py <didgeridoo.mp3>.
Only oscillator frequencies and amplitudes are written. No PCM or phases.
"""
import sys
import subprocess
from pathlib import Path
import numpy as np

FS, HOP, N, FFT = 48000, 192, 1536, 4096
TRACKS = 24
ROOT = Path(__file__).resolve().parents[2]


def extract(x, body=False, *, start=round(2.052*FS), frames=1388, level=None):
    size, count, low, high = (2496, 10, 45, 560) if body else (N, TRACKS, 560, 10500)
    # Normalize to the low register during the sustained warble.
    warble = level is None
    s = x[int(3.65*FS):int(7.25*FS)]
    bins = np.fft.rfftfreq(len(s), 1/FS)
    if warble: level = np.sqrt(2*np.sum(abs(np.fft.rfft(s)[(bins >= 50) & (bins < 400)])**2))/len(s)
    win = np.hanning(size)
    last = np.zeros(count)
    for j in range(frames):
        at = start + j*HOP - size//2
        spec = abs(np.fft.rfft(x[at:at+size]*win, FFT))*2/(win.sum()*level)
        pk = np.where((spec[1:-1] > spec[2:]) & (spec[1:-1] > spec[:-2]))[0]+1
        pk = pk[(pk*FS/FFT > low) & (pk*FS/FFT < high)]
        pk = pk[np.argsort(-spec[pk])[:count-2]]
        f = (pk + .5*(spec[pk-1]-spec[pk+1]) /
             (spec[pk-1]+spec[pk+1]-2*spec[pk])) * FS/FFT
        # Link peaks first. Reserve silent lanes for entering partials so
        # the renderer can crossfade without a glissando between voices.
        tracks = np.zeros((count, 2))
        used = set()
        for i, hz in enumerate(f):
            k = np.argmin(abs(last-hz))
            if abs(last[k]-hz) < (25 if body else 55) and not tracks[k,0]:
                tracks[k] = hz, spec[pk[i]]
                used.add(i)
        free = iter(np.where(last == 0)[0])
        for i, hz in enumerate(f):
            if i not in used:
                k = next(free, None)
                if k is None:
                    break
                tracks[k] = hz, spec[pk[i]]
        # The lip pulse and residual air mask the whistle and exaggerate
        # the upper sideband. Compensate the radiated response before
        # quantization, independently of the player's pitch controller.
        hz = [50,90,160,290,380,480,550,600,690,770,815,870,950,1090,1300,
              1650,1900,2250,2500,2950,3170,3400,3660,4050,5100,7100,10000]
        db = [-.4,-.4,-.65,-2.6,-.5,-2.35,-4,2.1,1.77,1.95,.3,-3.9,-8,1.2,-5,
              -4.6,0,2.8,1.4,-5,-7,0,3.8,3,-2,5,5]
        if warble: tracks[:,1] *= 10**(np.interp(tracks[:,0],hz,db)/20)
        last = tracks[:,0]
        yield np.round(tracks * [4, 4096]).clip(0,65535).astype('<u2')


if __name__ == '__main__':
    audio = subprocess.check_output(['ffmpeg','-v','error','-i',sys.argv[1],
        '-f','f32le','-ac','1','-ar',str(FS),'-'])
    x = np.frombuffer(audio, '<f4')
    if len(x) != 680448:
        raise ValueError('Expected the 14.176 second take')
    (ROOT/'src/warble_tracks.bin').write_bytes(b''.join(a.tobytes()+b.tobytes() for a,b in zip(extract(x), extract(x, True))))

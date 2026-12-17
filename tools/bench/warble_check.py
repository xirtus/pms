"""Compare the full MIDI 84 warble with the first recording. Pass the MP3
then one or more pms_bench executables. Measures the calibration take only.
"""
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from listen import render
import bench as b
from tone_distance import profile

EDGES = np.array([50,400,550,650,850,1000,1250,1700,2100,2600,3400,4250,5200,6500,9000,12000])


def analyze(x):
    if len(x) < 264000 or not np.isfinite(x).all():
        raise ValueError('Expected the complete 5.5 second excerpt')
    frames = np.lib.stride_tricks.sliding_window_view(x[:264000],1920)[::480]
    power = abs(np.fft.rfft(frames*np.hanning(1920)))**2
    scale = power[160:520,2:16].sum(1).mean()
    if scale < 1e-10:
        raise ValueError('Missing drone')
    bins = np.add.reduceat(power/scale,EDGES//25,axis=1)[:,:-1]
    return 10*np.log10(bins+1e-15), 600+25*np.argmax(power[:,24:34],axis=1)


def compare(source, engines):
    audio = subprocess.check_output(['ffmpeg','-v','error','-i',source,
        '-f','f32le','-ac','1','-ar','48000','-'])
    take = np.frombuffer(audio,'<f4')[round(2.052*b.FS):][:264000]
    ref, target = analyze(take)
    setup = [['set','recorded',1],['set','breath_pattern',0],
             ['set','falsetto_pitch',0.5],['pb',9175]]
    with tempfile.TemporaryDirectory() as t:
        base = None
        for exe in engines:
            events = [[0,'on',37,100]]
            def play():
                return render(exe,'didgeridoo',dict(dur=6.55,events=events),setup,str(Path(t)/'call.wav'))
            drone = play()
            if base is None:
                base = drone
            print(exe, 'same drone:',np.array_equal(drone,base))
            events.append([1,'on',84,95])
            call = play()[b.FS:].mean(1)[:264000]
            print('5.5 s mono tone distance %.6f' % (abs(profile(take)-profile(call)).sum()/2))
            bands, peak = analyze(call)
            for name, s in [('pickup',slice(0,145)),('sustained',slice(155,520))]:
                print(name, '50–550 Hz MAE %.3f dB'%(abs(bands[s,:2]-ref[s,:2]).mean()),
                      '550–12000 Hz MAE %.3f dB'%(abs(bands[s,2:]-ref[s,2:]).mean()),
                      'peak MAE %.2f Hz'%(abs(peak[s]-target[s]).mean()))


if __name__=='__main__':
    compare(sys.argv[1],sys.argv[2:])

"""Calibrate partial and breath levels against the six original performances.
Pass an executable containing the initial call_modes.py output.
"""
import sys
import tempfile
from pathlib import Path
import numpy as np
from call_modes import ROOT, FS, HOP, TAKES, recording, save
from call_check import original, clips
from tone_distance import profile
from bench import MEL

FREQ = np.fft.rfftfreq(2048,1/FS)
CENTERS = (MEL @ FREQ)/MEL.sum(axis=1)
AIR = 300*2**(np.arange(12)*np.log2(40)/11)


def spatial(x):
    frames = np.lib.stride_tricks.sliding_window_view(x,1920)[::480]
    power = abs(np.fft.rfft(frames*np.hanning(1920)))**2
    edges = np.array([50,140,240,400,550,650,850,1000,1250,1700,2100,2600,3400,4250,5200,6500,9000,12000])
    bands = np.add.reduceat(power,edges//25,axis=1)[:,:-1]
    return bands/bands.sum(), (edges[1:]+edges[:-1])*.5


def fit(data, ref, signal, amount):
    count = len(data)
    a,centers = spatial(ref)
    b,_ = spatial(signal)
    floor = 1.e-7/len(a)
    db = np.clip(10*np.log10((a+floor)/(b+floor)),-9,9)
    db = np.column_stack([np.convolve(np.pad(t,2,mode='edge'),[.1,.2,.4,.2,.1],'valid') for t in db.T])
    global_db = 10*np.log10((profile(ref)+2e-5)/(profile(signal)+2e-5))
    global_db = np.clip(global_db,-4,4)
    for j,row in enumerate(data):
        hz = np.r_[row[:68:2]/4,AIR]
        err = np.interp(hz,CENTERS,global_db)
        # Follow the moving upper sidebands. Limit short-term changes in
        # low modes where beating can be caused by arbitrary starting phases.
        delta = np.interp(hz,centers,db[min(max(round(j*HOP/480)-2,0),len(db)-1)])
        weight = np.interp(hz,[400,600,1050,2500],[.05,.2,.53,.72])
        g = 10**((err*(1-weight) + delta*weight)*amount/20)
        row[1:68:2] = np.rint(row[1:68:2]*g[:34]).clip(0,65535)
        row[68:] = np.rint(row[68:]*g[34:]).clip(0,65535)


def run(exe, amount):
    data = np.fromfile(ROOT/'src/call_modes.bin',dtype='<u2').reshape(-1,80)
    offsets = [0]
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(6):
            x = recording(k)
            results = dict(clips(exe,k,Path(tmp)/'clips.wav',full=(k==0)))
            for take in [t for t in TAKES if t[1]==k] if k else [(0,0,550,2.052)]:
                i,_,n,_ = take
                end = offsets[-1]+(round(n*480/HOP)+1 if k else 1388)
                fit(data[offsets[-1]:end],original(take,x),results[i],amount)
                offsets.append(end)
    assert len(data)==offsets[-1]
    save(offsets,data)


if __name__=='__main__':
    run(sys.argv[1],float(sys.argv[2]))

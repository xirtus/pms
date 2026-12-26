#!/usr/bin/env python3
"""Reference bench: plays every engine with the same performance as each reference
capture and scores the result. Needs numpy; everything else is stdlib.

  bench.py manifest                     (re)build clip scripts from ref/ reports + audio
  bench.py score [ID ...] [--json F]    render + score instruments (all by default)
  bench.py compare A.json B.json        before/after scorecard
  bench.py floor                        how far the reference is from itself

Metrics (lower is better unless noted):
  harm    H1-H12 level error, dB, after removing the overall level difference. This
          is the headline: it does not blow up when the fundamental is weak.
  h1rel   the legacy definition (every harmonic relative to H1), for old numbers
  cents   pitch error, absolute cents
  spec    log-mel spectrogram error over the whole note, dB (includes envelope)
  mss     multi-resolution STFT loss (spectral convergence + log-mag, FFT 128/512/2048, 50% hop)
  atk     same, first 80 ms only
  env     loudness envelope error, dB
  noise   error in between-harmonics (breath, bow, hiss) level, dB
  tune    instrument-wide tuning offset of the capture, cents (removed from `cents`)
          Spectra average the power of both channels, never a mono sum.
  level   loudness error against one gain shared by the whole instrument, dB
  *_ho    the same over the held-out quarter of clips (never fit on these)
  Struck and plucked sounds only; these catch "synthetic" that band averages miss:
  sharp   first-hit crest and peak-to-body error, dB
  line    ringing modes versus hiss: error in the share of each band's energy held by its
          sharpest 1% of bins, dB
  beat    shimmer: error in the ripple of partials 1-4 as they decay, dB
  knock   body thump: error in the between-partials energy under the pluck, dB
  corr    stereo correlation error;  sm  side/mid error, dB;  clk  clicks (count)
"""
import argparse, glob, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile, time
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ref_names import neutral, real

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REF = os.environ.get("PMS_REF", os.path.join(ROOT, "ref"))
MANDIR = os.path.join(ROOT, "tools", "bench", "manifests")
FS = 48000
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def n2m(s):
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", s)
    if not m:
        raise ValueError(s)
    return NOTE[m[1].upper()] + {"": 0, "#": 1, "b": -1}[m[2]] + 12 * (int(m[3]) + 1)


# ---------------------------------------------------------------- audio
def load(p):
    with open(real(p), "rb") as f:
        b = f.read()
    i, fmt, data = 12, None, b""
    while i + 8 <= len(b):
        cid, n = b[i:i + 4], int.from_bytes(b[i + 4:i + 8], "little")
        if cid == b"fmt ":
            fmt = b[i + 8:i + 8 + n]
        if cid == b"data":
            data = b[i + 8:i + 8 + n]
            break
        i += 8 + n + (n & 1)
    tag, ch, sr, bits = (int.from_bytes(fmt[a:c], "little") for a, c in ((0, 2), (2, 4), (4, 8), (14, 16)))
    if tag == 0xFFFE:
        tag = int.from_bytes(fmt[24:26], "little")
    n = len(data) // (ch * bits // 8) * (ch * bits // 8)
    if tag == 3:
        a = np.frombuffer(data[:n], "<f4").astype(float)
    elif bits == 16:
        a = np.frombuffer(data[:n], "<i2") / 32768.0
    elif bits == 24:
        q = np.frombuffer(data[:n], np.uint8).reshape(-1, 3).astype(np.int32)
        a = ((q[:, 0] | q[:, 1] << 8 | q[:, 2] << 16) ^ 0x800000) - 0x800000
        a = a / 8388608.0
    else:
        a = np.frombuffer(data[:n], "<i4") / 2147483648.0
    a = a.reshape(-1, ch)
    if ch == 1:
        a = np.repeat(a, 2, 1)
    assert sr == FS, (p, sr)
    return a[:, :2]


def db(x, floor=1e-12):
    return 10 * np.log10(np.maximum(x, floor))


def envelope(m, hop=96, win=960):
    c = np.concatenate([[0], np.cumsum(m * m)])
    t = np.arange(0, len(m) - win, hop)
    return db((c[t + win] - c[t]) / win)


# ---------------------------------------------------------------- manifests
def onset_offset(m, t_min_hold=0.35):
    """(note-on, note-off or None) in seconds, from the energy envelope."""
    e = envelope(m)
    hop = 96 / FS
    thr = e.max() - 35
    on = int(np.argmax(e > thr))
    # 20 ms analysis window: energy crosses when the window's end reaches the onset
    t_on = (on * 96 + 960) / FS - 0.004
    w = int(0.10 / hop)
    c = np.concatenate([[0], np.cumsum(np.maximum(e, thr - 30))])
    a = np.arange(on + int(t_min_hold / hop), len(e) - 2 * w - 12)
    if len(a) < 2:
        return t_on, None
    before = (c[a] - c[a - w]) / w
    after = (c[a + 12 + w] - c[a + 12]) / w
    drop = before - after
    k = int(np.argmax(drop))
    return t_on, ((a[k] * 96 + 480) / FS if drop[k] > 5 else None)


def f0_track(m, fmin, fmax, hop=480):
    """Normalized autocorrelation pitch track: (Hz, strength) every 10 ms."""
    n = int(max(1536, min(4096, 3.2 * FS / fmin)))
    out = []
    nf = 1 << int(math.ceil(math.log2(2 * n)))
    lo, hi = int(FS / fmax), min(int(FS / fmin) + 1, n - 2)
    for i in range(0, len(m) - n, hop):
        x = m[i:i + n] - m[i:i + n].mean()
        r = np.fft.irfft(np.abs(np.fft.rfft(x, nf)) ** 2)[:hi + 2]
        if r[0] < 1e-9:
            out.append((0, 0)); continue
        r = r / r[0] * n / (n - np.arange(hi + 2))
        s = r[lo:hi]
        good = np.flatnonzero((s > 0.9 * s.max()) & (s >= np.roll(s, 1)) & (s >= np.roll(s, -1)))
        k = lo + (good[0] if len(good) else int(np.argmax(s)))
        out.append((FS / k, r[k]))
    return np.array(out), n


def align_notes(m, notes, gap_db=-28):
    """Times for a known note sequence: Viterbi through the pitch track with rests."""
    lo, hi = min(notes) - 4, max(notes) + 4
    hz = lambda n: 440 * 2 ** ((n - 69) / 12)
    tr, n = f0_track(m, hz(lo), hz(hi))
    e = np.array([db(np.mean(m[i * 480:i * 480 + n] ** 2)) for i in range(len(tr))])
    e -= e.max()
    midi = 69 + 12 * np.log2(np.maximum(tr[:, 0], 1) / 440)
    S = 2 * len(notes) + 1                      # rest, n0, rest, n1, ... rest
    cost = np.zeros((len(tr), S))
    for s in range(S):
        if s % 2:
            cost[:, s] = np.minimum(np.abs(midi - notes[s // 2]), 2.0) + (e < gap_db) * 2
        else:
            cost[:, s] = np.where(e < gap_db, 0, 1.2)
    D = np.full((len(tr), S), 1e9); B = np.zeros((len(tr), S), int)
    D[0, 0] = cost[0, 0]
    for t in range(1, len(tr)):
        for s in range(S):
            c = [(D[t - 1, s], s)]
            if s >= 1: c.append((D[t - 1, s - 1] + 0.5, s - 1))
            if s >= 2 and s % 2: c.append((D[t - 1, s - 2] + 0.5, s - 2))
            D[t, s], B[t, s] = min(c); D[t, s] += cost[t, s]
    s = S - 1 if D[-1, S - 1] < D[-1, S - 2] else S - 2
    path = []
    for t in range(len(tr) - 1, -1, -1):
        path.append(s); s = B[t, s]
    path = np.array(path[::-1]); half = n / 2 / FS
    res = []
    for i in range(len(notes)):
        w = np.flatnonzero(path == 2 * i + 1)
        if len(w) == 0: return None
        res.append([w[0] * .01 + half, w[-1] * .01 + half + .01])
    return res


REF_DIRS = {  # ref dir -> (suite id, default cc11)
    **{f"strings_clean/{a}": a for a in "solo_violin solo_viola solo_cello solo_bass sec_violin sec_viola sec_cello sec_bass".split()},
    "trumpet/bb": "bb_trumpet", "trumpet/c": "c_trumpet", "trumpet/piccolo": "piccolo_trumpet",
    "trumpet/flugelhorn": "bb_flugelhorn", "trumpet/flugelhorn_eb/clean_study": "eb_flugelhorn",
    "trumpet/flugelhorn_eb/full_features": "eb_flugelhorn",
    "trombone/alto": "alto_trombone", "trombone/tenor": "tenor_trombone", "trombone/tenor_bass": "tenor_bass_trombone",
    "trombone/bass": "bass_trombone", "trombone/double_bass": "double_bass_trombone",
    "horns_tubas/horn_f": "french_horn_f", "horns_tubas/horn_bb": "french_horn_bb", "horns_tubas/euphonium": "euphonium",
    "horns_tubas/tuba_eb": "bass_tuba", "horns_tubas/bass_tuba": "contrabass_tuba",
    "woodwinds/clarinet": "bb_clarinet",
    **{f"woodwinds/{a}": a for a in "bass_clarinet soprano_sax alto_sax tenor_sax baritone_sax oboe english_horn bassoon contrabassoon flute piccolo alto_flute bass_flute".split()},
    "woodwinds/variflute_clean": "variflute",
}
BASS = {"ref_c_bass": "fretless", "studio_upright": "upright", "violin_bass": "violin_bass", "60s_pbass": "p_bass",
        "70s_jbass": "j_bass", "imperial_6str": "imperial6"}
PIANO = {"steinway_d": "concert_grand", "honky_tonk": "honky_tonk", "concert_harp": "concert_harp", "celtic_harp": "celtic_harp",
         "classical_guitar": "classical_guitar", "guitar_arpeggios": "guitar_arpeggios"}
DRUMS = {"studio_kit": "studio_kit", "metal_kit": "metal_kit", "extreme_kit": "extreme_kit"}
FAMILY = {"strings": ["solo_", "sec_"], "brass": ["trumpet", "flugel", "trombone", "french", "euphon", "tuba"],
          "flutes": ["flute", "piccolo"], "pianos": ["concert_grand", "honky"], "plucked": ["harp", "guitar"],
          "drums": ["_kit"], "basses": ["p_bass", "j_bass", "fretless", "upright", "violin_bass", "imperial6"]}


MALLETS = {"marimba", "vibraphone", "celesta", "tubular_bells", "steelpan", "bongos", "congas"}


def family(i):
    if i in MALLETS: return "mallets"
    if i == "piccolo_trumpet": return "brass"
    if i in ("sec_bass", "solo_bass"): return "strings"
    for f in ("strings", "brass", "flutes", "pianos", "plucked", "drums", "basses"):
        if any(k in i for k in FAMILY[f]): return f
    return "reeds"


def report_meta():
    """Per-clip performance metadata recorded at capture time."""
    out = {}
    def walk(x, base):
        if isinstance(x, dict):
            b = x.get("dir", base)
            if isinstance(b, str): b = b.replace("ref/", "")
            if "file" in x and isinstance(x["file"], str):
                for key in {(b or base, x["file"]), (base, x["file"])}:
                    out.setdefault(key, {}).update(x)
            for v in x.values(): walk(v, b)
        elif isinstance(x, list):
            for v in x: walk(v, base)
    for f in sorted(glob.glob(REF + "/**/*.json", recursive=True)):
        base = os.path.relpath(os.path.dirname(f), REF)
        walk(json.load(open(f)), base)
    return out


def ramp(t0, t1, fn, ev, step=0.04):
    for i in range(int((t1 - t0) / step) + 1):
        t = t0 + i * step
        ev.append([round(t, 3), *fn(min(1, i * step / (t1 - t0)))])


def build_ref(args):
    d, inst, p, meta = args
    f = os.path.basename(p)[:-4]
    a = load(p); m = a.mean(1)
    clip = {"ref": neutral(os.path.relpath(p, REF)), "dur": round(len(m) / FS, 3)}
    if np.abs(m).max() < 1e-4: return inst, f, dict(clip, note=None, kind="silent", events=None)
    note = next((int(meta[k]) for k in ("sounding_midi_target", "concert_midi", "sounding_midi", "midi", "midi_in") if isinstance(meta.get(k), (int, float))), None)
    mm = re.search(r"(?:^|-)([A-Ga-g]b?\d)(?:$|-)", f)
    if note is None and mm: note = n2m(mm[1])
    c11, vel = meta.get("cc11", 96), meta.get("vel", 100)
    if not isinstance(c11, (int, float)): c11 = 96
    for k, v in (("pp", 30), ("mp", 64), ("ff", 127)):
        if f.endswith("-" + k) and "cc11" not in meta: c11 = v
    if note is None and re.match(r"dyn|vel|expr|vib|cc|breath|flutter|growl|mute|pitch-bend|swell|staccato", f):
        e0, _ = onset_offset(m)
        tr, _ = f0_track(m[int((e0 + .2) * FS):int((e0 + 1.2) * FS)], 25, 1500)
        note = int(round(69 + 12 * math.log2(np.median(tr[:, 0]) / 440)))
    clip.update(note=note, vel=vel, cc11=c11)
    seq = next((meta[k] for k in ("phrase_sounding_notes", "sounding_midis_target", "sounding_notes", "notes") if isinstance(meta.get(k), list)), None)
    seq = [n2m(x) if isinstance(x, str) else int(x) for x in seq] if seq else None
    ev = [[0.0, "cc", 11, c11]]
    on, off = onset_offset(m)
    on = round(on, 3); off = round(off, 3) if off else None
    kind = "note"
    if seq and len(seq) > 1:
        kind = "phrase"
        if "chord" in f:
            for n in seq: ev += [[on, "on", n, vel], [off or clip["dur"], "off", n]]
        else:
            t = align_notes(m, seq)
            if t is None: kind, ev = "todo", None
            else:
                leg = "legato" in f
                for i, n in enumerate(seq):
                    ev.append([round(t[i][0], 3), "on", n, vel])
                    end = t[i][1]
                    if leg and i + 1 < len(seq) and t[i + 1][0] - end < 0.08: end = t[i + 1][0] + 0.03
                    ev.append([round(end, 3), "off", n])
        clip["notes"] = seq
    elif re.search(r"phrase|master|slide|legato|rip|pipe-modes|staccato|detache|break", f):
        kind, ev = "todo", None
    elif note is None or not (20 < note < 110): kind, ev = "todo", None
    elif fx := re.fullmatch(r"(flutter|growl|breath|mute-cc\d\d)-(\d+)", f):
        # reference brass factory map: 20 flutter, 22 growl, 27 breath noise
        n = {"flutter": 20, "growl": 22, "breath": 27}.get(fx[1]) or int(fx[1][-2:])
        kind = "cc"; ev += [[0.0, "cc", n, round(int(fx[2]) * 1.27)], [on, "on", note, vel], [off or clip["dur"] - 1.4, "off", note]]
    else:
        hold = off or clip["dur"] - 1.4
        ev += [[on, "on", note, vel], [hold, "off", note]]
        L = hold - on
        cc = re.search(r"cc(\d\d)", f)
        if re.search(r"expr-sweep|swell", f):
            kind = "sweep"; ramp(on, hold, lambda x: ("cc", 11, round(20 + 107 * math.sin(math.pi * x))), ev)
        elif re.search(r"vib", f):
            kind = "vibrato"
            if "cc1" in meta: ev.append([on, "cc", 1, meta["cc1"]])
            else: kind = "todo"
        elif "pitch-bend" in f: kind = "todo"
        elif cc:
            kind = "cc"
            if meta.get("mode", "").startswith("step"): kind, ev = "todo", None
            else: ramp(on + .15 * L, on + .85 * L, lambda x: ("cc", int(cc[1]), round(127 * math.sin(math.pi * x))), ev)
        elif "sweep" in f or "full" in f: kind = "todo"
    clip.update(kind=kind, events=sorted(ev, key=lambda e: e[0]) if ev else None)
    return inst, f"{f}" if "full_features" not in d else "ff_" + f, clip


def build_named(args):
    """Ref C / Ref A captures: performance is encoded in the file name."""
    d, inst, p, fam = args
    f = os.path.basename(p)[:-4]
    m = load(p).mean(1)
    clip = {"ref": neutral(os.path.relpath(p, REF)), "dur": round(len(m) / FS, 3), "note": None, "kind": "todo", "events": None}
    if re.search(r"phrase|groove|arp_|roll|choke|legato|hopo|slide|bend|sympath|sostenuto|triad|strum|noise|stop_strings|vibrato|lhpos", f):
        return inst, f, clip
    nm = re.search(r"_([A-G][b#]?\d)(?:_|$)", f); mi = re.search(r"_m(\d+)", f); ve = re.search(r"_v(\d+)", f)
    note = int(mi[1]) if mi else n2m(nm[1]) if nm else {"kick": 36, "snare": 38}.get(f.split("_")[1]) if fam == "drums" else None
    if note is None: return inst, f, clip
    vel = int(ve[1]) if ve else 95 if fam == "basses" else 90
    on, off = onset_offset(m, 0.3)
    off = off or clip["dur"] - 0.3
    ev = []
    for c, v in re.findall(r"_cc(\d+)_(\d+)", f): ev.append([0.0, "cc", int(c), int(v)])
    if "unacorda" in f and not any(e[2] == 67 for e in ev): ev.append([0.0, "cc", 67, 127])
    art = next((v for k, v in (("slap", 50), ("pop", 70), ("pick", 30), ("harm", 107)) if re.search(rf"_{k}_", f)), None)
    if fam == "basses" and art: ev.append([0.0, "cc", 72, art])
    ev += [[round(on, 3), "on", note, vel], [round(off, 3), "off", note]]
    clip.update(note=note if fam != "drums" else None, hit=note if fam == "drums" else None, vel=vel, kind="note", events=ev)
    return inst, f, clip


def cmd_manifest(a):
    meta = report_meta(); jobs, named = [], []
    for d, i in REF_DIRS.items():
        for p in sorted(glob.glob(f"{REF}/{d}/*.wav")):
            f = os.path.basename(p); md = {}
            for (b, n), v in meta.items():
                if n == f and (b or "") and (d == b or d.endswith("/" + b)): md.update(v)
            jobs.append((d, i, p, md))
    for root, tab, fam in (("bass", BASS, "basses"), ("piano", PIANO, None), ("drums", DRUMS, "drums")):
        for d, i in tab.items():
            named += [(d, i, p, fam) for p in sorted(glob.glob(real(f"{REF}/{root}/{d}") + "/*.wav"))]
    with Pool(4) as po: res = po.map(build_ref, jobs, 4) + po.map(build_named, named, 4)
    fams = {}
    for i, f, c in res: fams.setdefault(family(i), {}).setdefault(i, {})[f] = c
    os.makedirs(MANDIR, exist_ok=True)
    for i, cs in manifests().items():  # keep hand-transcribed performances and setups
        for f, c in cs.items():
            if f == "_setup" or c.get("by") == "hand":
                # Keep individually sourced SFZ manifests in their own files.
                if os.path.isfile(os.path.join(MANDIR, i + ".json")):
                    continue
                fams.setdefault(family(i), {}).setdefault(i, {})[f] = c
    for fam, x in fams.items():
        with open(f"{MANDIR}/{fam}.json", "w") as fh:
            fh.write("{\n" + ",\n".join(f' "{i}": {{\n' + ",\n".join(f'  "{f}": {json.dumps(c)}' for f, c in cs.items()) + "\n }" for i, cs in x.items()) + "\n}\n")
        n = sum(len(c) for c in x.values()); todo = sum(c["kind"] == "todo" for cs in x.values() for c in cs.values())
        print(f"{fam:8} {len(x):2} instruments {n:4} clips  {todo:3} still need a transcribed performance")


def manifests():
    out = {}
    for f in sorted(glob.glob(MANDIR + "/*.json")): out.update(json.load(open(f)))
    for f in sorted(glob.glob(REF + "/dense/*/grid.json")):  # recorded by pms_harness.py capture-grid
        i = os.path.basename(os.path.dirname(f))
        out.setdefault(i, {}).update({"dense/" + k: dict(c, ref=f"dense/{i}/{c['ref']}") for k, c in json.load(open(f)).items() if c.get("gate_pass")})
    return out


# ---------------------------------------------------------------- scoring
NM = 48
def _mel():
    n = 2048; f = np.fft.rfftfreq(n, 1 / FS); mel = lambda h: 2595 * np.log10(1 + h / 700)
    e = np.linspace(mel(35), mel(16000), NM + 2); x = mel(f)
    W = np.clip(np.minimum((x[None] - e[:-2, None]) / (e[1:-1] - e[:-2])[:, None], (e[2:, None] - x[None]) / (e[2:] - e[1:-1])[:, None]), 0, None)
    for k in range(NM):  # narrow low bands: take the nearest bin
        if W[k].sum() < 1: W[k, np.argmin(abs(x - e[k + 1]))] = 1
    return W / W.sum(1, keepdims=True)
MEL = _mel(); HANN = np.hanning(2048)


def melgram(m):
    """Log-mel frames. Stereo is averaged as power: wide captures cancel in a mono sum."""
    if m.ndim == 2: return db(0.5 * (10 ** (melgram(m[:, 0]) / 10) + 10 ** (melgram(m[:, 1]) / 10)))
    n = max(0, (len(m) - 2048) // 480 + 1)
    idx = np.arange(2048)[None] + 480 * np.arange(n)[:, None]
    return db(np.abs(np.fft.rfft(m[idx] * HANN, axis=1)) ** 2 @ MEL.T / (2048 * 2048 / 16))


MSS_FFTS = (128, 512, 2048)
_MSS_WIN = {n: np.hanning(n).astype(np.float32) for n in MSS_FFTS}
_MSS_NORM = {n: float(_MSS_WIN[n].sum() / 2.0) for n in MSS_FFTS}


def mss_specs(a):
    """Multi-resolution STFT magnitude spectra across FFT sizes [128, 512, 2048] with 50% hop."""
    x = np.asarray(a, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    out = {}
    for n in MSS_FFTS:
        hop = n // 2
        w = _MSS_WIN[n]
        norm = _MSS_NORM[n]
        pad = np.pad(x, ((0, n - len(x)), (0, 0))) if len(x) < n else x
        pwr = None
        for ch in range(pad.shape[1]):
            frames = np.lib.stride_tricks.sliding_window_view(pad[:, ch], n)[::hop]
            mag2 = np.abs(np.fft.rfft(frames * w, axis=1)) ** 2
            pwr = mag2 if pwr is None else pwr + mag2
        out[n] = (np.sqrt(pwr / pad.shape[1]) / norm).astype(np.float32)
    return out


def mss_loss(sr, sc, gain, s):
    """Average (spectral convergence + log-magnitude L1) STFT error over MSS_FFTS."""
    g = float(10.0 ** (gain / 20.0))
    eps_log, eps_sc = 1e-5, 1e-7
    losses = []
    for n in MSS_FFTS:
        X = sr[n]
        sh = int(round(s * 480 / (n // 2)))
        Y = shifted(sc[n], sh) * g
        m = min(len(X), len(Y))
        if m == 0:
            continue
        X, Y = X[:m], Y[:m]
        sc_err = float(np.linalg.norm(X - Y) / (np.linalg.norm(X) + eps_sc))
        lm_err = float(np.mean(np.abs(np.log(X + eps_log) - np.log(Y + eps_log))))
        losses.append(sc_err + lm_err)
    return float(np.mean(losses)) if losses else 0.0


def spectrum(m, n):
    if m.ndim == 2: return 0.5 * (spectrum(m[:, 0], n) + spectrum(m[:, 1], n))
    if len(m) < n: m = np.pad(m, (0, n - len(m)))
    w = np.hanning(n); k = max(1, (len(m) - n) // (n // 4) + 1)
    return sum(np.abs(np.fft.rfft(m[i * n // 4:i * n // 4 + n] * w)) ** 2 for i in range(k)) / k / (w.sum() / 2) ** 2


def partials(m, f_nom, K=16, B0=0.0):
    """Refined f0, partial powers and between-partials level of a steady segment."""
    if not np.isfinite(m).all() or np.max(np.abs(m)) < 1e-7:
        return f_nom * 2, 0.0, np.full(K, -120.0), -120.0  # silent or broken render: score as an octave error
    n = 16384 if f_nom < 130 else 8192
    P = spectrum(m, n); df = FS / n; f0, B = f_nom, B0; pk = {}
    for it in range(3):
        for k in range(1, K + 1):
            fk = k * f0 * math.sqrt(1 + B * k * k)
            if fk > 20000: break
            r = max(1.6, min(0.45 * f0, (0.035 if it == 0 else 0.012) * fk + 2 * df) / df)
            a, b = int(max(1, fk / df - r)), int(fk / df + r) + 2
            j = a + int(np.argmax(P[a:b]))
            if not 1 <= j < len(P) - 1: continue
            y = db(P[j - 1:j + 2], 1e-16); q = y[0] - 2 * y[1] + y[2]
            o = 0.5 * (y[0] - y[2]) / q if q < 0 else 0
            pk[k] = ((j + np.clip(o, -.5, .5)) * df, P[max(j - 2, 0):j + 3].sum() / 1.5)
        ks = np.array(sorted(pk)); fr = np.array([pk[k][0] for k in ks]); w = np.array([pk[k][1] for k in ks])
        w = np.sqrt(w) * (w > w.max() * 1e-4)
        if it == 0: ks_, fr_, w_ = ks[:6], fr[:6], w[:6]
        else: ks_, fr_, w_ = ks, fr, w
        if len(ks_) > 2 and (w_ > 0).sum() > 2:  # (f/k)^2 = f0^2 + f0^2 B k^2
            A = np.stack([np.ones(len(ks_)), ks_ ** 2.0], 1) * w_[:, None]
            s, *_ = np.linalg.lstsq(A, (fr_ / ks_) ** 2 * w_, rcond=None)
            if s[0] > 0 and 0 <= s[1] / s[0] < 0.02: f0, B = math.sqrt(s[0]), s[1] / s[0]
            else: f0, B = np.sum(w_ * fr_ / ks_) / w_.sum(), 0.0
        else: f0 = np.sum(w_ * fr_ / ks_) / max(w_.sum(), 1e-12)
    H = np.array([db(pk[k][1]) if k in pk else -120. for k in range(1, K + 1)])
    mask = np.ones(len(P), bool); mask[:int(40 / df)] = False; mask[int(12000 / df):] = False
    for k in range(1, int(12000 / f0) + 2):
        fk = k * f0 * math.sqrt(1 + B * k * k); mask[int(max(0, fk / df - 5)):int(fk / df + 6)] = False
    noise = db(np.median(P[mask]) * mask.size) if mask.sum() > 50 else np.nan
    return f0, B, H, noise


def clicks(m):
    d = np.abs(np.diff(m)); e = np.convolve(d, np.ones(480) / 480, "same")
    h = np.flatnonzero((d[1:-1] > 25 * e[1:-1]) & (d[1:-1] > 0.02) & (np.abs(m[3:] - 2 * m[2:-1] + m[1:-2]) > 0.02))
    return int((np.diff(h) > 240).sum() + 1) if len(h) else 0


def window(c):
    """Steady analysis window (start, end seconds) for single notes."""
    on = next(e[0] for e in c["events"] if e[1] == "on"); off = next(e[0] for e in c["events"] if e[1] == "off")
    L = off - on
    return (on + 0.06, on + min(0.75, L)) if c.get("decays") else (on + .25 * L, on + .85 * L)


def features(a, c, shift=0.0):
    bad = not np.isfinite(a).all(); a = np.nan_to_num(a, nan=0.0, posinf=0.0, neginf=0.0)
    m = a.mean(1); r = {"mel": melgram(a).astype(np.float32), "mss": mss_specs(a), "env": db(0.5 * (10 ** (envelope(a[:, 0], 480, 960) / 10) + 10 ** (envelope(a[:, 1], 480, 960) / 10))).astype(np.float32), "clk": clicks(m) + 100 * bad}
    k = c["kind"]
    t0, t1 = window(c) if k == "note" else (0.2, c["dur"] - 1.2)
    i, j = max(0, int((t0 + shift) * FS)), int((t1 + shift) * FS)
    s = a[i:j] if j - i > 4096 else a
    l, rr = s[:, 0], s[:, 1]
    r["corr"] = float(np.sum(l * rr) / math.sqrt(np.sum(l * l) * np.sum(rr * rr) + 1e-20))
    r["sm"] = max(-40.0, float(db(np.mean((l - rr) ** 2), 1e-14) - db(np.mean((l + rr) ** 2), 1e-14)))
    r["rms"] = float(db(np.mean(s ** 2)))
    P = spectrum(s, 4096); f = np.fft.rfftfreq(4096, 1 / FS); A = np.sqrt(P); r["cent"] = float((f * A).sum() / max(A.sum(), 1e-12))
    if k == "note" and c.get("decays"): r["real"] = realism(a, 440 * 2 ** ((c["note"] - 69) / 12) if c.get("note") else None)
    if c.get("note") and k == "note": r["f0"], r["B"], r["H"], r["noise"] = partials(s, 440 * 2 ** ((c["note"] - 69) / 12))
    return r


def realism(a, f0=None):
    """What band-averaged scores cannot hear: is it sharp, does it ring or hiss, does it shimmer?"""
    m = a.mean(1); pk = np.abs(m).max(); r = {}
    if pk < 1e-7: return {"crest": 0.0, "punch": 0.0, "line": [0.0] * 4}
    k = int(np.argmax(np.abs(m) > 0.04 * pk)); m = np.pad(m[k:], (0, 90000)); w = m[:1440]
    r["crest"] = float(20 * np.log10(np.abs(w).max() / np.sqrt(np.mean(w ** 2) + 1e-20)))
    r["punch"] = float(20 * np.log10(np.abs(m[:2400]).max() / np.sqrt(np.mean(m[4800:9600] ** 2) + 1e-12)))
    r["tpk"] = float(np.argmax(np.abs(m[:2400])) / 48)
    P = np.abs(np.fft.rfft(m[2400:35168] * np.hanning(32768))) ** 2; f = np.arange(len(P)) * FS / 32768; r["line"] = []
    for lo, hi in ((200, 800), (800, 3000), (3000, 8000), (8000, 16000)):
        q = P[(f > lo) & (f < hi)]; r["line"].append(float(db(np.sort(q)[-(len(q) // 100 + 2):].sum() / (q.sum() + 1e-30))))
    if f0:
        n = 8192; S = np.abs(np.fft.rfft(m[200:200 + n] * np.hanning(n))) ** 2; g = np.arange(len(S)) * FS / n; off = np.ones(len(S), bool)
        for h in range(1, 60): off &= np.abs(g - h * f0) > max(18, .012 * h * f0)
        r["knock"] = [float(db(S[(g >= lo) & (g < hi) & off].sum() / S.sum(), 1e-7)) for lo, hi in ((60, 400), (400, 1500))]
        r["beat"] = []
        for h in (1, 2, 3, 4):  # ripple of each partial's decay around a smooth curve, dB
            z = m[:60000] * np.exp(-2j * np.pi * h * f0 / FS * np.arange(60000)); L = max(480, int(FS / f0 * 1.5)); c = np.concatenate([[0], np.cumsum(z)])
            e = 20 * np.log10(np.abs(c[L::480] - c[:-L:480]) / L + 1e-7)[20:110]; e = np.maximum(e, e.max() - 35); t = np.arange(len(e))
            r["beat"].append(float(np.std(e - np.polyval(np.polyfit(t, e, 2), t))))
    return r


def xalign(er, ec, mx=12):
    """Frame shift (10 ms) of candidate vs reference that best matches the envelopes."""
    n = min(len(er), len(ec)); er, ec = np.maximum(er[:n], er.max() - 45), np.maximum(ec[:n], ec.max() - 45)
    er, ec = er - er.max(), ec - ec.max(); best = (1e9, 0)
    for s in range(-mx, mx + 1):
        a, b = (er[:n - s], ec[s:]) if s >= 0 else (er[-s:], ec[:n + s])
        best = min(best, (np.abs(a - b).mean() + .02 * abs(s), s))
    return best[1]


def shifted(x, s):
    return x[s:] if s >= 0 else np.concatenate([np.repeat(x[:1], -s, 0), x])


def compare(fr, fc, c, gain):
    r = {}; s = xalign(fr["env"], fc["env"])
    er, ec = fr["env"], shifted(fc["env"], s) + gain
    n = min(len(er), len(ec)); top = er.max(); act = er[:n] > top - 50
    r["env"] = float(np.abs(np.maximum(er[:n], top - 55) - np.maximum(ec[:n], top - 55))[act].mean())
    M, N = fr["mel"], shifted(fc["mel"], s) + gain
    n = min(len(M), len(N)); pk = M.max(); fl = pk - 65
    d = np.abs(np.maximum(M[:n], fl) - np.maximum(N[:n], fl))
    on = M[:n].max(1) > pk - 45; bands = np.maximum(M[:n], N[:n]).max(0) > fl + 6
    r["spec"] = float(d[on][:, bands].mean())
    if "mss" in fr and "mss" in fc:
        r["mss"] = mss_loss(fr["mss"], fc["mss"], gain, s)
    e0 = int(np.argmax(M.max(1) > pk - 35)); r["atk"] = float(d[max(0, e0 - 1):e0 + 8][:, bands].mean())
    r["level"] = float(fc["rms"] + gain - fr["rms"]); r["corr"] = float(fc["corr"] - fr["corr"]); r["sm"] = float(fc["sm"] - fr["sm"])
    r["cent"] = float(fc["cent"] - fr["cent"]); r["clk"] = max(0, fc["clk"] - fr["clk"]); r["lag"] = s * 10
    if "real" in fr:
        x, y = fr["real"], fc["real"]
        r["sharp"] = 0.5 * (abs(x["crest"] - y["crest"]) + abs(x["punch"] - y["punch"]))
        r["line"] = float(np.mean(np.abs(np.subtract(x["line"], y["line"]))))
        if "beat" in x: r["beat"] = float(np.mean(np.abs(np.subtract(x["beat"], y["beat"])))); r["knock"] = float(np.mean(np.abs(np.subtract(x["knock"], y["knock"]))))
        r["real"] = {k: [x[k], y[k]] for k in x}
    if "H" in fr and "H" in fc:
        a, b = fr["H"][:12], fc["H"][:12]; ok = a > a.max() - 60
        dd = np.maximum(b, b.max() - 70)[ok] - a[ok]
        r["harm"] = float(np.abs(dd - np.median(dd)).mean())
        o2 = (a - a[0] > -75) | (b - b[0] > -75); r["h1rel"] = float(np.abs((b - b[0]) - (a - a[0]))[o2].mean())
        r["cents"] = float(1200 * math.log2(fc["f0"] / fr["f0"])); r["dH"] = [round(float(x), 1) for x in dd - np.median(dd)]
        # absolute level after the instrument gain, floored at the captures' own 16-bit noise
        r["noise"] = float(max(fc["noise"] + gain, -92.0) - max(fr["noise"], -92.0))
    return r


CACHE = os.path.join(tempfile.gettempdir(), "pms_bench_cache")
VER = hashlib.md5(open(__file__, "rb").read()).hexdigest()[:8]
def _ref(job):
    c = job; p = real(os.path.join(REF, c["ref"])); os.makedirs(CACHE, exist_ok=True)
    # A recapture or alternate PMS_REF can reuse a manifest and filename.
    stat = os.stat(p)
    key = (VER, os.path.realpath(p), stat.st_size, stat.st_mtime_ns, c)
    k = os.path.join(CACHE, hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest() + ".npy")
    if os.path.exists(k): return np.load(k, allow_pickle=True).item()
    f = features(load(p), c); np.save(k + f".{os.getpid()}.npy", f, allow_pickle=True); os.replace(k + f".{os.getpid()}.npy", k); return f
def _cand(job):
    c, p = job; a = load(p); os.unlink(p); return features(a, c)


KEYS = ["harm", "h1rel", "cents", "spec", "mss", "atk", "env", "noise", "level", "corr", "sm", "sharp", "line", "beat", "knock"]
def summarize(clips, kinds=("note",)):
    s = {}
    for k in KEYS:
        v = [abs(c[k]) for c in clips.values() if c["kind"] in kinds and k in c and np.isfinite(c[k])]
        if v: s[k] = round(float(np.mean(v)), 3)
    s["clk"] = int(sum(c["clk"] for c in clips.values())); s["n"] = sum(c["kind"] in kinds for c in clips.values())
    p = [c["spec"] for c in clips.values() if c["kind"] not in kinds]
    if p: s["perf"] = round(float(np.mean(p)), 3)   # spec error over phrases, sweeps, grooves
    return s


def held_out(i, cs):
    """Legacy quarter split. Some newer calibration tables use all available recordings."""
    n = sorted((f for f, c in cs.items() if c["kind"] == "note"), key=lambda f: hashlib.md5((i + f).encode()).digest())
    return set(n[:max(1, round(len(n) / 4))]) if len(n) > 3 else set()


def select(man, ids, pat):
    out = {}
    for i, cs in man.items():
        if ids and i not in ids and family(i) not in ids: continue
        cs = {f: dict(c, decays=family(i) in ("basses", "plucked", "pianos", "drums", "mallets")) for f, c in cs.items() if f != "_setup" and c["events"] and (not pat or re.search(pat, f))}
        if cs: out[i] = cs
    return out


def scratch():
    """Fresh render folder; also clears ones left behind by runs that were killed."""
    for d in glob.glob(os.path.join(tempfile.gettempdir(), "pms_render_*")):
        if time.time() - os.path.getmtime(d) > 600: shutil.rmtree(d, ignore_errors=True)
    return tempfile.mkdtemp(prefix="pms_render_")


def run(ids=(), pat=None, binary=None, jobs=4, seed=2026, wear=None, sets=(), fit_only=False, strict_holdout=False):
    """Render and score. Importable: returns {instrument: {"summary":…, "clips":…}}."""
    man = manifests(); sel = select(man, ids, pat)
    HO = {i: held_out(i, {f: c for f, c in man[i].items() if f != "_setup" and c["events"]}) for i in sel}
    if fit_only: sel = {i: {f: c for f, c in cs.items() if f not in HO[i]} for i, cs in sel.items()}
    tmp = scratch(); lines, order = [], []
    for i, cs in sel.items():
        for f, c in cs.items():
            o = f"{tmp}/{len(order)}.wav"; lines.append(f"clip {i} {c['dur']} {o} {seed}")
            # optional "_setup" entry: events that put the engine in the capture's condition
            lines += ["0 " + " ".join(map(str, e)) for e in man[i].get("_setup", {}).get("events", [])]
            if wear is not None: lines.append(f"0 wear {wear}")
            lines += [f"0 set {k} {v}" for k, v in sets]
            lines += [" ".join(map(str, e)) for e in c["events"]]; order.append((i, f, c, o))
    exe = binary or os.path.join(os.environ.get("CARGO_TARGET_DIR", os.path.join(ROOT, "target")), "release", "pms_bench")
    p = subprocess.run([exe], input="\n".join(lines), text=True, capture_output=True, env={**os.environ, "PMS_THREADS": str(jobs)})
    if p.returncode: sys.exit(p.stderr)
    if p.stderr: print(p.stderr, file=sys.stderr)
    cpu = dict(l.split() for l in p.stdout.splitlines())
    with Pool(jobs) as po:
        R = po.map(_ref, [c for _, _, c, _ in order], 4); C = po.map(_cand, [(c, o) for _, _, c, o in order], 4)
    os.rmdir(tmp); out = {}
    for (i, f, _, _), x in zip(order, C):
        if x["rms"] < -110: print(f"SILENT: {i} {f}", file=sys.stderr)
    for i in sel:
        ix = [k for k, o in enumerate(order) if o[0] == i]
        notes = [k for k in ix if order[k][2]["kind"] == "note"] or ix
        if strict_holdout:
            notes = [k for k in notes if order[k][1] not in HO[i]]
            if not notes:
                raise ValueError(f"{i}: include training clips to normalize a held-out score")
        g = float(np.median([R[k]["rms"] - C[k]["rms"] for k in notes]))
        # instrument-wide tuning offset of the capture is reported, not scored
        tune = [1200 * math.log2(C[k]["f0"] / R[k]["f0"]) for k in notes if "f0" in R[k]]; tune = float(np.median(tune)) if tune else 0.0
        cl = {order[k][1]: dict(compare(R[k], C[k], order[k][2], g), kind=order[k][2]["kind"]) for k in ix}
        for f, x in cl.items():
            x["ho"] = f in HO[i]
            if "cents" in x: x["cents"] -= tune
        ho = summarize({f: x for f, x in cl.items() if f in HO[i]})
        out[i] = {"summary": dict(summarize(cl), **{"harm_ho": ho["harm"]} if "harm" in ho else {}, **{"spec_ho": ho["spec"]} if "spec" in ho else {}, tune=round(tune, 1), gain=round(g, 2), cpu=round(max(float(cpu[order[k][3]]) for k in ix), 4)), "clips": cl}
    return out


def table(res):
    cols = ["harm", "harm_ho", "cents", "tune", "spec", "spec_ho", "mss", "atk", "env", "noise", "level", "corr", "sm", "sharp", "line", "beat", "knock", "perf", "clk", "n", "cpu"]
    print(f"{'instrument':22}" + "".join(f"{c:>8}" for c in cols))
    for i, r in res.items():
        s = r["summary"]; print(f"{i:22}" + "".join(f"{s[c]:8.2f}" if isinstance(s.get(c), float) else f"{s.get(c, '-'):>8}" for c in cols))


def cmd_score(a):
    res = run(set(a.ids), a.clips, a.bin, a.jobs, wear=a.wear, strict_holdout=a.strict_holdout); table(res)
    if a.verbose:
        for i, r in res.items():
            print(f"\n{i}")
            for f, c in r["clips"].items():
                print(f"  {f[:34]:34} " + ("HO " if c.get("ho") else "   ") + " ".join(f"{k}={c[k]:+.2f}" if k in ("cents", "level", "corr", "sm", "noise") else f"{k}={c[k]:.2f}" for k in KEYS if k in c and k != "h1rel") + f" cent={c['cent']:+.0f}" + (f"  dH={c['dH']}" if "dH" in c else ""))
    if a.json: json.dump(res, open(a.json, "w"), indent=0, default=float)


def cmd_compare(a):
    A, B = json.load(open(a.a)), json.load(open(a.b)); ks = ["harm", "cents", "spec", "mss", "atk", "env", "noise", "level", "sharp", "line", "beat", "knock", "perf", "clk"]
    print(f"{'instrument':22}" + "".join(f"{k:>14}" for k in ks)); worse = []
    for i in B:
        if i not in A: continue
        x, y = A[i]["summary"], B[i]["summary"]
        print(f"{i:22}" + "".join(f"{x[k]:6.1f}>{y[k]:5.1f}{'*' if y[k] > x[k] * 1.03 + .05 else ' ' } " if k in x and k in y else f"{'-':>14}" for k in ks))
        worse += [f"{i}:{k}" for k in ks if k in x and k in y and y[k] > x[k] * 1.03 + .05]
    print("regressed:", ", ".join(worse) or "none"); sys.exit(1 if worse else 0)


def cmd_floor(a):
    """Score pairs of reference takes of the *same* performance against each other."""
    tot = {}
    for i, cs in select(manifests(), set(a.ids), None).items():
        g = {}
        for f, c in cs.items():
            if c["kind"] == "note" and not any(e[1] == "cc" and e[2] != 11 for e in c["events"]): g.setdefault((c["note"] or c.get("hit"), c["vel"], c.get("cc11")), []).append((f, c))
        res = {}  # level is matched per pair: takes differ in loudness far more than in timbre
        for v in g.values():
            for (f1, c1), (f2, c2) in [(v[x], v[y]) for x in range(len(v)) for y in range(x)]:
                A, B = _ref(c1), _ref(c2); res[f"{f1}|{f2}"] = dict(compare(A, B, c1, A["rms"] - B["rms"]), kind="note", level=A["rms"] - B["rms"])
        if res: tot[i] = {"summary": dict(summarize(res), gain=0.0, cpu=0.0), "clips": res}
    table(tot)
    if a.json: json.dump(tot, open(a.json, "w"), indent=0, default=float)


if __name__ == "__main__":
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); S = P.add_subparsers(dest="cmd", required=True)
    S.add_parser("manifest").set_defaults(f=cmd_manifest)
    q = S.add_parser("score"); q.add_argument("ids", nargs="*", help="instrument ids or family names"); q.add_argument("--clips", help="regex on clip names")
    q.add_argument("--strict-holdout", action="store_true", help="estimate instrument gain and tuning from training clips only")
    q.add_argument("--json"); q.add_argument("--bin"); q.add_argument("--jobs", type=int, default=4); q.add_argument("--wear", type=float); q.add_argument("-v", "--verbose", action="store_true"); q.set_defaults(f=cmd_score)
    q = S.add_parser("compare"); q.add_argument("a"); q.add_argument("b"); q.set_defaults(f=cmd_compare)
    q = S.add_parser("floor"); q.add_argument("ids", nargs="*"); q.add_argument("--json"); q.set_defaults(f=cmd_floor)
    z = P.parse_args(); z.f(z)

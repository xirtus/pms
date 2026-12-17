#!/usr/bin/env python3
"""Uncanny-valley perceptual & time-domain gate, independent of references.

For every selected instrument:
  attack    3 takes with distinct seeds: inter-take first-40 ms difference (atk_var, dB),
            spectral-flux CV, and pre-phonation energy (pre_db)
  vibrato   2.0 s sustained note: bloom (early 0.05..0.20 s vs sustain 0.60..1.50 s),
            non-flatline pitch motion, and H1..H4 modulation asynchrony (harm_corr)
  pitch     onset settle (0.05..0.12 s vs 0.40..0.80 s, cents) and release pitch sag
            (last 120 ms voiced tail vs sustain, cents)

Optional --export-slices DIR writes 4 WAVs per instrument into DIR/<id>/ for listening:
  attack_60ms.wav   concatenated 300 ms windows centered on pp, mf, ff attacks
  join_150ms.wav    legato + detached interval transition windows
  tail_250ms.wav    note-off decay + post-release air
  raw_phrase.wav    4-bar raw MIDI phrase with zero manual CC automation

Usage:
  uncanny_gate.py [id|family ...] [--jobs N] [--export-slices DIR] [-v]
  uncanny_gate.py --producer-audit [demo_or_wav ...] [--ref WAV] [--family FAM] [--json OUT.json] [-v]"""
import argparse, json, os, subprocess, sys, wave
from multiprocessing import Pool
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B

BIN = os.path.join(os.environ.get("CARGO_TARGET_DIR", B.ROOT + "/target"), "release")
PITCHED = lambda fam: fam != "drums"
SUSTAINED = lambda fam: fam not in ("drums", "pianos", "plucked", "mallets")


def catalog():
    out = subprocess.run([BIN + "/pms-edu", "list"], capture_output=True, text=True, check=True).stdout.splitlines()
    for l in out:
        w = l.split()
        yield w[1], w[-3], *map(int, w[-1].split("-"))


def save_wav(path, audio):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pcm = np.clip(audio, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype("<i2")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(B.FS)
        wf.writeframes(pcm.tobytes())


def spectral_flux(m, win=480, hop=240):
    if len(m) < win:
        return np.zeros(1)
    w = np.hanning(win)
    frames = [np.abs(np.fft.rfft(m[i:i + win] * w)) for i in range(0, len(m) - win + 1, hop)]
    if len(frames) < 2:
        return np.zeros(1)
    spec = np.stack(frames, 0)
    diff = np.maximum(0.0, spec[1:] - spec[:-1])
    return np.sqrt((diff * diff).sum(1))


def harmonic_envs(m, f0, t0=0.60, t1=1.50, win=2048, hop=480):
    """Return (4, T) dB power envelopes for harmonics 1..4 over [t0..t1]."""
    s0, s1 = int(t0 * B.FS), int(t1 * B.FS)
    seg = m[s0:min(len(m), s1)]
    if len(seg) < win:
        return None
    w = np.hanning(win)
    df = B.FS / win
    bw = max(1, int(0.15 * f0 / df))
    rows = []
    for i in range(0, len(seg) - win + 1, hop):
        P = np.abs(np.fft.rfft(seg[i:i + win] * w)) ** 2
        hs = []
        for h in range(1, 5):
            kc = int(round(h * f0 / df))
            lo, hi = max(1, kc - bw), min(len(P), kc + bw + 1)
            hs.append(B.db(P[lo:hi].sum()))
        rows.append(hs)
    return np.array(rows).T  # (4, T)


def analyze_instrument(task):
    inst, fam, mid, atk_paths, sus_path = task
    takes = [B.load(p) for p in atk_paths]
    sus = B.load(sus_path)
    for p in [*atk_paths, sus_path]:
        os.unlink(p)

    if any(not np.isfinite(x).all() for x in [*takes, sus]):
        return inst, fam, {"nan": 1}

    # --- 1. Attack Variance & Pre-Phonation Gate ---
    s_on = int(0.05 * B.FS)
    s_40 = int(0.09 * B.FS)
    s_early = int(0.065 * B.FS)
    ms = [x.mean(1) for x in takes]
    ws = [m[s_on:s_40] for m in ms]
    sig_pow = float(np.mean([np.mean(w * w) for w in ws]))
    pair_pow = float(np.mean([np.mean((ws[a] - ws[b]) ** 2) for a, b in ((0, 1), (0, 2), (1, 2))]))
    atk_var = float(B.db(pair_pow) - B.db(sig_pow))
    fluxes = [float(spectral_flux(w).mean()) for w in ws]
    flux_cv = float(np.std(fluxes) / max(np.mean(fluxes), 1e-12))
    pre_db = float(np.mean([B.db(np.mean(m[:s_on] ** 2)) for m in ms]))
    early_db = float(np.mean([B.db(np.mean(m[s_on:s_early] ** 2)) for m in ms]))

    flags = []
    if sig_pow < 1e-10:
        flags.append("silent_atk")
    elif atk_var < -50.0:
        flags.append(f"machine_gun({atk_var:.1f}dB)")
    if pre_db > -35.0:
        flags.append(f"pre_phon_loud({pre_db:.1f}dB)")

    out = {
        "atk_var": atk_var,
        "flux_cv": flux_cv,
        "pre_db": pre_db,
        "early_db": early_db,
        "flags": flags,
    }

    if not PITCHED(fam):
        return inst, fam, out

    # --- 2. Vibrato Coupling & Bloom Gate + 3. Pitch Trajectory Audit ---
    m_sus = sus.mean(1)
    f_nom = 440.0 * 2.0 ** ((mid - 69) / 12.0)
    track, win_n = B.f0_track(m_sus, max(25.0, f_nom * 0.7), min(8000.0, f_nom * 1.4), hop=480)
    # Center of each analysis frame in seconds
    t_ax = (np.arange(len(track)) * 480 + win_n * 0.5) / B.FS
    f0s, strg = track[:, 0], track[:, 1]
    voiced = (f0s > 0) & (strg > 0.45)

    ref_mask = voiced & (t_ax >= 0.40) & (t_ax <= 0.80)
    if ref_mask.sum() < 5:
        ref_mask = voiced & (t_ax >= 0.25) & (t_ax <= 1.50)
    if ref_mask.sum() < 3:
        flags.append("unpitched_sus")
        return inst, fam, out

    f_ref = float(np.median(f0s[ref_mask]))
    cents = np.where(voiced, 1200.0 * np.log2(np.maximum(f0s, 1e-6) / f_ref), np.nan)

    early_m = voiced & (t_ax >= 0.05) & (t_ax <= 0.20)
    sus_m = voiced & (t_ax >= 0.60) & (t_ax <= 1.50)
    onset_m = voiced & (t_ax >= 0.05) & (t_ax <= 0.12)
    tail_m = voiced & (t_ax >= 1.85) & (t_ax <= 1.97)
    if tail_m.sum() < 3:
        tail_m = voiced & (t_ax >= 1.73) & (t_ax <= 1.85)

    early_std = float(np.nanstd(cents[early_m])) if early_m.sum() >= 3 else 0.0
    sus_std = float(np.nanstd(cents[sus_m])) if sus_m.sum() >= 5 else 0.0
    onset_c = float(np.nanmedian(cents[onset_m])) if onset_m.sum() >= 2 else 0.0
    rel_sag_c = float(np.nanmedian(cents[tail_m])) if tail_m.sum() >= 2 else 0.0

    # Harmonic modulation asynchrony (H1..H4)
    henv = harmonic_envs(m_sus, f_ref, 0.60, 1.50)
    harm_corr = 0.0
    h1_std = 0.0
    if henv is not None and henv.shape[1] >= 8:
        h1_std = float(np.std(henv[0]))
        corrs = []
        for a in range(4):
            for b in range(a + 1, 4):
                sa, sb = np.std(henv[a]), np.std(henv[b])
                if sa > 1e-4 and sb > 1e-4:
                    c = np.corrcoef(henv[a], henv[b])[0, 1]
                    if np.isfinite(c):
                        corrs.append(abs(float(c)))
        harm_corr = float(np.mean(corrs)) if corrs else 1.0

    if SUSTAINED(fam):
        if sus_std < 0.15:
            flags.append(f"flatline({sus_std:.2f}c)")
        elif sus_std > 4.0 and early_std > sus_std * 1.15:
            flags.append(f"no_bloom({early_std:.1f}>{sus_std:.1f}c)")
        if h1_std > 0.15 and harm_corr > 0.985:
            flags.append(f"lockstep_harm({harm_corr:.3f})")

    if abs(onset_c) > 35.0:
        flags.append(f"onset_off({onset_c:+.1f}c)")

    out.update({
        "early_std": early_std,
        "sus_std": sus_std,
        "harm_corr": harm_corr,
        "onset_c": onset_c,
        "rel_sag_c": rel_sag_c,
        "flags": flags,
    })
    return inst, fam, out


def export_slices(selected, slice_dir, jobs):
    tmp = B.scratch()
    lines, jobs_meta = [], []

    def add(inst, kind, dur, ev):
        p = f"{tmp}/{len(jobs_meta)}.wav"
        lines.append(f"clip {inst} {dur} {p} 2026")
        lines.extend(ev)
        jobs_meta.append((inst, kind, p))

    for inst, fam, lo, hi in selected:
        dr = fam == "drums"
        mid = 38 if dr else (lo + hi) // 2
        # 1. attack_60ms.wav: 300ms windows centered on pp, mf, ff attacks (note-on at 0.15s)
        for dyn, cc11, vel in (("pp", 30, 35), ("mf", 90, 85), ("ff", 127, 122)):
            add(inst, f"atk_{dyn}", 0.45, [f"0 cc 11 {cc11}", f"0.15 on {mid} {vel}", f"0.40 off {mid}"])
        # 2. join_150ms.wav: legato + detached interval transitions
        n2 = mid if dr else min(hi, mid + 2)
        n3 = 42 if dr else min(hi, mid + 5)
        n4 = 46 if dr else min(hi, mid + 4)
        add(inst, "join", 2.60, [
            "0 cc 11 96",
            f"0.05 on {mid} 90",
            f"0.50 on {n2} 88", f"0.52 off {mid}",
            f"1.00 on {n3} 90", f"1.02 off {n2}",
            f"1.45 off {n3}",
            f"1.65 on {mid} 90", f"1.90 off {mid}",
            f"2.05 on {n4} 90", f"2.35 off {n4}",
        ])
        # 3. tail_250ms.wav: note-off decay + post-release air
        add(inst, "tail", 1.35, ["0 cc 11 96", f"0.05 on {mid} 96", f"0.80 off {mid}"])
        # 4. raw_phrase.wav: 4-bar raw MIDI phrase with zero manual CC automation
        if dr:
            ev = [
                "0.05 on 36 100", "0.30 on 42 80", "0.55 on 38 95", "0.80 on 42 85",
                "1.05 on 36 105", "1.30 on 42 80", "1.55 on 38 100", "1.80 on 46 90",
                "2.05 on 36 100", "2.30 on 42 80", "2.55 on 38 95", "2.80 on 42 85",
                "3.05 on 36 105", "3.30 on 47 90", "3.55 on 38 105", "3.80 on 49 110",
            ]
        else:
            p1 = mid
            p2 = min(hi, mid + 2)
            p3 = min(hi, mid + 4)
            p4 = min(hi, mid + 7)
            p5 = max(lo, mid - 2)
            ev = [
                f"0.05 on {p1} 82", f"0.50 off {p1}",
                f"0.55 on {p2} 88", f"1.00 off {p2}",
                f"1.05 on {p3} 94", f"1.50 off {p3}",
                f"1.55 on {p4} 102", f"2.50 off {p4}",
                f"2.60 on {p3} 90", f"3.05 off {p3}",
                f"3.10 on {p2} 84", f"3.55 off {p2}",
                f"3.60 on {p5} 78", f"4.10 off {p5}",
                f"4.15 on {p1} 92", f"5.70 off {p1}",
            ]
        add(inst, "raw_phrase", 6.0, ev)

    r = subprocess.run([BIN + "/pms_bench"], input="\n".join(lines), text=True, capture_output=True,
                       env={**os.environ, "PMS_THREADS": str(jobs)})
    if r.returncode:
        sys.exit(r.stderr)

    by_inst = {}
    for inst, kind, p in jobs_meta:
        by_inst.setdefault(inst, {})[kind] = B.load(p)
        os.unlink(p)
    os.rmdir(tmp)

    for inst, clips in by_inst.items():
        d = os.path.join(slice_dir, inst)
        # attack_60ms.wav: 300ms windows centered on pp, mf, ff attacks (0.00..0.30s)
        w300 = int(0.30 * B.FS)
        atk = np.concatenate([clips[k][:w300] for k in ("atk_pp", "atk_mf", "atk_ff")], axis=0)
        save_wav(os.path.join(d, "attack_60ms.wav"), atk)
        # join_150ms.wav: 150ms windows around legato joins (0.50s, 1.00s) and detached join (1.975s)
        jn = clips["join"]
        h75 = int(0.075 * B.FS)
        join_sl = np.concatenate([jn[int(t * B.FS) - h75:int(t * B.FS) + h75] for t in (0.50, 1.00, 1.975)], axis=0)
        save_wav(os.path.join(d, "join_150ms.wav"), join_sl)
        # tail_250ms.wav: note-off decay + post-release air [0.75..1.25s]
        tl = clips["tail"]
        save_wav(os.path.join(d, "tail_250ms.wav"), tl[int(0.75 * B.FS):int(1.25 * B.FS)])
        # raw_phrase.wav: full 4-bar raw MIDI phrase
        save_wav(os.path.join(d, "raw_phrase.wav"), clips["raw_phrase"])


def _is_woodwind(family, inst=""):
    fam = (family or "").lower()
    name = (inst or "").lower()
    if fam in ("reeds", "flutes", "woodwinds", "woodwind"):
        return True
    return any(tok in name for tok in ("sax", "clarinet", "flute", "oboe", "bassoon", "piccolo", "recorder"))


def _infer_family(path_or_name):
    s = (path_or_name or "").lower()
    if any(k in s for k in ("sax", "clarinet", "oboe", "bassoon")):
        return "reeds"
    if any(k in s for k in ("flute", "piccolo")):
        return "flutes"
    if any(k in s for k in ("trumpet", "flugel", "horn", "trombone", "tuba", "cornet", "bugle")):
        return "brass"
    if any(k in s for k in ("violin", "viola", "cello", "bass")):
        return "strings"
    return "unknown"


def _frame_rms_db(mono, win=960, hop=480):
    if len(mono) < win:
        return np.array([float(B.db(np.mean(mono * mono), floor=1e-16))], dtype=np.float64)
    cs = np.concatenate([[0.0], np.cumsum(mono * mono, dtype=np.float64)])
    starts = np.arange(0, len(mono) - win + 1, hop)
    p = (cs[starts + win] - cs[starts]) / float(win)
    return B.db(p, floor=1e-16)


def _stereo_stats(audio):
    """Return (lr_corr, ms_ratio_db) measured over active frames (> -45 dBFS)."""
    if audio.ndim == 1 or audio.shape[1] < 2:
        return 1.0, 222.0
    mono = audio.mean(axis=1)
    rms = _frame_rms_db(mono, win=960, hop=480)
    act_frames = np.flatnonzero(rms > -45.0)
    if len(act_frames) > 0:
        mask = np.zeros(len(mono), dtype=bool)
        for f in act_frames:
            i0 = int(f * 480)
            mask[i0:min(len(mono), i0 + 960)] = True
        l = audio[mask, 0]
        r = audio[mask, 1]
    else:
        l = audio[:, 0]
        r = audio[:, 1]
    diff = l - r
    mid = 0.5 * (l + r)
    side = 0.5 * diff
    e_mid = float(np.mean(mid * mid))
    e_side = float(np.mean(side * side))
    ms_db = 222.0 if e_side < 1e-22 else float(10.0 * np.log10(max(e_mid, 1e-24) / e_side))
    if np.max(np.abs(diff)) < 1e-12:
        return 1.0, ms_db
    sl, sr = float(np.std(l)), float(np.std(r))
    if sl < 1e-12 or sr < 1e-12:
        return 1.0, ms_db
    corr = float(np.corrcoef(l, r)[0, 1])
    if not np.isfinite(corr):
        corr = 1.0
    return corr, ms_db


def _gap_floor_stats(mono):
    """Return (inter_gap_min_db, floor_p05_db, n_gap_frames)."""
    rms = _frame_rms_db(mono, win=960, hop=480)
    floor_p05 = float(np.percentile(rms, 5))
    act = np.flatnonzero(rms > -45.0)
    if len(act) < 2:
        return None, floor_p05, 0
    lo, hi = int(act[0]), int(act[-1])
    interior = rms[lo:hi + 1]
    gap_mask = interior < -45.0
    n_gap = int(np.sum(gap_mask))
    if n_gap == 0:
        return None, floor_p05, 0
    return float(np.min(interior[gap_mask])), floor_p05, n_gap


def _sustain_plv_and_partials(mono, perf):
    """Compute Check 1 (PLV H2..H8) and Check 3 (CV H2-H4, CV H5-H8, pairwise lockstep r)."""
    W = 2048
    NFFT = 8192
    hop = 480
    hann = np.hanning(W)
    df = B.FS / float(NFFT)

    notes = perf.get("notes", [])
    f0_midi = perf["midi_f0"]
    voiced = perf["voiced"]
    n_fr = int(perf["n_frames"])

    plv_sum = np.zeros(7, dtype=np.float64)  # H2..H8
    plv_w = 0
    cv24_list, cv58_list, r_list, w_list = [], [], [], []

    def midi_to_hz(m):
        return 440.0 * (2.0 ** ((m - 69.0) / 12.0))

    # Build sustain segments from detected notes; fallback to contiguous voiced runs
    segments = []
    for note in notes:
        f0s = int(note["start_f"]) + 6
        f1s = int(note["end_f"]) - 3
        if f1s - f0s < 6:
            f0s = int(note["start_f"]) + 3
            f1s = int(note["end_f"]) - 2
        if f1s - f0s >= 6:
            segments.append((max(0, f0s), min(n_fr, f1s)))

    if not segments:
        v_idx = np.flatnonzero(voiced & np.isfinite(f0_midi))
        if len(v_idx) >= 6:
            splits = np.where(np.diff(v_idx) > 2)[0] + 1
            for grp in np.split(v_idx, splits):
                if len(grp) >= 8:
                    segments.append((int(grp[2]), int(grp[-1])))

    for f0s, f1s in segments:
        psi_frames = []
        hdb_frames = []
        for k in range(f0s, f1s):
            if not voiced[k] or not np.isfinite(f0_midi[k]):
                continue
            f0 = midi_to_hz(float(f0_midi[k]))
            if f0 < 40.0 or 8.0 * f0 >= 0.45 * B.FS:
                continue
            i0 = k * hop - W // 2
            if i0 < 0 or i0 + W > len(mono):
                continue
            xw = mono[i0:i0 + W] * hann
            X = np.fft.rfft(xw, NFFT)
            mag = np.abs(X)
            P = mag * mag

            # Peak-bin phase per harmonic H1..H8 (matches FINAL_MILE_PERFECTION_REPORT.md)
            phis = np.empty(8, dtype=np.float64)
            for h in range(1, 9):
                b = int(round(h * f0 / df))
                lo, hi = max(1, b - 4), min(len(mag) - 1, b + 4)
                pk = lo + int(np.argmax(mag[lo:hi + 1]))
                phis[h - 1] = float(np.angle(X[pk]))
            psi = phis[1:] - np.arange(2, 9, dtype=np.float64) * phis[0]
            psi_frames.append(psi)

            # Narrow-band harmonic power for H1..H8
            bw = max(1, int(round(min(0.22 * f0, max(18.0, 0.15 * f0)) / df)))
            hs = np.empty(8, dtype=np.float64)
            for h in range(1, 9):
                kh = int(round(h * f0 / df))
                hs[h - 1] = float(B.db(P[max(1, kh - bw):min(len(P), kh + bw + 1)].sum()))
            hdb_frames.append(hs)

        if len(psi_frames) >= 6:
            n_f = len(psi_frames)
            psi_arr = np.asarray(psi_frames, dtype=np.float64)
            plv_n = np.abs(np.mean(np.exp(1j * psi_arr), axis=0))
            plv_sum += plv_n * n_f
            plv_w += n_f

            H = np.asarray(hdb_frames, dtype=np.float64)  # (T, 8)
            H_tot = B.db(np.sum(10.0 ** (H / 10.0), axis=1, keepdims=True))
            H_rel_tot = H - H_tot

            cv24_list.append(float(np.mean(np.std(H_rel_tot[:, 1:4], axis=0))))
            cv58_list.append(float(np.mean(np.std(H_rel_tot[:, 4:8], axis=0))))

            corrs = []
            for a in range(1, 8):
                sa = float(np.std(H_rel_tot[:, a]))
                if sa <= 1e-4:
                    continue
                for b in range(a + 1, 8):
                    sb = float(np.std(H_rel_tot[:, b]))
                    if sb <= 1e-4:
                        continue
                    c = float(np.corrcoef(H_rel_tot[:, a], H_rel_tot[:, b])[0, 1])
                    if np.isfinite(c):
                        corrs.append(c)
            r_list.append(float(np.mean(corrs)) if corrs else 0.0)
            w_list.append(float(n_f))

    if plv_w == 0:
        return {
            "n_sustain_frames": 0,
            "plv_h2_8": [float("nan")] * 7,
            "plv_h2_3": float("nan"),
            "plv_h6_8": float("nan"),
            "cv_h2_4_db": float("nan"),
            "cv_h5_8_db": float("nan"),
            "lockstep_r": float("nan"),
        }

    plv = plv_sum / float(plv_w)
    w = np.asarray(w_list, dtype=np.float64)
    w = w / max(float(w.sum()), 1.0)
    return {
        "n_sustain_frames": int(plv_w),
        "plv_h2_8": [round(float(x), 4) for x in plv],
        "plv_h2_3": float(np.mean(plv[0:2])),
        "plv_h6_8": float(np.mean(plv[4:7])),
        "cv_h2_4_db": float(np.sum(w * np.asarray(cv24_list))),
        "cv_h5_8_db": float(np.sum(w * np.asarray(cv58_list))),
        "lockstep_r": float(np.sum(w * np.asarray(r_list))),
    }


def _find_detached_notes(mono, perf):
    """Return list of detached notes (start_s, end_s, f0_hz, sustain_rms)."""
    notes = perf.get("notes", [])
    if not notes:
        return []
    f0_midi = perf["midi_f0"]
    voiced = perf["voiced"]
    detached = []
    for idx, note in enumerate(notes):
        st_f, en_f = int(note["start_f"]), int(note["end_f"])
        if en_f - st_f < 10:
            continue
        st_s, en_s = st_f * 0.01, en_f * 0.01
        sus_a = min(len(mono), int((st_s + 0.06) * B.FS))
        sus_b = min(len(mono), int(min(en_s - 0.02, st_s + 0.35) * B.FS))
        if sus_b <= sus_a + 240:
            sus_a = min(len(mono), int((st_s + 0.02) * B.FS))
            sus_b = min(len(mono), int(en_s * B.FS))
        if sus_b <= sus_a + 120:
            continue
        sus_rms = float(np.sqrt(np.mean(mono[sus_a:sus_b] ** 2) + 1e-16))
        if sus_rms < 1e-4:
            continue

        is_det = (idx == 0)
        if not is_det:
            prev_en_s = int(notes[idx - 1]["end_f"]) * 0.01
            if st_s - prev_en_s >= 0.025:
                is_det = True
            else:
                pre_a = max(0, int((st_s - 0.045) * B.FS))
                pre_b = max(pre_a + 96, int((st_s + 0.005) * B.FS))
                pre_seg = mono[pre_a:min(len(mono), pre_b)]
                if len(pre_seg) >= 96:
                    # 4 ms sliding min RMS before onset
                    r_pre = _frame_rms_db(pre_seg, win=192, hop=48)
                    if float(np.min(r_pre)) < B.db(sus_rms * sus_rms) - 10.0:
                        is_det = True
        if not is_det:
            continue

        sl = slice(max(0, st_f + 3), min(len(f0_midi), max(st_f + 4, en_f - 2)))
        vm = voiced[sl] & np.isfinite(f0_midi[sl])
        if np.any(vm):
            m_med = float(np.median(f0_midi[sl][vm]))
        else:
            m_med = float(note.get("midi", 69.0))
        f0 = 440.0 * (2.0 ** ((m_med - 69.0) / 12.0))
        if f0 < 40.0 or 8.0 * f0 >= 0.45 * B.FS:
            continue
        detached.append({
            "start_s": st_s,
            "end_s": en_s,
            "f0": f0,
            "sus_rms": sus_rms,
        })
    if not detached and notes:
        # Fallback to first valid note
        for note in notes[:3]:
            st_f, en_f = int(note["start_f"]), int(note["end_f"])
            if en_f - st_f < 10:
                continue
            st_s, en_s = st_f * 0.01, en_f * 0.01
            sus_a = min(len(mono), int((st_s + 0.04) * B.FS))
            sus_b = min(len(mono), int(min(en_s, st_s + 0.30) * B.FS))
            if sus_b <= sus_a + 120:
                continue
            sus_rms = float(np.sqrt(np.mean(mono[sus_a:sus_b] ** 2) + 1e-16))
            f0 = 440.0 * (2.0 ** ((float(note.get("midi", 69.0)) - 69.0) / 12.0))
            if f0 >= 40.0 and 8.0 * f0 < 0.45 * B.FS:
                detached.append({"start_s": st_s, "end_s": en_s, "f0": f0, "sus_rms": sus_rms})
                break
    return detached


def _acoustic_onset_s(mono, start_s, end_s, sus_rms):
    """Find acoustic onset (first 2 ms frame crossing 15% of sustain RMS) near start_s."""
    hop = 96  # 2 ms
    win = 192  # 4 ms
    s_lo = max(0, int((start_s - 0.05) * B.FS))
    s_hi = min(len(mono), int(min(end_s, start_s + 0.12) * B.FS))
    if s_hi - s_lo < win:
        return start_s
    seg = mono[s_lo:s_hi]
    cs = np.concatenate([[0.0], np.cumsum(seg * seg, dtype=np.float64)])
    starts = np.arange(0, len(seg) - win + 1, hop)
    rms = np.sqrt(np.maximum((cs[starts + win] - cs[starts]) / float(win), 1e-16))
    thr = 0.15 * sus_rms
    hits = np.flatnonzero(rms >= thr)
    if len(hits) == 0:
        return start_s
    # If already above threshold at search start, look for minimum then crossing
    if hits[0] == 0:
        pk_rel = int(np.argmax(rms))
        trough = int(np.argmin(rms[:max(1, pk_rel)]))
        sub = np.flatnonzero(rms[trough:] >= thr)
        idx = trough + int(sub[0]) if len(sub) else 0
    else:
        idx = int(hits[0])
    return (s_lo + starts[idx] + win * 0.5) / float(B.FS)


def _attack_stagger_2ms(mono, perf, ref_mono=None, ref_perf=None):
    """Check 2: 2 ms-hop t(-6 dB) for H1, H2, H2-H4, H5-H8 + first-20 ms startup lag."""
    W = 512
    NFFT = 4096
    HOP = 96  # 2 ms at 48 kHz
    hann = np.hanning(W)
    df = B.FS / float(NFFT)
    n_steps = 61  # 0..120 ms in 2 ms steps

    detached = _find_detached_notes(mono, perf)
    ref_detached = _find_detached_notes(ref_mono, ref_perf) if (ref_mono is not None and ref_perf is not None) else None

    # Dead startup lag in first 20 ms after anchor onset (ref acoustic onset if available, else note start)
    startup_dbs = []
    anchors = ref_detached if ref_detached else detached
    for nd in anchors:
        if ref_mono is not None and ref_detached:
            t_anchor = _acoustic_onset_s(ref_mono, nd["start_s"], nd["end_s"], nd["sus_rms"])
        else:
            t_anchor = nd["start_s"]
        i0 = max(0, int(round(t_anchor * B.FS)))
        i1 = min(len(mono), i0 + int(round(0.020 * B.FS)))
        if i1 > i0:
            p = float(np.mean(mono[i0:i1] ** 2))
            startup_dbs.append(float(B.db(p, floor=1e-16)))

    # 2 ms harmonic bloom curves aligned to candidate's own acoustic onset
    t6_h1, t6_h2, t6_h24, t6_h58 = [], [], [], []

    def band_powers(center_samp, f0):
        i0 = center_samp - W // 2
        if i0 < 0 or i0 + W > len(mono):
            return None
        P = np.abs(np.fft.rfft(mono[i0:i0 + W] * hann, NFFT)) ** 2
        bw = max(1, int(round(min(0.42 * f0, max(25.0, 0.25 * f0)) / df)))
        hp = np.empty(8, dtype=np.float64)
        for h in range(1, 9):
            kc = int(round(h * f0 / df))
            hp[h - 1] = float(P[max(1, kc - bw):min(len(P), kc + bw + 1)].sum())
        return (
            float(B.db(hp[0])),
            float(B.db(hp[1])),
            float(B.db(hp[1:4].sum())),
            float(B.db(hp[4:8].sum())),
        )

    for nd in detached:
        f0 = nd["f0"]
        t_atk = _acoustic_onset_s(mono, nd["start_s"], nd["end_s"], nd["sus_rms"])
        # Sustain reference power for each harmonic group
        s_t0 = t_atk + 0.08
        s_t1 = min(nd["end_s"] - 0.03, t_atk + 0.40)
        if s_t1 <= s_t0 + 0.02:
            s_t0 = t_atk + 0.05
            s_t1 = max(s_t0 + 0.02, nd["end_s"] - 0.01)
        sus_rows = []
        for s_c in range(int(s_t0 * B.FS), min(len(mono) - W, int(s_t1 * B.FS)), 480):
            bp = band_powers(s_c, f0)
            if bp is not None:
                sus_rows.append(bp)
        if not sus_rows:
            continue
        sus_ref = np.median(np.asarray(sus_rows, dtype=np.float64), axis=0)  # (4,)

        atk_rows = []
        base_c = int(round(t_atk * B.FS))
        for st in range(n_steps):
            bp = band_powers(base_c + st * HOP, f0)
            if bp is None:
                break
            atk_rows.append(bp)
        if len(atk_rows) < 10:
            continue
        atk_arr = np.asarray(atk_rows, dtype=np.float64)  # (T, 4)

        def first_cross_ms(series, target_db):
            hits = np.flatnonzero(series >= target_db)
            if len(hits) == 0:
                return float((len(series) - 1) * 2.0)
            k = int(hits[0])
            if k == 0:
                return 0.0
            v0, v1 = float(series[k - 1]), float(series[k])
            frac = (target_db - v0) / max(v1 - v0, 1e-6)
            return float((k - 1 + np.clip(frac, 0.0, 1.0)) * 2.0)

        t6_h1.append(first_cross_ms(atk_arr[:, 0], float(sus_ref[0]) - 6.0))
        t6_h2.append(first_cross_ms(atk_arr[:, 1], float(sus_ref[1]) - 6.0))
        t6_h24.append(first_cross_ms(atk_arr[:, 2], float(sus_ref[2]) - 6.0))
        t6_h58.append(first_cross_ms(atk_arr[:, 3], float(sus_ref[3]) - 6.0))

    med = lambda xs: float(np.median(xs)) if xs else float("nan")
    t1, t2, t24, t58 = med(t6_h1), med(t6_h2), med(t6_h24), med(t6_h58)
    return {
        "n_detached": len(t6_h1),
        "t6_h1_ms": t1,
        "t6_h2_ms": t2,
        "t6_h2_4_ms": t24,
        "t6_h5_8_ms": t58,
        "h2_minus_h1_ms": (t2 - t1) if (np.isfinite(t1) and np.isfinite(t2)) else float("nan"),
        "h58_minus_h1_ms": (t58 - t1) if (np.isfinite(t1) and np.isfinite(t58)) else float("nan"),
        "startup_20ms_db": med(startup_dbs),
        "startup_20ms_min_db": float(np.min(startup_dbs)) if startup_dbs else float("nan"),
    }


def _butter5_hpf(x, fc_hz, fs=B.FS):
    """Causal 5th-order Butterworth highpass filter (SciPy sosfilt with exact NumPy fallback)."""
    x = np.asarray(x, dtype=np.float64)
    if len(x) == 0:
        return x
    wn = float(fc_hz) / (0.5 * float(fs))
    if not (0.0 < wn < 1.0):
        return np.zeros_like(x)
    try:
        from scipy.signal import butter, sosfilt
        sos = butter(5, wn, btype="highpass", output="sos")
        return sosfilt(sos, x)
    except ImportError:
        # Exact bilinear 5th-order Butterworth HPF via zero-padded FFT (matches sosfilt < 1e-14)
        n = len(x)
        n_fft = 1 << int(np.ceil(np.log2(n + 2048)))
        k_pre = np.tan(np.pi * float(fc_hz) / float(fs))
        p_lp = np.exp(1j * np.pi * (2 * np.arange(5) + 6) / 10.0)
        s_hp = k_pre / p_lp
        z_poles = (1.0 + s_hp) / (1.0 - s_hp)
        w = 2.0 * np.pi * np.fft.rfftfreq(n_fft, 1.0)
        ejw = np.exp(-1j * w)
        num = (1.0 - ejw) ** 5
        den = np.ones_like(ejw, dtype=np.complex128)
        for zp in z_poles:
            den *= (1.0 - zp * ejw)
        g_nyq = (2.0 ** 5) / np.prod(1.0 + z_poles)
        h_resp = (num / den) / np.real(g_nyq)
        return np.fft.irfft(np.fft.rfft(x, n_fft) * h_resp, n_fft)[:n]


def detect_attack_clicks(
    mono,
    fs=B.FS,
    onset_times_s=None,
    crest_thresh_db=18.0,
    thresh_6k8_db=-48.0,
    thresh_15k_db=-68.0,
    guard_ms=1.0,
    flank_ms=8.75,
    onset_pre_ms=10.0,
    onset_post_ms=62.0,
    refrac_ms=10.0,
):
    """CHIMERAX p. 22 dual-band 6.8 kHz / 15 kHz local-crest micro-click detector.

    Applies causal 5th-order Butterworth HPFs at 6.8 kHz (threshold -48 dBFS) and
    15 kHz (threshold -68 dBFS), flagging any peak inside [-10 ms, +62 ms] around
    note onsets/transitions or anywhere in active audio that exceeds flanking
    1.0-8.75 ms local RMS by > 18 dB.
    """
    mono = np.asarray(mono, dtype=np.float64)
    n = len(mono)
    g = max(1, int(round((guard_ms / 1000.0) * fs)))
    f = max(g + 2, int(round((flank_ms / 1000.0) * fs)))
    if n <= 2 * f + 2:
        return {
            "clk68": 0,
            "clk15": 0,
            "clk68_onset": 0,
            "clk15_onset": 0,
            "max_crest68_db": None,
            "max_crest15_db": None,
            "events_6k8": [],
            "events_15k": [],
        }

    # Active audio mask: 20 ms RMS > -55 dBFS dilated by +-65 ms
    win = max(16, int(round(0.020 * fs)))
    hop = max(8, int(round(0.010 * fs)))
    act_mask = np.zeros(n, dtype=bool)
    if n >= win:
        cs_x = np.concatenate(([0.0], np.cumsum(mono * mono, dtype=np.float64)))
        starts = np.arange(0, n - win + 1, hop)
        frm_db = 10.0 * np.log10(np.maximum((cs_x[starts + win] - cs_x[starts]) / float(win), 1e-16))
        pad_a = int(round(0.065 * fs))
        for fi in np.flatnonzero(frm_db > -55.0):
            s0 = max(0, int(fi * hop) - pad_a)
            s1 = min(n, int(fi * hop) + win + pad_a)
            act_mask[s0:s1] = True

    # Onset/transition window mask: [-10 ms, +62 ms]
    onset_mask = np.zeros(n, dtype=bool)
    if onset_times_s:
        pre_s = onset_pre_ms / 1000.0
        post_s = onset_post_ms / 1000.0
        for t0 in onset_times_s:
            s0 = max(0, int(round((float(t0) - pre_s) * fs)))
            s1 = min(n, int(round((float(t0) + post_s) * fs)))
            if s1 > s0:
                onset_mask[s0:s1] = True

    valid_mask = act_mask | onset_mask
    idx = np.arange(f, n - f)
    flank_cnt = float(2 * (f - g))
    refrac = max(1, int(round((refrac_ms / 1000.0) * fs)))

    def _scan_band(fc_hz, thresh_db):
        if fc_hz >= 0.49 * fs:
            return []
        y = _butter5_hpf(mono, fc_hz, fs=fs)
        cs = np.concatenate(([0.0], np.cumsum(y * y, dtype=np.float64)))
        e_left = cs[idx - g] - cs[idx - f]
        e_right = cs[idx + f + 1] - cs[idx + g + 1]
        rms_flank = np.sqrt(np.maximum((e_left + e_right) / flank_cnt, 1e-20))
        ay = np.abs(y[idx])
        peak_db = 20.0 * np.log10(np.maximum(ay, 1e-15))
        flank_db = 20.0 * np.log10(rms_flank)
        crest_db = peak_db - flank_db

        hits = np.flatnonzero((peak_db > thresh_db) & (crest_db > crest_thresh_db))
        if len(hits) == 0:
            return []
        cand_samps = idx[hits]
        cand_samps = cand_samps[valid_mask[cand_samps]]
        if len(cand_samps) == 0:
            return []

        # Greedy non-maximum suppression by peak amplitude with refrac_ms spacing
        order = np.argsort(np.abs(y[cand_samps]))[::-1]
        chosen = []
        for o in order:
            s = int(cand_samps[o])
            if all(abs(s - c) > refrac for c in chosen):
                chosen.append(s)
        chosen.sort()
        events = []
        for s in chosen:
            rel = s - f
            events.append({
                "t_s": round(s / float(fs), 4),
                "peak_db": round(float(peak_db[rel]), 1),
                "flank_rms_db": round(float(flank_db[rel]), 1),
                "crest_db": round(float(crest_db[rel]), 1),
                "in_onset": bool(onset_mask[s]),
            })
        return events

    ev68 = _scan_band(6800.0, thresh_6k8_db)
    ev15 = _scan_band(15000.0, thresh_15k_db)
    return {
        "clk68": len(ev68),
        "clk15": len(ev15),
        "clk68_onset": sum(1 for e in ev68 if e["in_onset"]),
        "clk15_onset": sum(1 for e in ev15 if e["in_onset"]),
        "max_crest68_db": max((e["crest_db"] for e in ev68), default=None),
        "max_crest15_db": max((e["crest_db"] for e in ev15), default=None),
        "events_6k8": ev68,
        "events_15k": ev15,
    }


def _note_transition_times_s(perf):
    """Collect note onset, release, and pitch-jump timestamps (seconds) from extract_performance()."""
    times = []
    for note in perf.get("notes", []):
        times.append(int(note["start_f"]) * 0.01)
        times.append(int(note["end_f"]) * 0.01)
    f0_m = perf.get("midi_f0")
    voiced = perf.get("voiced")
    if f0_m is not None and voiced is not None and len(f0_m) > 1:
        for k in range(1, len(f0_m)):
            if voiced[k] and voiced[k - 1] and np.isfinite(f0_m[k]) and np.isfinite(f0_m[k - 1]):
                if abs(float(f0_m[k]) - float(f0_m[k - 1])) > 0.5:
                    times.append(k * 0.01)
    return times


def producer_audit_pair(cand_audio, name, family="unknown", instrument_id="",
                        ref_audio=None, midi_range=(40, 96)):
    """Run all 5 structural producer-tell checks (including CHIMERAX 6.8/15 kHz click gate)."""
    import duplicate_cc0_solo as D

    cand_mono = cand_audio.mean(axis=1) if cand_audio.ndim == 2 else cand_audio
    midi_lo, midi_hi = int(midi_range[0]), int(midi_range[1])
    cand_perf = D.extract_performance(cand_mono, midi_lo, midi_hi)

    ref_mono = None
    ref_perf = None
    ref_metrics = None
    if ref_audio is not None:
        ref_mono = ref_audio.mean(axis=1) if ref_audio.ndim == 2 else ref_audio
        ref_perf = D.extract_performance(ref_mono, midi_lo, midi_hi)
        r_plv_part = _sustain_plv_and_partials(ref_mono, ref_perf)
        r_atk = _attack_stagger_2ms(ref_mono, ref_perf)
        r_igap, r_p05, r_ngap = _gap_floor_stats(ref_mono)
        r_lrc, r_ms = _stereo_stats(ref_audio)
        r_clk = detect_attack_clicks(ref_mono, fs=B.FS, onset_times_s=_note_transition_times_s(ref_perf))
        ref_metrics = {
            **r_plv_part,
            **r_atk,
            "inter_gap_min_db": r_igap,
            "floor_p05_db": r_p05,
            "n_gap_frames": r_ngap,
            "lr_corr": r_lrc,
            "ms_db": r_ms,
            "n_notes": len(ref_perf.get("notes", [])),
            **r_clk,
        }

    c_plv_part = _sustain_plv_and_partials(cand_mono, cand_perf)
    c_atk = _attack_stagger_2ms(cand_mono, cand_perf, ref_mono=ref_mono, ref_perf=ref_perf)
    c_igap, c_p05, c_ngap = _gap_floor_stats(cand_mono)
    c_lrc, c_ms = _stereo_stats(cand_audio)
    c_clk = detect_attack_clicks(cand_mono, fs=B.FS, onset_times_s=_note_transition_times_s(cand_perf))
    n_notes = len(cand_perf.get("notes", []))
    is_continuous = n_notes >= 3
    is_ww = _is_woodwind(family, instrument_id or name)

    # Evaluate the 4 structural producer-tell gates
    flags = []
    checks = {}

    # 1. High-Harmonic Phase Lock (PLV H6-H8 vs PLV H2-H3)
    c1_flags = []
    plv23, plv68 = c_plv_part["plv_h2_3"], c_plv_part["plv_h6_8"]
    if np.isfinite(plv68):
        if plv68 > 0.55:
            c1_flags.append(f"plv_h6_8_high({plv68:.3f}>0.55)")
        if np.isfinite(plv23) and plv68 >= plv23:
            c1_flags.append(f"plv_no_decay({plv68:.3f}>={plv23:.3f})")
    checks["plv_phase_lock"] = len(c1_flags) == 0
    flags.extend(c1_flags)

    # 2. Attack Harmonic Stagger Sign (2 ms hop) + dead startup lag
    c2_flags = []
    h2_m_h1 = c_atk["h2_minus_h1_ms"]
    if is_ww and np.isfinite(h2_m_h1) and h2_m_h1 < -8.0:
        c2_flags.append(f"inverted_ww_bloom(H2={c_atk['t6_h2_ms']:.0f}ms<H1={c_atk['t6_h1_ms']:.0f}ms)")
    st_db = c_atk["startup_20ms_db"]
    if np.isfinite(st_db) and st_db < -50.0:
        c2_flags.append(f"dead_startup_lag({st_db:.1f}dBFS<-50)")
    checks["attack_stagger"] = len(c2_flags) == 0
    flags.extend(c2_flags)

    # 3. Sustain Partial Independence (CV H2-H4 & pairwise lockstep r)
    c3_flags = []
    cv24, lck_r = c_plv_part["cv_h2_4_db"], c_plv_part["lockstep_r"]
    if np.isfinite(cv24) and cv24 < 1.0:
        c3_flags.append(f"frozen_sustain_cv({cv24:.2f}dB<1.0)")
    if is_continuous and np.isfinite(lck_r) and lck_r > 0.55:
        c3_flags.append(f"lockstep_partials(r={lck_r:.3f}>0.55)")
    checks["sustain_partials"] = len(c3_flags) == 0
    flags.extend(c3_flags)

    # 4. Interstitial Dead-Gap & Stereo-Honesty Check
    c4_flags = []
    ref_p05 = ref_metrics["floor_p05_db"] if ref_metrics is not None else None
    if c_igap is not None and c_igap < -95.0:
        c4_flags.append(f"dead_digital_gap(inter={c_igap:.1f}dBFS)")
    elif c_p05 < -110.0 and (ref_p05 is None or ref_p05 > -90.0):
        c4_flags.append(f"dead_digital_gap(p05={c_p05:.1f}dBFS)")
    if ref_metrics is not None:
        r_lrc = ref_metrics["lr_corr"]
        if r_lrc >= 0.999 and c_lrc < 0.98:
            c4_flags.append(f"stereo_dishonest_mono(lr={c_lrc:.3f})")
        elif r_lrc < 0.999 and abs(c_lrc - r_lrc) > 0.25:
            c4_flags.append(f"stereo_corr_mismatch(lr={c_lrc:+.3f} vs {r_lrc:+.3f})")
    checks["gap_and_stereo"] = len(c4_flags) == 0
    flags.extend(c4_flags)

    # 5. CHIMERAX Dual-Band 6.8 kHz / 15 kHz Local-Crest Attack-Click Gate
    c5_flags = []
    ref_clk68 = ref_metrics["clk68"] if ref_metrics is not None else 0
    ref_clk15 = ref_metrics["clk15"] if ref_metrics is not None else 0
    if c_clk["clk68"] > ref_clk68:
        c5_flags.append(f"click_6k8({c_clk['clk68']}>{ref_clk68})")
    if c_clk["clk15"] > ref_clk15:
        c5_flags.append(f"click_15k({c_clk['clk15']}>{ref_clk15})")
    checks["attack_clicks"] = len(c5_flags) == 0
    flags.extend(c5_flags)

    return {
        "name": name,
        "instrument_id": instrument_id or name,
        "family": family,
        "n_notes": n_notes,
        "is_continuous": is_continuous,
        "is_woodwind": is_ww,
        "passed": len(flags) == 0,
        "checks": checks,
        "flags": flags,
        "cand": {
            **c_plv_part,
            **c_atk,
            "inter_gap_min_db": c_igap,
            "floor_p05_db": c_p05,
            "n_gap_frames": c_ngap,
            "lr_corr": c_lrc,
            "ms_db": c_ms,
            **c_clk,
        },
        "ref": ref_metrics,
    }


FLAGSHIP_DEMOS = (
    "trumpet_iowa_a4",
    "trumpet_jazz",
    "trumpet_taps",
    "tenor_sax_jazz",
    "alto_sax_iowa_a4",
    "violin_bach",
)


def run_producer_audit(targets, ref_path=None, family_override=None, midi_range_override=None,
                       json_out=None, verbose=False):
    import duplicate_cc0_solo as D

    demo_root = os.path.join(B.ROOT, "out", "pms_demos")
    if not targets:
        targets = [os.path.join(demo_root, d) for d in FLAGSHIP_DEMOS]

    results = []
    for tgt in targets:
        resolved = tgt
        if not os.path.exists(resolved) and os.path.isdir(os.path.join(demo_root, tgt)):
            resolved = os.path.join(demo_root, tgt)

        if os.path.isdir(resolved):
            meta_path = os.path.join(resolved, "controls_used.json")
            if not os.path.isfile(meta_path):
                sys.exit(f"Missing controls_used.json in {resolved}")
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            name = os.path.basename(os.path.normpath(resolved))
            pms_wav = os.path.join(resolved, "02_pms_duplicate.wav")
            if not os.path.isfile(pms_wav):
                pms_wav = meta["outputs"]["pms_duplicate"]
            real_wav = ref_path or meta["real_wav"]
            start_s = float(meta.get("start_s", 0.0))
            dur_s = float(meta["dur_s"])
            fam = family_override or meta.get("family", _infer_family(name))
            inst_id = meta.get("instrument_id", name)
            mrange = tuple(midi_range_override) if midi_range_override else tuple(meta.get("midi_range", (40, 96)))

            full_real = D.load_wav_48k(real_wav)
            i0 = max(0, int(round(start_s * B.FS)))
            i1 = min(len(full_real), int(round((start_s + dur_s) * B.FS)))
            real_norm = D.normalize_rms(full_real[i0:i1], D.TARGET_RMS_DBFS)
            real_rms = D.rms_db(real_norm)

            pms_raw = D.load_wav_48k(pms_wav)
            if len(pms_raw) < len(real_norm):
                pms_raw = np.pad(pms_raw, ((0, len(real_norm) - len(pms_raw)), (0, 0)))
            else:
                pms_raw = pms_raw[:len(real_norm)]
            pms_norm = D.normalize_rms(pms_raw, real_rms)

            res = producer_audit_pair(
                pms_norm, name=name, family=fam, instrument_id=inst_id,
                ref_audio=real_norm, midi_range=mrange,
            )
            results.append(res)
        elif os.path.isfile(resolved):
            name = os.path.splitext(os.path.basename(resolved))[0]
            fam = family_override or _infer_family(resolved)
            mrange = tuple(midi_range_override) if midi_range_override else (40, 96)
            cand_raw = D.load_wav_48k(resolved)
            cand_norm = D.normalize_rms(cand_raw, D.TARGET_RMS_DBFS)
            ref_norm = None
            if ref_path:
                ref_raw = D.load_wav_48k(ref_path)
                n = min(len(ref_raw), len(cand_raw))
                ref_norm = D.normalize_rms(ref_raw[:n], D.TARGET_RMS_DBFS)
                cand_norm = D.normalize_rms(cand_raw[:n], D.rms_db(ref_norm))
            res = producer_audit_pair(
                cand_norm, name=name, family=fam, instrument_id=name,
                ref_audio=ref_norm, midi_range=mrange,
            )
            results.append(res)
        else:
            sys.exit(f"Target not found: {tgt}")

    # Pretty summary table
    print("=" * 138)
    print("PRODUCER-TELL FORENSIC AUDIT (5 Structural Uncanny Gates + CHIMERAX 6.8/15 kHz Local-Crest Click Gate)")
    print("=" * 138)
    hdr = (
        f"{'target':18} {'pass':>4} | "
        f"{'PLV23':>5} {'PLV68':>5} | "
        f"{'tH1':>5} {'tH2':>5} {'t2-4':>5} {'t5-8':>5} {'st20':>6} | "
        f"{'CV24':>5} {'lckR':>5} | "
        f"{'gapMin':>7} {'lrCor':>6} | "
        f"{'clk68':>5} {'clk15':>5} | flags"
    )
    print(hdr)
    print("-" * len(hdr))
    fmt = lambda v, spec: (format(v, spec) if (v is not None and np.isfinite(v)) else "  n/a")
    n_fail = 0
    for r in results:
        c = r["cand"]
        rf = r["ref"]
        status = "PASS" if r["passed"] else "FAIL"
        if not r["passed"]:
            n_fail += 1
        gap_val = c["inter_gap_min_db"] if c["inter_gap_min_db"] is not None else c["floor_p05_db"]
        fl = ", ".join(r["flags"]) if r["flags"] else "ok"
        print(
            f"{r['name']:18} {status:>4} | "
            f"{fmt(c['plv_h2_3'], '5.3f')} {fmt(c['plv_h6_8'], '5.3f')} | "
            f"{fmt(c['t6_h1_ms'], '5.1f')} {fmt(c['t6_h2_ms'], '5.1f')} "
            f"{fmt(c['t6_h2_4_ms'], '5.1f')} {fmt(c['t6_h5_8_ms'], '5.1f')} "
            f"{fmt(c['startup_20ms_db'], '6.1f')} | "
            f"{fmt(c['cv_h2_4_db'], '5.2f')} {fmt(c['lockstep_r'], '5.3f')} | "
            f"{fmt(gap_val, '7.1f')} {fmt(c['lr_corr'], '+6.3f')} | "
            f"{c['clk68']:5d} {c['clk15']:5d} | {fl}"
        )
        if rf is not None:
            r_gap = rf["inter_gap_min_db"] if rf["inter_gap_min_db"] is not None else rf["floor_p05_db"]
            print(
                f"{'  (ref)':18} {'----':>4} | "
                f"{fmt(rf['plv_h2_3'], '5.3f')} {fmt(rf['plv_h6_8'], '5.3f')} | "
                f"{fmt(rf['t6_h1_ms'], '5.1f')} {fmt(rf['t6_h2_ms'], '5.1f')} "
                f"{fmt(rf['t6_h2_4_ms'], '5.1f')} {fmt(rf['t6_h5_8_ms'], '5.1f')} "
                f"{fmt(rf['startup_20ms_db'], '6.1f')} | "
                f"{fmt(rf['cv_h2_4_db'], '5.2f')} {fmt(rf['lockstep_r'], '5.3f')} | "
                f"{fmt(r_gap, '7.1f')} {fmt(rf['lr_corr'], '+6.3f')} | "
                f"{rf['clk68']:5d} {rf['clk15']:5d} | "
                f"notes={r['n_notes']} ({'cont' if r['is_continuous'] else 'single'}, {r['family']})"
            )
        if verbose:
            print(f"    checks={r['checks']} plv_H2..8={c['plv_h2_8']} cv_h5_8={c['cv_h5_8_db']:.2f}dB ms={c['ms_db']:.1f}dB")
            if c["events_6k8"]:
                top68 = ", ".join(f"{e['t_s']:.3f}s({e['peak_db']:+.1f}dB,+{e['crest_db']:.1f}c)" for e in c["events_6k8"][:6])
                print(f"    PMS 6.8kHz clicks (onset={c['clk68_onset']}/{c['clk68']}): {top68}")
            if c["events_15k"]:
                top15 = ", ".join(f"{e['t_s']:.3f}s({e['peak_db']:+.1f}dB,+{e['crest_db']:.1f}c)" for e in c["events_15k"][:6])
                print(f"    PMS  15kHz clicks (onset={c['clk15_onset']}/{c['clk15']}): {top15}")

    print("-" * len(hdr))
    print(f"Producer Audit Summary: {len(results) - n_fail}/{len(results)} passed ({n_fail} failed)")

    if json_out:
        os.makedirs(os.path.dirname(os.path.abspath(json_out)), exist_ok=True)
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print(f"Wrote audit JSON -> {json_out}")

    return n_fail


def main():
    P = argparse.ArgumentParser()
    P.add_argument("ids", nargs="*")
    P.add_argument("--jobs", type=int, default=4)
    P.add_argument("--export-slices", metavar="DIR", default=None)
    P.add_argument("--producer-audit", action="store_true",
                   help="Run 4-gate structural producer-tell audit on demos or WAVs")
    P.add_argument("--ref", metavar="WAV", default=None,
                   help="Reference WAV for --producer-audit single-WAV mode")
    P.add_argument("--family", default=None,
                   help="Instrument family override for --producer-audit (e.g. reeds, brass, strings, flutes)")
    P.add_argument("--midi-range", nargs=2, type=int, metavar=("LO", "HI"), default=None,
                   help="MIDI range override for --producer-audit")
    P.add_argument("--json", metavar="OUT.json", default=None,
                   help="Write JSON output for --producer-audit")
    P.add_argument("-v", action="store_true")
    a = P.parse_args()

    if a.producer_audit:
        n_fail = run_producer_audit(
            a.ids,
            ref_path=a.ref,
            family_override=a.family,
            midi_range_override=a.midi_range,
            json_out=a.json,
            verbose=a.v,
        )
        sys.exit(n_fail > 0)

    selected = [x for x in catalog() if not a.ids or x[0] in a.ids or x[1] in a.ids]
    if not selected:
        sys.exit("no matching instruments")

    if a.export_slices:
        export_slices(selected, a.export_slices, a.jobs)
        print(f"exported 4 slices/instrument for {len(selected)} instruments -> {a.export_slices}")

    tmp = B.scratch()
    lines, tasks = [], []
    for inst, fam, lo, hi in selected:
        mid = 38 if fam == "drums" else (lo + hi) // 2
        atk_paths = []
        for k, seed in enumerate((2026, 2027, 2028)):
            p = f"{tmp}/{inst}_atk{k}.wav"
            lines.append(f"clip {inst} 0.8 {p} {seed}")
            lines.extend(["0 cc 11 96", f"0.05 on {mid} 95", f"0.55 off {mid}"])
            atk_paths.append(p)
        sus_path = f"{tmp}/{inst}_sus.wav"
        lines.append(f"clip {inst} 2.0 {sus_path} 2026")
        lines.extend(["0 cc 11 96", f"0.05 on {mid} 96", f"1.85 off {mid}"])
        tasks.append((inst, fam, mid, atk_paths, sus_path))

    r = subprocess.run([BIN + "/pms_bench"], input="\n".join(lines), text=True, capture_output=True,
                       env={**os.environ, "PMS_THREADS": str(a.jobs)})
    if r.returncode:
        sys.exit(r.stderr)

    with Pool(a.jobs) as po:
        results = po.map(analyze_instrument, tasks, 4)
    os.rmdir(tmp)

    print(f"{'instrument':22}{'atk_var':>9}{'flux_cv':>9}{'pre_db':>8}{'early_c':>9}{'sus_c':>8}{'h_corr':>8}{'onset_c':>9}{'sag_c':>8}  flags")
    issues = 0
    for inst, fam, r in results:
        if "nan" in r:
            print(f"{inst:22}  NAN")
            issues += 1
            continue
        fl = ", ".join(r["flags"]) if r["flags"] else "ok"
        issues += len(r["flags"])
        if PITCHED(fam) and "unpitched_sus" not in r["flags"]:
            print(f"{inst:22}{r['atk_var']:9.1f}{r['flux_cv']:9.3f}{r['pre_db']:8.1f}"
                  f"{r['early_std']:9.2f}{r['sus_std']:8.2f}{r['harm_corr']:8.3f}"
                  f"{r['onset_c']:+9.1f}{r['rel_sag_c']:+8.1f}  {fl}")
        else:
            print(f"{inst:22}{r['atk_var']:9.1f}{r['flux_cv']:9.3f}{r['pre_db']:8.1f}"
                  f"{'--':>9}{'--':>8}{'--':>8}{'--':>9}{'--':>8}  {fl}")
        if a.v and r["flags"]:
            print(f"    early_db={r['early_db']:.1f} dB, flags={r['flags']}")

    print("issues:", issues)
    sys.exit(issues > 0)


if __name__ == "__main__":
    main()

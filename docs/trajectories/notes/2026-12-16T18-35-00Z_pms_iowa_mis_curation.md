# 2026-12-16T18-35-00Z_pms_iowa_mis_curation

- **Timestamp:** `2026-12-16T18:35:00Z`
- **Teacher:** `google/gemini-3.1-pro` (`cot_access=summary`, `effort=high`)
- **Domain:** `audio-dataset-curation`
- **Verifier:** `PASS` via `python3 wave.open() + afinfo header check across all 16 WAVs in ref/cc0_solos/iowa_mis/*/*.wav` (repaired=True)

## Task
Source and curate Public Domain / Unrestricted anechoic chamber recordings (pp, mf, ff on mid-register notes) from University of Iowa Electronic Music Studios (MIS) into ref/cc0_solos/iowa_mis/<instrument>/ for trumpet, violin, alto_sax, and flute, converted to 48 kHz 16-bit PCM WAV and verified.

## Context
Repo: xirtus/pms (/Users/xmacbookm5/Projects/pms-education), ref/cc0_solos/vsco2_ce/SOURCES.md & tools/bench/bench.py (FS=48000)

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Verify Iowa MIS license terms on MIS.html and inspect all pre-2012 vs post-2012 instrument subpages via HTTP.
**Action:**
```
curl -sL https://theremin.music.uiowa.edu/MIS.html && curl/HTMLParser across MISBbtrumpet.html, MISviolin.html, MISviolin2012.html, MISaltosaxophone.html, MISflute.html, MISPost2012Intro.html, and MIS-Pitches-2012/*
```
**Observation:**
```
MIS.html states recordings 'may be downloaded and used for any projects, without restrictions'. Post-2012 (MIS Pitches - 2014) only contains ff takes that were normalized to -0.4 dB, HPF-filtered, denoised with a restoration tool, and mid-side widened (pp/mf return HTTP 404). Pre-2012 preserves fixed input gain across pp, mf, and ff chromatic scales.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Check concert pitch vs transposing notation, and compare 1997 KM84 violin vs 2012 Decca Tree violin recordings to select the cleanest dynamics and zero-truncation lead-ins.
**Action:**
```
Download pre-2012 AIFF scales, resample with afconvert --no-filler -f WAVE -d LEI16@48000 --src-quality 127, segment by RMS, and verify f0 via harmonic-comb DFT.
```
**Observation:**
```
Trumpet and AltoSax C4B4 scales are labeled in concert pitch (C4..B4). violin2012 sulD D4 starts abruptly at 0.00s and pp seg[5] had a -19.8 dB transient; 1997 KM84 Violin sulD has clean ~2s lead-in silence and +8 dB dynamic steps on D4 (-43.0, -34.7, -27.6 dBFS RMS) plus clean A4 mf.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Slice 16 single-note clips (A4 pp/mf/ff + G4 mf for trumpet/alto_sax/flute; D4 pp/mf/ff + A4 mf for violin) using multi-hop noise-floor boundary expansion so pre-attack breath and decay tails are preserved without truncation.
**Action:**
```
Python segmentation & slicing into ref/cc0_solos/iowa_mis/<inst>/*.wav, refine edge scanning to require 5 consecutive 20ms hops <= q_thr (fixing AltoSax_vib_A4_ff tail edge), write SOURCES.md, and validate all 16 WAVs with Python wave + afinfo.
```
**Observation:**
```
All 16 WAVs verified: 48000 Hz, 16-bit, 1ch PCM, durations 2.820s-7.420s, edges at noise floor (-60.9 to -93.9 dBFS), and monotonic pp < mf < ff dynamic scaling preserved.
```

## Verifier Notes
Initial AltoSax_vib_A4_ff tail and AltoSax_vib_A4_pp head stopped early at a single-hop dip before breath/key noise; fixed by requiring 5 consecutive 20 ms hops below floor+6 dB and re-verified all 16 WAVs.

# 2026-12-17T14-25-00Z_bb_flugelhorn_feels_so_good_benchmark

- **Timestamp:** `2026-12-17T14:25:00Z`
- **Teacher:** `google/gemini-4-hydrogen` (`cot_access=summary`, `effort=n/a`)
- **Domain:** `pms-benchmark`
- **Verifier:** `PASS` via `mel_autopsy` (repaired=False)

## Task
Extract the first 1:35 (95.0s) flugelhorn solo from Chuck Mangione's 'Feels So Good' and create a bb_flugelhorn PMS benchmark with baseline render, phys_fit control optimization, and mel_autopsy breakdown.

## Trajectory
### Turn 1
**Action:**
```
ffmpeg -ss 0 -t 95 -ar 48000 -c:a pcm_s16le ref/flugelhorn/feels_so_good_95s.wav
```
**Observation:**
```
48000 Hz, 2ch, 16-bit PCM, duration=95.000000s
```

### Turn 2
**Action:**
```
uv run --with numpy python3 tools/bench/duplicate_cc0_solo.py bb_flugelhorn ref/flugelhorn/feels_so_good_95s.wav --start 0.0 --dur 95.0 --dynamic-controls --out-dir out/pms_demos/flugelhorn_feels_so_good
```
**Observation:**
```
notes=198 (legato=151, detached=46), log_mel_db=7.447 dB, active_log_mel_db=7.465 dB
```

### Turn 3
**Action:**
```
uv run --with numpy python3 tools/bench/phys_fit.py bb_flugelhorn ref/flugelhorn/feels_so_good_95s.wav --dur 95.0 --iters 2 --threads 8 --out-dir out/pms_demos/flugelhorn_feels_so_good
```
**Observation:**
```
137 renders / 29 batches, loss=7.191->5.210 dB (log_mel_db=5.609, active_log_mel_db=5.618, resonator_l1_db=3.918, attack_60ms_db=6.331)
```

### Turn 4
**Action:**
```
uv run --with numpy python3 tools/bench/mel_autopsy.py flugelhorn_feels_so_good -v --json out/pms_demos/flugelhorn_feels_so_good/mel_autopsy.json
```
**Observation:**
```
base=5.618 dB, Harm=3.73 dB (36.0%), Vall=11.07 dB (46.4%, SubF0=16.03 dB / 30.2%), f0Med=3.7c, Drop%=0.9%
```

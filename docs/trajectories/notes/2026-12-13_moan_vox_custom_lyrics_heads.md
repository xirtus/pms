# 2026-12-13_moan_vox_custom_lyrics_heads

- **Timestamp:** `2026-12-13T18:36:09Z`
- **Teacher:** `openai/gpt-6` (`cot_access=summary`, `effort=n/a`)
- **Domain:** `web-audio-visualization`
- **Verifier:** `PASS` via `NODE_PATH=/tmp/voxbuild/node_modules CHROMIUM_PATH=$(echo ~/Library/Caches/ms-playwright/chromium_headless_shell-1248/*/chrome-headless-shell) node tools/moan_vox_smoke.cjs && NODE_PATH=/tmp/voxbuild/node_modules CHROMIUM_PATH=$(echo ~/Library/Caches/ms-playwright/chromium_headless_shell-1248/*/chrome-headless-shell) node tools/moan_vox_legato.cjs` (repaired=True)

## Task
Make distinct heads for every voice and keep typed lyrics on the selected Tuned Legato singer.

## Context
pms-education/docs/pms-studio/moan-vox and local connected singer banks

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Input coverage
**Action:**
```
Read legato.js and connected/worker.js
```
**Observation:**
```
The prior scorer returned null for out-of-list words or over 12 notes.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** English lyric rendering
**Action:**
```
Add lyrics.js, phrasing.js and CMUdict. Run node /tmp/voxbuild/custom.cjs
```
**Observation:**
```
RangeError: offset is out of bounds in perform at Float32Array.set.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Frame alignment
**Action:**
```
Align stop lengths to 50 ms and rerun node /tmp/voxbuild/custom.cjs
```
**Observation:**
```
Hello there I am a voice made of air rendered 236880 samples.
```

### Turn 4
**Reasoning Summary (CoT-Proxy):** Appearance
**Action:**
```
Update anatomy.js, identities.js and head.js. Run node /tmp/voxbuild/heads.cjs
```
**Observation:**
```
Eight different singer renders were reviewed at the same camera angle.
```

### Turn 5
**Reasoning Summary (CoT-Proxy):** Mode compatibility
**Action:**
```
Check connected/index.html and worker.js
```
**Observation:**
```
The local worker now maps Phrase Legato to mode 3 and Tuned Legato to mode 8.
```

### Turn 6
**Reasoning Summary (CoT-Proxy):** Regression checks
**Action:**
```
NODE_PATH=/tmp/voxbuild/node_modules CHROMIUM_PATH=$(echo ~/Library/Caches/ms-playwright/chromium_headless_shell-1248/*/chrome-headless-shell) node tools/moan_vox_smoke.cjs && NODE_PATH=/tmp/voxbuild/node_modules CHROMIUM_PATH=$(echo ~/Library/Caches/ms-playwright/chromium_headless_shell-1248/*/chrome-headless-shell) node tools/moan_vox_legato.cjs
```
**Observation:**
```
Recorded bytes 20916. PASS orbit, zoom, singing, recording, lyrics, keyboard, knobs and mobile width. PASS 15 scores, 8 banks, exact PCM lengths, finite levels, 6 poses, 20 heads, custom lyrics, and singer retention
```

## Verifier Notes
PCM length, levels, bank retention, missing-bank failure, 20 rendered heads and UI interaction checks. Pronunciation quality is not measured.

# pms-20261213-vocal-joins

- **Timestamp:** `2026-12-13T19:59:42Z`
- **Teacher:** `openai/gpt-6` (`cot_access=none`, `effort=unspecified`)
- **Domain:** `audio_dsp_physical_modeling`
- **Verifier:** `PASS` via `bash /tmp/mv8/pgate` (repaired=True)

## Task
Keep consonants continuous and in tune in custom sung lyrics across the eight local PMS voices. Carry the score and guided renderers into the studio.

## Context
Projects/pms-education, docs/pms-studio/moan-vox local preview. Shared Rust WASM engine from sibling vox.

## Trajectory
### Turn 1
**Action:**
```
Check the existing custom lyric timing and consonant carrier notes in docs/pms-studio/moan-vox/phrasing.js. Run node tools/moan_vox_custom_bench.mjs /tmp/mv8/prePMS docs/pms-studio/moan-vox/airflow /tmp/mv8/pc0
```
**Observation:**
```
The old fit shortened a 140 ms /s/ to 95 ms by increasing playback speed. Fades reintroduced the vowel at internal consonant boundaries. ` to show where the warning was created)
validated avela 169920
validated corven 169920
validated rasko 169920
validated mireli 169920
validated veyra 169920
validated tavren 169920
validated ordan 169920
validated liora 169920

{"peak": 0.30644180439412594, "rms": 0.0654306379146874, "seam_jump": 0.006458393384777342, "local_jump_score": 0.6964665294242358, "jump6": 0.0, "jump4": 0.0, "inside_low": -5.113738797262439, "s_centroid": 11849.978031049057, "s_power": -28.581014490127565}
```

### Turn 2
**Action:**
```
Compare isolated /s/ pickups from 120 local reference phrases with the synthetic /s/ events. Run /tmp/mv3/fit/bin/python /tmp/mv8/priorbridge in ../vox.
```
**Observation:**
```
{"total": 88, "mean_hz": 8622.63152615714, "by_voice": {"avela": 8552.813720205948, "corven": 9651.391788925946, "rasko": 8438.81699095682, "mireli": 9800.534466557992, "veyra": 7924.781821566127, "tavren": 7237.205041824814, "ordan": 8991.328645047848, "liora": 8384.179734171616}, "distance_before": 3227.346504891919, "distance_after": 432.96640100008176}
```

### Turn 3
**Action:**
```
Fit within voicing constraints at native speed, preserve bursts, overlap adjacent consonants as a single cluster and align repeated vowel context across long batches. Use the real carrier pitches. Run node tools/test_moan_vox_phrasing.mjs and evaluate both custom lines for all eight singers.
```
**Observation:**
```
The injected 8300 Hz carrier measured 8294.74 Hz. Less low-frequency leakage at adjacent consonants. The mean absolute sample jump increased as the high frequencies returned. No jump exceeded four local derivative RMS in either condition. {"peak": 0.3096778616309166, "rms": 0.06540035689249635, "seam_jump": 0.012698646087249342, "local_jump_score": 0.7815225697754484, "jump6": 0.0, "jump4": 0.0, "inside_low": -14.202214957086708, "s_centroid": 8351.84215090545, "s_power": -28.740231561660767}
```

### Turn 4
**Action:**
```
bash /tmp/mv8/pgate
set -e
source /tmp/mv8/env
M=docs/pms-studio/moan-vox
node tools/test_moan_vox_phrasing.mjs
node tools/moan_vox_custom_bench.mjs "$M" "$M/airflow" "$D/pcmain"
for f in "$D/pcmain/"*.f32;do cmp "$f" "$D/pc1/${f##*/}";done
$P $D/cspect pc0 pcmain
cd ../vox
bash $D/pms

```
**Observation:**
```
(node:64963) [MODULE_TYPELESS_PACKAGE_JSON] Warning: Module type of file:///Users/xmacbookm5/Projects/pms-education/docs/pms-studio/moan-vox/phrasing.js is not specified and it doesn't parse as CommonJS.
Reparsing as ES module because module syntax was detected. This incurs a performance overhead.
To eliminate this warning, add "type": "module" to /Users/xmacbookm5/package.json.
(Use `node --trace-warnings ...` to show where the warning was created)
PASS { frequency: 8294.736842105263, shared: 15, frames: 410160, cases: 6 }
(node:64964) [MODULE_TYPELESS_PACKAGE_JSON] Warning: Module type of file:///Users/xmacbookm5/Projects/pms-education/docs/pms-studio/moan-vox/phrasing.js is not specified and it doesn't parse as CommonJS.
Reparsing as ES module because module syntax was detected. This incurs a performance overhead.
To eliminate this warning, add "type": "module" to /Users/xmacbookm5/package.json.
(Use `node --trace-warnings ...` to show where the warning was created)
validated avela 169920
validated corven 169920
validated rasko 169920
validated mireli 169920
validated veyra 169920
validated tavren 169920
validated ordan 169920
validated liora 169920
pc0 {'peak': 0.30644180439412594, 'rms': 0.0654306379146874, 'seam_jump': 0.006458393384777342, 'local_jump_score': 0.6964665294242358, 'jump6': 0.0, 'jump4': 0.0, 'inside_low': -5.113738797262439, 's_centroid': 11849.978031049057, 's_power': -28.581014490127565}
pcmain {'peak': 0.3096778616309166, 'rms': 0.06540035689249635, 'seam_jump': 0.012698646087249342, 'local_jump_score': 0.7815225697754484, 'jump6': 0.0, 'jump4': 0.0, 'inside_low': -14.202214957086708, 's_centroid': 8351.84215090545, 's_power': -28.740231561660767}
PASS 15 scores, 8 banks, exact PCM lengths, finite levels, 6 poses, 20 heads, custom lyrics, and singer retention

```

## Verifier Notes
Six generated signal checks, 16 complete custom renders byte matched to the candidate, all 15 presets and the 3D view passed. The original words differ from the custom lyrics. These diagnostic measurements cannot demonstrate identical perception.

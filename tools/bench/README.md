# Reference bench

`bench.py` plays each engine with the same performance as each reference capture and
scores it. `bench.py --help` defines every metric.

```bash
cargo build --release
python3 tools/bench/bench.py score oboe -v --json /tmp/now.json   # ids or family names
python3 tools/bench/bench.py compare tools/bench/v1.json /tmp/now.json
python3 tools/bench/bench.py floor                                # reference vs itself
```

- **The floor is the finish line.** The references are live, randomized instruments: two
  takes of one performance differ. Below `floor.json` a lower number is overfitting.
- `*_ho` columns cover a fixed held-out quarter of the clips. Never fit on them.
- `manifests/<family>.json` holds the performance (timed MIDI) behind every capture.
  `kind: "todo"` clips still need transcribing; mark finished ones `"by": "hand"` so
  `bench.py manifest` keeps them. `_setup` puts an engine in the capture's condition.

## Known defects in the captures

- `sec_violin` and `sec_cello` were captured one octave below their labels (strong partials
  at half the nominal pitch), so their lowest notes fell out of range and are digital
  silence: `sec_violin` G3 and D4, `sec_cello` C2 and G2. Re-capture both sets an octave up.
- The `sec_violin` set is also about 31 cents flat throughout.
- The string sections were captured monophonically: the "divisi chord" clips are one note.
- `steinway_d` is Pianoteq's *wornout* preset: 45 to 107 cents flat, uneven by note.
- `drums/metal_kit/15_tom2` and a few `extreme_kit` toms carry a stick-onset click flag.

## Comparing with v1

`v1.json` is the v1 engines (commit `86aa9df`) scored with the current metrics and
manifests, so before/after is like for like. Rebuild it whenever either changes:
`bench.py score --bin <v1 pms_bench> --json tools/bench/v1.json`.

## Getting past the data limit

Most instruments have 5 to 10 reference notes. A smooth statistical model fitted straight to
those spectra still misses unseen notes by 3 to 5 dB, so per-fingering detail cannot be
learned from them. Record every semitone (about 13 minutes per instrument at three dynamics), with two takes
to measure the reference's own variation:

```bash
python3 tools/pms_harness.py capture-grid ref/dense/oboe --low 58 --high 91 --offset 12 --takes 2
```

Name the folder after the suite id. Clips are picked up by the bench automatically.

## Rechecking the studio quality pass

Use `bench.py score marimba --strict-holdout` to estimate shared gain and tuning
from training clips only. Include training clips in the selection. The default
retains the historical normalization. The seven `mallets` instruments now use
the early decay window for either option. Rerender both binaries with the same
bench before comparing them. See the [quality report](../../docs/STUDIO_QUALITY_REPORT.md).

## Collection pass

From the PMS checkout, with local references, ffmpeg, uv and a saved previous release benchmark executable available, run the following commands. Save the old executable before rebuilding. Use a fresh score directory for a full refresh.

```sh
cargo build --release
scores=$(mktemp -d)
uv run --with numpy python tools/bench/collection.py "$scores" --score
uv run --with numpy python tools/bench/collection_listen.py out/studio-pass/pms_bench_before_collection
open out/studio-pass/listen/index.html
(cd ../Moan && RUST_MIN_STACK=33554432 cargo run --offline -p moan-symp --example catalog_audio) > docs/measurements/moan-symp.csv
(cd ../vril && cargo run --release --example render_consistency) > docs/measurements/vril-consistency.csv
```

The listening desk contains local recording excerpts. Keep its WAVs private. For a partial refresh, reuse the populated score directory and supply IDs after `--score`. Missing JSON files appear as unscored. See the [collection report](../../docs/COLLECTION_PASS.md) for source limitations.

## Voice pass

Run from the project root with the local recordings, FFmpeg, uv and the saved previous executable. The commands below check two instruments. Omit both `--ids` filters for the complete [tone distance table](../../docs/measurements/tone-distance.csv). The [report](../../docs/VOICE_PASS.md) explains which rows can be compared.

```sh
cargo build --release --bin pms_bench
uv run --with numpy python tools/bench/tone_distance.py out/studio-pass/before_voice /tmp/old.csv --ids tenor_sax variflute
uv run --with numpy python tools/bench/tone_distance.py target/release/pms_bench /tmp/comparison.csv --baseline /tmp/old.csv --ids tenor_sax variflute
uv run --with numpy python tools/bench/field_fit.py target/release/pms_bench accordion
```

The last command prints trial settings. It leaves the sources unchanged. Use separate performances for independent validation.

## Resonance pass

Run from the project root. The previous executable is the local snapshot taken immediately after the voice pass. Use the original reference library and FFmpeg. The note comparison fails if any key differs from the voice-pass list.

```sh
cargo build --release
uv run --with numpy python tools/bench/tone_distance.py target/release/pms_bench /tmp/current.csv
python3 tools/bench/resonance_report.py /tmp/current.csv
uv run --with numpy python tools/bench/performance_check.py out/resonance/previous target/release/pms_bench /tmp/gestures.csv
uv run --with numpy python tools/bench/warble_check.py "$HOME/Music/Audio Hijack/didgeridoo.mp3" out/resonance/previous target/release/pms_bench
uv run --with numpy python tools/bench/collection_listen.py out/resonance/previous
```

The listening desk reads the score table from the preceding step. Keep its excerpts local. The fit scripts overwrite calibration data. Run them only when deliberately refitting, with new empty cache paths for each build.

```sh
uv run --with numpy python tools/bench/body_fit.py out/resonance/previous /tmp/body-cache
uv run --with numpy python tools/bench/piano_bridge.py /tmp/body-cache
uv run --with numpy python tools/bench/body_fit.py out/resonance/first /tmp/partial-cache --harmonic
uv run --with numpy python tools/bench/warble_tracks.py "$HOME/Music/Audio Hijack/didgeridoo.mp3"
```

The local first-stage executable includes the body corrections, preceding the partial corrections. The fit includes the historical held split. Reserve new takes for validation. See the [report](../../docs/RESONANCE_PASS.md) for the calibration and performance checks.

## SWAM guard (keep the sounds on the frontier references)

`swam_guard.py check` scores the 25 SWAM-referenced instruments (reeds, flutes, brass)
and fails if any score moves away from `swam_baseline.json` by more than a small tolerance.
The references are licensed and live only in the private repo `xirtus/pms-frontier-refs`;
set `PMS_REF` to its `ref/` folder (never copy them into a commit here). Run it before
merging any change to an engine, `voicing*.rs` or `reverb*.rs`; after a real improvement,
`swam_guard.py update <ids>` lowers the floor. Between Dec 12 and Dec 18 the reeds and
brass drifted 2-8 dB off SWAM unnoticed because nothing like this ran.

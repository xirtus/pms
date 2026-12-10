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

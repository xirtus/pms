# Wind and brass performance • December 13, 2026

This pass concentrated on last-note priority and transitions. It changed no reference files or fitted voicing tables. Three distinct checks cover reference availability, musical gestures and held-out rendering.

## Coverage and source limitations

The [reed](../../tools/bench/manifests/reeds.json), [flute](../../tools/bench/manifests/flutes.json) and [brass](../../tools/bench/manifests/brass.json) manifests point to 224, 123 and 167 local clips respectively. Three brass clips still need transcription, E-flat flugelhorn `ff_full-bb4-clean` and bass trombone `flutter-sweep` and `growl-sweep`. The manifests cover 10 of 11 core reed models, all five core flutes and all 15 brass models. E-flat clarinet has model tests but lacks its own entry in the reeds manifest.

The [pan flute](../../ref/pan_flute/SOURCES.md) and [shakuhachi](../../ref/shakuhachi/SOURCES.md) SFZ sets use alto and soprano recorders respectively. Treat these as proxy tests only. The [world-winds archive](../../ref/world_winds/SOURCES.md) contains separately sourced real performances. Transcribe their pitch curves, blowing gestures and microphone conditions before fitting the actual instruments.

## What the changes do

- [Reeds](../../src/reed.rs) now ignore release messages for superseded fingers. Previously, lifting the earlier finger restarted the new note's cross-fingering dip, key click and glide. The release velocity affects only the sounding note's release. Space for 128 different MIDI keys is reserved when constructing the engine.
- [Flutes](../../src/flute.rs), [brass](../../src/trumpet.rs) and reeds now return to the still-held fingering when the pedal lifts. Try holding F4, adding A4 under sustain, releasing A4 and lifting sustain. The pitch should return to F4. Unmatched note-offs no longer populate the pedal stack.
- [Shakuhachi](../../src/world_winds.rs) now follows a continuous 145 ms head-tilt decay. At 48 kHz, 72,000 frames of MIDI 62 played at velocity 100 in 31-frame versus 1,024-frame blocks had a peak absolute stereo sample difference of 0.011501 before and zero after. This measures host consistency, independently of tonal fidelity.

## Legato validation

The first overlapping note pair in each reed legato capture was replayed at CC11 96 and velocity 100. The second note starts at 200 ms. Releasing the first key 30 ms later versus holding it until the 300 ms render ends should leave the second note unchanged. The two renders now match exactly on all ten pairs. The unit test also checks E-flat clarinet with a three-semitone slur.

The full recorded phrases give a mixed result. Mean whole-phrase log-mel error increased from 5.293 to 5.317 dB, with five improvements and five regressions. Neither build added detected clicks. The behavioral fix eliminates false rearticulation. It does **not** establish better reference similarity. Revisit oboe, baritone sax and contrabassoon transition timing first, using fresh takes with varying overlap lengths.

| Instrument | Old overlap difference, peak | New overlap difference | Old phrase error, dB | New phrase error, dB |
|---|---:|---:|---:|---:|
| bb clarinet | 0.04013 | 0.0 | 4.9747 | 4.9796 |
| bass clarinet | 0.04265 | 0.0 | 5.3682 | 5.3621 |
| soprano sax | 0.09798 | 0.0 | 5.3177 | 5.3183 |
| alto sax | 0.04690 | 0.0 | 4.5415 | 4.5404 |
| tenor sax | 0.22568 | 0.0 | 6.8998 | 6.8925 |
| baritone sax | 0.06760 | 0.0 | 5.5564 | 5.6382 |
| oboe | 0.02571 | 0.0 | 5.3148 | 5.4378 |
| english horn | 0.01019 | 0.0 | 5.4449 | 5.4386 |
| bassoon | 0.02151 | 0.0 | 3.4766 | 3.4706 |
| contrabassoon | 0.00241 | 0.0 | 6.0305 | 6.0885 |

## Held-out integrity and reproduction

All 65 held-out single-note WAV renders across the 30 directly covered core instruments matched the baseline byte for byte. This checks that the gesture corrections preserve single-note sound. It does not measure a gain in solo-note fidelity. The split is the one produced by `bench.held_out` for each full manifest, with the recorded setup, timed events and seed 2026. No holdout material was used for fitting.

Use a baseline `pms_bench` built from PMS Education `4a1c47f` and the same current scorer on both sides. The phrase-only scores use the bench's per-render gain matching when no single notes are selected. They are separate from full-catalog runs with shared per-instrument gain.

```sh
cargo build --release --bin pms_bench
uv run --with numpy python tools/bench/bench.py score reeds --clips legato --bin "$BASELINE" --json /tmp/reeds-before.json
uv run --with numpy python tools/bench/bench.py score reeds --clips legato --json /tmp/reeds-after.json
cargo test --release --lib -- reed::tests flute::tests trumpet::tests world_winds::tests
```

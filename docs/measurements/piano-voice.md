# Piano sustain, damper contact and key release

## Listen to the seven programs

Each local demo plays C3, C4 and C5 at velocity 90. The previous model is followed by the revised model at 6.6 seconds. The [tine electric demo](../../out/studio-pass/piano-voice/rhodes.wav) starts with three local MkIII captures instead, then the previous model at 6.6 s and the revised model at 13.2 s. The three tine groups are peak matched using the middle strike. Their release timing is approximate. Keep capture excerpts local.

The other six demos share one output gain per file. The columns show mean change in stereo RMS relative to the 100–10 ms interval before key release, averaged across the three notes. These are actual output changes, independent of reference scores.

| Program | 20–50 ms after key release | 150–250 ms after key release |
|---|---:|---:|
| [Concert grand](../../out/studio-pass/piano-voice/concert_grand.wav) | −5.0 → −6.2 dB | −22.3 → −21.9 dB |
| [Honky-tonk](../../out/studio-pass/piano-voice/honky_tonk.wav) | −2.3 → −4.0 dB | −22.8 → −21.4 dB |
| [Felt upright](../../out/studio-pass/piano-voice/felt_upright.wav) | −5.4 → −3.7 dB | −32.2 → −22.5 dB |
| [Fortepiano](../../out/studio-pass/piano-voice/fortepiano.wav) | −0.5 → −1.1 dB | −23.0 → −19.7 dB |
| [Dream EP](../../out/studio-pass/piano-voice/dream_ep.wav) | −2.3 → −4.0 dB | −18.0 → −23.9 dB |
| [Reed electric](../../out/studio-pass/piano-voice/wurlitzer.wav) | −21.5 → −17.5 dB | −47.9 → −47.6 dB |

## What changed

The [piano engine](../../src/piano.rs) now models an initial damper impact that relaxes into a quieter residual ring for the grand and honky-tonk. The upright and fortepiano damp more gradually. Action noise falls with string energy down to a mechanical floor. This prevents the return thud from overwhelming very quiet notes. Dream EP retains its glassy sustained voice and releases more quickly for repeated notes.

The tine and reed electric models previously applied full damping on the first sample of a key release. Their felt pads now settle over time, responding to release velocity and pedal catches. The reed model uses a faster landing than the tine model. We have no matching Wurlitzer recording, so this is an engineering and articulation change only.

The tine pickup had a much shorter sustain than the recordings. The first three modes now ring longer, tapering the change in the upper register. High inharmonic attack modes keep their previous lifetimes. Long pedaled chords may accumulate more energy. The samples still differ in upper harmonics and attack color.

The room amount now starts at the selected setting and follows automation in sample time. The grand's hammer noise high-pass history and the open-harp update clock persist across buffers.

## Comparison with recordings

[Ten MkIII notes](tine-decay.csv) were used for calibration. Mean absolute error in level relative to the strike fell from 3.130 to 1.109 dB at 200 ms, 6.806 to 0.978 dB at 500 ms, 10.006 to 1.583 dB at 800 ms and **12.160 to 2.406 dB at 1.1 s**. The [analysis](../../tools/bench/tine_decay.py) starts at the first 20 ms frame within 20 dB of the capture peak. Each point averages four mono RMS frames in dB relative to the strongest of the first four frames. Later frames may include a release in the original performance. There was no separate MkIII holdout set.

[124 scripted clips including 30 held-out notes](piano-comparison.csv) show lower held-out spectral error in each tested model. Average harmonic error stayed unchanged at three decimal places.

| Model | Held-out spectral error in dB | Source limitation |
|---|---:|---|
| Concert grand | 3.334 → 3.256 | Different wear condition |
| Honky-tonk | 5.258 → 5.249 | Small improvement. Envelope and phrase scores regressed 0.025 and 0.019 dB |
| Felt upright | 6.823 → 6.619 | Knight upright variant |
| Fortepiano | 5.350 → 5.272 | Knight proxy, envelope score regressed 0.207 dB |
| Dream EP | 12.025 → 11.834 | FM piano proxy, still a substantial timbral mismatch |

All 11 piano tests passed, including the new checks for buffer sizes of 37 and 512 samples, pedal catches and release velocity.

```sh
cargo test --release --lib piano::tests
uv run --with numpy python tools/bench/tine_decay.py "$OLD_BENCH" target/release/pms_bench
```

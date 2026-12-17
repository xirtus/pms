# Didgeridoo calls and collection coverage

December 13, 2026 · [Blind call comparisons](../out/call-pass/listen/index.html) · [100-program listening desk](../out/studio-pass/listen/index.html) · [Previous measurements](RESONANCE_PASS.md)

## Start with the high calls

On Yidaki, select steady breathing, set Recorded character to 1 and Falsetto pitch to 0.5. Use pitch bend 9175 at the default range. Hold MIDI 37 at velocity 100 for one second, then trigger 84 at velocity 95. Listen for the high sliding whistle against the steady low note. For the other five calls hold 42 and play the keys below. One octave lower cycles the short takes. [Full performance map](DIDGERIDOO_PERFORMANCE.md)

| Call | MIDI | Previous distance | Current |
|---|---:|---:|---:|
| Warble | 84 | .012915 | .005603 |
| Whistle | 86 | .395252 | .005577 |
| Yips | 88 | .545612 | .006129 |
| Squeal | 89 | .430258 | .009872 |
| Chirps | 91 | .818890 | .003049 |
| Whoops | 93 | .837562 | .004976 |

The earlier voice tied most upper tones to a single pitch. The [engine](../src/didgeridoo.rs) now synthesizes 24 independently moving upper partials, ten lower modes and twelve filtered breath bands from 4 ms measurements. CC13 moves the high voice while the low modes follow drone tuning. The bank stores frequency and level trajectories. Phase and noise are generated live. The change covers keyboard calls in all three bores. Automatic rhythm patterns retain their earlier voices except for the warble.

For the first recording, the sustained peak missed by 13.01 Hz on average, down from 21.78 Hz. The 550 Hz–12 kHz pickup error fell from 4.04 to 1.63 dB. The drone-only check was identical. [All 51 trigger tests](measurements/calls.csv) clear .02 at seed 2026. The worst was the second short warble at .018922. The five other full calls reuse the longest cycling takes and the short warbles overlap the first recording. These are six calibration recordings. No independent listening panel or unseen player was tested.

[Four additional noise seeds](measurements/calls-seeds.csv) produced 203 passes in 204 renders. Seed 53 put the second short warble at .020673. Every full call passed on every seed. This checks repeatability on the same musical material. It leaves the sensitivity of the short warble to breath and phase variation open.

## PMS across the library

[Matched notes and approximate comparisons](measurements/calls-notes.csv) · [Program summaries by source](measurements/calls-programs.csv) · [Historical instruments](measurements/historic-next.md)

The matched set improved from 544 to **558 of 900** below .02. Mean distance fell from .09680 to .08637. Of 63 programs with matched notes, 35 clear the threshold on average and 13 on every matched note. The 51 didgeridoo triggers are separate from the 900. The generic didgeridoo audition uses an approximate reference and scores .627518. It does not reproduce the keyed performance above.

Distance measures the total variation between 48 normalized mono spectral energy shares integrated over a clip. It misses absolute level, timing, phase and stereo differences. The calibration includes earlier holdouts. E-flat clarinet, Music Man, Wurlitzer and both jazz and rock kits lack matching local takes. Other programs have partial or substitute coverage.

Harpsichord, timpani and kalimba account for the net gain. Check timpani in existing mixes because mean RMS dropped from .198 to .079. The xylophone and glockenspiel recordings sound an octave above their labels. The headline scores retain the original labels and concert tuning. Xylophone worsened from .99115 to .99615. The historical report includes the separate octave diagnostic.

### Remaining matched notes by family

| Family | Passes | Remaining | Largest discrepancy |
|---|---:|---:|---|
| Historical keyboards and percussion | 18/108 | 90 | xylophone · note072_v080 (0.999889) |
| Mallets | 35/90 | 55 | vibraphone · note053_v115 (0.962379) |
| Brass | 86/119 | 33 | bb_trumpet · bb3 (0.244522) |
| Basses | 96/127 | 31 | upright · 19_upright_harm_D2_ks29 (0.225948) |
| Organs | 3/27 | 24 | pipe_organ · note084_v040 (0.277819) |
| World winds | 0/21 | 21 | erhu · note072_v040 (0.955849) |
| Reeds | 88/107 | 19 | contrabassoon · dyn-mf (0.105994) |
| Strings | 69/86 | 17 | sec_viola · dyn-mf (0.219554) |
| Plucked | 39/54 | 15 | classical_guitar · 21_voicing_G3_cc70_0 (0.226035) |
| Pianos | 0/15 | 15 | honky_tonk · 01_grid_A0_m21_v90 (0.349983) |
| Drums | 69/79 | 10 | extreme_kit · 10_snare_radial_cc1_127_edge (0.061574) |
| Free reeds | 18/24 | 6 | harmonica · note060_v040 (0.041956) |
| Flutes | 37/43 | 6 | piccolo · dyn-ff (0.245655) |

## SYMP and VRIL

The [V Collection 9 matrix](measurements/v9.md) covers 33 entries. Seven new keyboards and Relay bring the Moan SYMP catalog to 78 instruments and 13 effects. There are 17 family models, ten related designs and two host functions. CMI, Mellotron, Synthi and Emulator II remain gaps. Relay accepts an audio carrier and has no direct MIDI input. [Keyboards](../../Moan/out/v9/registers.wav) · [Relay](../../Moan/out/v9/relay.wav)

The [FX Collection 3 matrix](measurements/fx3.md) maps 26 titles to related processing in VRIL. The new rack offers 16 Colour modes, granular freeze and dispersive plate and spring tanks. Select one Colour mode per instance. Leave headroom in Insert Only because it bypasses master trim and limiting. The stress sweep reached 1.486 before protection. [Listen to the effects](../../vril/out/studio-pass/colour/index.html)

Both matrices describe architecture and available controls. Neither establishes full feature parity or sonic superiority. Closing those gaps requires matched sources, comparable settings, parameter sweeps and level-matched listening against the target processors.

## Repeat the call checks

From the PMS root with FFmpeg and the six original MP3 files in ~/Music/Audio Hijack, use the local executables from this pass.

```sh
cdout=out/call-pass
uv run --with numpy python tools/bench/call_check.py "$cdout/previous" "$cdout/current" "$cdout/listen"
python3 tools/bench/call_room.py "$cdout/listen"
uv run --with numpy python tools/bench/call_seeds.py "$cdout/current" "$cdout/listen/calls.csv" "$cdout/alternate.csv"
uv run --with numpy python tools/bench/warble_check.py "$HOME/Music/Audio Hijack/didgeridoo.mp3" "$cdout/previous" "$cdout/current"
```

To regenerate the fitted bank in a separate checkout, run call_modes.py once, build pms_bench in release mode, run call_fit.py on that executable with factor 0.90, rebuild, run call_fit.py with factor 0.70 and rebuild again. These scripts rewrite the bank. Running another fit directly on the final bank changes the result.

All 154 PMS library tests passed, including rate and retrigger checks. The hosted PMS aftertouch check passed. The browser loaded 100 programs and valid WASM, played all six blind comparisons and revealed their identities. Both local CLAP bundles passed signature verification. No installed plug-ins were replaced.

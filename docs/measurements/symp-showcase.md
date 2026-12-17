# SYMP sessions · The Last Tram

[Play the interactive score](../../../Moan/out/showcase/index.html) · [Stereo mix](../../../Moan/out/showcase/ensemble.wav) · [Eight-track MIDI](../../../Moan/out/showcase/tram.mid) · [Updated V Collection 9 comparison](v9.md)

The piece runs eight bars in D minor at 100 BPM. Select a track while it plays to hear that instrument at the same point in the music. The waveforms show measured peaks in the stereo files. The player switches between rendered takes. Open Moan’s SYMP browser to play and edit the instruments.

| Part | What to listen for |
|---|---|
| [Spool](../../../Moan/out/showcase/spool.wav) | Four softly staggered strings rise into tune. Listen for the pitch movement and the overlap into the next chord. |
| [Mosaic](../../../Moan/out/showcase/mosaic.wav) | Syncopated electric reeds. Short replies leave space to hear converter texture and damping. |
| [Folio](../../../Moan/out/showcase/folio.wav) | Alternating velocity and slight swing shape the broken chords. This bell part joins the mix in bar three. |
| [Pinfield](../../../Moan/out/showcase/pinfield.wav) | Pitch scoops, a ring-modulated octave and the spring tail behind short notes enter the mix in bar five. |
| [Poly-5](../../../Moan/out/showcase/poly5.wav) | Offbeat low chords answer the strings. The second attack is softer. |
| [Monolith](../../../Moan/out/showcase/monolith.wav) | A chromatic pickup leads each bass change. Compare the short octave with the longer root. |
| [Freyja](../../../Moan/out/showcase/freyja.wav) | A lead line uses small overlaps and a negative bend resolving into a sustained note. |
| [Halcyon](../../../Moan/out/showcase/halcyon.wav) | The same line moves up an octave during the second half of the arrangement. |

The [renderer](../../../Moan/crates/moan-symp/examples/showcase.rs) uses the Moan SYMP factory and 128-frame blocks. Each stereo solo spans the full eight bars with a release tail, 21 seconds at 48 kHz and 24 bits. Solos receive fixed gain toward 0.115 RMS with a 0.81 peak cap and a short final fade. The mix adds individual gain, pan, entry and exit times. It uses no external effects. The MIDI score contains all eight complete parts and omits mix automation. Its track names hold the exact SYMP IDs. A generic MIDI player cannot infer the SYMP timbres from those names.

## Four new instruments

Each [engine](../../../Moan/crates/symp-dsp/src/archive.rs) has 16 voices, three factory registrations and 24 parameters. The last eight are pulse levels. Raise Pulse depth to hear the sequence and set Pulse speed for 1–9 steps per second. The pulse starts with a new phrase. Pressure opens the resonant low-pass filter. The modulation wheel adds pitch motion. The Moan version supports individual note pressure and pitch offsets. The standalone [DSP library](../../../symp/crates/symp-dsp/src/archive.rs) uses its narrower MIDI event interface. Standalone CLAP registration was outside this pass.

- **Spool** gives each key a finite eight-second tape travel and return. Fast repeats pick up before rewind completes. The motor has a start transient, wow and flutter. The playback source crossfades through a sustain loop during the travel.
- **Mosaic** maps three root zones per source. Adjust start, loop length, one-shot or looping playback, logarithmic compression, quantization, expansion and converter clock before the resonant voice filter.
- **Folio** measures 12 harmonic amplitudes at 12 time positions in each source. Move the frame, change scan depth, tilt or stretch the spectrum and blend the result with the sampled signal. The eight-step pulse shapes volume. A general song sequencer and editable sample library remain open.
- **Pinfield** routes two audio oscillators, a slow modulator and their ring product through a fixed selection of attenuators. A dispersive feedback delay with eight all-pass stages supplies the spring path. The routes are individually adjustable. A fully patchable pin grid and calibrated mechanical impulse responses remain open.

The [bank generator](../../../Moan/crates/moan-symp/examples/strip_bank.rs) renders Gossamer, Choir, Sparrow, Tangent, Kink and Boardwalk at MIDI 48, 60 and 72, then downsamples to 24 kHz mono with a windowed sinc filter. This original 18-strip bank contains two seconds per strip. Hardware tape recordings, third-party presets and external binary libraries were not used. These engines provide additional architectural coverage. No matched Arturia or historical hardware signal measurements were made.

## Verification

The bridge instantiates 82 instruments and 13 effects. All four bridge and three faceplate tests passed. Both DSP copies passed three archive tests covering all 12 presets at 16, 44.1, 48, 96 and 192 kHz, sample-offset starts, finite output, reset, split-block identity, panic, rewind and loop behavior. Moan’s DSP checked without default features. Chromium switched all nine sources while retaining playback position at 390 px width without page errors. A MIDI parse confirmed eight named tracks, 424 note starts, zero program changes and 19.2 seconds before the WAV release tails.

Reproduce from Moan with the local toolchain.

```sh
export RUST_MIN_STACK=33554432
cargo test --offline -p symp-dsp --lib archive::tests
cargo test --offline -p moan-symp --lib
cargo test --offline -p symp-model --lib ui_skin::tests
cargo check --offline -p symp-dsp --no-default-features
cargo run --offline -p moan-symp --example showcase
```

For a bank rebuild, keep the existing bank available while compiling. Direct the strip generator’s standard output to a temporary file and verify its 1,728,000-byte length before replacing the source asset.

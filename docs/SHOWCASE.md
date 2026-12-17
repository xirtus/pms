# Moan · Session 01

December 13, 2026 · [PMS player](../out/showcase/index.html) · [Stage](../out/showcase/stage.html) · [SYMP player](../../Moan/out/showcase/index.html) · [VRIL comparisons](../../vril/out/studio-pass/phrases/index.html)

[Phrase comparisons and playing notes](PHRASING.md) cover the later revisions to bowed strings, brass, reeds and flutes.

## A three-minute listening session

1. Start with [After hours](../out/showcase/quintet.wav). The kit, P-Bass, tine piano, classical guitar and tenor sax share four bars at 104 BPM. Switch from ensemble to a player during playback. Listen for the sax breathing between phrases, the guitar notes overlapping and the kick lining up with the bass. [Five-track MIDI](../out/showcase/quintet.mid)
2. Open the [stage preview](../out/showcase/stage.html) and move the tenor toward either side wall. Solo it and raise the reflection level. Each instrument is a mono fold-down of its stereo phrase. The browser computes the distance, level, left/right position and propagation time for direct sound plus six mirrored sources in a 10 × 10 × 4 m room. This is a separate study for a possible Moan interface. It omits late decay, diffraction, directional radiation and listener rotation. The stereo mix in the main player is separate.
3. Try the [didgeridoo](../out/showcase/index.html#didgeridoo), [Borealis flute](../out/showcase/index.html#variflute), [harmonica](../out/showcase/index.html#harmonica) and [erhu](../out/showcase/index.html#erhu). Each file has four bars plus release. The [call comparison](../out/call-pass/listen/index.html) also includes player recordings. The main desk contains original performances rendered from MIDI events. Family arrangements reuse musical ideas to help compare different timbres.
4. In [The Last Tram](../../Moan/out/showcase/index.html), switch between eight SYMP parts over eight bars at 100 BPM. Listen to the timing of the bowed strings, the soft replies of the reeds and the low chords. [Eight-track MIDI](../../Moan/out/showcase/tram.mid)
5. Compare the same [PMS guitar and sax through VRIL](../../vril/out/studio-pass/phrases/index.html) dry, with a compressor and plate, and with stereo motion and a repeating delay. Listen through the final three seconds of effects tail.

Audition gains are set per file with a peak cap. The downloads preserve MIDI notes, bends, tempo and controllers. Instrument settings, playback gain, stage placement and room effects are separate. In particular the Yidaki demo uses Recorded character 1, steady breathing and Falsetto pitch 0.5.

## Native Moan changes

[Routing source](../../Moan/crates/moan-studio/src/pms_routing.rs) · [Inspector](../../Moan/crates/moan-studio/src/inspector.rs) · [Mixer staging](../../Moan/crates/moan-studio/src/hosted_plugins.rs)

The MIDI importer recognizes exact PMS names, common instrument descriptions, supported General MIDI programs, drum channel 10, and explicit SYMP instrument IDs. It can restore a PMS choice after a track rename. A previously unassigned project track with notes can use the same mapping. Tracks with an existing instrument or external destination keep it. Unrecognized parts retain the existing fallback. Only the initial program is used. The current mapping targets the tested 100-program PMS Suite. The scanned CLAP catalog must contain PMS when routing occurs. The SYMP parts use Moan's internal catalog.

When VRIL is available and the strip has a free slot, a new PMS assignment gets a separate bypassed insert. Its process stays unloaded until first enabled. It starts in Insert Only mode on the tested VRIL build so a clean piano does not acquire guitar speaker coloration. Each track's chain can then be edited separately. A saved project preserves a deliberately removed insert. In an instrument track's inspector, open Hosted Instrument → PMS instruments to choose a family and program.

Local bundles are [PMS](../out/studio-pass/PMS.clap) and [VRIL](../../vril/out/studio-pass/VRIL.clap). No installed copy was replaced. This is development code and local audition material. A production Moan app distribution and a native version of the stage remain open.

## What passed

- PMS played all 100 individual phrases plus the ensemble in Chromium. Each stereo file had energy in all four bars and its note-on count matched the MIDI export. The stage test exercised five synchronized streams, drag, solo, reset and stop. All 156 PMS library tests passed.
- Moan passed 98 focused regression tests plus separate local routing and aftertouch checks. The routing fixture scanned both real bundles, checked 100 program labels, imported and reopened the five-track arrangement, rendered notes on each restored track, checked independent VRIL activation and loaded all eight SYMP IDs. This exercised the host code in-process. The full application and out-of-process plug-in lifecycle still need a live session test.
- VRIL passed 105 library, 43 integration and five CLAP tests. The [engineering comparison](../../vril/docs/STUDIO_PARITY.md) includes equipment manuals, dynamics measurements and limitations. The [FX Collection 3 matrix](measurements/fx3.md) is the earlier 26-title inventory. The newer strip adds processing to that baseline.
- [SYMP's new designs and tests](measurements/symp-showcase.md) bring the catalog to 82 instruments and 13 effects. The [33-entry V9 matrix](measurements/v9.md) distinguishes 19 family models, 12 related designs and two host functions. Commercial equivalence remains unverified for both SYMP and VRIL.

## What remains

[Matched-note results](measurements/phrase-fit.md) · [All comparisons](measurements/phrase-notes.csv) · [By program](measurements/phrase-programs.csv)

651 of 900 matched note comparisons are below 0.02. Of 63 programs with matched notes, 42 average below 0.02 and 22 pass every matched comparison. The other 37 programs need stronger references. The metric compares normalized energy in 48 frequency bands and uses calibration recordings including historical holdouts. It cannot establish a convincing performance on its own. Harpsichord and timpani now have lower output levels. Loud timpani may still reach the safety ceiling.

For the next validation pass, prioritize the 74 historical and 49 mallet misses, confirm the octave labels on xylophone, glockenspiel and erhu, and collect independent multibar takes with synchronized controllers. Keep the current scores until the pitch and articulation of the new captures are verified. For SYMP and VRIL, use identical control sweeps and dry inputs against named units, matched levels, repeatable blind comparisons, automation, latency, recall and CPU tests before claiming an advantage.

## Rebuild the local PMS showcase

Run from the PMS root. The player uses the existing SVG instrument artwork and expects the sibling Moan and VRIL project folders for cross-links.

```sh
cargo build --release --bin pms_bench
uv run --with mido --with numpy python tools/bench/showcase.py target/release/pms_bench
```

To run the local routing fixture after building the two CLAP bundles and both MIDI scores, run from Moan.

```sh
export PMS_CLAP_PATH="$PWD/../pms-education/out/studio-pass/PMS.clap"
export VRIL_CLAP_PATH="$PWD/../vril/out/studio-pass/VRIL.clap"
export SHOWCASE_MIDI="$PWD/../pms-education/out/showcase/quintet.mid"
export SYMP_MIDI="$PWD/out/showcase/tram.mid"
RUST_MIN_STACK=33554432 cargo test --offline -p moan-studio --bin moan pms_routing -- --include-ignored
```

# World plucked strings and field recordings

December 13, 2026 · [Engine](../../src/world_plucked.rs) · [Source selection](../../tools/bench/field_fit.py) · [Distance definition](../VOICE_PASS.md#how-to-read-002)

Nine field excerpts guided changes to five models. The steel-string G pluck is under 0.02. The other eight comparisons still exceed the threshold.

| Recording | Previous | Revised |
|---|---:|---:|
| Steel guitar G | .37092 | .01533 |
| Steel guitar low E | .35574 | .03778 |
| Twelve-string E-flat | .23143 | .16639 |
| Mandolin tremolo | .44661 | .04659 |
| Mandolin G chord | .15298 | .10946 |
| Oud A2 | .16755 | .13711 |
| Oud G2 | .48594 | .34447 |
| Oud C3 | .49121 | .30080 |
| Guzheng single note | .69912 | .17552 |

The first pass swept pluck position and pick hardness, then fitted the three existing body resonance filters against the difference between each model and its recordings. I kept the same response for every note and velocity of an instrument. The guzheng retained its excitation settings and gained a paired upper resonance near 650–700 Hz. The steel guitar benefited from a stronger low mode and a dip between the lower and upper body resonances. The steel measurements use the final body resonance setting of 0.62. The guzheng numbers include the collection's simultaneous output processing changes.

For each field comparison the renderer uses seed 2026, velocity 90, onset at 20 ms and note-off at 900 ms. Measure the first active second after the 3% peak threshold using the 48-band stereo power distance. The tremolo comparison uses MIDI 71. The chord comparison uses 62, 67, 71 and 79. The three oud recordings use 45, 43 and 48. These are approximate comparisons. The field performances lack synchronized MIDI and were also used for calibration. More recordings across pitches, dynamics and playing styles are needed to check generalization.

Seven family tests passed, including tuning across sample rates, decay, and wear and expression behavior. Run them with `cargo test --release --lib world_plucked::tests`.

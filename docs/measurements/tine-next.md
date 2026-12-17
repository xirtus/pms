# Tine electric piano and the MkIII grid

The [electric voice](../../src/piano.rs) now generates a velocity-dependent pickup spectrum from the phase and displacement of the sounding tine. Eight components follow continuous bends and tuning, with high partials fading near Nyquist. The model interpolates between register measurements. It retains the original hammer transient, mechanical noise, dampers and pickup controls. The Wurlitzer voice is unchanged.

**Seven of ten calibration notes scored below 0.02**, up from zero. Mean first-second distance fell from 0.30643 to 0.02126. The lowest octaves and the hardest C4 strike still need work. The same ten captures informed tuning and measurement. They cannot establish performance on other notes.

| Note | Velocity | Before | Revised |
|---|---:|---:|---:|
| C2 | 90 | .66948 | .06894 |
| C3 | 90 | .52569 | .03590 |
| G3 | 90 | .29649 | .01201 |
| C4 | 90 | .16248 | .01022 |
| G4 | 90 | .13717 | .00693 |
| C5 | 90 | .14868 | .01119 |
| C6 | 90 | .31127 | .01065 |
| C4 | 30 | .10121 | .00209 |
| C4 | 75 | .21775 | .01297 |
| C4 | 122 | .49411 | .04171 |

Mean absolute [decay error](../../tools/bench/tine_decay.py) fell from 1.109 to 0.721 dB at 200 ms, from 0.978 to 0.793 dB at 500 ms, from 1.583 to 0.853 dB at 800 ms and from 2.406 to 0.942 dB at 1.1 seconds.

The measurements use the first ten local MkIII files and the two-second render schedule in the decay script, with note onset at 100 ms, note release at 1.8 seconds and seed 2026. For [tone distance](../../tools/bench/tone_distance.py) each clip starts at 3% of its peak and runs one second. This gives a slightly different C4 result from the collection excerpt, whose release begins at 900 ms.

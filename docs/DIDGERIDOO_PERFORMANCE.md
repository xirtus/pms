# Playing the didgeridoo by hand: MIDI keys, controllers, OSC, and the six reference recordings

[Open Air showcase and original timing](../out/didge-review/index.html) · [Phrase test results](OPEN_AIR.md) · [Compare the six calls by ear](../out/call-pass/listen/index.html) · [Measurements and exact playback settings](CALL_AND_PARITY.md)

The three didgeridoos (`didgeridoo` Yidaki, `mago_didgeridoo`, `acid_didgeridoo`) split the keyboard in two:

- **Below C4 (MIDI 0–59): the drone.** Hold a key and the lips buzz the tube at that note. Legato between keys slides (Portamento, CC 5).
- **C4 and up (MIDI 60–93): performance keys.** One-shot mouth gestures and the falsetto animal calls measured from the reference players, played over the drone. Velocity sets how strong. If no drone key is held, a performance key starts the instrument's home drone (Yidaki C#2, Mago E2, Acid C2) and stops it when you let go.

## Bass drone

[Listen to the updated drone](../out/didge-review/index.html) and choose **Yips** or **Whistle**. Enable **Bass only** and switch among Musician, Previous and PMS. The monitor rolls off between 215 and 260 Hz. The normal mix and all scores use full-range audio.

Use CC40 for the drone fundamental, CC41 for its octave, CC42 for the third harmonic and CC43 for the fifth harmonic. The center values 63 and 64 are neutral. The extremes give −15 and +15 dB of adjustment around each moving harmonic. The controls track drone pitch and bend. CC13 still moves the call independently. The controls adjust the live bore before the call takes over. The measured call layer retains its own harmonic balance.

To play the second half of Open Air, move from drone key 37 to 42 and set CC40 to 70, CC41 to 121 and CC42 to 38. Use the default fifth harmonic. For a subtler version, move CC41 toward 64. Reduce output volume if the combined boosts overload a hot mix.

## Connected calls

Hold a cycling whistle, yip, squeal or whoop until just before the next strike to continue the mouth movement between attacks. Release early for the short one-shot. The final take in each cycle returns to the underlying drone. The long warble and chirps retain their original duration. A new strike interrupts the previous gesture. For a worked example load the [whistle sequence](../out/didge-review/whistle.mid) on a fresh Yidaki instance.

## Performance keys

| Key | MIDI | Plays | | Key | MIDI | Plays |
|---|---|---|---|---|---|---|
| C4 | 60 | tongue accent | | C5 | 72 | **warble** (the next take each press) |
| C#4 | 61 | double tongue | | C#5 | 73 | warble, a random take |
| D4 | 62 | "wa" | | D5 | 74 | **whistle** |
| D#4 | 63 | huff | | D#5 | 75 | whistle, random take |
| E4 | 64 | "ee" | | E5 | 76 | **yips** |
| F4 | 65 | "oo" | | F5 | 77 | **squeal** |
| F#4 | 66 | circular-breath sniff | | F#5 | 78 | squeal, random take |
| G4 | 67 | "ah" | | G5 | 79 | **kookaburra chirps** |
| G#4 | 68 | voice hum | | G#5 | 80 | chirps, random take |
| A4 | 69 | throat growl | | A5 | 81 | **dingo whoops** |
| A#4 | 70 | scoop | | A#5 | 82 | whoops, random take |
| B4 | 71 | toot (lips jump to the horn note) | | | | |

C6 (84) plays the **whole warble of reference 1 as recorded** (the measured call layer, over the live drone). D6 86, E6 88, F6 89, G6 91 and A6 93 play the fullest take of whistle, yips, squeal, chirps and whoops.

The keys resynthesize frequency and amplitude tracks measured from six recordings. The high voice follows **Falsetto pitch (CC 13)**: 0.5 is the pitch the player sang, 0 and 1 are 0.6 octave down and up.

## Controllers (MIDI CC)

| CC | Control | CC | Control |
|---|---|---|---|
| 11 | Breath pressure | 2 | Breath (pressure, also channel aftertouch) |
| 1 | Diaphragm pulse depth | 76 | Pulse rate |
| 86 | Rhythm pattern (22 patterns, 0 = steady) | 87 / 88 | Rhythm tempo / strength |
| 73 | Attack and accent | 5 | Slide time between drones |
| 80 | Toot | 12 / 13 | Falsetto amount / falsetto and call pitch |
| 14 / 15 / 17 | Lip tension / firmness / looseness | 18 / 19 | Lip air noise / tongue trill |
| 20 / 21 | Voice / voice pitch | 22 | Growl |
| 23 / 24 / 25 / 26 | Jaw / tongue / tract coupling / cheeks | 27–31, 9, 3 | Bore: taper, flare, bell, roughness, wall, mouthpiece, waist |
| 85 | Inhale noise | 89 | Humanize |
| 91 / 90 | Room / room size | 92 | Recorded character (0 dry, 0.5 field recording, 1 phone call sessions) |
| 7 | Volume | | |

MPE timbre (CC 74 per note) moves the jaw.

## OSC

Run the studio through its server and OSC goes straight into the page:

```bash
python3 tools/pms_studio_server.py --port 8765 --osc-port 9000              # this computer only
python3 tools/pms_studio_server.py --port 8765 --osc-port 9000 --osc-host 0.0.0.0   # a phone or tablet on your network
```

| Address | Arguments | Does |
|---|---|---|
| `/pms/instrument` | s id | load an instrument (`didgeridoo`, `mago_didgeridoo`, …) |
| `/pms/note` | i note, [f vel 0–1 or i 0–127] | note on (vel 0 = off) |
| `/pms/noteoff` | i note | note off |
| `/pms/cc` | i cc, f 0–1 or i 0–127 | controller |
| `/pms/bend` | f −1…1 | pitch bend |
| `/pms/midi` | i status, i data1, [i data2] | any raw MIDI message |
| `/pms/param/<id>` | f 0–1 | any control by id, e.g. `/pms/param/falsetto_pitch 0.5` |
| `/pms/didge/drone` | i note, [f vel] | start the drone |
| `/pms/didge/drone/off` | i note | stop it |
| `/pms/didge/call/<name>` | [f vel], [f hold seconds = 3.2] | `warble`, `whistle`, `yips`, `squeal`, `chirps`, `whoops` |
| `/pms/didge/ref/<name>` | [f vel], [f hold = 6] | the fullest take; `ref/warble` is reference 1 whole |
| `/pms/didge/gesture/<name>` | [f vel], [f hold = 0.3] | `accent`, `double`, `wa`, `huff`, `ee`, `oo`, `sniff`, `ah`, `hum`, `growl`, `scoop`, `toot` |
| `/pms/didge/pattern` | i 0–21 | rhythm pattern |
| `/pms/didge/match` | — | the "Match recordings" setup below |

In the studio the same calls and gestures are pads under the didgeridoo (hold a pad as long as the call lasts).

## Duplicating the six reference recordings

1. Load **Yidaki Didgeridoo**, press **Match recordings** (or send `/pms/didge/match`): phone-recording character (Recorded = 1), steady breath so no calls start by themselves, falsetto pitch at the players' own pitch.
2. Fine-tune +24 cents: the players' tubes sit between keys. Set A4 = 446.2 Hz where your host or the studio offers a tuning setting, or hold pitch bend at +0.24 semitone (with the default ±2 range, 14-bit bend 9175, or `/pms/bend 0.12`).
3. Hold the drone and play the call:

| Reference | Drone | Call | Keys |
|---|---|---|---|
| 1 `didgeridoo.mp3` | C#2 (37) | warble | hold C#2, then C6 for the whole recorded call, or C5 for its halves |
| 2 | F#2 (42) | whistle | hold F#2, D5 (or D6 for the fullest take) |
| 3 | F#2 | yips | F#2, E5 repeatedly |
| 4 | F#2 | squeal | F#2, F5 |
| 5 | F#2 | kookaburra chirps | F#2, G5 |
| 6 | F#2 | dingo whoops | F#2, A5 |

Velocity around 90–100 matches the players' level over the drone; Breath (CC 2 / 11) shapes the drone under them.

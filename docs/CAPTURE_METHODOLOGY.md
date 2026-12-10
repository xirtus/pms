# Clean-Room Black-Box Capture Methodology (`pms-education`)

This document defines the mandatory reference-capture standard for **all** SWAM / physical-modeling instrument families in `pms-education` (Strings, Woodwinds, Brass, and future instruments).

## Mandatory Capture Rules
1. **Bit-Exact CoreAudio HAL Recorder Only:**
   - **ALWAYS** capture via `tools/rec_blackhole.swift` (compiled to `/tmp/rec_blackhole`, 48 kHz 16-bit PCM stereo using a real-time CoreAudio HAL IOProc).
   - **NEVER** use `ffmpeg -f avfoundation` for live BlackHole capture (it drops CoreAudio packets every ~64–75 ms, creating audible clicks and fake ~13.7 Hz AM artifacts).
2. **Full Release & Room Tail Padding (No Clipped Endings):**
   - **ALWAYS** keep recording for **at least `+1.3 s` after the final Note Off** so the complete note release, lip/bow/jet decay, and hall reverb tail finish naturally.
3. **Automatic 0-Click Quality Gate:**
   - Every captured WAV must be verified by script before any acoustic analysis or fitting:
     - `clicks == 0` (zero sample discontinuities `> 25× mean |Δx|`)
     - `mid_audio_zero_dropouts == 0`
     - `peak > -45 dBFS` and `< -0.5 dBFS`
     - Tail ends cleanly (`last 100 ms RMS < -55 dBFS`)
4. **Complete Feature Extraction Matrix (Every Instrument Family):**
   Record isolated + combined sweeps for every expressive control and play mode:
   - **Pitch Grid** across the full playable range (lowest note to highest altissimo)
   - **Expression / Dynamics** (`pp`, `mp`, `mf`, `ff`, plus continuous swell & diminuendo)
   - **Velocity** (soft vs. hard attack transients)
   - **Vibrato** (rate & depth sweep)
   - **Pitch Bend** (full down/up range)
   - **Articulations & Transitions:** Legato, Staccato (keyswitches), Portamento/Glissando, Valve/Lip Slurs, Harmonics, Tremolo/Flutter Tongue, Growl
   - **Timbre & Mechanical Controls:** Breath Noise, Bow/Lip Pressure & Position, Mutes & Hand-Mute/Wah, Pipe Model / Pipe Gesture / Pipe Selection / Half-Valve, Alternate Fingering, Unison Anti-Phasing, Sordino / Bow Lift / Pizzicato
   - **Full Expressive Phrase** combining dynamics, vibrato, legato/staccato, and FX with a full natural release tail.

## Backlog Note: Earlier Captures to Re-Record on Polish Pass
Earlier reference captures recorded before we switched to `tools/rec_blackhole.swift` (using `ffmpeg -f avfoundation`) may contain buffer-drop clicks or shortened tails:
- `ref/violin/`, `ref/viola/`, `ref/cello/`, `ref/bass/`
- `ref/variflute/`
- Initial `ref/trumpet/{bb,c,piccolo,flugelhorn}/`

Whenever we revisit those families for a final parity polish before SYMP integration, re-capture them with `tools/rec_blackhole.swift` + full `≥ 1.3 s` release tails following the checklist above.

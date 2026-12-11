# Didgeridoo Acoustic Reference Sources (Public Domain / CC0)

All reference audio files in this directory are verified Public Domain / CC0 recordings downloaded from the Internet Archive for acoustic spectral analysis and physical-modeling calibration.

## Sources

1. **1.72m Eucalyptus Yidaki (`yidaki_172m_a.wav`, `yidaki_172m_b.wav`)**
   - Source: Internet Archive — `esporas-yidaki-distorcion-2` ("Fragmentos de yidaki 1.72m")
   - URLs:
     - `https://archive.org/download/esporas-yidaki-distorcion-2/espora-yidaki-distorcion-1.mp3`
     - `https://archive.org/download/esporas-yidaki-distorcion-2/esporas-yidaki-distorcion-2.mp3`
   - License: Creative Commons Public Domain Mark 1.0 (`https://creativecommons.org/publicdomain/mark/1.0/`)
   - Measurements (`studio_eq.py`):
     - Fundamental: `f0 ≈ 50.5 Hz` (G#1)
     - Harmonic profile (`H1..H8` rel H1): `[0.0, -18.7, +6.8, -17.7, -7.1, -20.7, -12.5, -30.7] dB` — classic closed-open cylindrical/gently-tapered yidaki odd-harmonic dominance (`H3`, `H5`, `H7`).
     - Studio EQ: Sub `-8.9 dB`, Warmth `-1.2 dB`, Mud/LowMid `-10.7 dB`, Body/Mid `-16.6 dB`, Presence `-24.3 dB`, Brilliance `-39.5 dB`, Air `-40.7 dB`.

2. **Solo Drone & Rhythmic Didgeridoo (`yogis_trip_drone.wav`, `yogis_trip_rhythm.wav`)**
   - Source: Internet Archive — `musician` (`yogis_trip.ogg`, excerpts `0:10–0:22` and `0:45–0:57`)
   - URL: `https://archive.org/download/musician/yogis_trip.ogg`
   - License: Creative Commons Public Domain (`http://creativecommons.org/licenses/publicdomain/`)
   - Measurements (`studio_eq.py`):
     - Fundamental: `f0 ≈ 78.5–79.5 Hz` (D#2/E2)
     - Harmonic profile (`H1..H8` rel H1): `[0.0, +1.4, -7.9, -13.4, -14.6, -5.5, -2.9, -11.4] dB` (strong H1/H2 + boosted H6/H7 around 470–558 Hz formant!).
     - Studio EQ: Sub `-43.8 dB`, Warmth `-3.7 dB`, Mud/LowMid `-6.2 dB`, Body/Mid `-5.2 dB`, Presence `-15.4 dB`, Brilliance `-36.4 dB`, Air `-45.6 dB`.
     - Prominent formant peaks: `472 Hz`, `558 Hz`, `865 Hz`, `3065 Hz`.

3. **Dual Flared Didgeridoo Drone (`rob_jouke_drone.wav`)**
   - Source: Internet Archive — `didgeridoorelax` (`Rob_and_Jouke.ogg`, excerpt `0:15–0:27`)
   - URL: `https://archive.org/download/didgeridoorelax/Rob_and_Jouke.ogg`
   - License: Creative Commons Public Domain (`http://creativecommons.org/licenses/publicdomain/`)
   - Measurements (`studio_eq.py`):
     - Fundamental: `f0 ≈ 79.5 Hz`
     - Harmonic profile (`H1..H8` rel H1): `[0.0, +8.9, +13.6, -0.9, -1.5, -2.2, +1.3, -4.6] dB` — flared bell radiation (+6 dB/oct below ~1 kHz) strongly lifts H2/H3 relative to H1.
     - Studio EQ: Sub `-40.6 dB`, Warmth `-9.0 dB`, Mud/LowMid `-2.6 dB`, Body/Mid `-6.4 dB`, Presence `-10.2 dB`, Brilliance `-29.0 dB`, Air `-44.9 dB`.

## Composite Onboarding Profile (`studio_eq.py onboard`)
- **Studio EQ:** Sub `-40.5 dB`, Warmth `-3.7 dB`, Mud/LowMid `-5.7 dB`, Body/Mid `-6.4 dB`, Presence `-18.6 dB`, Brilliance `-36.4 dB`, Air `-44.9 dB`.
- **Key Acoustic Takeaways for `src/didgeridoo.rs`:**
  - `bore_taper` continuously morphs between a gently-tapered yidaki (odd-harmonic closed-open reflection, strong H1/H3/H5) and a flared conical didgeridoo (balanced even+odd harmonics, strong H2/H3, lower overblow horn mode around +15 semitones / 2.38×f0).
  - Bell radiation filter acts as a gentle high-shelf/highpass tilt boosting 150–1200 Hz relative to sub-70 Hz while wood wall damping rolls off steeply above 3.5 kHz (`Brilliance ≈ -35 dB`, `Air ≈ -45 dB`).
  - Vocal tract formants (`F1/F2/F3`) shape the 250–3200 Hz band dramatically (`Body/Mid` and `Presence`) via inverse-impedance notching + resonant formant emphasis.

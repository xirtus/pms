# University of Iowa Electronic Music Studios (MIS) Anechoic Reference Solos

Curated anechoic chamber single-note WAVs extracted from **University of Iowa Musical Instrument Samples (MIS)** (`https://theremin.music.uiowa.edu/MIS.html`), resampled from native `44100 Hz` 16-bit mono AIFF to `48000 Hz` 16-bit standard Microsoft PCM WAV via macOS `afconvert --no-filler -f WAVE -d LEI16@48000 --src-quality 127` with zero normalization, filtering, or dynamic scaling applied.

## License & Provenance
- **Source Library:** University of Iowa Electronic Music Studios — Musical Instrument Samples (MIS), created by Lawrence Fritts (Professor of Composition & Director of EMS, University of Iowa)
- **Main Page:** `https://theremin.music.uiowa.edu/MIS.html`
- **License / Terms:** **Public Domain / Unrestricted** — per `MIS.html`: *"Since 1997, these recordings have been freely available on this website and may be downloaded and used for any projects, without restrictions."*
- **Recording Environment:** Anechoic chamber (30'x30'x30' isolated spring-mounted vault, 36" wedges down to 60 Hz) at the Wendell Johnson Speech and Hearing Center, University of Iowa.
- **Microphone & Dynamic Integrity:** Single Neumann KM 84 cardioid condenser microphone at 16-bit / 44.1 kHz mono (pre-2012 dataset). Input gain was held fixed across `pp`, `mf`, and `ff` takes so true dynamic level and spectral bloom are preserved (unlike the post-2012 `MIS-Pitches-2012` edits, which only include normalized, denoised, mid-side widened `ff` takes).

## Curated Files (16 WAVs, 6.79 MiB / 7,123,904 bytes)

### `trumpet/` — Bb Trumpet (4 files)
| File | Pitch & Dynamics | Format | Duration | Peak / RMS | Source Slice | Source URL |
|---|---|---|---|---|---|---|
| `trumpet/Trumpet_vib_A4_pp.wav` | A4 (MIDI 69), pp, vibrato (`f0=440.0 Hz`, `+0c`) | 48000 Hz, 16-bit, 1ch PCM | 5.340s | -15.3 / -25.6 dBFS | `[83.90s–89.24s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Brass/Bbtrumpet/Trumpet.vib.pp.C4B4.aiff` |
| `trumpet/Trumpet_vib_A4_mf.wav` | A4 (MIDI 69), mf, vibrato (`f0=437.5 Hz`, `-10c`) | 48000 Hz, 16-bit, 1ch PCM | 5.100s | -8.6 / -19.0 dBFS | `[83.68s–88.78s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Brass/Bbtrumpet/Trumpet.vib.mf.C4B4.aiff` |
| `trumpet/Trumpet_vib_A4_ff.wav` | A4 (MIDI 69), ff, vibrato (`f0=442.5 Hz`, `+10c`) | 48000 Hz, 16-bit, 1ch PCM | 4.880s | -6.0 / -17.4 dBFS | `[85.38s–90.26s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Brass/Bbtrumpet/Trumpet.vib.ff.C4B4.aiff` |
| `trumpet/Trumpet_vib_G4_mf.wav` | G4 (MIDI 67), mf, vibrato (`f0=389.7 Hz`, `-10c`) | 48000 Hz, 16-bit, 1ch PCM | 5.620s | -10.6 / -20.8 dBFS | `[65.86s–71.48s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Brass/Bbtrumpet/Trumpet.vib.mf.C4B4.aiff` |

### `violin/` — Violin (4 files)
| File | Pitch & Dynamics | Format | Duration | Peak / RMS | Source Slice | Source URL |
|---|---|---|---|---|---|---|
| `violin/Violin_arco_D4_pp.wav` | D4 (MIDI 62), pp, arco sul D (`f0=292.0 Hz`, `-10c`) | 48000 Hz, 16-bit, 1ch PCM | 5.620s | -35.1 / -43.0 dBFS | `[1.92s–7.54s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Strings/violin/Violin.arco.pp.sulD.D4Bb4.aiff` |
| `violin/Violin_arco_D4_mf.wav` | D4 (MIDI 62), mf, arco sul D (`f0=291.1 Hz`, `-15c`) | 48000 Hz, 16-bit, 1ch PCM | 5.860s | -26.6 / -34.7 dBFS | `[2.12s–7.98s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Strings/violin/Violin.arco.mf.sulD.D4A4.aiff` |
| `violin/Violin_arco_D4_ff.wav` | D4 (MIDI 62), ff, arco sul D (`f0=292.0 Hz`, `-10c`) | 48000 Hz, 16-bit, 1ch PCM | 7.420s | -17.9 / -27.6 dBFS | `[1.78s–9.20s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Strings/violin/Violin.arco.ff.sulD.D4B4.aiff` |
| `violin/Violin_arco_A4_mf.wav` | A4 (MIDI 69), mf, arco sul D (`f0=436.2 Hz`, `-15c`) | 48000 Hz, 16-bit, 1ch PCM | 5.020s | -24.8 / -33.5 dBFS | `[89.16s–94.18s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Strings/violin/Violin.arco.mf.sulD.D4A4.aiff` |

### `alto_sax/` — Eb Alto Saxophone (4 files)
| File | Pitch & Dynamics | Format | Duration | Peak / RMS | Source Slice | Source URL |
|---|---|---|---|---|---|---|
| `alto_sax/AltoSax_vib_A4_pp.wav` | A4 (MIDI 69 concert), pp, vibrato (`f0=445.1 Hz`, `+20c`) | 48000 Hz, 16-bit, 1ch PCM | 4.180s | -15.7 / -22.5 dBFS | `[52.10s–56.28s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Woodwinds/altosaxophone/AltoSax.Vib.pp.C4B4.aiff` |
| `alto_sax/AltoSax_vib_A4_mf.wav` | A4 (MIDI 69 concert), mf, vibrato (`f0=445.1 Hz`, `+20c`) | 48000 Hz, 16-bit, 1ch PCM | 4.360s | -8.3 / -16.2 dBFS | `[49.40s–53.76s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Woodwinds/altosaxophone/AltoSax.Vib.mf.C4B4.aiff` |
| `alto_sax/AltoSax_vib_A4_ff.wav` | A4 (MIDI 69 concert), ff, vibrato (`f0=441.3 Hz`, `+5c`) | 48000 Hz, 16-bit, 1ch PCM | 4.660s | -3.9 / -13.8 dBFS | `[51.36s–56.02s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Woodwinds/altosaxophone/AltoSax.Vib.ff.C4B4.aiff` |
| `alto_sax/AltoSax_vib_G4_mf.wav` | G4 (MIDI 67 concert), mf, vibrato (`f0=396.5 Hz`, `+20c`) | 48000 Hz, 16-bit, 1ch PCM | 4.320s | -10.3 / -18.6 dBFS | `[38.88s–43.20s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Woodwinds/altosaxophone/AltoSax.Vib.mf.C4B4.aiff` |

### `flute/` — Flute (4 files)
| File | Pitch & Dynamics | Format | Duration | Peak / RMS | Source Slice | Source URL |
|---|---|---|---|---|---|---|
| `flute/Flute_vib_A4_pp.wav` | A4 (MIDI 69), pp, vibrato (`f0=441.3 Hz`, `+5c`) | 48000 Hz, 16-bit, 1ch PCM | 3.320s | -28.9 / -38.7 dBFS | `[31.82s–35.14s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Woodwinds/flute/Flute.vib.pp.B3B4.aiff` |
| `flute/Flute_vib_A4_mf.wav` | A4 (MIDI 69), mf, vibrato (`f0=442.5 Hz`, `+10c`) | 48000 Hz, 16-bit, 1ch PCM | 2.820s | -18.9 / -27.8 dBFS | `[33.70s–36.52s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Woodwinds/flute/Flute.vib.mf.B3B4.aiff` |
| `flute/Flute_vib_A4_ff.wav` | A4 (MIDI 69), ff, vibrato (`f0=442.5 Hz`, `+10c`) | 48000 Hz, 16-bit, 1ch PCM | 2.820s | -13.7 / -26.9 dBFS | `[28.70s–31.52s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Woodwinds/flute/Flute.vib.ff.B3B4.aiff` |
| `flute/Flute_vib_G4_mf.wav` | G4 (MIDI 67), mf, vibrato (`f0=392.0 Hz`, `+0c`) | 48000 Hz, 16-bit, 1ch PCM | 2.860s | -22.6 / -32.1 dBFS | `[27.24s–30.10s]` | `https://theremin.music.uiowa.edu/sound%20files/MIS/Woodwinds/flute/Flute.vib.mf.B3B4.aiff` |

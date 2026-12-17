# Continuous Unaccompanied Solo CC0 / Public Domain Reference Audio

Curated continuous unaccompanied solo acoustic instrument excerpts in `/Users/xmacbookm5/Projects/pms-education/ref/cc0_solos/continuous/<instrument>/`.
Every track was verified by listening (`read_file` audio audit), license inspection via upstream API/HTML metadata (strictly **CC0 1.0** or **Public Domain**; zero CC-BY or restricted works), `ffprobe` validation, and `tools/bench/non_note_isolate.py isolate` execution.

All delivered files are 48,000 Hz 16-bit signed little-endian PCM WAV (`pcm_s16le`) normalized to 41–45 s excerpts for fast analysis.

## Track Inventory

| Instrument | Local File | Duration | Format | License |
|---|---|---|---|---|
| `violin` | `violin/bach_partita2_allemande_u87.wav` | 45.000000 s | 48 kHz mono `pcm_s16le` | CC0 1.0 Universal |
| `cello` | `cello/bach_suite1_bwv1007_prelude.wav` | 45.000000 s | 48 kHz stereo `pcm_s16le` | CC0 1.0 (`cc-zero`) |
| `flute` | `flute/taffanel_gaubert_ex05.wav` | 45.000000 s | 48 kHz stereo `pcm_s16le` | CC0 1.0 Universal |
| `flute` | `flute/taffanel_gaubert_ex25.wav` | 41.000000 s | 48 kHz stereo `pcm_s16le` | CC0 1.0 Universal |
| `trumpet` | `trumpet/usaf_taps_solo.wav` | 45.000000 s | 48 kHz stereo `pcm_s16le` | Public Domain (`PD-USGov-Military-Air Force`) |
| `sax` | `sax/sax_solo_dry.wav` | 45.000000 s | 48 kHz mono `pcm_s16le` | CC0 1.0 Universal |

## Detailed Provenance & Verification

### 1. Violin — `violin/bach_partita2_allemande_u87.wav`
- **Title:** Bach Partita 2 - Allemanda - 18-04-2013
- **Notes:** Dry studio close-mic (Neumann U87) recording in the MAT Listening Room, QMUL, London, UK.
- **Page URL:** `https://archive.org/details/BachAllemanda_18042013`
- **Direct Download URL:** `https://archive.org/download/BachAllemanda_18042013/Raw%20Tracks/U8704.aiff`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `pcm_s24be`, 48,000 Hz, mono, 180.000000 s (25,920,054 bytes)
- **Conversion:** `ffmpeg -y -v error -vn -t 45 -i U8704.aiff -ar 48000 -c:a pcm_s16le bach_partita2_allemande_u87.wav`
- **Delivered Size / SHA-256:** 4,320,078 bytes / `5a0477dbd0d217f471f7950023652ac08b9826826aa72ade24c979482fb81112`
- **`non_note_isolate.py`:** `voiced=98.6%`, `transition_count=140`, `residual_to_harmonic_db=-14.28 dB`, `median_glide_ms=5.65 ms`

### 2. Cello — `cello/bach_suite1_bwv1007_prelude.wav`
- **Title:** Bach Cello Suite 1 Prelude (BWV 1007) Played by Chris
- **Performer / Uploader:** `Fopseh` (Wikimedia Commons, 2024-12-21)
- **Page URL:** `https://commons.wikimedia.org/wiki/File:Bach_Cello_Suite_1_Prelude_(BWV_1007)_Played_by_Chris.ogg`
- **Direct Download URL:** `https://upload.wikimedia.org/wikipedia/commons/a/a7/Bach_Cello_Suite_1_Prelude_%28BWV_1007%29_Played_by_Chris.ogg`
- **License:** CC0 1.0 (`{{self|cc-zero}}`, `http://creativecommons.org/publicdomain/zero/1.0/deed.en`)
- **Raw Source:** `vorbis`, 48,000 Hz, stereo, 154.712604 s (8,025,732 bytes)
- **Conversion:** `ffmpeg -y -v error -vn -t 45 -i cello_chris_bwv1007.ogg -ar 48000 -c:a pcm_s16le bach_suite1_bwv1007_prelude.wav`
- **Delivered Size / SHA-256:** 8,640,078 bytes / `4db60db65113d6eeeb5848f068b9cc9ed50ab858a0d1fb2aeba443713a1d948e`
- **`non_note_isolate.py`:** `voiced=95.8%`, `transition_count=214`, `residual_to_harmonic_db=-9.07 dB`, `median_glide_ms=10.38 ms`

### 3. Flute (Sustained Cantabile) — `flute/taffanel_gaubert_ex05.wav`
- **Title:** Ejercicio 5 TG.wav (Taffanel & Gaubert Exercise 5)
- **Uploader:** `paolacruz84` (Freesound ID `636037`)
- **Page URL:** `https://freesound.org/people/paolacruz84/sounds/636037/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/636/636037_13992793-hq.ogg`
- **License:** Creative Commons 0 / CC0 1.0 (`https://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, stereo, 67.500000 s (1,023,421 bytes)
- **Conversion:** `ffmpeg -y -v error -vn -t 45 -i 636037_13992793-hq.ogg -ar 48000 -c:a pcm_s16le taffanel_gaubert_ex05.wav`
- **Delivered Size / SHA-256:** 8,640,078 bytes / `5fbc1bf916b3d2218b28d2183a6a090b4adc4515e7ca7db42678379ec19f7031`
- **`non_note_isolate.py`:** `voiced=99.0%`, `transition_count=54`, `residual_to_harmonic_db=-13.46 dB`, `median_glide_ms=27.77 ms`

### 4. Flute (Agile Arpeggios) — `flute/taffanel_gaubert_ex25.wav`
- **Title:** Ejercicio 25 TG.wav (Taffanel & Gaubert Exercise 25)
- **Uploader:** `paolacruz84` (Freesound ID `636053`)
- **Page URL:** `https://freesound.org/people/paolacruz84/sounds/636053/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/636/636053_13992793-hq.ogg`
- **License:** Creative Commons 0 / CC0 1.0 (`https://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, stereo, 41.000000 s (624,190 bytes)
- **Conversion:** Full track (untrimmed); `ffmpeg -y -v error -vn -t 45 -i 636053_13992793-hq.ogg -ar 48000 -c:a pcm_s16le taffanel_gaubert_ex25.wav`
- **Delivered Size / SHA-256:** 7,872,078 bytes / `0c1ec93b84fae52908889d65f4d3d114dd52925dc4d7ab4a6d01e084a5747f3b`
- **`non_note_isolate.py`:** `voiced=97.3%`, `transition_count=57`, `residual_to_harmonic_db=-14.25 dB`, `median_glide_ms=17.87 ms`

### 5. Trumpet — `trumpet/usaf_taps_solo.wav`
- **Title:** Taps (solo, dotted eighth) — *Ceremonial Music*, disc 1 track 22 (2005)
- **Performer:** United States Air Force Heritage of America Band (solo bugle/trumpet)
- **Page URL:** `https://commons.wikimedia.org/wiki/File:Taps_(solo,_dotted_eighth)_-_Concert_Band_-_United_States_Air_Force_Heritage_of_America_Band.mp3`
- **Direct Download URL:** `https://upload.wikimedia.org/wikipedia/commons/d/d0/Taps_%28solo%2C_dotted_eighth%29_-_Concert_Band_-_United_States_Air_Force_Heritage_of_America_Band.mp3`
- **Upstream USAF Origin:** `https://www.music.af.mil/Multimedia/Music/Public-Domain-Music/`
- **License:** Public Domain — traditional composition; `{{PD-USGov-Military-Air Force}}` for both Performance and Recording
- **Raw Source:** `mp3`, 44,100 Hz, stereo, 61.215689 s (1,248,084 bytes; embedded `png` artwork stripped with `-vn`)
- **Conversion:** `ffmpeg -y -v error -vn -t 45 -i Taps.mp3 -ar 48000 -c:a pcm_s16le usaf_taps_solo.wav`
- **Delivered Size / SHA-256:** 8,640,292 bytes / `571e94ad2e8ebae1d05517b85d2dfb8f8b0e92be55cced8406c71e373cbc5bf7`
- **`non_note_isolate.py`:** `voiced=91.8%`, `transition_count=43`, `residual_to_harmonic_db=-14.61 dB`, `median_glide_ms=3.75 ms`

### 6. Saxophone — `sax/sax_solo_dry.wav`
- **Title:** sax solo dry
- **Uploader:** `DieRechnug` (Freesound ID `607303`)
- **Page URL:** `https://freesound.org/people/DieRechnug/sounds/607303/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/607/607303_10576796-hq.ogg`
- **License:** Creative Commons 0 / CC0 1.0 (`https://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 96,000 Hz, mono, 115.997333 s (1,469,003 bytes)
- **Trim Note:** Upstream recording contains muffled room speech/chatter at `00:00.0–00:05.3` before the saxophone enters at `00:06.4`. Trimmed via `-ss 6.3 -t 45` so the excerpt begins cleanly ~0.1 s prior to the first saxophone note with zero speech.
- **Conversion:** `ffmpeg -y -v error -vn -ss 6.3 -t 45 -i 607303_10576796-hq.ogg -ar 48000 -c:a pcm_s16le sax_solo_dry.wav`
- **Delivered Size / SHA-256:** 4,320,078 bytes / `3a1f73654433c9b38b6d49043d15096c00f436b9307841a07a622c966a21202e`
- **`non_note_isolate.py`:** `voiced=94.8%`, `transition_count=90`, `residual_to_harmonic_db=-12.35 dB`, `median_glide_ms=13.71 ms`

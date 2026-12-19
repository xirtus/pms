# Brass — CC0 / Public-Domain unaccompanied solo phrase references

> **Round 2 addendum (2026-12-19):** `euphonium` was filled with three CC0 solo files. The other remaining brass gaps stayed at zero. See [ROUND2_SOURCES.md](ROUND2_SOURCES.md) and [ROUND2_VALIDATION.json](ROUND2_VALIDATION.json). Round-1 content below is unchanged.

New files added 2026-12-19 under `ref/cc0_solos/found/brass/` for the PMS CC0 solo phrase collection. Nothing outside this directory was created or modified.

**Contents: 17 WAV files — 17 verified CC0 1.0 Universal licences** (16 Freesound sound pages + 1 Wikimedia Commons file page; 17 distinct source sounds). No CC-BY, CC-BY-SA, CC-BY-NC or unclear licence was used. All files are 48,000 Hz, 16-bit `pcm_s16le`, peak ≤ −1.50 dBFS, clipped samples = 0, 8.0–51.8 s, 0.88–9.48 MiB, with 17 distinct SHA-256 hashes.

## Method and licence evidence

- **Freesound.** Candidate discovery used CC0-filtered Freesound search pages, then every selected sound was opened individually and its per-sound licence link/text was read (`http://creativecommons.org/publicdomain/zero/1.0/` plus the “Creative Commons 0 … copy, modify, distribute and perform … even for commercial purposes” wording quoted under each entry). The filter alone was never treated as licence evidence.
- **Wikimedia Commons.** The `File:Hunting_horn_tone.ogg` licence was read from the file page wikitext (`{{self|cc-zero}}`, `source={{own}}`, author Alon-De-Lon) and the Commons API `imageinfo.extmetadata` (`LicenseShortName=CC0`, `UsageTerms=Creative Commons Zero, Public Domain Dedication`, `LicenseUrl=http://creativecommons.org/publicdomain/zero/1.0/deed.en`).
- **No login/paywall was bypassed.** Freesound originals need a (free) account, so every Freesound WAV here was made from the publicly served **HQ preview** (`cdn.freesound.org/previews/...-hq.ogg`, Vorbis). These are lossy previews of the uploaded originals — the main fidelity limitation of this batch. The Commons file is the original Ogg (32 kHz Vorbis).
- **Conversion.** Downloads were made with `curl`; all audio was decoded/resampled with `ffmpeg` to 48 kHz/16-bit PCM, trimmed only at leading/trailing dead air (or around a rest-delimited window, as stated), and written as `pcm_s16le` WAV. Channel count is preserved from the source (7 mono HenKonen horn files; the rest stereo). No synthetic extension, no pitch/time manipulation. One file (`pepetrombone`) needed the single allowed gain change, −1.5 dB, to reach a ≤ −0.5 dBFS peak; every other file preserves its source gain.
- **Validation.** Every final WAV was checked with `ffprobe` and Python `wave` (rate 48000, 16-bit/2-byte samples, ≥8 s, non-empty, peak ≤ −0.5 dBFS, clipped sample count 0), SHA-256 hashed, and the hashes were checked for duplicates (none). Full machine-readable results: `VALIDATION.json`.
- **Solo/unaccompanied sanity check.** Every selected upload has explicit descriptive evidence of a solo (e.g. “A french horn melody sample”, “Trumpet alone”, “Taps on flugelhorn …”, “My friend playing the trombone!”). In addition, spectrogram inspection of every accepted file showed a single monophonic harmonic series (no simultaneous chord, no regular accompaniment pulses), and no other instrument was identified. These are real, non-synthetic recordings (none is labelled synthetic/AI; the only pitched sources are brass instruments). Listening was by spectral/envelope analysis, not by ear.

## Inventory

| Instrument id | File | Style | Duration | Ch | Peak dBFS | Size |
|---|---|---|---:|---:|---:|---:|
| `french_horn_f` | [henkonen_fhorn10_lyrical_melody_cc0.wav](french_horn_f/henkonen_fhorn10_lyrical_melody_cc0.wav) | solo French horn — lyrical motif / study | 9.62 s | 1 | -7.49 | 0.88 MiB |
| `french_horn_f` | [henkonen_fhorn15_mobile_motif_cc0.wav](french_horn_f/henkonen_fhorn15_mobile_motif_cc0.wav) | solo French horn — lyrical motif / study | 14.15 s | 1 | -2.71 | 1.30 MiB |
| `french_horn_f` | [henkonen_fhorn16_mobile_motif_cc0.wav](french_horn_f/henkonen_fhorn16_mobile_motif_cc0.wav) | solo French horn — lyrical motif / study | 16.00 s | 1 | -6.17 | 1.46 MiB |
| `french_horn_f` | [henkonen_fhorn19_mobile_melody_cc0.wav](french_horn_f/henkonen_fhorn19_mobile_melody_cc0.wav) | solo French horn — lyrical motif / study | 16.05 s | 1 | -5.84 | 1.47 MiB |
| `french_horn_f` | [henkonen_fhorn9_rising_motif_cc0.wav](french_horn_f/henkonen_fhorn9_rising_motif_cc0.wav) | solo French horn — lyrical motif / study | 10.55 s | 1 | -5.10 | 0.97 MiB |
| `french_horn_f` | [henkonen_fhorn2_serene_motif_cc0.wav](french_horn_f/henkonen_fhorn2_serene_motif_cc0.wav) | solo French horn — lyrical motif / study | 10.25 s | 1 | -12.27 | 0.94 MiB |
| `french_horn_f` | [henkonen_fhorn5_mobile_motif_cc0.wav](french_horn_f/henkonen_fhorn5_mobile_motif_cc0.wav) | solo French horn — lyrical motif / study | 11.05 s | 1 | -8.47 | 1.01 MiB |
| `french_horn_f` | [taranp_strauss_horn_concerto_no1_opening_cc0.wav](french_horn_f/taranp_strauss_horn_concerto_no1_opening_cc0.wav) | classical — solo horn fanfare | 10.45 s | 2 | -5.79 | 1.91 MiB |
| `french_horn_f (adjacent: natural hunting horn, NOT valved French horn)` | [alondelon_natural_hunting_horn_call_cc0.wav](french_horn_f/alondelon_natural_hunting_horn_call_cc0.wav) | folk / ceremonial — natural hunting-horn signal | 12.00 s | 2 | -1.55 | 2.20 MiB |
| `bb_flugelhorn` | [composingatnight_taps_memorial_flugelhorn_cc0.wav](bb_flugelhorn/composingatnight_taps_memorial_flugelhorn_cc0.wav) | ceremonial / military funeral call (Taps) | 51.80 s | 2 | -9.95 | 9.48 MiB |
| `tenor_trombone` | [mricken1_friend_trombone_phrase_cc0.wav](tenor_trombone/mricken1_friend_trombone_phrase_cc0.wav) | informal solo trombone (free improvisation / practice) | 30.95 s | 2 | -11.77 | 5.67 MiB |
| `tenor_trombone` | [pepetrombone_warmup_exercises_cc0.wav](tenor_trombone/pepetrombone_warmup_exercises_cc0.wav) | technical warm-up — flexibility / articulation exercises | 40.00 s | 2 | -1.50 | 7.32 MiB |
| `tenor_trombone` | [phanormethtrodex_stoplight_trombone_jam_cc0.wav](tenor_trombone/phanormethtrodex_stoplight_trombone_jam_cc0.wav) | street / jazz-style solo improvisation | 38.90 s | 1 | -6.59 | 3.56 MiB |
| `bass_tuba` | [growingup_chris_bacon_tuba_mixdown_cc0.wav](bass_tuba/growingup_chris_bacon_tuba_mixdown_cc0.wav) | solo tuba riff / sample-library demo (low-brass) | 16.02 s | 2 | -5.42 | 2.93 MiB |
| `bb_trumpet (already covered; extra)` | [trumpetplayer_blues_lick_cc0.wav](bb_trumpet/trumpetplayer_blues_lick_cc0.wav) | jazz / blues — solo Bb trumpet lick | 10.60 s | 2 | -11.20 | 1.94 MiB |
| `bb_trumpet (already covered; extra)` | [trumpetplayer_blues_chorus_cc0.wav](bb_trumpet/trumpetplayer_blues_chorus_cc0.wav) | jazz / blues — solo Bb trumpet chorus | 21.00 s | 2 | -8.11 | 3.85 MiB |
| `bb_trumpet (adjacent: rotary-valved Bb cornet, NOT trumpet)` | [composingatnight_rotary_cornet_large_church_cc0.wav](bb_trumpet/composingatnight_rotary_cornet_large_church_cc0.wav) | classical / ceremonial — solo rotary-valved cornet in a large church | 48.15 s | 2 | -2.52 | 8.82 MiB |

## Detailed provenance & verification

### 1. `henkonen_fhorn10_lyrical_melody_cc0.wav`

- **Instrument id:** `french_horn_f`
- **Style / genre:** solo French horn — lyrical motif / study
- **Title:** “FHorn 10.wav”
- **Performer / uploader:** HenKonen (Freesound uploader; same account that posted the horn sample set) — dated 2023-04-03
- **Uploader description:** A french horn melody sample
- **Source page:** https://freesound.org/people/HenKonen/sounds/682223/
- **Direct download used:** https://cdn.freesound.org/previews/682/682223_10938187-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 16-bit, mono, 0:09.798 s, 1.1 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz mono, 0:09.798 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.12–9.74 s (removed 0.12 s lead and 0.06 s tail dead air)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 682223-hq.ogg -ss 0.12 -t 9.62 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/henkonen_fhorn10_lyrical_melody_cc0.wav`
- **Final audio properties:** 48,000 Hz, mono, 16-bit PCM (`pcm_s16le`), 9.620 s (461,760 frames), peak **-7.49 dBFS** (max 13837), clipped samples **0**, 923,598 bytes (0.88 MiB)
- **Final SHA-256:** `4dfeda1dadd71c631eb70d15bb6334f68420d8756b2a3f2b7880867c40e80f7f`
- **Quality notes / limitations:** Clean single-line horn melody with a smooth connected contour and some detached articulations. Mono close sample; quiet noise floor; one harmonic series only (spectrogram check); no accompaniment. Short (9.6 s) but above the 8 s floor.

### 2. `henkonen_fhorn15_mobile_motif_cc0.wav`

- **Instrument id:** `french_horn_f`
- **Style / genre:** solo French horn — lyrical motif / study
- **Title:** “FHorn 15.wav”
- **Performer / uploader:** HenKonen (Freesound uploader; same account that posted the horn sample set) — dated 2023-04-03
- **Uploader description:** A Mobile french horn sample
- **Source page:** https://freesound.org/people/HenKonen/sounds/682228/
- **Direct download used:** https://cdn.freesound.org/previews/682/682228_10938187-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 16-bit, mono, 0:15.111 s, 1.6 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz mono, 0:15.111 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.00–14.15 s (removed 0.96 s trailing silence)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 682228-hq.ogg -ss 0.0 -t 14.15 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/henkonen_fhorn15_mobile_motif_cc0.wav`
- **Final audio properties:** 48,000 Hz, mono, 16-bit PCM (`pcm_s16le`), 14.150 s (679,200 frames), peak **-2.71 dBFS** (max 23997), clipped samples **0**, 1,358,478 bytes (1.30 MiB)
- **Final SHA-256:** `153f174cb3850aae572147f42fc1b4d908a37fceabbe1f09b664eb2419bbfe39`
- **Quality notes / limitations:** Continuous, rhythmically active solo phrase with repeated-note articulations and a flowing line. Described by uploader as “mobile” (portable/moving recorder); still a clear single horn voice with natural room/room-handling noise. No accompaniment detected.

### 3. `henkonen_fhorn16_mobile_motif_cc0.wav`

- **Instrument id:** `french_horn_f`
- **Style / genre:** solo French horn — lyrical motif / study
- **Title:** “FHorn 16.wav”
- **Performer / uploader:** HenKonen (Freesound uploader; same account that posted the horn sample set) — dated 2023-04-03
- **Uploader description:** A mobile french horn sample
- **Source page:** https://freesound.org/people/HenKonen/sounds/682229/
- **Direct download used:** https://cdn.freesound.org/previews/682/682229_10938187-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 16-bit, mono, 0:16.721 s, 1.7 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz mono, 0:16.721 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.00–16.00 s (removed 0.72 s trailing silence)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 682229-hq.ogg -ss 0.0 -t 16.0 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/henkonen_fhorn16_mobile_motif_cc0.wav`
- **Final audio properties:** 48,000 Hz, mono, 16-bit PCM (`pcm_s16le`), 16.000 s (768,000 frames), peak **-6.17 dBFS** (max 16103), clipped samples **0**, 1,536,078 bytes (1.46 MiB)
- **Final SHA-256:** `8de450a7abec3ca0cd043291312813011dbfdb2da2c9cd661d22affd36df8da1`
- **Quality notes / limitations:** Continuous solo with contrasting articulated repeated notes, sustained tones and a falling close; clear gaps between sub-phrases are part of the performance. “Mobile” sample; mono; clean enough for phrase contour use.

### 4. `henkonen_fhorn19_mobile_melody_cc0.wav`

- **Instrument id:** `french_horn_f`
- **Style / genre:** solo French horn — lyrical motif / study
- **Title:** “FHorn 19.wav”
- **Performer / uploader:** HenKonen (Freesound uploader; same account that posted the horn sample set) — dated 2023-04-03
- **Uploader description:** A mobile french horn melody
- **Source page:** https://freesound.org/people/HenKonen/sounds/682233/
- **Direct download used:** https://cdn.freesound.org/previews/682/682233_10938187-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 16-bit, mono, 0:16.218 s, 1.7 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz mono, 0:16.218 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.15–16.20 s (removed 0.15 s lead, 0.018 s tail)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 682233-hq.ogg -ss 0.15 -t 16.05 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/henkonen_fhorn19_mobile_melody_cc0.wav`
- **Final audio properties:** 48,000 Hz, mono, 16-bit PCM (`pcm_s16le`), 16.050 s (770,400 frames), peak **-5.84 dBFS** (max 16719), clipped samples **0**, 1,540,878 bytes (1.47 MiB)
- **Final SHA-256:** `5a38e9c06890894598a994b16c9f285220d4ca98839df7ec7f9d369c5ba2ce50`
- **Quality notes / limitations:** A longer continuous horn melody: staccato repeated-note figures followed by sustained lyrical lines. Single voice; mono; slight natural ambience. No accompaniment.

### 5. `henkonen_fhorn9_rising_motif_cc0.wav`

- **Instrument id:** `french_horn_f`
- **Style / genre:** solo French horn — lyrical motif / study
- **Title:** “FHorn 9.wav”
- **Performer / uploader:** HenKonen (Freesound uploader; same account that posted the horn sample set) — dated 2023-04-03
- **Uploader description:** A rising and resolving french horn motif
- **Source page:** https://freesound.org/people/HenKonen/sounds/682241/
- **Direct download used:** https://cdn.freesound.org/previews/682/682241_10938187-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 16-bit, mono, 0:11.669 s, 1.3 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz mono, 0:11.669 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.25–10.80 s (removed 0.25 s lead, 0.87 s tail)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 682241-hq.ogg -ss 0.25 -t 10.55 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/henkonen_fhorn9_rising_motif_cc0.wav`
- **Final audio properties:** 48,000 Hz, mono, 16-bit PCM (`pcm_s16le`), 10.550 s (506,400 frames), peak **-5.10 dBFS** (max 18206), clipped samples **0**, 1,012,878 bytes (0.97 MiB)
- **Final SHA-256:** `4f15bd8671436c6171618fa40d5652e32e82394e80a6587e12cbe4044866b02a`
- **Quality notes / limitations:** A rising, resolving solo horn motif; connected phrasing with a broad final tone. Single voice, mono, low noise floor. Its short 10.5 s length still satisfies the 8 s minimum.

### 6. `henkonen_fhorn2_serene_motif_cc0.wav`

- **Instrument id:** `french_horn_f`
- **Style / genre:** solo French horn — lyrical motif / study
- **Title:** “FHorn 2.wav”
- **Performer / uploader:** HenKonen (Freesound uploader; same account that posted the horn sample set) — dated 2023-04-03
- **Uploader description:** A mobile and serene french horn motif
- **Source page:** https://freesound.org/people/HenKonen/sounds/682234/
- **Direct download used:** https://cdn.freesound.org/previews/682/682234_10938187-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 16-bit, mono, 0:10.600 s, 1.2 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz mono, 0:10.600 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.05–10.30 s (removed 0.05 s lead, 0.30 s tail)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 682234-hq.ogg -ss 0.05 -t 10.25 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/henkonen_fhorn2_serene_motif_cc0.wav`
- **Final audio properties:** 48,000 Hz, mono, 16-bit PCM (`pcm_s16le`), 10.250 s (492,000 frames), peak **-12.27 dBFS** (max 7983), clipped samples **0**, 984,078 bytes (0.94 MiB)
- **Final SHA-256:** `70feaa0dc9a4a6bc417cb07ab13f0e19ece3f2a799f935e9a73cb1f49cacb217`
- **Quality notes / limitations:** Gentle, mostly stepwise motif at a soft dynamic, with a roughly 1.8 s internal rest between the two halves. The rest is musical phrasing (uploader calls it a “serene motif”), not padding. Mono; clean; single voice.

### 7. `henkonen_fhorn5_mobile_motif_cc0.wav`

- **Instrument id:** `french_horn_f`
- **Style / genre:** solo French horn — lyrical motif / study
- **Title:** “FHorn 5.wav”
- **Performer / uploader:** HenKonen (Freesound uploader; same account that posted the horn sample set) — dated 2023-04-03
- **Uploader description:** A mobile french horn motif
- **Source page:** https://freesound.org/people/HenKonen/sounds/682237/
- **Direct download used:** https://cdn.freesound.org/previews/682/682237_10938187-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 16-bit, mono, 0:11.532 s, 1.3 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz mono, 0:11.532 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.25–11.30 s (removed 0.25 s lead, 0.23 s tail)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 682237-hq.ogg -ss 0.25 -t 11.05 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/henkonen_fhorn5_mobile_motif_cc0.wav`
- **Final audio properties:** 48,000 Hz, mono, 16-bit PCM (`pcm_s16le`), 11.050 s (530,400 frames), peak **-8.47 dBFS** (max 12360), clipped samples **0**, 1,060,878 bytes (1.01 MiB)
- **Final SHA-256:** `71ff152d00bde2e9bb408b8492c443e99741457671d30133224e61234a3397a3`
- **Quality notes / limitations:** Two short articulated motif phrases separated by a brief rest; clear solo horn, mono. The spectrogram shows no second simultaneous instrument. Short natural reverb tail retained.

### 8. `taranp_strauss_horn_concerto_no1_opening_cc0.wav`

- **Instrument id:** `french_horn_f`
- **Style / genre:** classical — solo horn fanfare
- **Title:** “horncall_strauss1_Eflatmajor.wav”
- **Performer / uploader:** TaranP (Freesound uploader; solo horn) — dated 2016-10-06
- **Uploader description:** “The opening fanfare to Strauss' First Horn Concerto in E-flat. Recorded with a Zoom h4n placed about a metre behind the bell.”
- **Source page:** https://freesound.org/people/TaranP/sounds/361684/
- **Direct download used:** https://cdn.freesound.org/previews/361/361684_6629901-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 48,000 Hz, 16-bit, stereo, 0:12.320 s, 2.3 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz stereo, 12.320 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.50–10.95 s (removed 0.50 s lead and c. 1.37 s tail)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 361684-hq.ogg -ss 0.50 -t 10.45 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/taranp_strauss_horn_concerto_no1_opening_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 10.450 s (501,600 frames), peak **-5.79 dBFS** (max 16830), clipped samples **0**, 2,006,478 bytes (1.91 MiB)
- **Final SHA-256:** `f0e024e5817abc962c968399ae945d02230e3dee87a46a8eeb5ffef74c028ca3`
- **Quality notes / limitations:** Classical solo French horn: opening fanfare of Strauss Horn Concerto No. 1 in E-flat, with the natural pauses between the opening calls. Recorded behind the bell (Zoom H4n, ~1 m) with audible room reverb; no orchestra or accompaniment. Stereo. Strongest “classical” reference in the set.

### 9. `alondelon_natural_hunting_horn_call_cc0.wav`

- **Instrument id:** `french_horn_f (adjacent: natural hunting horn, NOT valved French horn)`
- **Style / genre:** folk / ceremonial — natural hunting-horn signal
- **Title:** “Hunting horn tone.ogg”
- **Performer / uploader:** Alon-De-Lon (Wikimedia Commons uploader; “own work”, dated 1991-08-14) — dated 1991-08-14 (upload date not recorded)
- **Uploader description:** Тональность охотничьего позывного рожка (Russian: “pitch/key of the hunting horn signal”); categorised under Hunting horns and Signal horns.
- **Source page:** https://commons.wikimedia.org/wiki/File:Hunting_horn_tone.ogg
- **Direct download used:** https://upload.wikimedia.org/wikipedia/commons/d/df/Hunting_horn_tone.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — Commons API extmetadata: LicenseShortName “CC0”, UsageTerms “Creative Commons Zero, Public Domain Dedication”, LicenseUrl http://creativecommons.org/publicdomain/zero/1.0/deed.en; file-page wikitext: {{self|cc-zero}}; Source: {{own}}, Author: Alon-De-Lon.
- **Original upload metadata:** Ogg Vorbis, 32,000 Hz, stereo, 0:14.292 s, 6,367,779 bytes (includes an embedded PNG cover-art stream)
- **Downloaded source:** Wikimedia Commons original Ogg (32 kHz stereo Vorbis, 14.292 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.45–12.45 s (removed 0.45 s lead, c. 1.84 s tail)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i Hunting_horn_tone.ogg -ss 0.45 -t 12.00 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/french_horn_f/alondelon_natural_hunting_horn_call_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 12.000 s (576,000 frames), peak **-1.55 dBFS** (max 27407), clipped samples **0**, 2,304,078 bytes (2.20 MiB)
- **Final SHA-256:** `5afc4aac61081a3bcc6ff43196ea9a954cbf58d0b760795db9c6cce9e1cbd898`
- **Quality notes / limitations:** A short natural horn (no valves) hunting call spanning several rising harmonic-series tones. Clearly a single solo horn with some room ambience; quiet recorded. IMPORTANT: this is a hunting horn, not a valved French horn; placed in french_horn_f only as an adjacent horn-family/ceremonial reference and must not be treated as F-horn calibration data. CC0 evidence is the Commons file page, not a Freesound page.

### 10. `composingatnight_taps_memorial_flugelhorn_cc0.wav`

- **Instrument id:** `bb_flugelhorn`
- **Style / genre:** ceremonial / military funeral call (Taps)
- **Title:** “Taps for the Fallen”
- **Performer / uploader:** composingatnight (Freesound uploader; flugelhorn player) — dated 2023-07-06
- **Uploader description:** “Taps on flugelhorn in a memorial with flagpole and birds”
- **Source page:** https://freesound.org/people/composingatnight/sounds/693767/
- **Direct download used:** https://cdn.freesound.org/previews/693/693767_5557765-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 48,000 Hz, 32-bit, stereo, 1:03.557 s, 23.3 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 48 kHz stereo, 63.558 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 10.00–61.80 s: removed the 10 s pre-roll ambience and the c. 1.76 s tail; the complete Taps phrase is retained
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 693767-hq.ogg -ss 10.00 -t 51.80 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/bb_flugelhorn/composingatnight_taps_memorial_flugelhorn_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 51.800 s (2,486,400 frames), peak **-9.95 dBFS** (max 10420), clipped samples **0**, 9,945,678 bytes (9.48 MiB)
- **Final SHA-256:** `e408e56cbe51ca31cf7ab9d340ac8914120b141331150b8c72152ac5fef007f8`
- **Quality notes / limitations:** The only verified CC0 solo flugelhorn phrase found. A solo flugelhorn playing Taps (24-note U.S. military funeral call) unaccompanied. NOT dry: outdoor memorial recording with birds, wind and flagpole audible in the background (per uploader description and spectrogram); the 10 s before the first note is ambient sound and was removed. No other pitched instrument, vocal formant pattern, or regular pulse was evident in the spectrogram of the retained section. 32-bit original; use as a ceremonial flugelhorn reference, and expect the outdoor ambience in the noise floor. Retained span ≈51.8 s / 9.48 MiB fits the limits.

### 11. `mricken1_friend_trombone_phrase_cc0.wav`

- **Instrument id:** `tenor_trombone`
- **Style / genre:** informal solo trombone (free improvisation / practice)
- **Title:** “Trombone.wav”
- **Performer / uploader:** A friend of Freesound uploader mricken1 (performer not named in description) — dated 2017-03-16
- **Uploader description:** “My friend playing the trombone!”
- **Source page:** https://freesound.org/people/mricken1/sounds/384391/
- **Direct download used:** https://cdn.freesound.org/previews/384/384391_7043106-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 16-bit, stereo, 1:13.975 s, 12.4 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz stereo, 73.976 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 17.40–48.35 s, chosen between two silent rests (silence run at ~16.0–17.5 s; pause after ~48.3 s). The removed 0–17.4 s and 48.35–73.98 s also contain playing, so this is a phrase window, not only dead-air removal. No phrase is cut mid-note.
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 384391-hq.ogg -ss 17.40 -t 30.95 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/tenor_trombone/mricken1_friend_trombone_phrase_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 30.950 s (1,485,600 frames), peak **-11.77 dBFS** (max 8447), clipped samples **0**, 5,942,478 bytes (5.67 MiB)
- **Final SHA-256:** `9d3b3af2ec311a1a37055f7d6870748dafc28c23769ae11d6e87e313beee999e`
- **Quality notes / limitations:** Unusual continuous trombone solo from a friend’s informal recording: glissandi, pitch bends, wide intervals and articulated runs, all clearly one monophonic brass voice. Home-recorded with modest room noise and some level variation; the selected window is 30.95 s. Not a polished conservatoire recording. No accompaniment or metronome detected. Good “rough live solo” reference; the genre is not stated by the uploader.

### 12. `pepetrombone_warmup_exercises_cc0.wav`

- **Instrument id:** `tenor_trombone`
- **Style / genre:** technical warm-up — flexibility / articulation exercises
- **Title:** “Warm up trombone”
- **Performer / uploader:** Pepetrombone (Freesound uploader; trombone player) — dated 2023-10-31
- **Uploader description:** “Con este audio podremos hacer diversos ejercicios de flexibilidad y de articulado.” (“With this audio we can do various flexibility and articulation exercises.”)
- **Source page:** https://freesound.org/people/Pepetrombone/sounds/707677/
- **Direct download used:** https://cdn.freesound.org/previews/707/707677_15359115-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** M4a (.m4a), 44,100 Hz, 128 kbps, stereo, 1:15.604 s, 1.2 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz stereo, 75.604 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 2.38–42.38 s (starts at first exercise after the opening rests); added 0.30 s fade-out at the excerpt end and a single −1.5 dB gain change.
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 707677-hq.ogg -ss 2.38 -t 40.00 -af volume=-1.5dB,afade=t=out:st=39.7:d=0.3 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/tenor_trombone/pepetrombone_warmup_exercises_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 40.000 s (1,920,000 frames), peak **-1.50 dBFS** (max 27570), clipped samples **0**, 7,680,078 bytes (7.32 MiB)
- **Final SHA-256:** `8ea23e2df22e99ca122678d4123975cc5bc8de12baf69a8dd2aff6383bb29d1f`
- **Quality notes / limitations:** A continuous sequence of trombone flexibility/articulation exercises, not a ballad. Rich upper harmonics and rapid lip-slur/arpeggio movement; long for a phrase but 40 s fits. The source preview contained a clipped transient at 2.424 s (5 samples ≥0.999 in the stereo preview, peak 0.00 dBFS); the single −1.5 dB gain brings peak to −1.50 dBFS and clipped-sample count to 0, but the original transient distortion cannot be undone. The source is 128 kbps M4A, so this is the least clean of the “clean” trombone files. No accompaniment.

### 13. `phanormethtrodex_stoplight_trombone_jam_cc0.wav`

- **Instrument id:** `tenor_trombone`
- **Style / genre:** street / jazz-style solo improvisation
- **Title:** “stoplight trombone jam”
- **Performer / uploader:** An unnamed street trombonist; recorded by Freesound uploader phanormethtrodex — dated 2024-08-02
- **Uploader description:** “driving home, got to a stop light, on the corner some dude just jamming out solo on the trombone -- so I snagged a quick clip of it via my flip phone sound recorder then the light turned green and unfortunately I had to drive off”
- **Source page:** https://freesound.org/people/phanormethtrodex/sounds/749717/
- **Direct download used:** https://cdn.freesound.org/previews/749/749717_16030370-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 16,000 Hz, 16-bit, mono, 0:38.900 s, 1.2 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis, mono, 16 kHz source; 38.901 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** no trim (source is continuous from start to end); added a 0.25 s fade-out at the original end
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 749717-hq.ogg -af afade=t=out:st=38.65:d=0.25 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/tenor_trombone/phanormethtrodex_stoplight_trombone_jam_cc0.wav`
- **Final audio properties:** 48,000 Hz, mono, 16-bit PCM (`pcm_s16le`), 38.901 s (1,867,230 frames), peak **-6.59 dBFS** (max 15340), clipped samples **0**, 3,734,538 bytes (3.56 MiB)
- **Final SHA-256:** `101a2cd6b3bbb57dd2ba290c0025c0cfe19a1389489820e25ee6f3aad88c41b0`
- **Quality notes / limitations:** LOW-FI / street recording: a genuine solo trombone improvisation captured on a flip-phone at 16 kHz. Continuous traffic/street noise is audible throughout; bandwidth stops near 8 kHz after the 48 kHz resample. No accompaniment, speech formants, or metronome pulse were evident in the spectrogram. Included as the only bluesy/jazz-style solo trombone phrase with a clear sole-player description, not as a high-fidelity calibration sample; run a de-noise pass if used for analysis.

### 14. `growingup_chris_bacon_tuba_mixdown_cc0.wav`

- **Instrument id:** `bass_tuba`
- **Style / genre:** solo tuba riff / sample-library demo (low-brass)
- **Title:** “TUBA_Mixdown.mp3”
- **Performer / uploader:** Chris S. Bacon (Home Sick Recordings) — uploader description: “All compositions where written and performed by Chris S. Bacon” — dated 2016-07-14
- **Uploader description:** “A collection of samples/loops intended for personal and commercial music production. For use under Creative Commons and royalty free. All compositions where written and performed by Chris S. Bacon on Home Sick Recordings. Take things, shake things, make things.”
- **Source page:** https://freesound.org/people/GrowingUp/sounds/350224/
- **Direct download used:** https://cdn.freesound.org/previews/350/350224_4637523-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Mp3 (.mp3), 48,000 Hz, 320 kbps, stereo, 0:16.021 s, 626.5 KB
- **Downloaded source:** Freesound public HQ preview (Vorbis 48 kHz stereo, 16.021 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** none — full 16.021 s clip used
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 350224-hq.ogg -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/bass_tuba/growingup_chris_bacon_tuba_mixdown_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 16.021 s (769,007 frames), peak **-5.42 dBFS** (max 17552), clipped samples **0**, 3,076,106 bytes (2.93 MiB)
- **Final SHA-256:** `33d771b262600f187de6d09be4f7c1e8a65db8ccf68db5714def409105ce87ea`
- **Quality notes / limitations:** One continuous 16 s low-brass/tuba line with a growly, close, harmonic-rich tone; no accompaniment is present in this mixdown. This is the only verified solo tuba phrase found. The source is a 320 kbps MP3 from a “samples/loops” upload, the uploader calls it a Mixdown, and no session details are given (it is presumed a single performed tuba take; uploader states compositions were written and performed by Chris S. Bacon). Strong breath/noise component; not audiophile. The spectrogram is monophonic; no second simultaneous instrument is visible.

### 15. `trumpetplayer_blues_lick_cc0.wav`

- **Instrument id:** `bb_trumpet (already covered; extra)`
- **Style / genre:** jazz / blues — solo Bb trumpet lick
- **Title:** “Trumpet Blues Lick.wav”
- **Performer / uploader:** trumpetplayer (Freesound uploader; solo trumpet) — dated 2022-09-23
- **Uploader description:** “Trumpet alone, blues lick in Bb”
- **Source page:** https://freesound.org/people/trumpetplayer/sounds/651201/
- **Direct download used:** https://cdn.freesound.org/previews/651/651201_4772755-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 24-bit, stereo, 0:13.318 s, 3.4 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz stereo, 13.319 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 1.55–12.15 s (removed 1.55 s leading digital silence and 1.17 s tail)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 651201-hq.ogg -ss 1.55 -t 10.60 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/bb_trumpet/trumpetplayer_blues_lick_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 10.600 s (508,800 frames), peak **-11.20 dBFS** (max 9027), clipped samples **0**, 2,035,278 bytes (1.94 MiB)
- **Final SHA-256:** `a04599bbaa69d49a82273aeb29b5c665ade2651ea394ab50316c3cd6b1fd21fc`
- **Quality notes / limitations:** Dry close-mic solo Bb trumpet, explicitly “Trumpet alone, blues lick in Bb”: expressive blue-note bends and a short bluesy cadence. Very low noise floor (near digital silence before the entrance); clean harmonics; no accompaniment. 10.6 s after trimming, above the 8 s floor.

### 16. `trumpetplayer_blues_chorus_cc0.wav`

- **Instrument id:** `bb_trumpet (already covered; extra)`
- **Style / genre:** jazz / blues — solo Bb trumpet chorus
- **Title:** “Trumpet Blues Chorus.wav”
- **Performer / uploader:** trumpetplayer (Freesound uploader; solo trumpet) — dated 2022-09-23
- **Uploader description:** “Trumpet alone, blues chorus in Bb”
- **Source page:** https://freesound.org/people/trumpetplayer/sounds/651202/
- **Direct download used:** https://cdn.freesound.org/previews/651/651202_4772755-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 44,100 Hz, 24-bit, stereo, 0:22.265 s, 5.6 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 44.1 kHz stereo, 22.266 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 0.00–21.00 s (removed 1.26 s trailing silence)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 651202-hq.ogg -t 21.00 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/bb_trumpet/trumpetplayer_blues_chorus_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 21.000 s (1,008,000 frames), peak **-8.11 dBFS** (max 12887), clipped samples **0**, 4,032,078 bytes (3.85 MiB)
- **Final SHA-256:** `01466e0befeb9a29e2b17a669cf6262ce0e2e402d524b493a12e5fe49bb7422a`
- **Quality notes / limitations:** Dry close-mic solo Bb trumpet, explicitly “Trumpet alone, blues chorus in Bb”: a full sung chorus with bends, falls, articulated phrases and short breaths. Clean, loud enough (peak −8.11 dBFS), no accompaniment. One 0.1 s phrase gap at ~13.9 s is part of the chorus. Strong extra blues reference for the already-covered Bb trumpet.

### 17. `composingatnight_rotary_cornet_large_church_cc0.wav`

- **Instrument id:** `bb_trumpet (adjacent: rotary-valved Bb cornet, NOT trumpet)`
- **Style / genre:** classical / ceremonial — solo rotary-valved cornet in a large church
- **Title:** “Cornet in Large Church”
- **Performer / uploader:** composingatnight (Freesound uploader; player of the cornet; horn built with Bill Jones) — dated 2019-03-13
- **Uploader description:** “This is my new rotary-valved cornet with German valves and a 1913 Holton bell all plated in gold and white rhodium. The sample was recorded in a large church in North Carolina. With the help of Bill Jones I designed this horn and Dr. Jones built it. It starts loud at a forte but then plays some quieter phrases around a mezzo piano.”
- **Source page:** https://freesound.org/people/composingatnight/sounds/463411/
- **Direct download used:** https://cdn.freesound.org/previews/463/463411_5557765-hq.ogg
- **License (verified on the actual source page):** CC0 1.0 Universal — page licence line: “Creative Commons 0 — You can copy, modify, distribute and perform the sound, even for commercial purposes, all without the need of asking permission to the author.”; the page links to http://creativecommons.org/publicdomain/zero/1.0/
- **Original upload metadata:** Wave (.wav), 48,000 Hz, 32-bit, stereo, 0:54.893 s, 20.1 MB
- **Downloaded source:** Freesound public HQ preview (Vorbis 48 kHz stereo, 54.893 s); lossy no-login preview (the original WAV/MP3 download is account-gated).
- **Trim / gain:** trimmed to source span 1.80–49.95 s (removed 1.80 s lead and c. 4.94 s tail)
- **Conversion command (from the downloaded HQ preview):** `ffmpeg -y -v error -i 463411-hq.ogg -ss 1.80 -t 48.15 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/bb_trumpet/composingatnight_rotary_cornet_large_church_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 48.150 s (2,311,200 frames), peak **-2.52 dBFS** (max 24517), clipped samples **0**, 9,244,878 bytes (8.82 MiB)
- **Final SHA-256:** `1806eb46df8414be1d6461b26cfd32df394f0e06ff898917140081877891297f`
- **Quality notes / limitations:** A real solo rotary-valved cornet in a large church: loud forte opening followed by quieter phrases; natural church reverb throughout; no organ, no other instrument. IMPORTANT: a cornet (conical bore, rotary valves) is NOT a Bb trumpet; it lives under bb_trumpet only as an adjacent brass-family extra. Do not feed it to trumpet-specific calibration without review. The instrument is also a one-off hybrid build, so its timbre is idiosyncratic.

---

## Coverage by target

| Catalog brass target | Files added | Status / note |
|---|---:|---|
| `bb_flugelhorn` | 1 | Filled once: `composingatnight` Taps (ceremonial, outdoor ambience). No dry CC0 flugelhorn solo phrase found. |
| `french_horn_f` | 9 | 7 HenKonen free motifs (mono) + TaranP Strauss concerto opening (classical, stereo) + 1 natural hunting horn call marked ADJACENT (not valved FH). Strong coverage. |
| `tenor_trombone` | 3 | 1 informal solo phrase window, 1 technical warm-up (gain-trimmed), 1 lo-fi street jazz improvisation. No studio-dry CC0 trombone solo found. |
| `bass_tuba` | 1 | One 16 s tuba mixdown, solo line; no alternative found. |
| `bb_trumpet` (already covered) | 3 | Extra: 2 dry solo Bb-trumpet blues bits + 1 ADJACENT rotary-valved cornet (NOT trumpet). |
| `c_trumpet` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `piccolo_trumpet` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `eb_flugelhorn` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `french_horn_bb` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `alto_trombone` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `tenor_bass_trombone` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `bass_trombone` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `double_bass_trombone` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `euphonium` | 0 | No verified CC0/PD unaccompanied solo phrase found. |
| `contrabass_tuba` | 0 | No verified CC0/PD unaccompanied solo phrase found. |

## Searched but unfilled — and notable rejected candidates

Searches run (all public, no login): Freesound CC0-filtered pages for `flugelhorn`, `flugel`, `Fhorn`, `french horn`, `french-horn`, `horn`, `horn solo`, `horn melody`, `horn concerto`, `horn practice`, `horn call`, `trombone`, `trombone solo`, `trombone jazz`, `trombone melody`, `trombone improv`, `trombone practice`, `trombone street`, `slide trombone`, `bass trombone`, `tuba`, `tuba solo`, `tuba melody`, `euphonium`, `baritone horn`, `tenor horn`, `mellophone`, `sousaphone`, `cornet`, `brass`, `trumpet solo`, etc.; Openverse audio API (license=cc0); Wikimedia Commons search + category enumeration + `imageinfo` license metadata; Internet Archive advancedsearch (licenseurl zero/publicdomain + brass terms, “solo trombone/tuba/flugelhorn”, etc.); Musopen collection file list; Musopen/other web searches.

Rejected on licence, performance or solo criteria:

- **PhonosUPF** Freesound trombone, French-horn, and tuba sets (ids in the 490xxx–501xxx ranges, e.g. `490183 french horn largo 4`, `501270 trombone melody 2`, `501493 tuba melody`): CC0, but descriptions explicitly say “processed sample remix”, “stretched sample”, “pitch transformation sample remix”, “band filtered sample remix” etc. Not straight human solo performances → rejected.
- **Freesound `FHorn Atonal Madness.wav`** (682242, HenKonen, CC0, 24.9 s): real atonal horn improvisation, but its public preview hits full scale (32767; 0.00 dBFS) and has clipped samples → rejected (avoided clipping). **`FHorn 1.wav`** (682222) and **`FHorn 8.wav`** (682240), CC0: contain multi-second internal gaps (≈4 s) and were not selected. **`FHorn 11/12/14/17/18`** are shorter than 8 s or single notes → rejected.
- **Freesound Vlad99 `G0-1.wav`/`F1-1.wav`/…** (CC0, 4.7–8.2 s): isolated flugelhorn notes, not phrases and mostly <8 s → rejected. Freesound `french horn built up.WAV` (343062) is a built-up sound-design/synth texture, not a performance → rejected. `French Horn with practice mute.m4a` (533043, CC0) is one static concert-F dynamic exercise → rejected.
- **Freesound `French Horn in Street`** (518728, CC0, 186 s): single horn but Vienna street with passing trains, heavy urban noise → rejected. **`Tuba Practice Outside Music Hall`** (856379, CC0, 35.9 s): uploader warns of “noticeable wind noise throughout” and spectrogram confirms broadband wind → rejected. **`Trombone` by gusvelasco1** (850522, CC0, 24.9 s, iPhone street) is noise-dominated and very quiet → rejected. **`A Tuba`** (204359, CC0) is a 22.6 s “tuba drone” → rejected (static).
- **Freesound `Horn Introduction`** (871250, CC0): horns, two trumpets, bass trombone and tuba in harmony → ensemble, rejected. **`French horn built up.WAV`** rejected as above. **`Trumpet/Cornet Flourish.mp3`** (384849, CC0) is only ~3.5 s of audio → under 8 s, rejected. **`Warm up trombone`** was kept but required −1.5 dB (see entry). Freesound `trombone ensemble` (488192), `trombone stretched…`, `trombone pitch transformation…` etc. → ensemble or processed, rejected.
- **Wikimedia Commons `Short flugelhorn excerpt.ogg`** and **`Trumpet playing short excerpt for comparison with flugelhorn.ogg`** (Ovinus Real): **CC BY-SA 4.0** → licence rejected. **`Gustav Mahler - Trombone Solo from 3rd Symphony…`**: CC BY-SA 2.0 and with wind ensemble + organ → rejected. **`Siegfried's Horn Call.wav`** (Tagged Public domain / PD-old-70-1923, source “Gotterdamerung”) gives only the 1876 Wagner composition provenance — no performer/recording grant; unverified recording → rejected. **`The Bride of the Waves - U.S. Coast Guard Band.ogg`** (euphonium/cornet solo with band) and other US military band features are public domain but accompanied → rejected. **`Hejnał Warszawski`** is CC BY 3.0 → rejected. **`Pedal tone demonstration.ogg`** (CC0, 3 static notes) and **`Tuba-range-C-low/high.ogg`** (PD, single notes) are not musical phrases → rejected. **`Hunting horn tone.ogg`** was the only accepted Commons item. **`Horn 02/03 L/R.wav`** (Musopen, CC0, Mozart) were not selected/verified as unaccompanied solos.
- **Internet Archive:** `Trombone_201711` (Extended Technique Trombone, Public Domain Mark) contains isolated extended-technique gestures (multiphonics, blowing, etc.), not a musical phrase → rejected. 78rpm flugelhorn item `Unter deinem bezaubernden Blick` (Felix Silbers) is with orchestra → accompanied, rejected. IA CC0 brass hits were overwhelmingly full jazz-band songs with accompaniment or spoken-word/metadata-only uploads → no qualifying solo phrase found. Musopen Kickstarter collection file list contains no brass solo items (zero horn/trombone/tuba/euphonium/trumpet/cornet files).
- **instrumentsounds.org** (euphonium/horn/trombone “CC0/public-domain” demos): although the page copy says CC0/public-domain, its Terms say “Instrument Sounds does not grant a separate license to copy, redistribute, sell, or reuse the audio files in another project” and no source/recording provenance is given → licence not verifiable for reuse, rejected.
- **Pixabay “The Lonely Instrument Series – Flugelhorn”**: Pixabay Content License, not CC0/PD → rejected. **TinySOL / VSCO2 / Samulis / sgossner** etc.: CC0 but isolated single notes, not phrases → no new phrase candidates. **Zero-G Brass Elements** is a commercial library → rejected.

## Overall limitations

- All Freesound files derive from **lossy HQ Ogg previews** (original uploads need an account). They are 44.1–48 kHz Vorbis, fine for phrase analysis but not bit-exact masters. A logged-in maintainer can later re-download the original WAVs at the page URLs above and replace them, keeping the same trims.
- Several accepted files carry real-world limitations (clearly flagged above): outdoor memorial ambience on the flugelhorn Taps, church reverb on the cornet, a clipped transient in the cleaned-up trombone warm-up, street noise on the stoplight trombone, “mobile” recorder ambience on some HenKonen horn motifs, and a 16 s MP3 tuba mixdown. None has accompaniment, singing or synthetic content.
- Coverage is uneven: no verified CC0/PD unaccompanied solo phrases were found for the remaining 10 catalog targets (c_trumpet, piccolo_trumpet, eb_flugelhorn, french_horn_bb, alto / tenor-bass / bass / double-bass trombone, euphonium, contrabass_tuba), so those remain MISSING. Zero results were found for these targets, not merely “not selected”.
- `french_horn_f/alondelon_natural_hunting_horn_call_cc0.wav` is a natural hunting horn, and `bb_trumpet/composingatnight_rotary_cornet_large_church_cc0.wav` is a rotary-valved cornet: both are marked ADJACENT and should not be treated as the catalog instrument without the root agent’s review.

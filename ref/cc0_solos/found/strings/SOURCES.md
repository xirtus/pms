# Found Solo Strings & Plucked — CC0 / Public Domain

New reference phrases added under `ref/cc0_solos/found/strings/<catalog_instrument_id>/` for the PMS strings + plucked instrument gaps. 
Only new files in this directory were written (17 WAVs + this manifest + `VALIDATION.json`). No existing file or `.gitignore` was edited.

**Round 2 (electric basses + koto) is documented separately in [ROUND2_SOURCES.md](ROUND2_SOURCES.md) / [ROUND2_VALIDATION.json](ROUND2_VALIDATION.json).** Round-1 content below is unchanged.

## Summary

- **Files:** 17 WAVs, 13 catalog instrument ids covered (`solo_violin` extra, `solo_viola`, `solo_bass`, `upright`, `classical_guitar`, `guitar_arpeggios`, `steel_guitar`, `twelve_string_guitar`, `banjo`, `mandolin`, `concert_harp`, `celtic_harp`, `sitar`).
- **Licenses verified from individual source pages/APIs:** **16 × CC0 1.0 Universal** + **1 × Public Domain Mark 1.0** = **17 files**, 0 CC-BY / CC-BY-SA / NC / unclear. No license was inferred from a search filter alone: every Freesound page was opened and its license block read; every Internet Archive item was read through `archive.org/metadata`.
- **Format:** all files 48,000 Hz, 16-bit signed little-endian PCM WAV (`pcm_s16le`), native channel layout preserved (mono stays mono, stereo stays stereo), 11.156–51.500 s, 1.07–9.77 MB (all < 15 MiB).
- **Validation:** every file checked with `ffprobe` and Python `wave` (sample width 2, rate 48000, non-empty, channels, duration, integer peak). **Zero clipped samples in all 17 files**; highest peak -0.648 dBFS (lowest -13.375 dBFS); all 17 SHA-256 values distinct.
- **Speech / accompaniment check:** each final excerpt was transcribed with `whisper.cpp` 1.9.6 + `ggml-tiny.en.bin`; outputs were only music labels (e.g. `[MUSIC PLAYING]`, `(gentle music)`) — no words/lyrics detected in any delivered file. This is a screening aid, not a formal proof of unaccompanied performance; see per-file limitations.
- **Processing rule applied:** excerpts cut at phrase boundaries where possible with only 30–40 ms boundary fades; dead air trimmed; otherwise level preserved. A single gain was applied only where needed to meet the peak <= -0.5 dBFS / zero-clip rule (three quiet recordings were raised; two hot recordings attenuated). Public Freesound HQ previews were used where the site requires login for the original; this is documented per file. No resynthesis, no synthetic extension, no denoising, no EQ, no compression.

### File inventory (relative links)

| Instrument id | File | Style (short) | Dur (s) | Ch | Peak dBFS | Size (B) | Final SHA-256 |
|---|---|---|---:|---:|---:|---:|---|
| `solo_violin` | [`solo_violin/christopher_brooks_violin_improv.wav`](solo_violin/christopher_brooks_violin_improv.wav) | violin — free improv | 36.750000 | 2 | -6.46 | 7056078 | `faf6d8b999799eba631196b93c2ecc33e442d175cb7a6d03d2696db0137ec2ff` |
| `solo_viola` | [`solo_viola/austin_larkin_racer_sessions_viola.wav`](solo_viola/austin_larkin_racer_sessions_viola.wav) | viola — harmonics/glissandi improv | 40.000000 | 2 | -12.67 | 7680078 | `4fe767da36f8e005cc18ad7de2e6bd12bd19422378acc3a2315554681668a6a7` |
| `solo_bass` | [`solo_bass/adam_goodwin_remnants_of_ouroboros.wav`](solo_bass/adam_goodwin_remnants_of_ouroboros.wav) | double bass — contemporary arco | 40.000000 | 2 | -13.37 | 7680078 | `e6e7b823d55fced09fed3c6cad2a45d7cc69c286b44b0cde8f07bb7e95f35bb6` |
| `upright` | [`upright/lostphosphene_double_bass_walking.wav`](upright/lostphosphene_double_bass_walking.wav) | upright — walking pizzicato | 40.000000 | 1 | -8.36 | 3840078 | `be817b1cb5af572c683c4861099a8adf11594a91832fc5295d8c5b43fa560be7` |
| `classical_guitar` | [`classical_guitar/brylie_oxley_nylon_phrase_variations.wav`](classical_guitar/brylie_oxley_nylon_phrase_variations.wav) | nylon guitar — phrase variations | 51.500000 | 1 | -6.14 | 4944078 | `ffb6bd237744d749f977caa29d1cd4aa004a4d614bcf92a4ce2cf7131f403b84` |
| `classical_guitar` | [`classical_guitar/amy_waltz_1890_parlor_guitar.wav`](classical_guitar/amy_waltz_1890_parlor_guitar.wav) | 1890 parlor guitar — historical waltz | 50.900000 | 2 | -0.75 | 9772878 | `d52ec567369107918e9168b23509615955ab9eb810752bb67616a8d3c5b76dd4` |
| `guitar_arpeggios` | [`guitar_arpeggios/brylie_oxley_tremolo_e_major.wav`](guitar_arpeggios/brylie_oxley_tremolo_e_major.wav) | nylon — tremolo arpeggio (E) | 40.000000 | 1 | -5.56 | 3840078 | `a79e83c8004e55de48a0d957bc4593bb711798a229e08dfb6e0336fb38177646` |
| `guitar_arpeggios` | [`guitar_arpeggios/barry_zweig_round_midnight_fingerstyle.wav`](guitar_arpeggios/barry_zweig_round_midnight_fingerstyle.wav) | jazz chord-melody solo guitar | 40.000000 | 2 | -1.13 | 7680078 | `6eea4057067181ee06dad2782157179cbdf8ddb614cb59c651b8dec3f5564adc` |
| `steel_guitar` | [`steel_guitar/garuda_steel_string_picking.wav`](steel_guitar/garuda_steel_string_picking.wav) | steel-string guitar — picked melody | 40.090479 | 2 | -1.98 | 7697450 | `05b9d30af115549d62015ab72beea5b9c73d3c4720fcdaef6c996adcef1a8e66` |
| `twelve_string_guitar` | [`twelve_string_guitar/dan_dust_and_scratches_blues.wav`](twelve_string_guitar/dan_dust_and_scratches_blues.wav) | 12-string acoustic blues | 40.000000 | 1 | -2.52 | 3840078 | `4864d2d92fe074379890046864bcaa2d9a7d0a3ce1047a0677d85efba2a523ef` |
| `banjo` | [`banjo/pflanigan_noodling_banjo.wav`](banjo/pflanigan_noodling_banjo.wav) | banjo — folk noodling | 22.505562 | 1 | -6.04 | 2160612 | `c67b085df91fc157ad5348aaf1c816aa1a619a658d302b2d173f29c4b6c527d4` |
| `mandolin` | [`mandolin/cottager_sad_mandolin.wav`](mandolin/cottager_sad_mandolin.wav) | mandolin — bluegrass/folk melody | 49.000000 | 2 | -0.65 | 9408078 | `694c6975c98b42c4b99d93c797f178f3c086886932a07882e19ee0e2650b4555` |
| `mandolin` | [`mandolin/seufert_coastal_mandolin.wav`](mandolin/seufert_coastal_mandolin.wav) | mandolin — coastal folk sketch | 40.000000 | 2 | -2.60 | 7680078 | `351d6c18684e6e4dc45aad64727091b5330f6bdba8bd9fa1e82ccaac30aecde8` |
| `concert_harp` | [`concert_harp/ina_zdorovetchi_bach_bwv825_prelude.wav`](concert_harp/ina_zdorovetchi_bach_bwv825_prelude.wav) | concert harp — Bach BWV 825 Prelude | 45.000000 | 2 | -5.81 | 8640078 | `04e55a2916794efffd60e42969e262664e785a57e607ad67739f5f8cfed2202e` |
| `celtic_harp` | [`celtic_harp/chalicewell_little_celtic_harp.wav`](celtic_harp/chalicewell_little_celtic_harp.wav) | Celtic harp — German folk tune | 34.730688 | 2 | -0.83 | 6668370 | `ecd6d0ee9a3631489b2fd3337093b9d2e62bb9d2d038a52d3c58e1afe510958b` |
| `celtic_harp` | [`celtic_harp/rhamby_harp_for_cc.wav`](celtic_harp/rhamby_harp_for_cc.wav) | harp — short melody | 11.156000 | 1 | -2.83 | 1071054 | `d937031433d6ebc96ea9592feeebb6c683124980aa552065b4fd1317b4e218a8` |
| `sitar` | [`sitar/zozzy_sitarscape.wav`](sitar/zozzy_sitarscape.wav) | sitar — ambient soundscape | 30.048979 | 2 | -1.95 | 5769482 | `f838b8d7044e4c21bb9e8e812a20d8f8d5711e947fdc01da68ddca7311f56d64` |

## Detailed provenance

### 1. `solo_violin` — [`solo_violin/christopher_brooks_violin_improv.wav`](solo_violin/christopher_brooks_violin_improv.wav)
- **Instrument id:** `solo_violin`  ·  **Style:** solo violin — free improvisation (extended glissandi, dynamic range, tonal variation)
- **Title:** violin improv.wav
- **Performer / credit:** christopherbrooks (Freesound uploader; describes it as "me improvising")
- **Source page URL:** https://freesound.org/people/christopherbrooks/sounds/276887/
- **Direct download URL used:** https://cdn.freesound.org/previews/276/276887_5315012-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal. Individual Freesound sound page displays the license block "Creative Commons 0" linking to http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19; not just the search filter).
- **Original upload metadata / duration / downloaded source:** Uploaded WAV, 96 kHz, 16-bit, stereo, 36.750 s, 13.5 MB. Downloaded public HQ preview (Ogg Vorbis, 96 kHz stereo, 36.750 s, 971,020 B, ~211 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -i 276887.ogg -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 christopher_brooks_violin_improv.wav  # full file used (no trim, no gain)`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 36.750000 s, 7056078 bytes, peak -6.46 dBFS, RMS -25.4 dBFS, clipped samples = 0.
- **Final SHA-256:** `faf6d8b999799eba631196b93c2ecc33e442d175cb7a6d03d2696db0137ec2ff`
- **Quality notes / limitations:** Extra style entry (not one of the primary targets). "recording on an old italian violin of me improvising, exploring dynamic range, free rhythms, tonal variation, and glissandi"; recorded at home with a Zoom H4n and a small amount of Audacity reverb. No speech (whisper.cpp tiny.en only produced music tags). Public HQ preview, not the original WAV (no Freesound login). Full phrase preserved.

### 2. `solo_viola` — [`solo_viola/austin_larkin_racer_sessions_viola.wav`](solo_viola/austin_larkin_racer_sessions_viola.wav)
- **Instrument id:** `solo_viola`  ·  **Style:** solo viola — free improvisation / extended technique: natural harmonics, glissando, overtone lattice
- **Title:** Racer Sessions - Austin Larkin (solo track "Austin Larkin.mp3")
- **Performer / credit:** Austin Larkin (viola)
- **Source page URL:** https://archive.org/details/RacerSessions-AustinLarkin12062015
- **Direct download URL used:** https://archive.org/download/RacerSessions-AustinLarkin12062015/Austin%20Larkin.mp3
- **License / exact evidence:** Public Domain Mark 1.0 — Internet Archive metadata `licenseurl`: http://creativecommons.org/publicdomain/mark/1.0/ (item uploaded by racersessions@gmail.com). NOT a CC0 deed; used as public-domain declaration.
- **Original upload metadata / duration / downloaded source:** MP3, 44.1 kHz, stereo, 1,270.455 s, 16,506,368 B (one 21:10 solo-set track). The item also has 12 separate "Improv" group tracks; those were not used.
- **Conversion / trim command:** `ffmpeg -y -v error -ss 70 -i "Austin Larkin.mp3" -t 40 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=39.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 austin_larkin_racer_sessions_viola.wav`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 40.000000 s, 7680078 bytes, peak -12.67 dBFS, RMS -36.9 dBFS, clipped samples = 0.
- **Final SHA-256:** `4fe767da36f8e005cc18ad7de2e6bd12bd19422378acc3a2315554681668a6a7`
- **Quality notes / limitations:** Excerpt = 1:10–1:50. The recording begins with a spoken artist introduction; whisper.cpp tiny.en finds speech only in the first ~46.5 s and labels the rest music (the excerpt itself produced only music tags). Item description: "I'll begin this week's session on the viola by creating a duality of a natural harmonic on one string and a node on a parallel adjacent string... Succeeding this will be a piece for violin". Excerpt is taken from the early viola section. LIMITATIONS: live audience/room recording with a clearly audible broadband noise floor (mono sounding; file is stereo), RMS about -37 dBFS in this passage; level preserved, not normalized. Instrument identity follows the performer's own description; not confirmed by ear. This is the strongest available clean-ish CC0/PD unaccompanied viola phrase found; see rejected candidates for the PhonosUPF processed viola alternatives.

### 3. `solo_bass` — [`solo_bass/adam_goodwin_remnants_of_ouroboros.wav`](solo_bass/adam_goodwin_remnants_of_ouroboros.wav)
- **Instrument id:** `solo_bass`  ·  **Style:** solo double bass — contemporary / experimental bowed (arco) long tones and harmonic texture
- **Title:** Remnants of Ouroboros
- **Performer / credit:** Adam Goodwin (composer / credited artist; performer not separately credited in item metadata)
- **Source page URL:** https://archive.org/details/RemnantsOfOuroboros
- **Direct download URL used:** https://archive.org/download/RemnantsOfOuroboros/RemnantsOfOurbrs1stMondayMp3.mp3
- **License / exact evidence:** CC0 1.0 Universal — Internet Archive metadata `licenseurl`: http://creativecommons.org/publicdomain/zero/1.0/ (item description: "double bass solo composed by Adam Goodwin. Composed 2009, revised 2010. An exploration inside and outside of a pitch.").
- **Original upload metadata / duration / downloaded source:** MP3, 44.1 kHz, stereo, 597.525 s, 14,344,694 B; the item also has an Ogg Vorbis version. Downloaded the MP3 (higher-bitrate of the two public derivatives).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 122 -i RemnantsOfOurbrs1stMondayMp3.mp3 -t 40 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=39.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 adam_goodwin_remnants_of_ouroboros.wav`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 40.000000 s, 7680078 bytes, peak -13.37 dBFS, RMS -29.8 dBFS, clipped samples = 0.
- **Final SHA-256:** `e6e7b823d55fced09fed3c6cad2a45d7cc69c286b44b0cde8f07bb7e95f35bb6`
- **Quality notes / limitations:** Excerpt = 2:02–2:42 of the 9:57 piece (a slowly swelling bowed passage with rich upper harmonics). Very quiet excerpt: level preserved (peak -13.37, RMS ~-30 dBFS); no speech (whisper music tags only). LIMITATIONS: MP3 upload (no lossless master in item), performer not separately named, contemporary non-tonal texture rather than a conventional melody phrase. No accompaniment is described in the item metadata.

### 4. `upright` — [`upright/lostphosphene_double_bass_walking.wav`](upright/lostphosphene_double_bass_walking.wav)
- **Instrument id:** `upright`  ·  **Style:** upright bass — unedited walking pizzicato practice/improv (jazz/blues)
- **Title:** Double bass 1.aif
- **Performer / credit:** lostphosphene (Freesound uploader; "recorded some double bass un-edited")
- **Source page URL:** https://freesound.org/people/lostphosphene/sounds/253965/
- **Direct download URL used:** https://cdn.freesound.org/previews/253/253965_4587471-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" → http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / duration / downloaded source:** Uploaded AIFF, 44.1 kHz, 16-bit, mono, 100.850 s, 8.5 MB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz mono, 100.851 s, 955,532 B, ~75.8 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 3.0 -i 253965.ogg -t 40 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=39.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 lostphosphene_double_bass_walking.wav`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 40.000000 s, 3840078 bytes, peak -8.36 dBFS, RMS -20.9 dBFS, clipped samples = 0.
- **Final SHA-256:** `be817b1cb5af572c683c4861099a8adf11594a91832fc5295d8c5b43fa560be7`
- **Quality notes / limitations:** Excerpt = 0:03–0:43. Bass enters at ~2.65 s after leading silence; 3.0 s start trims that. Tags: Upright, bass, contrabass, double, walking. Genuine acoustic double bass walking-line performance (not electric), unedited, mono. No speech. LIMITATIONS: public HQ preview is only ~76 kbps Vorbis (cannot fetch original WAV without login), mono; audible room noise. Level preserved.

### 5. `classical_guitar` — [`classical_guitar/brylie_oxley_nylon_phrase_variations.wav`](classical_guitar/brylie_oxley_nylon_phrase_variations.wav)
- **Instrument id:** `classical_guitar`  ·  **Style:** classical guitar — nylon-string variations on a few musical phrases
- **Title:** Brylie Christopher Oxley - guitar - 2018-03-31 (track c)
- **Performer / credit:** Brylie Christopher Oxley
- **Source page URL:** https://archive.org/details/BrylieChristopherOxleyGuitar20180331c
- **Direct download URL used:** https://archive.org/download/BrylieChristopherOxleyGuitar20180331c/BrylieChristopherOxley-guitar-2018-03-31c.flac
- **License / exact evidence:** CC0 1.0 Universal — Internet Archive metadata `licenseurl`: http://creativecommons.org/publicdomain/zero/1.0/; creator Brylie Christopher Oxley, uploader brylie@gnumedia.org.
- **Original upload metadata / duration / downloaded source:** FLAC, 44.1 kHz, mono, 55.130 s, 2,259,412 B (downloaded the lossless original). Item description: "Variations on a few musical phrases. Yamaha C-40 nylon string acoustic."
- **Conversion / trim command:** `ffmpeg -y -v error -ss 1.3 -i BrylieChristopherOxley-guitar-2018-03-31c.flac -t 51.5 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=51.460:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 brylie_oxley_nylon_phrase_variations.wav`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 51.500000 s, 4944078 bytes, peak -6.14 dBFS, RMS -24.8 dBFS, clipped samples = 0.
- **Final SHA-256:** `ffb6bd237744d749f977caa29d1cd4aa004a4d614bcf92a4ce2cf7131f403b84`
- **Quality notes / limitations:** Excerpt = 1.3–52.8 s of the 55.13 s take, removing the leading ~1.5 s and trailing ~2 s of room silence while keeping the full played phrase set. Solo nylon string guitar. LIMITATIONS: home recording, mono, audible noise floor; excerpt ends with a short fade at the natural tail. No speech.

### 6. `classical_guitar` — [`classical_guitar/amy_waltz_1890_parlor_guitar.wav`](classical_guitar/amy_waltz_1890_parlor_guitar.wav)
- **Instrument id:** `classical_guitar`  ·  **Style:** classical / historical American parlor guitar (19th-century-style waltz)
- **Title:** Amy Waltz Nov 12 2012  (track "Amy Waltz (Nov 12 2012)")
- **Performer / credit:** Performer not named in item metadata; uploader Lucas Gonze. Piece: "Amy Waltz" (1854) by D. E. Jannon, played on an 1890 parlor guitar.
- **Source page URL:** https://archive.org/details/AmyWaltzNov122012
- **Direct download URL used:** https://archive.org/download/AmyWaltzNov122012/Amy-Waltz-Nov-12-2012.mp3
- **License / exact evidence:** CC0 1.0 Universal — Internet Archive metadata `licenseurl`: http://creativecommons.org/publicdomain/zero/1.0/ (uploader lucas@gonze.com).
- **Original upload metadata / duration / downloaded source:** MP3, 44.1 kHz, stereo, 53.000 s, 2,198,679 B.
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0.05 -i Amy-Waltz-Nov-12-2012.mp3 -t 50.9 -af "volume=11dB,afade=t=in:st=0:d=0.03,afade=t=out:st=50.860:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 amy_waltz_1890_parlor_guitar.wav`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 50.900000 s, 9772878 bytes, peak -0.75 dBFS, RMS -19.3 dBFS, clipped samples = 0.
- **Final SHA-256:** `d52ec567369107918e9168b23509615955ab9eb810752bb67616a8d3c5b76dd4`
- **Quality notes / limitations:** Excerpt = 0.05–50.95 s, nearly the whole 53 s track (trims trailing silence). Source was very quiet: single +11 dB gain applied (peak -0.75 dBFS, zero clips after gain); otherwise unprocessed. Description: "Sorta kinda classical guitar. Historical Americana: 1854 composition ... played on 1890 parlor guitar. The mood ... fast, light, jittery." No speech. LIMITATIONS: performer not explicitly credited, MP3 source, room noise lifted by the gain.

### 7. `guitar_arpeggios` — [`guitar_arpeggios/brylie_oxley_tremolo_e_major.wav`](guitar_arpeggios/brylie_oxley_tremolo_e_major.wav)
- **Instrument id:** `guitar_arpeggios`  ·  **Style:** classical guitar — continuous tremolo arpeggio pattern in E major (nylon string)
- **Title:** Brylie Christopher Oxley guitar 2018-05-20 (tremolo pattern in key of E)
- **Performer / credit:** Brylie Christopher Oxley
- **Source page URL:** https://archive.org/details/BrylieChristopherOxleyGuitar20180520
- **Direct download URL used:** https://archive.org/download/BrylieChristopherOxleyGuitar20180520/BrylieChristopherOxley-guitar-2018-05-20.flac
- **License / exact evidence:** CC0 1.0 Universal — Internet Archive metadata `licenseurl`: http://creativecommons.org/publicdomain/zero/1.0/; creator Brylie Christopher Oxley.
- **Original upload metadata / duration / downloaded source:** FLAC, 44.1 kHz, mono, 140.789 s, 6,304,658 B. Description: "Tremolo pattern in key of E on nylon string guitar (Yamaha C-40)."
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0 -i BrylieChristopherOxley-guitar-2018-05-20.flac -t 40 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=39.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 brylie_oxley_tremolo_e_major.wav`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 40.000000 s, 3840078 bytes, peak -5.56 dBFS, RMS -23.7 dBFS, clipped samples = 0.
- **Final SHA-256:** `a79e83c8004e55de48a0d957bc4593bb711798a229e08dfb6e0336fb38177646`
- **Quality notes / limitations:** Excerpt = 0:00–0:40 of a 140.8 s continuous tremolo session. Solo nylon guitar. LIMITATIONS: home recording, mono, audible noise floor; recording continues beyond excerpt; short fades at boundaries. No speech.

### 8. `guitar_arpeggios` — [`guitar_arpeggios/barry_zweig_round_midnight_fingerstyle.wav`](guitar_arpeggios/barry_zweig_round_midnight_fingerstyle.wav)
- **Instrument id:** `guitar_arpeggios`  ·  **Style:** jazz / fingerstyle chord-melody solo guitar (live)
- **Title:** 'Round Midnight (solo guitar, La Belle Epoque cafe, Los Feliz CA, 1996-09-26)
- **Performer / credit:** Barry Zweig (guitar); composed by Thelonious Monk; transcribed for guitar by Barry Zweig
- **Source page URL:** https://archive.org/details/bzguitar_roundmidnight
- **Direct download URL used:** https://archive.org/download/bzguitar_roundmidnight/C4-S1-BZweigSolo_RoundMidnight_9-26-96.flac
- **License / exact evidence:** CC0 1.0 Universal — Internet Archive metadata `licenseurl`: http://creativecommons.org/publicdomain/zero/1.0/ (creator Barry Zweig, uploader tryworks@gmail.com).
- **Original upload metadata / duration / downloaded source:** FLAC, 96 kHz, stereo, 153.390 s, 57,023,795 B (downloaded the lossless original; item also has WAV/MP3).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 40.5 -i C4-S1-BZweigSolo_RoundMidnight_9-26-96.flac -t 40 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=39.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 barry_zweig_round_midnight_fingerstyle.wav`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 40.000000 s, 7680078 bytes, peak -1.13 dBFS, RMS -16.4 dBFS, clipped samples = 0.
- **Final SHA-256:** `6eea4057067181ee06dad2782157179cbdf8ddb614cb59c651b8dec3f5564adc`
- **Quality notes / limitations:** Excerpt = 0:40.5–1:20.5 of the 2:33 performance. Solo jazz guitar at a cafe (live audience/room ambience); description says "Solo guitar performance ... at La Belle Epoque cafe in Los Feliz, California". LIMITATIONS: instrument model and picking technique not stated (jazz chord-melody, standard guitar; filename uses "fingerstyle" as style label); room ambience; not a classical-guitar recording. No speech.

### 9. `steel_guitar` — [`steel_guitar/garuda_steel_string_picking.wav`](steel_guitar/garuda_steel_string_picking.wav)
- **Instrument id:** `steel_guitar`  ·  **Style:** steel-string acoustic guitar — fingerpicked melody (clean)
- **Title:** acoustic guitar melody picking relaxing
- **Performer / credit:** Garuda1982 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/Garuda1982/sounds/523825/
- **Direct download URL used:** https://cdn.freesound.org/previews/523/523825_2061858-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" → http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / duration / downloaded source:** Uploaded WAV, 96 kHz, 24-bit, stereo, 40.090 s, 22.0 MB. Downloaded public HQ preview (Ogg Vorbis, 96 kHz stereo, 40.090 s, 1,023,372 B, ~204 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -i 523825.ogg -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 garuda_steel_string_picking.wav  # full file used (no trim, gain, or fades)`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 40.090479 s, 7697450 bytes, peak -1.98 dBFS, RMS -20.1 dBFS, clipped samples = 0.
- **Final SHA-256:** `05b9d30af115549d62015ab72beea5b9c73d3c4720fcdaef6c996adcef1a8e66`
- **Quality notes / limitations:** Interpretation: repo catalog id `steel_guitar` is the steel-string acoustic guitar (the existing ref/world_plucked steel_guitar folder also contains steel-string acoustic plucks). Description: "acoustic guitar melody picking recorded with Olympus LS-P4. Guitar is a Simon & Patrick woodland pro." Freesound tags include `steel`. Full 40.09 s file, solo, no speech (whisper music tags only). LIMITATIONS: public HQ preview, not original WAV; mild outdoor/room ambience.

### 10. `twelve_string_guitar` — [`twelve_string_guitar/dan_dust_and_scratches_blues.wav`](twelve_string_guitar/dan_dust_and_scratches_blues.wav)
- **Instrument id:** `twelve_string_guitar`  ·  **Style:** 12-string acoustic guitar — instrumental acoustic blues
- **Title:** dust and scratches
- **Performer / credit:** "dan" (Internet Archive creator field; uploader ramontheloved@gmail.com)
- **Source page URL:** https://archive.org/details/DustAndScratches
- **Direct download URL used:** https://archive.org/download/DustAndScratches/DustAndScratches.mp3
- **License / exact evidence:** CC0 1.0 Universal — Internet Archive metadata `licenseurl`: http://creativecommons.org/publicdomain/zero/1.0/. Description: "acoustic instrumental blues recording using a 12 string acoustic guitar, recorded in calinan, davao city on october 2012, philippines".
- **Original upload metadata / duration / downloaded source:** MP3, 8,000 Hz, mono, 473.922 s, 3,794,330 B. The item has only MP3 and an Ogg Vorbis derivative; both are 8 kHz (no higher-quality file in the item).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 220 -i DustAndScratches.mp3 -t 40 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=39.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 dan_dust_and_scratches_blues.wav`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 40.000000 s, 3840078 bytes, peak -2.52 dBFS, RMS -22.2 dBFS, clipped samples = 0.
- **Final SHA-256:** `4864d2d92fe074379890046864bcaa2d9a7d0a3ce1047a0677d85efba2a523ef`
- **Quality notes / limitations:** Excerpt = 3:40–4:20. Solo 12-string acoustic instrumental blues; no speech (whisper music tags only). LIMITATIONS: source is 8 kHz (telephone-quality bandwidth, energy ends at 4 kHz after upsample to 48 kHz) — a serious fidelity limitation; include only if the low fidelity is acceptable to the analysis workflow. The 40 s excerpt peaks at -2.52 dBFS with zero clips, so no gain was needed.

### 11. `banjo` — [`banjo/pflanigan_noodling_banjo.wav`](banjo/pflanigan_noodling_banjo.wav)
- **Instrument id:** `banjo`  ·  **Style:** banjo — informal old-time / folk solo noodles (field recording)
- **Title:** 070714 banjo.mp3
- **Performer / credit:** pflanigan (Freesound uploader)
- **Source page URL:** https://freesound.org/people/pflanigan/sounds/390309/
- **Direct download URL used:** https://cdn.freesound.org/previews/390/390309_6132202-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" → http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / duration / downloaded source:** Uploaded MP3, 44.1 kHz, mono, 22.505 s, 222 KB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz mono, 22.506 s, 251,045 B, ~89 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -i 390309.ogg -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 pflanigan_noodling_banjo.wav  # full file used (no trim or gain)`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 22.505562 s, 2160612 bytes, peak -6.04 dBFS, RMS -25.6 dBFS, clipped samples = 0.
- **Final SHA-256:** `c67b085df91fc157ad5348aaf1c816aa1a619a658d302b2d173f29c4b6c527d4`
- **Quality notes / limitations:** Full 22.51 s file; description "Noodling on the banjo"; tags banjo, field-recording, music, plucking. Solo unaccompanied banjo, no speech (whisper only "[Music]"). LIMITATIONS: informal field recording with background room noise; HQ preview bitrate ~89 kbps; MP3 origin.

### 12. `mandolin` — [`mandolin/cottager_sad_mandolin.wav`](mandolin/cottager_sad_mandolin.wav)
- **Instrument id:** `mandolin`  ·  **Style:** mandolin — bluegrass/folk sad melody with light reverb
- **Title:** Sad Mandolin.aif
- **Performer / credit:** cottager (Freesound uploader; "I played the instrument")
- **Source page URL:** https://freesound.org/people/cottager/sounds/90058/
- **Direct download URL used:** https://cdn.freesound.org/previews/90/90058_1454243-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" → http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / duration / downloaded source:** Uploaded AIFF, 44.1 kHz, 16-bit, stereo, 55.263 s, 9.3 MB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz stereo, 55.263 s, 1,178,819 B, ~171 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 2.6 -i 90058.ogg -t 49.0 -af "volume=8dB,afade=t=in:st=0:d=0.03,afade=t=out:st=48.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 cottager_sad_mandolin.wav`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 49.000000 s, 9408078 bytes, peak -0.65 dBFS, RMS -24.9 dBFS, clipped samples = 0.
- **Final SHA-256:** `694c6975c98b42c4b99d93c797f178f3c086886932a07882e19ee0e2650b4555`
- **Quality notes / limitations:** Excerpt = 2.6–51.6 s; trims 2.6 s leading silence. Description: played into a high-quality mono mic with preamp, then some reverb added. Source was quiet; single +8 dB gain applied (peak -0.65 dBFS, 0 clips). LIMITATIONS: light added reverb, very quiet source, preview transcode; silence gaps inside the raw 55 s file (part of the performance). No speech.

### 13. `mandolin` — [`mandolin/seufert_coastal_mandolin.wav`](mandolin/seufert_coastal_mandolin.wav)
- **Instrument id:** `mandolin`  ·  **Style:** mandolin — folk / sea-shanty sketch, solo
- **Title:** coastalmandolin.wav  ("Coastal Mandolin")
- **Performer / credit:** Christopher Seufert (mooncusser; description: "© Christopher Seufert")
- **Source page URL:** https://freesound.org/people/mooncusser/sounds/646002/
- **Direct download URL used:** https://cdn.freesound.org/previews/646/646002_7099811-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" → http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19). Description invites credit but the license is CC0.
- **Original upload metadata / duration / downloaded source:** Uploaded WAV, 44.1 kHz, 16-bit, stereo, 76.285 s, 12.9 MB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz stereo, 76.286 s, 1,389,775 B, ~146 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0 -i 646002.ogg -t 40 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=39.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 seufert_coastal_mandolin.wav`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 40.000000 s, 7680078 bytes, peak -2.60 dBFS, RMS -23.1 dBFS, clipped samples = 0.
- **Final SHA-256:** `351d6c18684e6e4dc45aad64727091b5330f6bdba8bd9fa1e82ccaac30aecde8`
- **Quality notes / limitations:** Excerpt = 0:00–0:40 of a 1:16 solo mandolin sketch. No speech (whisper produced only "(upbeat music)"). LIMITATIONS: preview transcode; informal sketch with some room/breath noise. Good level (peak -2.60 dBFS), no gain needed.

### 14. `concert_harp` — [`concert_harp/ina_zdorovetchi_bach_bwv825_prelude.wav`](concert_harp/ina_zdorovetchi_bach_bwv825_prelude.wav)
- **Instrument id:** `concert_harp`  ·  **Style:** Baroque classical — solo pedal/concert harp, BWV 825 Prelude
- **Title:** 01_BWV_825_Prelude.flac — J. S. Bach, Partita No. 1 in B-flat major, BWV 825: Prelude (harp)
- **Performer / credit:** Ina Zdorovetchi (harp)
- **Source page URL:** https://archive.org/details/Ina_11_21_2010
- **Direct download URL used:** https://archive.org/download/Ina_11_21_2010/01_BWV_825_Prelude.flac
- **License / exact evidence:** CC0 1.0 Universal — Internet Archive metadata `licenseurl`: http://creativecommons.org/publicdomain/zero/1.0/ (uploader tom.k@archive.org). Item description: "Ina Zdorovetchi performs Bach, Tournier, Hindemith, Liszt, and Alvars at Brown Hall, Boston MA, November 21st 2010. -24bit 96khz binaural recording".
- **Original upload metadata / duration / downloaded source:** FLAC, 96 kHz, 24-bit, stereo, 116.000 s, 42,070,609 B (lossless original).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 1.5 -i 01_BWV_825_Prelude.flac -t 45 -af "volume=-0.6dB,afade=t=in:st=0:d=0.03,afade=t=out:st=44.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 ina_zdorovetchi_bach_bwv825_prelude.wav`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 45.000000 s, 8640078 bytes, peak -5.81 dBFS, RMS -23.7 dBFS, clipped samples = 0.
- **Final SHA-256:** `04e55a2916794efffd60e42969e262664e785a57e607ad67739f5f8cfed2202e`
- **Quality notes / limitations:** Excerpt = 0:01.5–0:46.5 of the 1:56 Prelude (trims the leading room tone). Live solo harp recital in a resonant hall, binaural 96k/24-bit original. Single -0.6 dB gain to ensure peak <= -0.5 dBFS. No speech (whisper gentle-music tags). LIMITATIONS: live hall ambience/audience noise is present; excerpt boundaries faded 30–40 ms.

### 15. `celtic_harp` — [`celtic_harp/chalicewell_little_celtic_harp.wav`](celtic_harp/chalicewell_little_celtic_harp.wav)
- **Instrument id:** `celtic_harp`  ·  **Style:** Celtic/folk harp — "Viel Glück und viel Segen" tune
- **Title:** viel glück und viel segen.mp3
- **Performer / credit:** ChaliceWell (Freesound uploader; "with my little celtic harp")
- **Source page URL:** https://freesound.org/people/ChaliceWell/sounds/579087/
- **Direct download URL used:** https://cdn.freesound.org/previews/579/579087_11309845-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" → http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / duration / downloaded source:** Uploaded MP3, 44.1 kHz, stereo, 34.730 s, 547.7 KB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz stereo, 34.731 s, 508,839 B, ~117 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -i 579087.ogg -af "volume=9.7dB" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 chalicewell_little_celtic_harp.wav  # full file, no trim`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 34.730688 s, 6668370 bytes, peak -0.83 dBFS, RMS -26.0 dBFS, clipped samples = 0.
- **Final SHA-256:** `ecd6d0ee9a3631489b2fd3337093b9d2e62bb9d2d038a52d3c58e1afe510958b`
- **Quality notes / limitations:** Full 34.73 s. Source very quiet (peak -10.51 dBFS); one +9.7 dB gain applied → peak -0.83 dBFS, zero clips. Solo little Celtic harp, no speech (whisper "gentle music"). LIMITATIONS: home recording, quiet source, MP3 → HQ Ogg preview, room noise raised by gain; instrument described only as "my little celtic harp".

### 16. `celtic_harp` — [`celtic_harp/rhamby_harp_for_cc.wav`](celtic_harp/rhamby_harp_for_cc.wav)
- **Instrument id:** `celtic_harp`  ·  **Style:** harp — short solo melody (folk harp; instrument simply called "harp")
- **Title:** HarpForCC.mp3
- **Performer / credit:** rhamby (Freesound uploader; "A short melody I recorded on harp and edited in Audacity")
- **Source page URL:** https://freesound.org/people/rhamby/sounds/562617/
- **Direct download URL used:** https://cdn.freesound.org/previews/562/562617_12628157-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" → http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / duration / downloaded source:** Uploaded MP3, 44.1 kHz, mono, 11.156 s, 163.7 KB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz mono, 11.156 s, 123,302 B, ~88 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -i 562617.ogg -af "volume=-3dB" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 rhamby_harp_for_cc.wav  # full file, no trim`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 11.156000 s, 1071054 bytes, peak -2.83 dBFS, RMS -15.2 dBFS, clipped samples = 0.
- **Final SHA-256:** `d937031433d6ebc96ea9592feeebb6c683124980aa552065b4fd1317b4e218a8`
- **Quality notes / limitations:** Full 11.16 s (above the 8 s minimum but short). Freesound original decodes slightly over full scale (source peak +0.17 dBFS, ~258 clipped samples over 11 s); one -3 dB gain brings the final WAV to peak -2.83 dBFS / 0 clips. LIMITATIONS: mild source clipping distortion remains; mono; instrument is not explicitly IDed as Celtic (placed here as the closest harp-style peer, alongside the explicit celtic-harp file).

### 17. `sitar` — [`sitar/zozzy_sitarscape.wav`](sitar/zozzy_sitarscape.wav)
- **Instrument id:** `sitar`  ·  **Style:** sitar — ambient sitar soundscape (heavily resonant)
- **Title:** sitarscape.mp3
- **Performer / credit:** Zozzy (Freesound uploader; performer not explicitly credited)
- **Source page URL:** https://freesound.org/people/Zozzy/sounds/56649/
- **Direct download URL used:** https://cdn.freesound.org/previews/56/56649_91975-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" → http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / duration / downloaded source:** Uploaded MP3, 48 kHz, stereo, 30.060 s, 621.6 KB. Downloaded public HQ preview (Ogg Vorbis, 48 kHz stereo, 30.049 s, 590,524 B, ~157 kbps).
- **Conversion / trim command:** `ffmpeg -y -v error -i 56649.ogg -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 zozzy_sitarscape.wav  # full file, no trim or gain`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 30.048979 s, 5769482 bytes, peak -1.95 dBFS, RMS -19.0 dBFS, clipped samples = 0.
- **Final SHA-256:** `f838b8d7044e4c21bb9e8e812a20d8f8d5711e947fdc01da68ddca7311f56d64`
- **Quality notes / limitations:** Full 30.05 s. Description only "ambient sitar soundscape"; tags ambient, sitar. Solo single melodic string instrument with long resonant/ambient tails; no speech (whisper "[MUSIC PLAYING]"). LIMITATIONS (significant): no performer/recording-chain details, heavy reverb/ambient treatment, and tonal authenticity cannot be independently confirmed from metadata — the least certain entry in this batch. Included only to begin covering the sitar target; the root agent may drop it without affecting any other file.

## Searched but NOT filled (new files)

- **`koto`** — no new clean CC0/PD solo phrase accepted. Freesound CC0 searches (`koto`, `koto solo`, `koto melody`, `koto traditional`) returned only the already-referenced `RutgerMuller` session (used in `ref/world_plucked/koto/`) and synth/processed/duet entries (Freesound 416059 Syntheway virtual koto VST; 712013 "the hidden temple" = ney flute + Chinese harp sound + digital percussion; 365261 taishogoto, a different instrument; 720017 CC0=false). Internet Archive CC0 `koto` hits were koto ensembles/game soundtracks, not solo field recordings; Commons `filetype:audio koto` returned no files. **Zero new koto files.**
- **`guzheng`** — no new clean CC0/PD solo phrase accepted. Freesound `guzheng`/`chinese zither` CC0 hits beyond already-referenced 472707/396868 were plugin/synth compositions ("made with extraordinary plugins erhu guzheng yangquin", 573972; "uses Guzheng instrument and some plugins", 664200; 521367), and 666269 is a short 8.8 s synthetic chop. IA CC0 search returned 0; Commons `filetype:audio guzheng` returned no CC0/PD music. **Zero new guzheng files.**
- **`oud`** — no new clean CC0/PD solo phrase accepted. Freesound CC0 oud hits were processed/sample-loop works: 386064 "Oud Lute Verbscape 2" (reversed, long reverb/delay), 160461 "Oud.wav" (short Akai-loop samples + artificial/synthetic decay, 51 s silence, clipping), 424388 "GO Z GO" (also contains clarinet), 128355 (oud + ney). Internet Archive CC0 `oud` hits were unrelated; Commons `filetype:audio oud` produced only Dutch pronunciation files. **Zero new oud files.**
- **Pedal/lap steel** — no new clean solo lap/pedal-steel recording accepted. Freesound CC0 "steel guitar"/"slide guitar"/"pedal steel" hits were modeled SoundFonts/demos, Morphagene reels, or multi-instrument/backing tracks; the delivered `steel_guitar` file is steel-string **acoustic guitar** (the interpretation used by the repo's existing `ref/world_plucked/steel_guitar/`). No lap-steel folder was created. **Zero lap/pedal-steel files.**
- (Lower priority, not attempted exhaustively: extra solo cello in rock/jazz/folk — no candidate searched/added; `solo_violin` extra was filled with the free-improvisation recording above.)

## Rejected candidates (brief)

- **PhonosUPF viola sequences/glissandi** (Freesound 502747–502749, 502731, 502730, 495724, 495935/36/43, 502743, 495940, 495944 …) — CC0 but descriptions say "viola processed samples remix" / "pitch processed" / "band filtered"; clean natural timbre not preserved → rejected in favour of Austin Larkin. The 6.67 s (628823) and 4.34 s (628821) unprocessed viola items from owstu are below the 8 s minimum.
- **Freesound 572522 "Upright"** — "Made in Ample Bass" (sampled/synth bass) → reject. **648744 "brush & upright"** — drums + bass → reject. **613392/613393/613394/613390/613395** elzozo upright loops — processed/electronic-tagged loop files, broad-band/synth-like spectra, not clean solo natural bass → reject.
- **Freesound 516652 "Violin Solo: Little Sad Story (Concert Hall)"** — "Made by FL Studio +FXs"; **575619** — synthetic/cinematic violin → reject as not verified human solo. **135128 "Denver Belle"** — violin with guitar backup (plus clipping) → reject (accompaniment).
- **Freesound 509495 "Banjo Melody.wav"** — "Midi Banjo melody" → synthetic reject. **411781 "Banjo Improv"** — smartphone detuned banjo; decoded source has 345 clipped samples and 12 s of silence → not used (alternate: pflanigan). **162700 "Mandolin Riff (with ambiance)"** — party recording, tags laughing/laughter → voices/ambience reject.
- **Freesound harp candidates 505063/505064** ("Reason orchestral soundbank"), **436129** (Harp SoundFont + SFZ Player), **608955 "Branches Of The Autumn Sun"** & **638626 "Reflective River"** (Sonokinetic Arpeggio / Music Boxes libraries), **682451 "harp melody"** (Beepbox loop) → sampled/synth, reject. **362419/365423** are individual harp samples, not phrases. **415448** is Swar SanGam (swandam), not concert harp (and rejected as instrument mismatch).
- **IA "PatrickBall" (Music of Turlough O'Carolan, 6h joined mp3)** — third-party uploader `gusj55002@gmail.com`, CC0 tag on a commercial album joined by audio-joiner.com, creator field Patrick Ball; provenance/authority doubtful → reject.
- **Freesound 571988 "12-string-135bpm.wav"** — "just two 12 string guitars playing a gentle riff" (duo, not single solo instrument) → reject. **360725 "12 String Acoustic Hard Rock Octaver Riff"** — uses octaver effect / semi-acoustic 12-string → not natural clean; not used. **markiboy123 422047, kvgarlic 135829, Zesty17 669114, makenoisemusic 815574** — already referenced in ref/world_plucked/twelve_string → duplicate avoided.
- **Freesound 573972/664200/521367 neolein guzheng tracks** — plugin-based; **712013 the hidden temple** — not solo koto; **396903/396868** Pufermufin — already referenced in ref/world_plucked/guzheng.
- **Wikimedia Commons viola audio** — "Viola CGDA.ogg" is CC-BY-SA 4.0; "Viola.ogg" CC-BY-SA 2.5; "Viola-walshimprov.ogg" CC-BY-SA 3.0; "Viola B/F 02/03.wav" (MusOpen, CC0) are movements of Mozart's Marriage of Figaro orchestral overture, not solo viola; "Lloyd-Suite" is clarinet/viola + piano, CC-BY-SA 4.0. No CC0/PD solo viola recording found there → rejected.
- **Internet Archive "Racer Sessions – Heather Bentley / Philippe Lavoipierre"** — viola + guitar improvisation (not solo) → not used. **"Michael Owcharuk"** (string quartet) → ensemble, not used.

## Notes for reviewer

- Per instructions, only new paths under `ref/cc0_solos/found/strings/` were touched. Other agents' additions elsewhere under `ref/cc0_solos/found/` were left untouched.
- `steel_guitar` is interpreted as steel-string acoustic guitar (same meaning as `ref/world_plucked/steel_guitar/`); there is no new lap/pedal-steel file.
- The two highest-risk inclusions are `solo_viola/austin_larkin_racer_sessions_viola.wav` (PD Mark, live/noisy room, identity from performer announcement) and `sitar/zozzy_sitarscape.wav` (ambient sitar soundscape, uncredited performer). Both were included because they are unambiguously free-of-copyright-performer uploads and no better licensed alternates were found; they can be removed without affecting the rest.
- `twelve_string_guitar/dan_dust_and_scratches_blues.wav` is included despite its 8 kHz source bandwidth; if 4 kHz ceiling is unacceptable, drop it and the target remains unfilled.
- The temporary work/output originals, previews, command logs and the validator JSON remain under `/tmp/strwork/` (not in the repository).

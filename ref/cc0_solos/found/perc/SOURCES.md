# Found Percussion & Mallets — CC0 / Public Domain solo phrase references

> **Round 2 addendum (2026-12-19):** `steelpan` was filled with one caveated CC0 solo excerpt. See [ROUND2_STEELPAN.md](ROUND2_STEELPAN.md) and [ROUND2_VALIDATION.json](ROUND2_VALIDATION.json). Round-1 content below is unchanged.

New reference phrase material for the PMS percussion / mallet instruments that previously had no continuous reference audio. Everything here is new and lives only under `ref/cc0_solos/found/perc/`. No existing file was edited; no git commit/push was made by this agent.

Search / verification date: **2026-12-19**. Sources: Freesound (CC0-filtered search then individual sound pages), Internet Archive (metadata API), Wikimedia Commons API, general web search.

## Summary

- **Files:** **46 WAVs** in **18 catalog instrument directories**; **18 of the 19 assigned target ids were filled** (`steelpan` is the one documented gap, see below).
- **Licenses (verified on the source page/API, not from the search filter):** **45 × CC0 1.0 Universal** (individual Freesound sound page license block reads “Creative Commons 0”, linking to <https://creativecommons.org/publicdomain/zero/1.0/>) + **1 × Public Domain Mark 1.0** (Internet Archive `licenseurl` = <https://creativecommons.org/publicdomain/mark/1.0/>; 1915 US recording). **0** CC-BY / CC-BY-SA / CC-BY-NC / unclear files.
- **Format:** all 46 are 48,000 Hz, 16-bit signed little-endian PCM WAV (`pcm_s16le`); **5 mono, 41 stereo** — channel layout preserved from the downloaded source. Durations **8.000–51.342 s** (four long originals and the celesta are 45.0 s excerpts; everything else is the complete upload). File size **971,022–9,122,166 B**, all < 15 MiB; total **196,235,748 B**.
- **Validation:** every file checked with `ffprobe` + Python `wave`: codec `pcm_s16le`, 48,000 Hz, 16-bit, expected channels, non-empty, 0 clipped samples (`|sample| ≥ 32767`), peak **-0.61…-18.49 dBFS** (all ≤ -0.5 dBFS, highest -0.61), 46 distinct SHA-256 values. Full numeric table in [`VALIDATION.json`](VALIDATION.json).
- **Speech / accompaniment screening:** uploader descriptions + category/tags + spectrogram inspection, plus whisper.cpp 1.9.6 `ggml-tiny.en.bin` transcription of all 46 finals. 45/46 gave only music tags (`(upbeat music)`, `[MUSIC PLAYING]`, `(bells chiming)`, …); `marimba/marimba_sweeps_glissandi.wav` returned `Oops. (chime) (chime) (chime)` — treated as a tiny-model hallucination (the uploader describes solo marimba sweeps, no speech; the spectrogram has only marimba gestures). This is a screening aid, not proof of unaccompanied performance. Three metal loops are explicitly flagged because their uploader did not state whether the kit was acoustic or programmed (see their entries).
- **Conversion:** ffmpeg decode → 48 kHz → `pcm_s16le`, native channel count, `-map_metadata -1`; no dead-air trimming was applied; 45.0 s excerpts for the four >60 s performances and for the 110 s 1915 celesta (cut at 45 s with a 40 ms fade-out). No EQ, compression, denoise, resynthesis or synthetic extension. A **single gain reduction** was applied only to the 17 files whose converted peak exceeded a conservative internal ceiling (acceptance ≤ -0.6 dBFS; target ≈ -0.7; stricter than the required -0.5 dBFS). Quiet sources were not boosted (values in the entries).
- **Preview limitation:** the Freesound originals require a site login, so the public high-quality preview (`cdn.freesound.org/...-hq.mp3`, VBR ~130–205 kbps) was used wherever available; each entry states the original upload metadata from its Freesound page. The 1915 celesta came from the Internet Archive public FLAC (lossless transfer, but inherently band-limited 78 rpm source). No paywall/login/rate-limit was bypassed.

## File inventory (relative links)

| Instrument id | File | Style (short) | Dur (s) | Ch | Peak dBFS | Size (B) | Final SHA-256 |
|---|---|---:|---:|---:|---:|---:|---|
| `jazz_kit` | [`swing_shuffle_110bpm.wav`](jazz_kit/swing_shuffle_110bpm.wav) | swing shuffle, 110 BPM (live overhead) | 38.901 | 2 | -0.70 | 7,469,070 | `b22267b824c3c0deeeb1e01635d47a706ada743e7d4073f1b1d6352d8bf0b478` |
| `jazz_kit` | [`gretsch_75bpm_groove.wav`](jazz_kit/gretsch_75bpm_groove.wav) | Gretsch jazz groove, 75 BPM | 26.047 | 2 | -0.70 | 5,001,066 | `4b43a7d74305b30eea32f0784c1f0f9ed23fdc361aa04d350235add6366da5cc` |
| `jazz_kit` | [`brush_groove_107bpm_4bars.wav`](jazz_kit/brush_groove_107bpm_4bars.wav) | brush groove, 107 BPM, 4 bars | 9.080 | 2 | -16.02 | 1,743,438 | `04db1f4bb50198550ee02411bd799723c00964ef8f11d2ccb1a6f0791e6795fa` |
| `rock_kit` | [`uptempo_rock_160bpm.wav`](rock_kit/uptempo_rock_160bpm.wav) | uptempo rock groove, 160 BPM | 12.000 | 2 | -1.10 | 2,304,078 | `2111275a37f6b48a76eeae6006020851a19f2991f718146fbdad98f83d17973b` |
| `rock_kit` | [`end_rock_groove_90bpm.wav`](rock_kit/end_rock_groove_90bpm.wav) | rock end groove + fill, 90 BPM | 13.667 | 2 | -2.10 | 2,624,078 | `145d11659df7a5b80584ecae557181cb9aa05615e67ea9a37cd6c0fef3609a66` |
| `rock_kit` | [`flammes_studio_groove_fill.wav`](rock_kit/flammes_studio_groove_fill.wav) | studio hard-rock groove + fill | 16.641 | 2 | -0.66 | 3,195,150 | `fa65dc2346a68eddf965238a56654a4abaf4f763c147900df810a34fd1b0c31a` |
| `rock_kit` | [`punk_rock_140bpm.wav`](rock_kit/punk_rock_140bpm.wav) | punk rock groove, 140 BPM | 27.429 | 2 | -5.82 | 5,266,366 | `d2f072a4a434dcc98133cd59b2c4970219b41dd942ffb3adfdefc7fd79112894` |
| `studio_kit` | [`funk_ride_groove.wav`](studio_kit/funk_ride_groove.wav) | funk ride groove (mono, acoustic) | 10.114 | 1 | -0.70 | 971,022 | `d6e6a43f96fb8272f6ec73cd71cf0d09eee5ee949045e8903a52effb52b2ae2a` |
| `studio_kit` | [`simple_groove_90bpm.wav`](studio_kit/simple_groove_90bpm.wav) | studio groove, 90 BPM, 4/4 | 10.667 | 2 | -12.92 | 2,048,078 | `958869c84de935978c8e82f436bd9ae559188c3f8cd52e65f3bd605381874714` |
| `studio_kit` | [`rock_funk_backbeat.wav`](studio_kit/rock_funk_backbeat.wav) | rock-funk backbeat, 86 BPM | 36.634 | 2 | -0.70 | 7,033,806 | `928c8084e91da0317670f3915c8c532e45b1138c5f1c37d994b80ef4e5d6608f` |
| `studio_kit` | [`acoustic_groove_106bpm.wav`](studio_kit/acoustic_groove_106bpm.wav) | studio acoustic groove, 106 BPM | 18.109 | 2 | -3.56 | 3,476,942 | `9ad2c6f5f5339bc1f6866c6448d2fb1544a9e46b237b32da89871c615ecb1ac8` |
| `studio_kit` | [`sweet_groove_104bpm.wav`](studio_kit/sweet_groove_104bpm.wav) | soft sticks groove, 104 BPM | 18.462 | 2 | -10.11 | 3,544,698 | `4559ddc0bd3919456463aacd5ec43b1451afcee82c393e3d23ac47061718b8c8` |
| `studio_kit` | [`live_take1_sm58.wav`](studio_kit/live_take1_sm58.wav) | lo-fi live kit take (SM58) | 23.674 | 2 | -2.31 | 4,545,486 | `6ed00ed8c5023fa05b0e0a87eb19bf8fa771ccf06182dc481fc340a6d70d230c` |
| `metal_kit` | [`death_metal_drums_loop.wav`](metal_kit/death_metal_drums_loop.wav) | death metal drum loop | 22.832 | 2 | -0.70 | 4,383,822 | `76fff64e08150bb016b9d31da5156d1ef187346c105910b0d0367d50578ab3ac` |
| `metal_kit` | [`death_metal_drum_track_1.wav`](metal_kit/death_metal_drum_track_1.wav) | death metal drum beat | 17.908 | 2 | -1.45 | 3,438,414 | `15419862ea6c6349c0ceeb39bffbb15be1adb7eff6fd0549c1deaafc5f2f6739` |
| `extreme_kit` | [`metal_machine_blastbeat_170bpm.wav`](extreme_kit/metal_machine_blastbeat_170bpm.wav) | extreme metal blast, 170 BPM | 29.350 | 2 | -0.77 | 5,635,278 | `d2986c6c01d0e71530e3a02f7c194125019b1b331881941527f0e09672846b7a` |
| `timpani` | [`timpani_roll_kevinsticks.wav`](timpani/timpani_roll_kevinsticks.wav) | timpani roll (crescendo) | 16.344 | 2 | -0.70 | 3,138,094 | `b2b79b43fcb7d600c6b0f9d7ba12edcf35096f05fd1acbd609d72d5aa18edb90` |
| `timpani` | [`timpano_superball_glissando.wav`](timpani/timpano_superball_glissando.wav) | timpani superball pitch bend | 10.757 | 1 | -18.49 | 1,032,750 | `6daa5c61babcf589f6f4ae7b8b84cad282ebfa8037879e5ae310a74e1f5f3fb1` |
| `timpani` | [`vsco2_timpani_roll_e3.wav`](timpani/vsco2_timpani_roll_e3.wav) | VSCO2 timpani roll, E3 | 20.239 | 2 | -11.46 | 3,885,922 | `f7c12fbd1ff54979363eafadeca1c7eb9a2877cf557625d4d7b8f5c861715cd7` |
| `marimba` | [`marimba_sweeps_glissandi.wav`](marimba/marimba_sweeps_glissandi.wav) | marimba glissandi / sweeps | 29.944 | 2 | -2.34 | 5,749,246 | `0844cdc6e357e66dabcb62ae7ef246c30a0b87ebb51123c20e65e2daa0fb1bca` |
| `marimba` | [`cheap_marimba_dual_note_improvisation.wav`](marimba/cheap_marimba_dual_note_improvisation.wav) | cheap-marimba two-note improv (45 s excerpt) | 45.000 | 2 | -1.00 | 8,640,078 | `3c318ff0cc0167e5bcae50199397721c21d4109389b2d1f85f441e5d7ab7ad61` |
| `vibraphone` | [`outdoor_public_vibraphone_improvisation.wav`](vibraphone/outdoor_public_vibraphone_improvisation.wav) | outdoor public vibraphone improv | 46.000 | 2 | -5.23 | 8,832,078 | `7b5668f353aa802c5023827be022679e69768bae06d9c666aa446cd57e29930b` |
| `vibraphone` | [`short_vibes_melody.wav`](vibraphone/short_vibes_melody.wav) | short vibes melody | 9.660 | 2 | -3.08 | 1,854,706 | `628ae5459f052a7c025b17cb3eb6d5772033a5f9770692781f24e9ee9200eb3d` |
| `vibraphone` | [`short_vibraphone_melody_95bpm.wav`](vibraphone/short_vibraphone_melody_95bpm.wav) | vibraphone melody, 95 BPM | 12.632 | 2 | -5.55 | 2,425,342 | `6e58ddda18598cfb2402afcf22c95263c089f5a75c7eeeca6ad317c4b416d958` |
| `xylophone` | [`burmese_patala_xylophone_solo.wav`](xylophone/burmese_patala_xylophone_solo.wav) | Burmese patala xylophone solo | 47.511 | 2 | -2.68 | 9,122,166 | `454bec4b17b22ca4d6eb80ce6d57775c67b7a1f2284725daadac7021f7d4001a` |
| `xylophone` | [`freenotes_outdoor_xylophone.wav`](xylophone/freenotes_outdoor_xylophone.wav) | outdoor pentatonic xylophone | 20.625 | 2 | -0.70 | 3,960,078 | `4956248ad62f6420e36296657022db851aa255f1001ab8820427b151b122a0ca` |
| `glockenspiel` | [`chopsticks_on_glockenspiel.wav`](glockenspiel/chopsticks_on_glockenspiel.wav) | Chopsticks on glockenspiel | 25.730 | 2 | -5.98 | 4,940,146 | `885db6bc323f2c35af816916a3d5d407947ef9dcc2cc5de5c8c2d77eef15be4e` |
| `glockenspiel` | [`bright_glockenspiel_arpeggio.wav`](glockenspiel/bright_glockenspiel_arpeggio.wav) | glockenspiel arpeggio | 9.845 | 2 | -8.39 | 1,890,318 | `7db2f6446fe553c5626a1752e98091978f929285cedc479e2cc92636bac0ab5d` |
| `glockenspiel` | [`jingle_bells_sankyo_glockenspiel.wav`](glockenspiel/jingle_bells_sankyo_glockenspiel.wav) | Jingle Bells (Sankyo glockenspiel) | 45.000 | 2 | -5.16 | 8,640,078 | `10629e2a2e462056f4eb4cc34d168e834603c2eef52262982a0c5ec9a449c5f5` |
| `tubular_bells` | [`tubes_ooti_en_vrak.wav`](tubular_bells/tubes_ooti_en_vrak.wav) | tubular bells free phrase | 51.342 | 1 | -2.83 | 4,928,910 | `842d6f34fac37bac04c0c359bbd78e841abdaf0e803ca3ba37810d7fa933f1d3` |
| `kalimba` | [`kalimba_4_melody.wav`](kalimba/kalimba_4_melody.wav) | kalimba melody 4 | 47.056 | 2 | -0.61 | 9,034,830 | `fe2176bf12d84ca43295530400ac7731f22d6a6566f9c719e0a84cd03cc0cb78` |
| `kalimba` | [`kalimbastrum17_improvisation.wav`](kalimba/kalimbastrum17_improvisation.wav) | pentatonic kalimba improvisation | 17.420 | 2 | -15.08 | 3,344,718 | `193b6abbfc974401074bf0ddd5fa57bba8704b70ee60782a00bb2ff5aae4a82d` |
| `kalimba` | [`kalimba_3_melody.wav`](kalimba/kalimba_3_melody.wav) | kalimba melody 3 | 15.317 | 2 | -0.70 | 2,940,898 | `9664bc6c08592b2816848cf6909f00ea11236ab5623fbc7121412e2852a96ca4` |
| `handpan` | [`handpan_e_akebono_dry.wav`](handpan/handpan_e_akebono_dry.wav) | handpan E Akebono (dry) | 16.000 | 2 | -8.78 | 3,072,078 | `385ed6d8d616438075e40d2fe786b87ecd10b225a56881a9bb283da33bba0cc4` |
| `handpan` | [`handpan_performance_heckfricker.wav`](handpan/handpan_performance_heckfricker.wav) | handpan performance (45 s excerpt) | 45.000 | 2 | -0.70 | 8,640,078 | `013939230f16510745d21c886a6cde66e4b7472c85e3176887cbfbd3706fc11b` |
| `handpan` | [`handpan_basic_melody.wav`](handpan/handpan_basic_melody.wav) | handpan basic melody (45 s excerpt) | 45.000 | 2 | -8.99 | 8,640,078 | `5e2696a062e1a4709ad886036ac01f9dab2ad831db3cefe50385648eaeb8027d` |
| `bongos` | [`wood_bongos_tumbao_145bpm.wav`](bongos/wood_bongos_tumbao_145bpm.wav) | wood bongo tumbao, 145 BPM | 14.862 | 2 | -7.53 | 2,853,570 | `8a36c507c7da39cf0a1644bbf96616295914114f05096f0c8eeffddc4f804079` |
| `bongos` | [`bongo_martillo_3finger.wav`](bongos/bongo_martillo_3finger.wav) | bongo martillo, slow (mono) | 23.829 | 1 | -0.70 | 2,287,662 | `29a3393c6534e012721d0b0ef6637e1b58ce1ed5d3cd85b0baca1c5270153a68` |
| `bongos` | [`playing_around_with_bongos.wav`](bongos/playing_around_with_bongos.wav) | bongo noodling (beginner) | 18.267 | 2 | -0.70 | 3,507,278 | `d5cf35e76ae1e0df38ab6890217bbdca0ec6c3016d4bd3f4356a98c071ffac26` |
| `congas` | [`conga_increasing_cadence.wav`](congas/conga_increasing_cadence.wav) | conga accelerando | 15.078 | 2 | -0.70 | 2,895,018 | `e15ea0bb96bb9d421a7db5d913da4c625afc2d1c434dd77aba8422bbc671186e` |
| `tabla` | [`tabla_sound_jasonlee.wav`](tabla/tabla_sound_jasonlee.wav) | tabla phrase (details sparse) | 28.010 | 2 | -0.70 | 5,377,998 | `8b6564fed01fe301aaffa3ad5a2335eaf4880ee4cf5dec00a533451d749c753f` |
| `tabla` | [`tabla_bayan_kherwa.wav`](tabla/tabla_bayan_kherwa.wav) | tabla Kherwa, single drum | 12.028 | 2 | -0.70 | 2,309,454 | `c86e320f30d2f961bf75609cfc0bc909b8dbe3bbe50da04b7c2844f30d9c015b` |
| `djembe` | [`djembe_kassa_120bpm.wav`](djembe/djembe_kassa_120bpm.wav) | djembe Kassa, 120 BPM | 8.000 | 2 | -0.70 | 1,536,078 | `ddf916ef589c493ae4fa84fa8dbd3a2fa60c96faa72d6107e3f065e4a68be1d4` |
| `djembe` | [`djembe_loop_09_111bpm.wav`](djembe/djembe_loop_09_111bpm.wav) | djembe loop, 111 BPM | 8.649 | 2 | -2.12 | 1,660,622 | `ebdff09cd16d0294659e4ea752dc5c23eeae98604bf9926c45aad88f84b11d5d` |
| `djembe` | [`small_djembe_88bpm_loop.wav`](djembe/small_djembe_88bpm_loop.wav) | small djembe loop, 88 BPM | 10.909 | 2 | -3.29 | 2,094,606 | `8a4f5467b0291ec1515067f6790be1133313f753dbf9acafcdb03022d56fcc18` |
| `celesta` | [`to_a_wild_rose_1915_celesta_solo.wav`](celesta/to_a_wild_rose_1915_celesta_solo.wav) | MacDowell “To a Wild Rose”, celesta solo (1915) | 45.000 | 1 | -6.99 | 4,320,078 | `356a0221e426b1fa9787a52a6f4c2f33a86404ebdcbdce89bc326096966283f9` |

## Detailed provenance

### 1. `jazz_kit` — [`jazz_kit/swing_shuffle_110bpm.wav`](jazz_kit/swing_shuffle_110bpm.wav)

- **Instrument id:** `jazz_kit`  ·  **Style:** jazz / swing shuffle — acoustic kit, 110 BPM triplet feel (live overhead recording)
- **Title:** 110drumsshuffle.WAV
- **Performer / credit:** stomachache (Freesound uploader)
- **Source page URL:** https://freesound.org/people/stomachache/sounds/139060/
- **Direct download URL used:** https://cdn.freesound.org/previews/139/139060_177850-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 24 bit, Stereo, duration 0:38.901, 9.8 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~191 kbps, 38.901 s, 930,110 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_139060_hq.mp3 -ss 0.000 -t 38.901 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.90dB swing_shuffle_110bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 38.901000 s, 7,469,070 B, peak -0.70 dBFS, RMS -19.3 dBFS, **clipped samples = 0**; a single gain of -0.90 dB was applied to reach the peak rule; full 38.901 s used.
- **Final SHA-256:** `b22267b824c3c0deeeb1e01635d47a706ada743e7d4073f1b1d6352d8bf0b478`
- **Quality notes / limitations:** Uploader: 'Triplet drum beat at 110 bpm, heavy swing feel'; treated with moderate EQ and compression; timing is 'not the most accurate'. Tags include 'live overhead'. Real drum-kit transients only in spectrogram. ~30 s of continuous playing followed by decay; keep as a human-feel shuffle reference rather than a tight loop.

### 2. `jazz_kit` — [`jazz_kit/gretsch_75bpm_groove.wav`](jazz_kit/gretsch_75bpm_groove.wav)

- **Instrument id:** `jazz_kit`  ·  **Style:** jazz / vintage-style acoustic groove, 75 BPM (Gretsch Renown kit)
- **Title:** Gretsch Drums Loop1
- **Performer / credit:** mikey_2021 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/mikey_2021/sounds/630528/
- **Direct download URL used:** https://cdn.freesound.org/previews/630/630528_13446301-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** WAV, 44.1 kHz, 16-bit, 6-channel upload — a Freesound comment notes only front L/R are non-silent, so effectively stereo; 0:26.046; 13.2 MB. Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~186 kbps, 26.047 s, 607,348 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_630528_hq.mp3 -ss 0.000 -t 26.047 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.38dB gretsch_75bpm_groove.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 26.046813 s, 5,001,066 B, peak -0.70 dBFS, RMS -27.5 dBFS, **clipped samples = 0**; a single gain of -0.38 dB was applied to reach the peak rule; full 26.047 s used.
- **Final SHA-256:** `4b43a7d74305b30eea32f0784c1f0f9ed23fdc361aa04d350235add6366da5cc`
- **Quality notes / limitations:** Improvised session on a friend's Gretsch Renown RN2-E825 5-piece, uploaded as 'Loop1'. A Freesound comment notes the original 6-channel WAV has only front L/R non-silent; the public HQ preview used here is stereo. Some compression and room sound; no other instruments described.

### 3. `jazz_kit` — [`jazz_kit/brush_groove_107bpm_4bars.wav`](jazz_kit/brush_groove_107bpm_4bars.wav)

- **Instrument id:** `jazz_kit`  ·  **Style:** jazz / brush groove — brushed kit, 107 BPM, 4 bars
- **Title:** Ritme_107_BBM_4_bars.wav
- **Performer / credit:** germona (Freesound uploader)
- **Source page URL:** https://freesound.org/people/germona/sounds/653603/
- **Direct download URL used:** https://cdn.freesound.org/previews/653/653603_10938609-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 32 bit, Stereo, duration 0:09.080, 3.1 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~155 kbps, 9.080 s, 176,689 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_653603_hq.mp3 -ss 0.000 -t 9.080 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le brush_groove_107bpm_4bars.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 9.080000 s, 1,743,438 B, peak -16.02 dBFS, RMS -39.0 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 9.080 s used.
- **Final SHA-256:** `04db1f4bb50198550ee02411bd799723c00964ef8f11d2ccb1a6f0791e6795fa`
- **Quality notes / limitations:** Uploader: 'Brushes at 107 beats per minute over 4 bars'. Very quiet recording (preview peak -16.1 dBFS; source level kept). Spectral envelope is continuous brush swish with soft low thumps; no other instruments apparent. Instrument/method (acoustic kit vs sampled brush kit) is not explicitly stated; category is Solo percussion, tags 'alternative brush drums'. A 9.08 s four-bar brushed groove, useful for brush timbre even at low level.

### 4. `rock_kit` — [`rock_kit/uptempo_rock_160bpm.wav`](rock_kit/uptempo_rock_160bpm.wav)

- **Instrument id:** `rock_kit`  ·  **Style:** rock — uptempo 160 BPM acoustic kit groove
- **Title:** Uptempo Rock Drum Groove Upbeat 160 BpM
- **Performer / credit:** lennartgreen (Freesound uploader)
- **Source page URL:** https://freesound.org/people/lennartgreen/sounds/860527/
- **Direct download URL used:** https://cdn.freesound.org/previews/860/860527_3661618-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:12.000, 3.3 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~198 kbps, 12.000 s, 297,504 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_860527_hq.mp3 -ss 0.000 -t 12.000 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le uptempo_rock_160bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 12.000000 s, 2,304,078 B, peak -1.10 dBFS, RMS -20.0 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 12.000 s used.
- **Final SHA-256:** `2111275a37f6b48a76eeae6006020851a19f2991f718146fbdad98f83d17973b`
- **Quality notes / limitations:** Gretsch Renown kit (24in kick, 13in/16in toms) + Mapex Daisy Cutter 14x6.5in snare; multitrack session with natural sound; 24-bit/48 kHz original. 12 s groove idea from the 'Loop Sessions 2026 June' pack.

### 5. `rock_kit` — [`rock_kit/end_rock_groove_90bpm.wav`](rock_kit/end_rock_groove_90bpm.wav)

- **Instrument id:** `rock_kit`  ·  **Style:** rock — 90 BPM end-of-song groove with fill
- **Title:** end rock groove.wav
- **Performer / credit:** vincent sermonne (Freesound uploader)
- **Source page URL:** https://freesound.org/people/vincent%20sermonne/sounds/423272/
- **Direct download URL used:** https://cdn.freesound.org/previews/423/423272_404624-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:13.666, 2.3 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~187 kbps, 13.667 s, 319,565 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_423272_hq.mp3 -ss 0.000 -t 13.667 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le end_rock_groove_90bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 13.666667 s, 2,624,078 B, peak -2.10 dBFS, RMS -24.9 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 13.667 s used.
- **Final SHA-256:** `145d11659df7a5b80584ecae557181cb9aa05615e67ea9a37cd6c0fef3609a66`
- **Quality notes / limitations:** Uploaded as an ending rock groove (acoustic drum loops). Short (13.7 s); a final fill/cadence style section; no other instruments described.

### 6. `rock_kit` — [`rock_kit/flammes_studio_groove_fill.wav`](rock_kit/flammes_studio_groove_fill.wav)

- **Instrument id:** `rock_kit`  ·  **Style:** rock / hard rock — studio drum groove & fill
- **Title:** flammes drum groove & fill_master processed_48_24.wav
- **Performer / credit:** Fedor_Ogon (Freesound uploader)
- **Source page URL:** https://freesound.org/people/Fedor_Ogon/sounds/663322/
- **Direct download URL used:** https://cdn.freesound.org/previews/663/663322_8111269-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:16.641, 4.6 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~191 kbps, 16.641 s, 398,352 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_663322_hq.mp3 -ss 0.000 -t 16.641 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.70dB flammes_studio_groove_fill.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 16.641000 s, 3,195,150 B, peak -0.66 dBFS, RMS -16.9 dBFS, **clipped samples = 0**; a single gain of -0.70 dB was applied to reach the peak rule; full 16.641 s used.
- **Final SHA-256:** `fa65dc2346a68eddf965238a56654a4abaf4f763c147900df810a34fd1b0c31a`
- **Quality notes / limitations:** Multitrack studio-recorded acoustic kit with a 14x3.5in piccolo snare (per uploader); the upload is a mastered/processed file. 16.6 s groove + fill; no other instruments described.

### 7. `rock_kit` — [`rock_kit/punk_rock_140bpm.wav`](rock_kit/punk_rock_140bpm.wav)

- **Instrument id:** `rock_kit`  ·  **Style:** punk rock — acoustic kit groove, 140 BPM
- **Title:** punk-rock groove 140 bpm.wav
- **Performer / credit:** vincent sermonne (Freesound uploader)
- **Source page URL:** https://freesound.org/people/vincent%20sermonne/sounds/423720/
- **Direct download URL used:** https://cdn.freesound.org/previews/423/423720_404624-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:27.428, 4.6 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~193 kbps, 27.429 s, 663,637 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_423720_hq.mp3 -ss 0.000 -t 27.429 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le punk_rock_140bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 27.428583 s, 5,266,366 B, peak -5.82 dBFS, RMS -28.8 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 27.429 s used.
- **Final SHA-256:** `d2f072a4a434dcc98133cd59b2c4970219b41dd942ffb3adfdefc7fd79112894`
- **Quality notes / limitations:** From vincent sermonne's acoustic drum loops series: a 'long punk rock groove 140 bpm'; fast, aggressive feel; no other instruments described.

### 8. `studio_kit` — [`studio_kit/funk_ride_groove.wav`](studio_kit/funk_ride_groove.wav)

- **Instrument id:** `studio_kit`  ·  **Style:** funk groove with ride cymbal (mono acoustic kit)
- **Title:** Drums Funk Groove 7 Ride.wav
- **Performer / credit:** RutgerMuller (Freesound uploader)
- **Source page URL:** https://freesound.org/people/RutgerMuller/sounds/50722/
- **Direct download URL used:** https://cdn.freesound.org/previews/50/50722_179538-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Mono, duration 0:10.114, 873.9 KB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 1 ch, ~185 kbps, 10.114 s, 234,506 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_50722_hq.mp3 -ss 0.000 -t 10.114 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.16dB funk_ride_groove.wav`
- **Final audio properties:** 48,000 Hz, 1 ch, 16-bit PCM WAV (`pcm_s16le`), 10.114000 s, 971,022 B, peak -0.70 dBFS, RMS -19.4 dBFS, **clipped samples = 0**; a single gain of -0.16 dB was applied to reach the peak rule; full 10.114 s used.
- **Final SHA-256:** `d6e6a43f96fb8272f6ec73cd71cf0d09eee5ee949045e8903a52effb52b2ae2a`
- **Quality notes / limitations:** Rutger Muller acoustic drumkit series, recorded at home (Presonus Firebox, Samson C01); funky groove using the ride. Mono preview matches the mono source upload.

### 9. `studio_kit` — [`studio_kit/simple_groove_90bpm.wav`](studio_kit/simple_groove_90bpm.wav)

- **Instrument id:** `studio_kit`  ·  **Style:** studio drum groove — 90 BPM, 4/4
- **Title:** Simple groove 90 BPM in 4
- **Performer / credit:** wilhelm_tranberg (Freesound uploader)
- **Source page URL:** https://freesound.org/people/wilhelm_tranberg/sounds/799615/
- **Direct download URL used:** https://cdn.freesound.org/previews/799/799615_15091291-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 24 bit, Stereo, duration 0:10.666, 2.7 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~199 kbps, 10.667 s, 266,128 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_799615_hq.mp3 -ss 0.000 -t 10.667 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le simple_groove_90bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 10.666667 s, 2,048,078 B, peak -12.92 dBFS, RMS -37.1 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 10.667 s used.
- **Final SHA-256:** `958869c84de935978c8e82f436bd9ae559188c3f8cd52e65f3bd605381874714`
- **Quality notes / limitations:** Uploader: 'Studio session drum loop samples — drum loop sample from recent studio session' (Ry, Central Denmark). Live kit recording, 10.7 s; short loopable idea.

### 10. `studio_kit` — [`studio_kit/rock_funk_backbeat.wav`](studio_kit/rock_funk_backbeat.wav)

- **Instrument id:** `studio_kit`  ·  **Style:** rock-funk backbeat — 86 BPM room recording
- **Title:** Rock-funk backbeat
- **Performer / credit:** jmarcosfer (Freesound uploader)
- **Source page URL:** https://freesound.org/people/jmarcosfer/sounds/592756/
- **Direct download URL used:** https://cdn.freesound.org/previews/592/592756_5039423-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 24 bit, Stereo, duration 0:36.634, 9.2 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~188 kbps, 36.634 s, 865,382 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_592756_hq.mp3 -ss 0.000 -t 36.634 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.58dB rock_funk_backbeat.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 36.634000 s, 7,033,806 B, peak -0.70 dBFS, RMS -27.7 dBFS, **clipped samples = 0**; a single gain of -0.58 dB was applied to reach the peak rule; full 36.634 s used.
- **Final SHA-256:** `928c8084e91da0317670f3915c8c532e45b1138c5f1c37d994b80ef4e5d6608f`
- **Quality notes / limitations:** Acoustic groove recorded with a Zoom H2n placed just behind the drummer in a relatively dry room; 16in bass drum. 36.6 s; more open room sound than close-mic loops.

### 11. `studio_kit` — [`studio_kit/acoustic_groove_106bpm.wav`](studio_kit/acoustic_groove_106bpm.wav)

- **Instrument id:** `studio_kit`  ·  **Style:** studio acoustic drum groove — 106 BPM
- **Title:** 106 BPM Drum Loop 1.wav
- **Performer / credit:** esares (Freesound uploader)
- **Source page URL:** https://freesound.org/people/esares/sounds/431874/
- **Direct download URL used:** https://cdn.freesound.org/previews/431/431874_8454413-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:18.108, 5.0 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~194 kbps, 18.109 s, 440,496 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_431874_hq.mp3 -ss 0.000 -t 18.109 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le acoustic_groove_106bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 18.108667 s, 3,476,942 B, peak -3.56 dBFS, RMS -27.2 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 18.109 s used.
- **Final SHA-256:** `9ad2c6f5f5339bc1f6866c6448d2fb1544a9e46b237b32da89871c615ecb1ac8`
- **Quality notes / limitations:** Uploader: 'Acoustic Drums Recording ... performed by Studio Drummer, Pedro Galindo.' 18.1 s loop.

### 12. `studio_kit` — [`studio_kit/sweet_groove_104bpm.wav`](studio_kit/sweet_groove_104bpm.wav)

- **Instrument id:** `studio_kit`  ·  **Style:** soft acoustic groove — 104 BPM, sticks
- **Title:** sweet-groove 104bpm.wav
- **Performer / credit:** vincent sermonne (Freesound uploader)
- **Source page URL:** https://freesound.org/people/vincent%20sermonne/sounds/427559/
- **Direct download URL used:** https://cdn.freesound.org/previews/427/427559_404624-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:18.461, 3.1 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~198 kbps, 18.462 s, 457,323 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_427559_hq.mp3 -ss 0.000 -t 18.462 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le sweet_groove_104bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 18.461562 s, 3,544,698 B, peak -10.11 dBFS, RMS -34.5 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 18.462 s used.
- **Final SHA-256:** `4559ddc0bd3919456463aacd5ec43b1451afcee82c393e3d23ac47061718b8c8`
- **Quality notes / limitations:** Quiet, dynamic recording (preview peak about -10 dBFS): uploader describes 'acoustic drum loops soft groove ... sticks'. Source level preserved (no boost). 18.5 s.

### 13. `studio_kit` — [`studio_kit/live_take1_sm58.wav`](studio_kit/live_take1_sm58.wav)

- **Instrument id:** `studio_kit`  ·  **Style:** live acoustic drum take — lo-fi close mics (SM58 snare, kick mic)
- **Title:** Live_Drum_take1.wav
- **Performer / credit:** bainmack (Freesound uploader)
- **Source page URL:** https://freesound.org/people/bainmack/sounds/616777/
- **Direct download URL used:** https://cdn.freesound.org/previews/616/616777_4294742-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:23.674, 4.0 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~185 kbps, 23.674 s, 550,249 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_616777_hq.mp3 -ss 0.000 -t 23.674 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le live_take1_sm58.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 23.674000 s, 4,545,486 B, peak -2.31 dBFS, RMS -14.7 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 23.674 s used.
- **Final SHA-256:** `6ed00ed8c5023fa05b0e0a87eb19bf8fa771ccf06182dc481fc340a6d70d230c`
- **Quality notes / limitations:** Live drum recorded ~10 years earlier: SM58 on snare + kick mic into a mixer, then Line 6 Tone Port into Ableton. Lo-fi, raw; not a polished loop. 23.7 s.

### 14. `metal_kit` — [`metal_kit/death_metal_drums_loop.wav`](metal_kit/death_metal_drums_loop.wav)

- **Instrument id:** `metal_kit`  ·  **Style:** death metal — fast dense drum loop, saturated production
- **Title:** Death Metal Drums
- **Performer / credit:** erich94 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/erich94/sounds/187757/
- **Direct download URL used:** https://cdn.freesound.org/previews/187/187757_3110415-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Mp3 (.mp3), 44.1 kHz, bit depth not stated, Stereo, duration 0:22.845, 892.9 KB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~185 kbps, 22.832 s, 529,883 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_187757_hq.mp3 -ss 0.000 -t 22.832 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.69dB death_metal_drums_loop.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 22.832000 s, 4,383,822 B, peak -0.70 dBFS, RMS -19.2 dBFS, **clipped samples = 0**; a single gain of -0.69 dB was applied to reach the peak rule; full 22.832 s used.
- **Final SHA-256:** `76fff64e08150bb016b9d31da5156d1ef187346c105910b0d0367d50578ab3ac`
- **Quality notes / limitations:** Uploader: 'A loop of some death metal drums from one of my bands songs.' Only drums audible (dense, loud, saturated). The uploader does not state whether the kit is acoustic or programmed/sampled — flagged: verify before relying on it as a 'real human performance only' reference.

### 15. `metal_kit` — [`metal_kit/death_metal_drum_track_1.wav`](metal_kit/death_metal_drum_track_1.wav)

- **Instrument id:** `metal_kit`  ·  **Style:** death metal — double-kick heavy drum beat
- **Title:** Drum Track 1
- **Performer / credit:** erich94 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/erich94/sounds/220751/
- **Direct download URL used:** https://cdn.freesound.org/previews/220/220751_3110415-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Mp3 (.mp3), 44.1 kHz, bit depth not stated, Stereo, duration 0:17.908, 700.1 KB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~141 kbps, 17.908 s, 317,124 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_220751_hq.mp3 -ss 0.000 -t 17.908 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le death_metal_drum_track_1.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 17.908000 s, 3,438,414 B, peak -1.45 dBFS, RMS -22.9 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 17.908 s used.
- **Final SHA-256:** `15419862ea6c6349c0ceeb39bffbb15be1adb7eff6fd0549c1deaafc5f2f6739`
- **Quality notes / limitations:** Uploader: 'Here is a drum beat I made for use in any kind of metal creations.' Tags include death/brutal/djent. Low-heavy dense drum track; different pattern from the 22.8 s loop. Recording method not stated — flagged.

### 16. `extreme_kit` — [`extreme_kit/metal_machine_blastbeat_170bpm.wav`](extreme_kit/metal_machine_blastbeat_170bpm.wav)

- **Instrument id:** `extreme_kit`  ·  **Style:** extreme metal — 170 BPM blast-beat style drum loop
- **Title:** Metal Machine Beat.wav
- **Performer / credit:** booshroot (Freesound uploader)
- **Source page URL:** https://freesound.org/people/booshroot/sounds/448531/
- **Direct download URL used:** https://cdn.freesound.org/previews/448/448531_9131937-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 24 bit, Stereo, duration 0:29.350, 7.4 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~190 kbps, 29.350 s, 698,846 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_448531_hq.mp3 -ss 0.000 -t 29.350 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le metal_machine_blastbeat_170bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 29.350000 s, 5,635,278 B, peak -0.77 dBFS, RMS -22.1 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 29.350 s used.
- **Final SHA-256:** `d2986c6c01d0e71530e3a02f7c194125019b1b331881941527f0e09672846b7a`
- **Quality notes / limitations:** Uploader tags: 170bpm, blast, drum-set, fast-drum, studio-drum-kit; title 'Metal Machine Beat'. Dense fast blast-style hits for ~24 s then a tail. Recording method not stated (kit or samples) — flagged.

### 17. `timpani` — [`timpani/timpani_roll_kevinsticks.wav`](timpani/timpani_roll_kevinsticks.wav)

- **Instrument id:** `timpani`  ·  **Style:** orchestral timpani — single roll (crescendo), hall acoustic
- **Title:** Timpani Roll kevinsticks.aif
- **Performer / credit:** hallkev (Freesound uploader)
- **Source page URL:** https://freesound.org/people/hallkev/sounds/428611/
- **Direct download URL used:** https://cdn.freesound.org/previews/428/428611_1703519-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** AIFF (.aiff), 44.1 kHz, 16 bit, Stereo, duration 0:16.343, 2.8 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~145 kbps, 16.344 s, 297,348 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_428611_hq.mp3 -ss 0.000 -t 16.344 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.33dB timpani_roll_kevinsticks.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 16.343833 s, 3,138,094 B, peak -0.70 dBFS, RMS -23.2 dBFS, **clipped samples = 0**; a single gain of -0.33 dB was applied to reach the peak rule; full 16.344 s used.
- **Final SHA-256:** `b2b79b43fcb7d600c6b0f9d7ba12edcf35096f05fd1acbd609d72d5aa18edb90`
- **Quality notes / limitations:** Uploader: 'Was doing a show with timpani and decided to record some samples... here's a roll.' One continuous roll, 16.3 s; hall reverb; pitch not documented.

### 18. `timpani` — [`timpani/timpano_superball_glissando.wav`](timpani/timpano_superball_glissando.wav)

- **Instrument id:** `timpani`  ·  **Style:** contemporary timpani — superball mallet pitch bend (low → up ~semitone → back)
- **Title:** timp_superball_mallet_2.flac
- **Performer / credit:** spt3125 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/spt3125/sounds/24799/
- **Direct download URL used:** https://cdn.freesound.org/previews/24/24799_164315-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Flac (.flac), 48 kHz, 24 bit, Mono, duration 0:10.757, 636.0 KB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 1 ch, ~178 kbps, 10.757 s, 240,624 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_24799_hq.mp3 -ss 0.000 -t 10.757 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le timpano_superball_glissando.wav`
- **Final audio properties:** 48,000 Hz, 1 ch, 16-bit PCM WAV (`pcm_s16le`), 10.757000 s, 1,032,750 B, peak -18.49 dBFS, RMS -32.2 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 10.757 s used.
- **Final SHA-256:** `6daa5c61babcf589f6f4ae7b8b84cad282ebfa8037879e5ae310a74e1f5f3fb1`
- **Quality notes / limitations:** Uploader: timpano played with a superball mallet; starts with a low note, rises about a semitone, back down, bends; 'this is an acoustic recording, no effects have been added'; apparent reverb is from the drum. Mono 48k/24-bit original.

### 19. `timpani` — [`timpani/vsco2_timpani_roll_e3.wav`](timpani/vsco2_timpani_roll_e3.wav)

- **Instrument id:** `timpani`  ·  **Style:** orchestral timpani — E3 roll (VSCO 2 Community Edition sample library)
- **Title:** Timpani - rolls - E3 (Timpani4_Roll_v5_rr1_Sum.wav)
- **Performer / credit:** Justin B. Belanger (timpani performer, named in the sample metadata); Freesound upload by sgossner
- **Source page URL:** https://freesound.org/people/sgossner/sounds/373946/
- **Direct download URL used:** https://cdn.freesound.org/previews/373/373946_2475994-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:20.238, 3.4 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~162 kbps, 20.239 s, 411,586 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_373946_hq.mp3 -ss 0.000 -t 20.239 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le vsco2_timpani_roll_e3.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 20.238771 s, 3,885,922 B, peak -11.46 dBFS, RMS -31.2 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 20.239 s used.
- **Final SHA-256:** `f7c12fbd1ff54979363eafadeca1c7eb9a2877cf557625d4d7b8f5c861715cd7`
- **Quality notes / limitations:** One-shot roll, E3 (MIDI 52), from Versilian Studios Chamber Orchestra 2: Community Edition public-domain sample library; performer Justin B. Belanger; large auditorium, 2x Rode NT1-A spaced pair + sE2200aII close. Single-pitch roll only, not a melodic phrase.

### 20. `marimba` — [`marimba/marimba_sweeps_glissandi.wav`](marimba/marimba_sweeps_glissandi.wav)

- **Instrument id:** `marimba`  ·  **Style:** marimba — sweeps / glissandi (small hard plastic mallet)
- **Title:** Marimba sweeps.wav
- **Performer / credit:** Noted451 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/Noted451/sounds/530434/
- **Direct download URL used:** https://cdn.freesound.org/previews/530/530434_9818404-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:29.943, 5.0 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~205 kbps, 29.944 s, 768,177 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_530434_hq.mp3 -ss 0.000 -t 29.944 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le marimba_sweeps_glissandi.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 29.943583 s, 5,749,246 B, peak -2.34 dBFS, RMS -29.0 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 29.944 s used.
- **Final SHA-256:** `0844cdc6e357e66dabcb62ae7ef246c30a0b87ebb51123c20e65e2daa0fb1bca`
- **Quality notes / limitations:** Uploader: 'Sweeps/glissandos on a marimba played with a small hard plastic mallet.' Solo; 29.9 s.

### 21. `marimba` — [`marimba/cheap_marimba_dual_note_improvisation.wav`](marimba/cheap_marimba_dual_note_improvisation.wav)

- **Instrument id:** `marimba`  ·  **Style:** marimba — improvised two-note harmony/melody/rhythm on a cheap marimba
- **Title:** marimba nice dual note harmony melody rythum 48000 1.wav
- **Performer / credit:** clivew (Freesound uploader)
- **Source page URL:** https://freesound.org/people/clivew/sounds/528668/
- **Direct download URL used:** https://cdn.freesound.org/previews/528/528668_832398-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 16 bit, Stereo, duration 1:05.443, 12.0 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~194 kbps, 65.443 s, 1,589,568 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_528668_hq.mp3 -ss 0.000 -t 45.000 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af afade=t=out:st=44.960:d=0.040 cheap_marimba_dual_note_improvisation.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 45.000000 s, 8,640,078 B, peak -1.00 dBFS, RMS -28.8 dBFS, **clipped samples = 0**; no gain applied (source level preserved); excerpt 0.000–45.000 s of the 65.443 s source (40 ms fade-out).
- **Final SHA-256:** `3c318ff0cc0167e5bcae50199397721c21d4109389b2d1f85f441e5d7ab7ad61`
- **Quality notes / limitations:** Uploader: 'percussive tapping on a cheap marimba', 'ambient improvised'. Roomy with audible noise floor; excerpt 0–45 s of a 65.4 s take (40 ms fade-out at cut). Same player throughout; no other instruments identified. Room noise should be considered before pitch analysis.

### 22. `vibraphone` — [`vibraphone/outdoor_public_vibraphone_improvisation.wav`](vibraphone/outdoor_public_vibraphone_improvisation.wav)

- **Instrument id:** `vibraphone`  ·  **Style:** vibraphone — meditative free improvisation on a public outdoor instrument (Switzerland)
- **Title:** Vibraphone
- **Performer / credit:** xkeril (Freesound uploader)
- **Source page URL:** https://freesound.org/people/xkeril/sounds/720303/
- **Direct download URL used:** https://cdn.freesound.org/previews/720/720303_13504080-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:46.000, 12.7 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~185 kbps, 46.000 s, 1,065,840 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_720303_hq.mp3 -ss 0.000 -t 46.000 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le outdoor_public_vibraphone_improvisation.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 46.000000 s, 8,832,078 B, peak -5.23 dBFS, RMS -33.5 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 46.000 s used.
- **Final SHA-256:** `7b5668f353aa802c5023827be022679e69768bae06d9c666aa446cd57e29930b`
- **Quality notes / limitations:** Uploader: improvised music on a public vibraphone found in nature at Zermatt (instrument made of wood and tube); Zoom H5n stereo outdoors. 46 s continuous. Not a concert vibraphone, but a real tuned idiophone performance.

### 23. `vibraphone` — [`vibraphone/short_vibes_melody.wav`](vibraphone/short_vibes_melody.wav)

- **Instrument id:** `vibraphone`  ·  **Style:** vibraphone — short melodic phrase
- **Title:** vibes
- **Performer / credit:** blikmusic (Freesound uploader)
- **Source page URL:** https://freesound.org/people/blikmusic/sounds/353129/
- **Direct download URL used:** https://cdn.freesound.org/previews/353/353129_3665289-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** AIFF (.aiff), 44.1 kHz, 16 bit, Stereo, duration 0:09.659, 1.6 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~185 kbps, 9.660 s, 223,421 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_353129_hq.mp3 -ss 0.000 -t 9.660 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le short_vibes_melody.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 9.659521 s, 1,854,706 B, peak -3.08 dBFS, RMS -19.2 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 9.660 s used.
- **Final SHA-256:** `628ae5459f052a7c025b17cb3eb6d5772033a5f9770692781f24e9ee9200eb3d`
- **Quality notes / limitations:** blikmusic: 'Short melody on vibes.' 9.66 s. AIFF 16-bit stereo original; harmonic partials only in spectrogram (no accompaniment visible).

### 24. `vibraphone` — [`vibraphone/short_vibraphone_melody_95bpm.wav`](vibraphone/short_vibraphone_melody_95bpm.wav)

- **Instrument id:** `vibraphone`  ·  **Style:** vibraphone — two-bar melody at 95 BPM, repeated twice (outdoor public vibraphone)
- **Title:** Short vibraphone melody
- **Performer / credit:** xkeril (Freesound uploader)
- **Source page URL:** https://freesound.org/people/xkeril/sounds/753345/
- **Direct download URL used:** https://cdn.freesound.org/previews/753/753345_13504080-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:12.631, 3.5 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~191 kbps, 12.632 s, 302,496 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_753345_hq.mp3 -ss 0.000 -t 12.632 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le short_vibraphone_melody_95bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 12.631583 s, 2,425,342 B, peak -5.55 dBFS, RMS -29.0 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 12.632 s used.
- **Final SHA-256:** `6e58ddda18598cfb2402afcf22c95263c089f5a75c7eeeca6ad317c4b416d958`
- **Quality notes / limitations:** xkeril: recorded outside on a public vibraphone with a Zoom H5n, 'and then processed'; light, airy, high-pitched. 12.63 s. Processed tone, not raw. Same session's loop/dirty versions were not used.

### 25. `xylophone` — [`xylophone/burmese_patala_xylophone_solo.wav`](xylophone/burmese_patala_xylophone_solo.wav)

- **Instrument id:** `xylophone`  ·  **Style:** Burmese traditional (Mahāgīta-inspired) — solo patala xylophone
- **Title:** Mandaki-SOLO XYLOPHONE
- **Performer / credit:** ManDaKi | MDK Music Family (Freesound uploader)
- **Source page URL:** https://freesound.org/people/ManDaKi/sounds/875246/
- **Direct download URL used:** https://cdn.freesound.org/previews/875/875246_15096086-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:47.510, 13.1 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~181 kbps, 47.511 s, 1,075,248 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_875246_hq.mp3 -ss 0.000 -t 47.511 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le burmese_patala_xylophone_solo.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 47.510875 s, 9,122,166 B, peak -2.68 dBFS, RMS -23.8 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 47.511 s used.
- **Final SHA-256:** `454bec4b17b22ca4d6eb80ce6d57775c67b7a1f2284725daadac7021f7d4001a`
- **Quality notes / limitations:** ManDaKi | MDK Music Family: 'A traditional Burmese instrumental piece inspired by a passage from the Mahāgīta ... performed on the traditional Burmese patala xylophone.' 47.5 s. Non-Western tuning. The Freesound page carries a content-warning banner (unexplained); description confirms an instrumental solo.

### 26. `xylophone` — [`xylophone/freenotes_outdoor_xylophone.wav`](xylophone/freenotes_outdoor_xylophone.wav)

- **Instrument id:** `xylophone`  ·  **Style:** outdoor pentatonic xylophone — improvised sequence
- **Title:** Freenotes Harmony Park Xylophone
- **Performer / credit:** vhschool2019 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/vhschool2019/sounds/716933/
- **Direct download URL used:** https://cdn.freesound.org/previews/716/716933_9589340-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 24 bit, Stereo, duration 0:20.625, 5.2 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~146 kbps, 20.625 s, 376,942 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_716933_hq.mp3 -ss 0.000 -t 20.625 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.35dB freenotes_outdoor_xylophone.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 20.625000 s, 3,960,078 B, peak -0.70 dBFS, RMS -13.7 dBFS, **clipped samples = 0**; a single gain of -0.35 dB was applied to reach the peak rule; full 20.625 s used.
- **Final SHA-256:** `4956248ad62f6420e36296657022db851aa255f1001ab8820427b151b122a0ca`
- **Quality notes / limitations:** Freenotes Harmony Park outdoor xylophone, improvised sequence recorded on an iPad. 20.6 s, loud level, outdoor ambience; fixed-pitch pentatonic outdoor instrument (not a concert xylophone).

### 27. `glockenspiel` — [`glockenspiel/chopsticks_on_glockenspiel.wav`](glockenspiel/chopsticks_on_glockenspiel.wav)

- **Instrument id:** `glockenspiel`  ·  **Style:** glockenspiel — 'Chopsticks' played twice (probably student/toy instrument)
- **Title:** Glockenspiel.wav
- **Performer / credit:** BeeProductive (Freesound uploader)
- **Source page URL:** https://freesound.org/people/BeeProductive/sounds/430049/
- **Direct download URL used:** https://cdn.freesound.org/previews/430/430049_4298084-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:25.729, 7.1 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~187 kbps, 25.730 s, 603,024 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_430049_hq.mp3 -ss 0.000 -t 25.730 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le chopsticks_on_glockenspiel.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 25.729521 s, 4,940,146 B, peak -5.98 dBFS, RMS -29.1 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 25.730 s used.
- **Final SHA-256:** `885db6bc323f2c35af816916a3d5d407947ef9dcc2cc5de5c8c2d77eef15be4e`
- **Quality notes / limitations:** BeeProductive: 'playing "Chopsticks" a couple of times on a glockenspiel'. 25.7 s; some room/noise. Not a concert glockenspiel; simple tune but a clear phrase.

### 28. `glockenspiel` — [`glockenspiel/bright_glockenspiel_arpeggio.wav`](glockenspiel/bright_glockenspiel_arpeggio.wav)

- **Instrument id:** `glockenspiel`  ·  **Style:** glockenspiel — single bright arpeggio
- **Title:** Glockenspeil.wav
- **Performer / credit:** 0megaMan (Freesound uploader)
- **Source page URL:** https://freesound.org/people/0megaMan/sounds/561079/
- **Direct download URL used:** https://cdn.freesound.org/previews/561/561079_12589317-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 24 bit, Stereo, duration 0:09.845, 2.5 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~136 kbps, 9.845 s, 167,579 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_561079_hq.mp3 -ss 0.000 -t 9.845 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le bright_glockenspiel_arpeggio.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 9.845000 s, 1,890,318 B, peak -8.39 dBFS, RMS -32.3 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 9.845 s used.
- **Final SHA-256:** `7db2f6446fe553c5626a1752e98091978f929285cedc479e2cc92636bac0ab5d`
- **Quality notes / limitations:** 0megaMan: 'Bright Glockenspiel sound played in a single arpeggio.' 9.85 s; one gesture/phrase. Instrument type not specified.

### 29. `glockenspiel` — [`glockenspiel/jingle_bells_sankyo_glockenspiel.wav`](glockenspiel/jingle_bells_sankyo_glockenspiel.wav)

- **Instrument id:** `glockenspiel`  ·  **Style:** glockenspiel (Sankyo, Japan) — 'Jingle Bells'
- **Title:** glockenspiel2.wav
- **Performer / credit:** tuberatanka (Freesound uploader)
- **Source page URL:** https://freesound.org/people/tuberatanka/sounds/117066/
- **Direct download URL used:** https://cdn.freesound.org/previews/117/117066_1537422-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 1:02.728, 10.6 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~185 kbps, 62.728 s, 1,453,664 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_117066_hq.mp3 -ss 0.000 -t 45.000 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af afade=t=out:st=44.960:d=0.040 jingle_bells_sankyo_glockenspiel.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 45.000000 s, 8,640,078 B, peak -5.16 dBFS, RMS -32.6 dBFS, **clipped samples = 0**; no gain applied (source level preserved); excerpt 0.000–45.000 s of the 62.728 s source (40 ms fade-out).
- **Final SHA-256:** `10629e2a2e462056f4eb4cc34d168e834603c2eef52262982a0c5ec9a449c5f5`
- **Quality notes / limitations:** Uploader: glockenspiel (made by 'Sankyo, Japan') playing 'Jingle Bells'. 62.7 s original; delivered 0–45 s excerpt with a 40 ms fade-out. Leading ~1 s quiet. Some room noise; simple traditional melody.

### 30. `tubular_bells` — [`tubular_bells/tubes_ooti_en_vrak.wav`](tubular_bells/tubes_ooti_en_vrak.wav)

- **Instrument id:** `tubular_bells`  ·  **Style:** tubular bells — sparse free phrase
- **Title:** Tubes ooTi en vrak.wav
- **Performer / credit:** johntrap (Freesound uploader)
- **Source page URL:** https://freesound.org/people/johntrap/sounds/528291/
- **Direct download URL used:** https://cdn.freesound.org/previews/528/528291_11653850-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Mono, duration 0:51.342, 4.3 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 1 ch, ~178 kbps, 51.342 s, 1,145,871 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_528291_hq.mp3 -ss 0.000 -t 51.342 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le tubes_ooti_en_vrak.wav`
- **Final audio properties:** 48,000 Hz, 1 ch, 16-bit PCM WAV (`pcm_s16le`), 51.342000 s, 4,928,910 B, peak -2.83 dBFS, RMS -24.7 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 51.342 s used.
- **Final SHA-256:** `842d6f34fac37bac04c0c359bbd78e841abdaf0e803ca3ba37810d7fa933f1d3`
- **Quality notes / limitations:** johntrap: description only 'Tubes tubular bells chime'. 51.3 s mono. Spectrogram shows sustained harmonic bell partials only (no other instruments); instrumentation assumed solo tubular bells. Source metadata is sparse.

### 31. `kalimba` — [`kalimba/kalimba_4_melody.wav`](kalimba/kalimba_4_melody.wav)

- **Instrument id:** `kalimba`  ·  **Style:** kalimba (sanza) — little melody, Zoom H4N Pro
- **Title:** KALIMBA - 4
- **Performer / credit:** SamuelGremaud (Freesound uploader)
- **Source page URL:** https://freesound.org/people/SamuelGremaud/sounds/517644/
- **Direct download URL used:** https://cdn.freesound.org/previews/517/517644_8031303-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:47.055, 12.9 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~190 kbps, 47.056 s, 1,123,200 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_517644_hq.mp3 -ss 0.000 -t 47.056 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.70dB kalimba_4_melody.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 47.056000 s, 9,034,830 B, peak -0.61 dBFS, RMS -21.0 dBFS, **clipped samples = 0**; a single gain of -0.70 dB was applied to reach the peak rule; full 47.056 s used.
- **Final SHA-256:** `fe2176bf12d84ca43295530400ac7731f22d6a6566f9c719e0a84cd03cc0cb78`
- **Quality notes / limitations:** Samuel Gremaud: 'Sample of a little melody I played on a kalimba.' 47.06 s (about 1.5 s trailing room/silence); 24-bit/48k original.

### 32. `kalimba` — [`kalimba/kalimbastrum17_improvisation.wav`](kalimba/kalimbastrum17_improvisation.wav)

- **Instrument id:** `kalimba`  ·  **Style:** kalimba — pentatonic improvisation, strums and chords
- **Title:** Kalimbastrum17
- **Performer / credit:** ondrosik (Freesound uploader)
- **Source page URL:** https://freesound.org/people/ondrosik/sounds/728677/
- **Direct download URL used:** https://cdn.freesound.org/previews/728/728677_2140699-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Flac (.flac), 48 kHz, 16 bit, Stereo, duration 0:17.420, 797.7 KB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~184 kbps, 17.420 s, 401,856 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_728677_hq.mp3 -ss 0.000 -t 17.420 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le kalimbastrum17_improvisation.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 17.420000 s, 3,344,718 B, peak -15.08 dBFS, RMS -35.4 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 17.420 s used.
- **Final SHA-256:** `193b6abbfc974401074bf0ddd5fa57bba8704b70ee60782a00bb2ff5aae4a82d`
- **Quality notes / limitations:** ondrosik: kalimba improvisation on a pentatonic kalimba, strums and chords; recorded with Zoom H1 Essential and filtered with a Bertom denoiser. 17.4 s; processed/denoised.

### 33. `kalimba` — [`kalimba/kalimba_3_melody.wav`](kalimba/kalimba_3_melody.wav)

- **Instrument id:** `kalimba`  ·  **Style:** kalimba (sanza) — short melody (same session as KALIMBA - 4)
- **Title:** KALIMBA - 3
- **Performer / credit:** SamuelGremaud (Freesound uploader)
- **Source page URL:** https://freesound.org/people/SamuelGremaud/sounds/517645/
- **Direct download URL used:** https://cdn.freesound.org/previews/517/517645_8031303-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:15.316, 4.2 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~184 kbps, 15.317 s, 353,688 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_517645_hq.mp3 -ss 0.000 -t 15.317 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.94dB kalimba_3_melody.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 15.316771 s, 2,940,898 B, peak -0.70 dBFS, RMS -24.7 dBFS, **clipped samples = 0**; a single gain of -0.94 dB was applied to reach the peak rule; full 15.317 s used.
- **Final SHA-256:** `9664bc6c08592b2816848cf6909f00ea11236ab5623fbc7121412e2852a96ca4`
- **Quality notes / limitations:** Another little melody by Samuel Gremaud, Zoom H4N Pro; 15.3 s; different take from KALIMBA - 4.

### 34. `handpan` — [`handpan/handpan_e_akebono_dry.wav`](handpan/handpan_e_akebono_dry.wav)

- **Instrument id:** `handpan`  ·  **Style:** handpan — E Akebono scale, dry
- **Title:** Handpan 1 e akebono 16bit 44100 DRY version.wav
- **Performer / credit:** deleted_user_4087401 (Freesound uploader; account later deleted)
- **Source page URL:** https://freesound.org/people/deleted_user_4087401/sounds/520472/
- **Direct download URL used:** https://cdn.freesound.org/previews/520/520472_4087401-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:16.000, 2.7 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~178 kbps, 16.000 s, 356,141 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_520472_hq.mp3 -ss 0.000 -t 16.000 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le handpan_e_akebono_dry.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 16.000000 s, 3,072,078 B, peak -8.78 dBFS, RMS -25.8 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 16.000 s used.
- **Final SHA-256:** `385ed6d8d616438075e40d2fe786b87ecd10b225a56881a9bb283da33bba0cc4`
- **Quality notes / limitations:** Uploader (account later deleted): 'Sampled handpan in e akebono, traditional japanese scale. DRY version'. 16 s stereo, quiet (preview peak -8.8 dBFS); dry handpan phrase.

### 35. `handpan` — [`handpan/handpan_performance_heckfricker.wav`](handpan/handpan_performance_heckfricker.wav)

- **Instrument id:** `handpan`  ·  **Style:** handpan — extended solo performance (faint AC hum)
- **Title:** Handpan Performance
- **Performer / credit:** Michael (handpan player, friend of uploader); Freesound upload by HECKFRICKER
- **Source page URL:** https://freesound.org/people/HECKFRICKER/sounds/625312/
- **Direct download URL used:** https://cdn.freesound.org/previews/625/625312_12863902-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 1:25.425, 14.4 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~185 kbps, 85.425 s, 1,976,351 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_625312_hq.mp3 -ss 0.000 -t 45.000 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.43dB,afade=t=out:st=44.960:d=0.040 handpan_performance_heckfricker.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 45.000000 s, 8,640,078 B, peak -0.70 dBFS, RMS -20.7 dBFS, **clipped samples = 0**; a single gain of -0.43 dB was applied to reach the peak rule; excerpt 0.000–45.000 s of the 85.425 s source (40 ms fade-out).
- **Final SHA-256:** `013939230f16510745d21c886a6cde66e4b7472c85e3176887cbfbd3706fc11b`
- **Quality notes / limitations:** HECKFRICKER: 'My childhood friend Michael kindly playing his handpan ... with the faint sound of the air conditioning from his duplex', TASCAM DR-05X. Original 85.4 s; delivered 0–45 s excerpt (40 ms fade-out). Faint AC noise; continuous solo playing.

### 36. `handpan` — [`handpan/handpan_basic_melody.wav`](handpan/handpan_basic_melody.wav)

- **Instrument id:** `handpan`  ·  **Style:** handpan — basic melody
- **Title:** handpan recording.wav
- **Performer / credit:** soundguy103 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/soundguy103/sounds/642771/
- **Direct download URL used:** https://cdn.freesound.org/previews/642/642771_14153089-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 16 bit, Stereo, duration 1:11.680, 13.2 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~150 kbps, 71.680 s, 1,348,704 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_642771_hq.mp3 -ss 0.000 -t 45.000 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af afade=t=out:st=44.960:d=0.040 handpan_basic_melody.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 45.000000 s, 8,640,078 B, peak -8.99 dBFS, RMS -26.6 dBFS, **clipped samples = 0**; no gain applied (source level preserved); excerpt 0.000–45.000 s of the 71.680 s source (40 ms fade-out).
- **Final SHA-256:** `5e2696a062e1a4709ad886036ac01f9dab2ad831db3cefe50385648eaeb8027d`
- **Quality notes / limitations:** soundguy103: 'Hand pan instrument recording, playing a basic melody.' 71.68 s; delivered 0–45 s excerpt (40 ms fade-out). Freesound category is 'Multiple instruments' but description says hand pan instrument; spectrogram shows one tuned idiophone. 48k/16-bit original.

### 37. `bongos` — [`bongos/wood_bongos_tumbao_145bpm.wav`](bongos/wood_bongos_tumbao_145bpm.wav)

- **Instrument id:** `bongos`  ·  **Style:** Latin — wood bongos tumbao, 145 BPM
- **Title:** bongopattern145bpm.WAV
- **Performer / credit:** stomachache (Freesound uploader)
- **Source page URL:** https://freesound.org/people/stomachache/sounds/47249/
- **Direct download URL used:** https://cdn.freesound.org/previews/47/47249_177850-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 24 bit, Stereo, duration 0:14.861, 3.8 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~190 kbps, 14.862 s, 354,759 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_47249_hq.mp3 -ss 0.000 -t 14.862 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le wood_bongos_tumbao_145bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 14.861937 s, 2,853,570 B, peak -7.53 dBFS, RMS -35.0 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 14.862 s used.
- **Final SHA-256:** `8a36c507c7da39cf0a1644bbf96616295914114f05096f0c8eeffddc4f804079`
- **Quality notes / limitations:** stomachache: 'Wood bongos. Tumbao pattern at 145bpm. The downbeat is after the quick roll.' 14.86 s.

### 38. `bongos` — [`bongos/bongo_martillo_3finger.wav`](bongos/bongo_martillo_3finger.wav)

- **Instrument id:** `bongos`  ·  **Style:** Latin — bongo martillo pattern with 3-finger right hand (slow, separable hits)
- **Title:** bongo_martillo_individual_hits_3fingers.flac
- **Performer / credit:** KJose (Freesound uploader)
- **Source page URL:** https://freesound.org/people/KJose/sounds/620248/
- **Direct download URL used:** https://cdn.freesound.org/previews/620/620248_8667548-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Flac (.flac), 48 kHz, 16 bit, Mono, duration 0:23.829, 863.9 KB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 1 ch, ~186 kbps, 23.829 s, 556,272 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_620248_hq.mp3 -ss 0.000 -t 23.829 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.52dB bongo_martillo_3finger.wav`
- **Final audio properties:** 48,000 Hz, 1 ch, 16-bit PCM WAV (`pcm_s16le`), 23.829000 s, 2,287,662 B, peak -0.70 dBFS, RMS -25.6 dBFS, **clipped samples = 0**; a single gain of -0.52 dB was applied to reach the peak rule; full 23.829 s used.
- **Final SHA-256:** `29a3393c6534e012721d0b0ef6637e1b58ce1ed5d3cd85b0baca1c5270153a68`
- **Quality notes / limitations:** KJose: 'Slowly played martillo pattern on bongo drums with 3 fingers on the right hand. Played slowly enough that you should be able to cleanly separate individual hits in a sampler.' Mono FLAC 48k/16-bit; external mic to phone; bongos tuned higher.

### 39. `bongos` — [`bongos/playing_around_with_bongos.wav`](bongos/playing_around_with_bongos.wav)

- **Instrument id:** `bongos`  ·  **Style:** bongos — casual rhythmic noodling (beginner)
- **Title:** playing_around_with_bongos.aif
- **Performer / credit:** Heigh-hoo (Freesound uploader)
- **Source page URL:** https://freesound.org/people/Heigh-hoo/sounds/34531/
- **Direct download URL used:** https://cdn.freesound.org/previews/34/34531_21830-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** AIFF (.aiff), 44.1 kHz, 16 bit, Stereo, duration 0:18.266, 3.1 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~199 kbps, 18.267 s, 455,910 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_34531_hq.mp3 -ss 0.000 -t 18.267 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.42dB playing_around_with_bongos.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 18.266667 s, 3,507,278 B, peak -0.70 dBFS, RMS -27.3 dBFS, **clipped samples = 0**; a single gain of -0.42 dB was applied to reach the peak rule; full 18.267 s used.
- **Final SHA-256:** `d5cf35e76ae1e0df38ab6890217bbdca0ec6c3016d4bd3f4356a98c071ffac26`
- **Quality notes / limitations:** Heigh-hoo: 'I tried playing the bongos. Actually I don't know how to do it, but it's fun.' AKG C451Bs + Korg MR-1, 18.3 s. Not a virtuosic phrase; useful as unpolished natural bongo noodling.

### 40. `congas` — [`congas/conga_increasing_cadence.wav`](congas/conga_increasing_cadence.wav)

- **Instrument id:** `congas`  ·  **Style:** conga — single-drum accelerando (increasing cadence)
- **Title:** Conga Increasing Cadence 15 sec
- **Performer / credit:** sciencewithmike (Freesound uploader)
- **Source page URL:** https://freesound.org/people/sciencewithmike/sounds/756217/
- **Direct download URL used:** https://cdn.freesound.org/previews/756/756217_14629538-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 24 bit, Stereo, duration 0:15.077, 4.1 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~183 kbps, 15.078 s, 345,048 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_756217_hq.mp3 -ss 0.000 -t 15.078 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.56dB conga_increasing_cadence.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 15.077813 s, 2,895,018 B, peak -0.70 dBFS, RMS -23.0 dBFS, **clipped samples = 0**; a single gain of -0.56 dB was applied to reach the peak rule; full 15.078 s used.
- **Final SHA-256:** `e15ea0bb96bb9d421a7db5d913da4c625afc2d1c434dd77aba8422bbc671186e`
- **Quality notes / limitations:** sciencewithmike: 'Increasing cadence of percussion on a conga.' 15.1 s. Spectrogram shows conga-like onsets only; recording method not stated. One conga (no tumbadoras), steady accelerando, not a traditional tumbao.

### 41. `tabla` — [`tabla/tabla_sound_jasonlee.wav`](tabla/tabla_sound_jasonlee.wav)

- **Instrument id:** `tabla`  ·  **Style:** Hindustani tabla — solo phrase (details sparse)
- **Title:** tabla sound
- **Performer / credit:** jasonlee3071 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/jasonlee3071/sounds/719950/
- **Direct download URL used:** https://cdn.freesound.org/previews/719/719950_7413715-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 32 bit, Stereo, duration 0:28.010, 10.3 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~146 kbps, 28.010 s, 512,832 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_719950_hq.mp3 -ss 0.000 -t 28.010 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.45dB tabla_sound_jasonlee.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 28.010000 s, 5,377,998 B, peak -0.70 dBFS, RMS -17.6 dBFS, **clipped samples = 0**; a single gain of -0.45 dB was applied to reach the peak rule; full 28.010 s used.
- **Final SHA-256:** `8b6564fed01fe301aaffa3ad5a2335eaf4880ee4cf5dec00a533451d749c753f`
- **Quality notes / limitations:** jasonlee3071: 'The sound of a tabla playing.' 28.0 s. 48k/32-bit original stereo. Description gives no further detail about player/recording; spectrogram shows percussion only.

### 42. `tabla` — [`tabla/tabla_bayan_kherwa.wav`](tabla/tabla_bayan_kherwa.wav)

- **Instrument id:** `tabla`  ·  **Style:** Hindustani tabla — Kherwa taal (uploader says only one drum of the pair)
- **Title:** Tabla Rhythm Bayan Tala Kherwa.wav
- **Performer / credit:** afleetingspeck (Freesound uploader)
- **Source page URL:** https://freesound.org/people/afleetingspeck/sounds/151176/
- **Direct download URL used:** https://cdn.freesound.org/previews/151/151176_2522406-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 48 kHz, 16 bit, Stereo, duration 0:12.028, 2.2 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 48 kHz, 2 ch, ~182 kbps, 12.028 s, 274,608 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_151176_hq.mp3 -ss 0.000 -t 12.028 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.58dB tabla_bayan_kherwa.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 12.028000 s, 2,309,454 B, peak -0.70 dBFS, RMS -29.6 dBFS, **clipped samples = 0**; a single gain of -0.58 dB was applied to reach the peak rule; full 12.028 s used.
- **Final SHA-256:** `c86e320f30d2f961bf75609cfc0bc909b8dbe3bbe50da04b7c2844f30d9c015b`
- **Quality notes / limitations:** afleetingspeck: 'A tabla loop played only with the bayan (the bass drum). The taal is kherwa ... the bayan isn't used at all.' (description contradicts itself; likely means one drum of the pair). Behringer C-1U, EQ to remove 60 Hz hum. 12.0 s.

### 43. `djembe` — [`djembe/djembe_kassa_120bpm.wav`](djembe/djembe_kassa_120bpm.wav)

- **Instrument id:** `djembe`  ·  **Style:** West African — Kassa rhythm on djembe, 120 BPM
- **Title:** djembe grooves_kassa_120bpm.wav
- **Performer / credit:** mikesh (Freesound uploader)
- **Source page URL:** https://freesound.org/people/mikesh/sounds/427469/
- **Direct download URL used:** https://cdn.freesound.org/previews/427/427469_28920-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:08.000, 1.3 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~185 kbps, 8.000 s, 185,149 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_427469_hq.mp3 -ss 0.000 -t 8.000 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af volume=-0.42dB djembe_kassa_120bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 8.000000 s, 1,536,078 B, peak -0.70 dBFS, RMS -24.7 dBFS, **clipped samples = 0**; a single gain of -0.42 dB was applied to reach the peak rule; full 8.000 s used.
- **Final SHA-256:** `ddf916ef589c493ae4fa84fa8dbd3a2fa60c96faa72d6107e3f065e4a68be1d4`
- **Quality notes / limitations:** mikesh: 'This is a basic Kassarhythme I played on my djembe. Homerecording.' 8.0 s (at the minimum-length limit).

### 44. `djembe` — [`djembe/djembe_loop_09_111bpm.wav`](djembe/djembe_loop_09_111bpm.wav)

- **Instrument id:** `djembe`  ·  **Style:** West African — djembe loop, 111 BPM
- **Title:** Djembe Loop 09 - 111 BPM.wav
- **Performer / credit:** Ancient.Sounds (Freesound uploader)
- **Source page URL:** https://freesound.org/people/Ancient.Sounds/sounds/485399/
- **Direct download URL used:** https://cdn.freesound.org/previews/485/485399_9585786-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 16 bit, Stereo, duration 0:08.648, 1.5 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~190 kbps, 8.649 s, 206,027 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_485399_hq.mp3 -ss 0.000 -t 8.649 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le djembe_loop_09_111bpm.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 8.648667 s, 1,660,622 B, peak -2.12 dBFS, RMS -23.7 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 8.649 s used.
- **Final SHA-256:** `ebdff09cd16d0294659e4ea752dc5c23eeae98604bf9926c45aad88f84b11d5d`
- **Quality notes / limitations:** Ancient.Sounds (Manuel.Ed): 'A simple Djembe Loop recorded with the SM57 microphone.' 8.65 s; from a djembe sample/loop pack.

### 45. `djembe` — [`djembe/small_djembe_88bpm_loop.wav`](djembe/small_djembe_88bpm_loop.wav)

- **Instrument id:** `djembe`  ·  **Style:** West African — small djembe loop, 88 BPM
- **Title:** small-djembe-88bpm-loop.wav
- **Performer / credit:** trubalesk (Freesound uploader)
- **Source page URL:** https://freesound.org/people/trubalesk/sounds/651231/
- **Direct download URL used:** https://cdn.freesound.org/previews/651/651231_14238989-hq.mp3
- **License / exact evidence:** CC0 1.0 Universal. The individual Freesound sound page (fetched 2026-12-19) displays the license block text **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>; the page HTML contains that license URL. The CC0 search filter was only used to find candidates.
- **Original upload metadata / duration / downloaded source:** Wave (.wav), 44.1 kHz, 32 bit, Stereo, duration 0:10.909, 3.7 MB (Freesound page metadata). Downloaded public HQ preview: MP3, 44.1 kHz, 2 ch, ~200 kbps, 10.909 s, 272,837 B.
- **Conversion / trim command:** `ffmpeg -y -v error -i freesound_651231_hq.mp3 -ss 0.000 -t 10.909 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le small_djembe_88bpm_loop.wav`
- **Final audio properties:** 48,000 Hz, 2 ch, 16-bit PCM WAV (`pcm_s16le`), 10.909000 s, 2,094,606 B, peak -3.29 dBFS, RMS -24.8 dBFS, **clipped samples = 0**; no gain applied (source level preserved); full 10.909 s used.
- **Final SHA-256:** `8a4f5467b0291ec1515067f6790be1133313f753dbf9acafcdb03022d56fcc18`
- **Quality notes / limitations:** trubalesk: small djembe 88 BPM, 'toca rope tuned wood djembe loop'; all sounds recorded by uploader. 10.9 s; 44.1k/32-bit original.

### 46. `celesta` — [`celesta/to_a_wild_rose_1915_celesta_solo.wav`](celesta/to_a_wild_rose_1915_celesta_solo.wav)

- **Instrument id:** `celesta`  ·  **Style:** historical classical — MacDowell “To a Wild Rose”, solo celesta (1915 acoustic 78 rpm transfer)
- **Title:** To a Wild Rose (Edward MacDowell) — Felix Arndt, celesta solo; Victor 17691-A (matrix B-15440)
- **Performer / credit:** Felix Arndt (celesta). Transfer/upload: “Animating Apothecary Archives” on Internet Archive.
- **Source page URL:** https://archive.org/details/1915-to-a-wild-rose-mac-dowell-felix-arndt-celesta-vic-17691-a
- **Direct download URL used:** https://archive.org/download/1915-to-a-wild-rose-mac-dowell-felix-arndt-celesta-vic-17691-a/1915%20To%20a%20Wild%20Rose%20-%20MacDowell%20-%20Felix%20Arndt%20-%20Celesta%20-%20VIC%2017691%20A.flac
- **License / exact evidence:** **Public Domain Mark 1.0** — Internet Archive item metadata (`archive.org/metadata/<id>`) gives `licenseurl: https://creativecommons.org/publicdomain/mark/1.0/`; a 1915 acoustic 78 rpm Victor record (recorded 1914-12-08; US public domain by date). The discography of American Historical Recordings matrix page (B-15440) and the Library of Congress “National Jukebox” item both describe it as **“Celeste solo”** — Felix Arndt, celesta (pages returned HTTP 403 to our automated fetch, but the search-index excerpts and the Archive item description confirm the 1915 celesta recording).
- **Original upload metadata / duration / downloaded source:** FLAC, 44.1 kHz, mono, 110.132 s, 5,426,135 B (the Archive item also offers a WAV and MP3 of the same transfer). Downloaded: the FLAC (lossless from the 78 rpm transfer).
- **Conversion / trim command:** `ffmpeg -y -v error -i celesta_victor17691.flac -ss 0 -t 45 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af afade=t=out:st=44.960:d=0.040 to_a_wild_rose_1915_celesta_solo.wav`
- **Final audio properties:** 48,000 Hz, 1 ch, 16-bit PCM WAV (`pcm_s16le`), 45.000000 s, 4,320,078 B, peak -6.99 dBFS, RMS -25.3 dBFS, clipped samples = 0; no gain (source level preserved); excerpt 0–45 s of the 110.132 s transfer (40 ms fade-out).
- **Final SHA-256:** `356a0221e426b1fa9787a52a6f4c2f33a86404ebdcbdce89bc326096966283f9`
- **Quality notes / limitations:** Felix Arndt, celesta solo (Victor 17691-A, matrix B-15440, recorded 1914-12-08, released 1915). DAHR and the Library of Congress National Jukebox catalogue call it 'Celeste solo'. Internet Archive item uploaded by Animating Apothecary Archives as a 78 rpm transfer, PD Mark. Surface noise/hiss and the limited bandwidth of an acoustic-era record; excerpt 0–45 s of the 110.132 s transfer. Historical celesta, not a modern concert model.

## Searched but not filled

- **`steelpan` — ZERO results.** No recording meeting the strict standard (verified CC0/PD, real unaccompanied solo acoustic steelpan, 8–60 s phrase) was found. Searched: Freesound CC0-filtered queries `steelpan`, `steel pan`, `steel pan solo`, `steelpan solo`, `steelpan melody`, `steel drum solo`, `steel drum melody`, `steel band`, `steelband`, `trinidad steel drum`, `tenor pan`, `pan yard`, `pan solo`; Wikimedia Commons audio search + categories; Internet Archive advancedsearch for CC0/PD-mark audio and the full steel-band audio index; Freesound user `thedialogueproject` (CC0 world-instrument recordist).
  - Hits were: kitchen pans/steel saucepan foley; single-strike steel-tongue-drum samples; handpans/doubles (different instrument); ensemble/school steel-band videos (`StMargaretsBoys5thPanExtravanganza`, IA CC0 — an ensemble concert, not solo); or items without a CC0/PD license. Freesound 458524 `Steel Drum 105BPM Gm.wav` is tagged Electronic and its provenance/performance is unclear — not used. `StMargaret...` is not an unaccompanied solo and has no usable audio file (video only).
- **Not attempted / intentionally out of scope:** `concert_grand` and other keys (keys agent); no other instrument ids were invented. Non-catalog percussion (orchestral snare, marching snare, darbuka, cajon, frame drum, bodhrán, gamelan, djembe-adjacent etc.) was not added because no matching `src/suite.rs` catalog id exists (or the target was not assigned).
- **Coverage quality caveats:** the only celesta is an inherently noisy 1915 acoustic 78 rpm transfer; the only vibraphone is a public outdoor xylophone/vibraphone-type field instrument (`xkeril`), not a concert vibraphone; glockenspiel entries are toy/student Sankyo-type instruments; the xylophone set includes a Burmese patala xylophone and an outdoor pentatonic xylophone rather than orchestral xylophone; `extreme_kit`/`metal_kit` are 3 loops whose recording method is not stated (flagged).

## Representative rejected candidates

| Source / ID | Candidate | Why rejected |
|---|---|---|
| Freesound 540036 / 180020 | tubbers — SOR-DRUM SOLO / DRUM SOLO | Roland TD-9 electronic kit; 540036 says it was played along to the School Of Rock soundtrack. |
| Freesound 569928 / 569929 | trevormoye95 — Rock Drum Solo | “Made with FL Studio.” |
| Freesound 360785 / 365213 | bastardwrio — Drum Groove / Acoustic Drum Beat | programmed in FL Studio. |
| Freesound 853456 / 853457 / 853460 | bassimat — Jazz Drum Loop series | “Produced with iPad Jazz Drummer” (virtual instrument). |
| Freesound 861544 | Robo9418 — Vintage Isolated Live Drums 106BPM | drums isolated from a live band tape by AI stem separation; not unaccompanied performance. |
| Freesound 648744 | tripjazz — brush & upright | upright bass accompaniment. |
| Freesound 556129 | skaiware — MuseScore_Brush_kit.wav | MuseScore render (synthetic). |
| Freesound 82389 | vidergates — SevenEightMayhem | metal kitchen-sink, acoustic guitar, Nord Lead synth bass + distortion. |
| Freesound 641823 | szegvari — DrumJam Conga Solo Sample | EDM production tags incl. bass/kick, full production mix — not clearly unaccompanied conga. |
| Freesound 50741 / 50742 | RutgerMuller — Metal Band Jam 5/6 | electric guitars in a band jam. |
| Freesound 614732 / 678503 / 697891 | bainmack — Metal_Song_Short / Heavy_rock_short | EZdrummer + EZbass + guitars. |
| Freesound 352006 | thunderstorm10 — Thrash Metal Loop | drums made with Rhythm Rascal software. |
| Freesound 631853 | nicovize — industrial_metal_drums_rythm7_loop | electronic/industrial drum pattern. |
| Freesound 835735 | nanonic_sounds — nnc_blastbeats_chain | Twisted Electrons BlastBeats synth hits. |
| Freesound 110335 | genocidalguitar — kollias2.wav | “ezdrummer” per description. |
| Freesound 437625 | szymalix — short set vol.2.wav | made with Samplisizer. |
| Freesound 810696 | CVLTIV8R — Ripped apart beat | FL Studio hard-style/industrial beat. |
| Freesound 548002 / 548026 | szegvari — beach HandPan / Flying over the hill HandPan | “AI generated” MuseNet material, rewritten with FX/mastering. |
| Freesound 568142 | Johnnie_Holiday — Cinematic Handpan 100bpm | layering + frequency processing, media bed. |
| Freesound 470958 | jjboeke — Barton Springs Marimba | playground field recording with children (not solo performance). |
| Freesound 521390 / 521391 / 521393 | BrickDeveloper171 — Marimba loop(s) | Chrome Music Lab Song Maker synth. |
| Freesound 275763 | levelclearer — trava3.wav | FL Studio synth marimba-like phrase. |
| Freesound 835083 | bangcorrupt — Pitched Percussion | Nord Drum 3p electronic sample. |
| Freesound 564058 | deleted_user — Vibraphone fantasy ritual dance | LMMS Synth1 plugin. |
| Freesound 396337 | blikmusic — vibes + piano sample clip | piano accompaniment. |
| Freesound 790805 | Randibu — marimba conga song misterious | Chrome Music Lab. |
| Freesound 830556 | solarpsychedelic — faraway celeste | vintage Casio keyboard celeste tone, not a celesta. |
| Freesound 527218 / 615745 | rap2h — berceuse à cologne / charlette | synth loops. |
| Freesound 96057 | stamperadam — G#3 soft.wav | single celesta sample note (not a phrase). |
| Freesound 617041 | D4XX — Top Gun tubular bell replication | VPS Avenger synth + copyrighted Top Gun tune. |
| Freesound 623881 / 623722 | Jim-Bretherick — Bells / Orchestral Bells Tuning | modular synthesis (Rings/Morphagene), not acoustic bells. |
| Freesound 275334 | AndrewStewart — Trust.wav | FL Studio + drums. |
| Freesound 83614 / 83647 | adamfk — bali xylophone | two men on one xylophone, 20 s loop repeated 5×; not a single unaccompanied solo phrase. |
| Freesound 484370 | tootoos24 — Timpani | MIDI instrument. |
| Freesound 322589 / 554290 / 462942 | Stereo Surgeon / tullio / KlangRaumWort — timpani | synth; Moog/Korg electronic; Native Instruments electronic. |
| Freesound 24806 / 24805 | spt3125 — timp64_dents / timp64_coinspin | non-musical SFX (dents, coin spin). |
| Freesound 704512 | good.ol.hazel — jazzDrumLoop | plays a “One Beer” drum sample on a kit — sample-derived pattern. |
| Freesound 324401 | peterattarian — Jazz Drums Drums Only | electric drum kits. |
| Freesound 261100 / 259666 | FrankyBoomer — Jazz loop / Drum Loop | Ableton Live; first one tags organ/piano. |
| Freesound 559497 | Beetlemuse — Vibraphone Loop (1) | no evidence of a real acoustic performance; skipped. |
| Freesound 458524 | animastudios — Steel Drum 105BPM Gm | tagged Electronic; unclear performance provenance — steelpan gap stays. |
| Freesound 868787 / 497849 / 868? | SignatureSoundsOrg / tosha73 — steel tongue drum samples | single-strike SFX / hit samples; not steelpan (and not a phrase). |
| Wikimedia Commons — File:Bali xylophone.ogg | thedialogueproject — Bali xylophone (164 s) | CC0, but two old men on one gamelan xylophone, long field recording; not a solo phrase. |
| Internet Archive — StMargaretsBoys5thPanExtravanganza | Steel pan schoolboys concert | CC0 but school ensemble performance, no solo; video-only item. |

## Notes for the reviewer

- The strongest / most idiomatic new references are probably: `jazz_kit/swing_shuffle_110bpm.wav` (live swing shuffle), `jazz_kit/brush_groove_107bpm_4bars.wav` (very quiet but a real brushed groove), `jazz_kit/gretsch_75bpm_groove.wav`, the `studio_kit/*` set, `marimba/marimba_sweeps_glissandi.wav`, `xylophone/burmese_patala_xylophone_solo.wav`, `bongos/wood_bongos_tumbao_145bpm.wav`, `congas/conga_increasing_cadence.wav`, `djembe/djembe_kassa_120bpm.wav` and the `kalimba/*` melodies.
- Listenable weakest links (already flagged): 3 metal loops without stated recording method; sparse-source tubular bells (`528291`); 1915 celesta noise; outdoor/pentatonic/student xylophone+glockenspiel rather than concert instruments; `congas` is a single accelerando rather than a traditional tumbao; `tabla/151176` is a one-drum pattern; two djembe loops are 8.0–8.6 s (at the minimum).
- All paths above are relative to this `perc/` directory.

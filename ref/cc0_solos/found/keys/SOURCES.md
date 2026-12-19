# CC0 1.0 solo phrase references — KEYS / ORGANS / FREE REEDS

> **Round 2 addendum (2026-12-19):** a Public-Domain solo bandoneon file was added for the previously empty `bandoneon` id; `fortepiano` and `pianet_t` remained at zero after a second search pass. Full addendum + search log: [SOURCES_ROUND2.md](SOURCES_ROUND2.md).

New files, 2026-12-19. Scope: `ref/cc0_solos/found/keys/` only. 16 files, all **CC0 1.0 Universal** (no CC-BY / CC-BY-SA / CC-BY-NC accepted). Every file was converted to **48,000 Hz, 16-bit PCM WAV (`pcm_s16le`)**, native channel layout preserved, peak ≤ −0.5 dBFS, zero clipped samples.

Sourcing was done from live source metadata: Freesound sound pages (CC0-filtered search results plus the individual sound page licence block and uploader description), Wikimedia Commons file wikitext / API `extmetadata` (`LicenseShortName`), and Internet Archive metadata (`licenseurl` + item description). Public **HQ previews** were used for Freesound (the original uploads are login-gated); no paywall/login bypass was attempted. All original URLs are listed below.

Validation: every delivered file was checked with `ffprobe` (codec/rate/channels) and Python `wave` (sampwidth=2, framerate=48000, frame count, peak dBFS = 20·log10(max|x|/32768), clipped-sample count = samples at ±full-scale, RMS), plus SHA-256. All 16 passed with `clips=0` and peak ≤ −0.5 dBFS.

**Solo/unaccompanied check (as far as tools allow):** selection is based on uploader descriptions/tags/title (quoted below), one continuous lead instrument in the waveform/envelope, and the absence of any second source in source metadata. I could not audition by ear, so provenance caveats are stated explicitly per file (digital patch, unconfirmed instrument, historic tape noise etc.).

## Track inventory

| # | Instrument | Local file | Style | Duration (s) | Channels / format | Peak (dBFS) | Size (B) | Licence |
|---|---|---|---|---|---|---|---|---|
| 1 | `concert_grand` | [ishizaka_bach_goldberg_var4_excerpt_cc0.wav](concert_grand/ishizaka_bach_goldberg_var4_excerpt_cc0.wav) | Baroque keyboard variation · solo concert grand piano (classical) | 34.040000 | stereo / 48 kHz 16-bit WAV | -1.68 | 6,535,758 | CC0 1.0 |
| 2 | `concert_grand` | [musopen_chopin_prelude_op28_no1_cc0.wav](concert_grand/musopen_chopin_prelude_op28_no1_cc0.wav) | Romantic solo piano prelude (classical) | 31.350000 | stereo / 48 kHz 16-bit WAV | -1.47 | 6,019,278 | CC0 1.0 |
| 3 | `concert_grand` | [szegvari_summer_night_piano_solo_cc0.wav](concert_grand/szegvari_summer_night_piano_solo_cc0.wav) | Contemporary cinematic/melancholic solo piano (jazz-tinged ballad) | 52.000000 | stereo / 48 kHz 16-bit WAV | -1.94 | 9,984,078 | CC0 1.0 |
| 4 | `concert_grand` | [korgboy_piano_boogie_woogie_cc0.wav](concert_grand/korgboy_piano_boogie_woogie_cc0.wav) | Boogie-woogie / blues solo piano | 21.550000 | stereo / 48 kHz 16-bit WAV | -2.07 | 4,137,678 | CC0 1.0 |
| 5 | `harpsichord` | [stith_couperin_art_de_toucher_cc0.wav](harpsichord/stith_couperin_art_de_toucher_cc0.wav) | French Baroque harpsichord (≍30 s excerpt from L'Art de toucher le clavecin) | 30.880000 | stereo / 48 kHz 16-bit WAV | -6.45 | 5,929,038 | CC0 1.0 |
| 6 | `pipe_organ` | [dollins_charpentier_te_deum_fanfare_cc0.wav](pipe_organ/dollins_charpentier_te_deum_fanfare_cc0.wav) | Baroque organ fanfare (Eurovision theme; excerpt of a larger organ Prelude) | 27.920000 | stereo / 48 kHz 16-bit WAV | -4.71 | 5,360,718 | CC0 1.0 |
| 7 | `tonewheel_organ` | [henkonen_rock_organ_chords_cc0.wav](tonewheel_organ/henkonen_rock_organ_chords_cc0.wav) | Rock organ — descending/shifting chord phrase (rock / groove) | 14.751208 | mono / 48 kHz 16-bit WAV | -11.37 | 1,416,194 | CC0 1.0 |
| 8 | `reed_organ` | [mielitietty_pump_organ_riff_153bpm_cc0.wav](reed_organ/mielitietty_pump_organ_riff_153bpm_cc0.wav) | Folk/contemporary pump-organ riff (reed organ), 153 bpm | 34.509833 | stereo / 48 kHz 16-bit WAV | -6.05 | 6,625,966 | CC0 1.0 |
| 9 | `accordion` | [forsen_fredrikavalsen_smv_cc0.wav](accordion/forsen_fredrikavalsen_smv_cc0.wav) | Swedish folk waltz · solo diatonic button accordion (historical archive recording, 1957) | 54.800000 | mono / 48 kHz 16-bit WAV | -3.08 | 5,260,878 | CC0 1.0 |
| 10 | `harmonica` | [serylis_hohner_harp_blues_cc0.wav](harmonica/serylis_hohner_harp_blues_cc0.wav) | Blues diatonic harmonica solo (Hohner Silver Star) | 50.050000 | stereo / 48 kHz 16-bit WAV | -9.07 | 9,609,678 | CC0 1.0 |
| 11 | `clavinet` | [ekvelika_wah_clavinet_funky_cc0.wav](clavinet/ekvelika_wah_clavinet_funky_cc0.wav) | Funk / jazz-funk clavinet-with-wah groove | 26.950708 | stereo / 48 kHz 16-bit WAV | -1.94 | 5,174,614 | CC0 1.0 |
| 12 | `felt_upright` | [szegvari_late_jazz_piano_pure_cc0.wav](felt_upright/szegvari_late_jazz_piano_pure_cc0.wav) | Late-night felt piano jazz / ambient solo piano | 46.000000 | stereo / 48 kHz 16-bit WAV | -1.89 | 8,832,078 | CC0 1.0 |
| 13 | `honky_tonk` | [vdublin_saloon_piano_honky_tonk_cc0.wav](honky_tonk/vdublin_saloon_piano_honky_tonk_cc0.wav) | Western saloon / honky-tonk piano | 22.161646 | stereo / 48 kHz 16-bit WAV | -2.43 | 4,255,114 | CC0 1.0 |
| 14 | `rhodes` | [iimar10ii_fender_rhodes_melody_cc0.wav](rhodes/iimar10ii_fender_rhodes_melody_cc0.wav) | Fender Rhodes electric piano melody (soul/jazz-tinged solo) | 54.000000 | mono / 48 kHz 16-bit WAV | -12.54 | 5,184,078 | CC0 1.0 |
| 15 | `wurlitzer` | [ekvelika_wurlitzer_theme_cc0.wav](wurlitzer/ekvelika_wurlitzer_theme_cc0.wav) | Wurlitzer electric-piano theme (solo, mellow/old style) | 52.400000 | stereo / 48 kHz 16-bit WAV | -1.03 | 10,060,878 | CC0 1.0 |
| 16 | `dream_ep` | [near_the_atmosphere_msyntherious_keys_excerpt_cc0.wav](dream_ep/near_the_atmosphere_msyntherious_keys_excerpt_cc0.wav) | Dreamy/ambient electric-piano-style keys (mellow, 95 bpm) | 50.000000 | stereo / 48 kHz 16-bit WAV | -2.70 | 9,600,078 | CC0 1.0 |
---

## Detailed provenance

### 1. `concert_grand` — [concert_grand/ishizaka_bach_goldberg_var4_excerpt_cc0.wav](concert_grand/ishizaka_bach_goldberg_var4_excerpt_cc0.wav)
- **Instrument id:** `concert_grand`
- **Style:** Baroque keyboard variation · solo concert grand piano (classical)
- **Title / work:** J. S. Bach, Goldberg Variations BWV 988 — “Variatio 4 a 1 Clav.”, excerpt 0.000–34.040 s of track 05
- **Performer / uploader:** Kimiko Ishizaka — Bösendorfer 290 Imperial, Teldex Studio Berlin; produced by Anne-Marie Sylvestre (Open Goldberg Variations, 2012)
- **Source page:** https://archive.org/details/cassetteur-open-goldberg-v1 (project page: https://opengoldbergvariations.org/)
- **Direct download URL:** https://archive.org/download/cassetteur-open-goldberg-v1/05.flac
- **License / evidence:** CC0 1.0 Universal. IA item metadata `licenseurl` = https://creativecommons.org/publicdomain/zero/1.0/ ; item description: “Kimiko Ishizaka's CC0 recording, the performer's own Bandcamp download, unchanged (FLAC 24-bit / 96 kHz)”; project page: “public domain recording”, “free of copyright (all uses allowed)”.
- **Original format / duration:** FLAC, 96,000 Hz, stereo, 24-bit, 68.573333 s, 19,963,388 B (2,328 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 05.flac -ss 0 -t 34.04 -af "afade=t=in:st=0:d=0.01,afade=t=out:st=33.99:d=0.05" -map_metadata -1 -ar 48000 -c:a pcm_s16le ishizaka_bach_goldberg_var4_excerpt_cc0.wav`
- **Final audio:** 34.040000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -1.68 dBFS, RMS -20.99 dBFS, clips 0, 6,535,758 B, 1633920 frames
- **Final SHA-256:** `199255da33f51e53a0123ac5d6b00553378b9b8feb30471ee98226cfa00d856d`
- **Quality notes / limitations:** Clean in-tune studio grand with natural sustain/pedal; no talking. Excerpt ends at the observed phrase boundary before the next attack at ≈34.08 s (RMS dip at 33.98–34.07 s), so the piano is not cut mid-note. 10 ms fade-in and 50 ms fade-out only; no gain. The second half of the variation (34–69 s) is not included.

### 2. `concert_grand` — [concert_grand/musopen_chopin_prelude_op28_no1_cc0.wav](concert_grand/musopen_chopin_prelude_op28_no1_cc0.wav)
- **Instrument id:** `concert_grand`
- **Style:** Romantic solo piano prelude (classical)
- **Title / work:** Frédéric Chopin, Prelude in C major, Op. 28 No. 1 (“Reunion”), complete (FLAC filename: “Preludes, Op. 28 - No. 1 'Reunion'.flac”)
- **Performer / uploader:** Jeannette Fang (performer from the FLAC `ARTIST` tag); Musopen / “The Complete Works of Frédéric Chopin”, 2015, produced by Musopen via Kickstarter 2012
- **Source page:** https://archive.org/details/musopen-chopin-complete-works-flac
- **Direct download URL:** https://archive.org/download/musopen-chopin-complete-works-flac/Preludes%2C%20Op.%2028%20-%20No.%201%20%27Reunion%27.flac
- **License / evidence:** CC0 1.0 Universal. IA item metadata `licenseurl` = https://creativecommons.org/publicdomain/zero/1.0/ ; item description: “214 FLAC recordings of Chopin's complete works, produced by Musopen via Kickstarter (2012). … CC0 public domain.”
- **Original format / duration:** FLAC, 44,100 Hz, stereo, 32.850136 s, 2,384,837 B (580 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i chopin_prelude_28_1.flac -t 31.35 -af "afade=t=out:st=31.05:d=0.30" -map_metadata -1 -ar 48000 -c:a pcm_s16le musopen_chopin_prelude_op28_no1_cc0.wav`
- **Final audio:** 31.350000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -1.47 dBFS, RMS -17.26 dBFS, clips 0, 6,019,278 B, 1504800 frames
- **Final SHA-256:** `e343fb45991fc05c7b8e741b521693cbf201a5146fc7bdceea998a23ea9a269c`
- **Quality notes / limitations:** Complete prelude; only the trailing 1.5 s of near-silence was removed (silence begins 31.08 s at −35 dB), with the natural decaying ending kept and a 0.30 s fade over that decay. No gain. Solo acoustic piano, no voice/other instrument; performer credit comes from the FLAC tag (`Jeannette Fang`).

### 3. `concert_grand` — [concert_grand/szegvari_summer_night_piano_solo_cc0.wav](concert_grand/szegvari_summer_night_piano_solo_cc0.wav)
- **Instrument id:** `concert_grand`
- **Style:** Contemporary cinematic/melancholic solo piano (jazz-tinged ballad)
- **Title / work:** “Summer night piano solo” (Freesound sound 577844)
- **Performer / uploader:** szegvari (Freesound uploader/performer)
- **Source page:** https://freesound.org/people/szegvari/sounds/577844/
- **Direct download URL:** https://cdn.freesound.org/previews/577/577844_2282212-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ and the wording “You can copy, modify, distribute and perform the sound, even for commercial purposes, all without asking permission.”
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 48,000 Hz, stereo, 52.000000 s, 1,066,468 B (164 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 577844_2282212-hq.ogg -af volume=-2.0dB -map_metadata -1 -ar 48000 -c:a pcm_s16le szegvari_summer_night_piano_solo_cc0.wav`
- **Final audio:** 52.000000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -1.94 dBFS, RMS -23.25 dBFS, clips 0, 9,984,078 B, 2496000 frames
- **Final SHA-256:** `78897584d81648733eb642c4312059e8d5b7aee9bdf1b7ee09b9ad2f2e9349fc`
- **Quality notes / limitations:** Full 52 s phrase; title says “piano solo” and tags include piano/pianist/pedal. One gain adjustment of −2.0 dB was required: the 48 kHz conversion peaked at 0 dBFS with 4 clipped samples (the source preview already sat near full scale). Instrument (grand vs upright, physical vs sampled) is not stated; the uploader is a prolific recorder of live piano solos. Public HQ preview only — the original upload is login-gated; the preview is stereo 164 kbps.

### 4. `concert_grand` — [concert_grand/korgboy_piano_boogie_woogie_cc0.wav](concert_grand/korgboy_piano_boogie_woogie_cc0.wav)
- **Instrument id:** `concert_grand`
- **Style:** Boogie-woogie / blues solo piano
- **Title / work:** “Piano boogie woogie.wav” (Freesound sound 559841) — “Left hand 12 bar boogie woogie pattern in C major at 140 bpm”
- **Performer / uploader:** Korgboy (Freesound uploader)
- **Source page:** https://freesound.org/people/Korgboy/sounds/559841/
- **Direct download URL:** https://cdn.freesound.org/previews/559/559841_12468670-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 44,100 Hz, stereo, 25.260295 s, 505,669 B (160 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 559841_12468670-hq.ogg -t 21.55 -af "volume=-2.0dB,afade=t=out:st=21.35:d=0.20" -map_metadata -1 -ar 48000 -c:a pcm_s16le korgboy_piano_boogie_woogie_cc0.wav`
- **Final audio:** 21.550000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -2.07 dBFS, RMS -19.77 dBFS, clips 0, 4,137,678 B, 1034400 frames
- **Final SHA-256:** `c32f8d0eb5b3881747e9096bc7ff939d888c6993c0793480ae55db9d94617982`
- **Quality notes / limitations:** 12-bar C-major boogie-woogie pattern at 140 bpm; uploader tags include `steinway`. The last 3.86 s were digital silence (detected at 21.40–25.26 s) and were trimmed with a 0.20 s fade; one −2.0 dB gain was needed because the resampled peak was −0.07 dBFS. Solo left-hand-pattern piano, no accompaniment mentioned.

### 5. `harpsichord` — [harpsichord/stith_couperin_art_de_toucher_cc0.wav](harpsichord/stith_couperin_art_de_toucher_cc0.wav)
- **Instrument id:** `harpsichord`
- **Style:** French Baroque harpsichord (≍30 s excerpt from L'Art de toucher le clavecin)
- **Title / work:** “L'Art de toucher le Clavecin François Couperin.ogg” — 30-second excerpt from François Couperin, L'Art de toucher le clavecin (1716)
- **Performer / uploader:** David Joseph Stith, harpsichord built by Gerald Self (2020); recorded 2021-01-27 with TASCAM DR-100MKIII internal electret condenser mics, then SoX processed (`treble -4 bass +11`) per the Commons file description
- **Source page:** https://commons.wikimedia.org/wiki/File:L%27Art_de_toucher_le_Clavecin_Fran%C3%A7ois_Couperin.ogg
- **Direct download URL:** https://upload.wikimedia.org/wikipedia/commons/d/db/L%27Art_de_toucher_le_Clavecin_Fran%C3%A7ois_Couperin.ogg
- **License / evidence:** CC0 1.0 Universal. Commons wikitext licence section: `{{cc-zero}}`; API `LicenseShortName` = “CC0”, `UsageTerms` = “Creative Commons Zero, Public Domain Dedication”, `LicenseUrl` = http://creativecommons.org/publicdomain/zero/1.0/deed.en
- **Original format / duration:** Ogg Vorbis, 44,100 Hz, stereo, 32.795692 s, 1,959,324 B (477 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i couperin_art_de_toucher.ogg -ss 0.42 -t 30.88 -af "afade=t=in:st=0:d=0.01,afade=t=out:st=30.80:d=0.08" -map_metadata -1 -ar 48000 -c:a pcm_s16le stith_couperin_art_de_toucher_cc0.wav`
- **Final audio:** 30.880000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -6.45 dBFS, RMS -24.33 dBFS, clips 0, 5,929,038 B, 1482240 frames
- **Final SHA-256:** `ae86834f19d876a1fb6c1be23f9b5101386b69dd6c873baf41ff876984faa5f8`
- **Quality notes / limitations:** Solo harpsichord, real 2020 Gerald Self instrument. Leading 0.49 s and trailing 1.76 s silences removed (cut at 31.30 s; source silence begins 31.03 s). Source is already SoX-EQ'd (bass boost) by the recordist; cannot be undone. One short 30-second piece excerpt; no other instruments.

### 6. `pipe_organ` — [pipe_organ/dollins_charpentier_te_deum_fanfare_cc0.wav](pipe_organ/dollins_charpentier_te_deum_fanfare_cc0.wav)
- **Instrument id:** `pipe_organ`
- **Style:** Baroque organ fanfare (Eurovision theme; excerpt of a larger organ Prelude)
- **Title / work:** “Eurovisionsfanfare.ogg” — opening fanfare of the Prélude from Marc-Antoine Charpentier, Te Deum, H. 146. Excerpted from “Charpentier, Te Deum (Prelude).ogg” (163.0 s, Musopen)
- **Performer / uploader:** Ian Dollins (organ performance, source recording via Musopen http://musopen.org/music/927/); cut by Christoph Waghubinger (Lewenstein)
- **Source page:** https://commons.wikimedia.org/wiki/File:Eurovisionsfanfare.ogg (source file: https://commons.wikimedia.org/wiki/File:Charpentier,_Te_Deum_(Prelude).ogg)
- **Direct download URL:** https://upload.wikimedia.org/wikipedia/commons/c/c0/Eurovisionsfanfare.ogg
- **License / evidence:** CC0 1.0 Universal. Commons wikitext licence section: `{{cc-zero}}`; API `LicenseShortName` = “CC0”, `UsageTerms` = “Creative Commons Zero, Public Domain Dedication”, `LicenseUrl` = http://creativecommons.org/publicdomain/zero/1.0/deed.en. Source is a derivative of the CC0 Musopen recording.
- **Original format / duration:** Ogg Vorbis, 48,000 Hz, stereo, 27.920000 s, 714,508 B (204 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i eurovisionsfanfare.ogg -map_metadata -1 -ar 48000 -c:a pcm_s16le dollins_charpentier_te_deum_fanfare_cc0.wav`
- **Final audio:** 27.920000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -4.71 dBFS, RMS -19.14 dBFS, clips 0, 5,360,718 B, 1340160 frames
- **Final SHA-256:** `6bf38e95c00c710f08f5d605ae772946c512c0aa6e647fbf1bd0fa3afde2cd42`
- **Quality notes / limitations:** Solo organ fanfare with full chords and held cadence; no other instrument. Commons files it in the organ-music and “Reductions (music)” categories; the description does not name the instrument make or venue, so the “pipe organ” attribution is based on the organ recording/category rather than a stated spec. Complete short fanfare (no trim).

### 7. `tonewheel_organ` — [tonewheel_organ/henkonen_rock_organ_chords_cc0.wav](tonewheel_organ/henkonen_rock_organ_chords_cc0.wav)
- **Instrument id:** `tonewheel_organ`
- **Style:** Rock organ — descending/shifting chord phrase (rock / groove)
- **Title / work:** “Organ 4.wav” (Freesound sound 682254) — description “Descending and shifting chords, rock organ”
- **Performer / uploader:** HenKonen (Freesound uploader)
- **Source page:** https://freesound.org/people/HenKonen/sounds/682254/
- **Direct download URL:** https://cdn.freesound.org/previews/682/682254_10938187-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 44,100 Hz, mono, 14.751202 s, 153,942 B (83 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 682254_10938187-hq.ogg -map_metadata -1 -ar 48000 -c:a pcm_s16le henkonen_rock_organ_chords_cc0.wav`
- **Final audio:** 14.751208 s, mono, 48,000 Hz, 16-bit PCM WAV, peak -11.37 dBFS, RMS -24.89 dBFS, clips 0, 1,416,194 B, 708058 frames
- **Final SHA-256:** `d07526161b222e7e1e70a11d85c0bbcd3b8d26a36dd2a5bd295564e35e6b84ec`
- **Quality notes / limitations:** CAVEAT: the uploader labels this only “rock organ” (tags: organ, keyboard, sample); it does **not** state Hammond/tonewheel, real instrument or model. It is a human-played solo chord phrase with no accompaniment. Best CC0 “rock organ” candidate found, but should be treated as a style reference, not a verified physical tonewheel/Hammond capture. Mono, 83 kbps preview, 14.75 s.

### 8. `reed_organ` — [reed_organ/mielitietty_pump_organ_riff_153bpm_cc0.wav](reed_organ/mielitietty_pump_organ_riff_153bpm_cc0.wav)
- **Instrument id:** `reed_organ`
- **Style:** Folk/contemporary pump-organ riff (reed organ), 153 bpm
- **Title / work:** “pump-organ riff 153bpm” (Freesound sound 727500) — “groovy pump-organ riff (or bassline) played with old finnish Fazer-harmooni in the tempo of 153bpm”
- **Performer / uploader:** MieliTietty (Freesound uploader)
- **Source page:** https://freesound.org/people/MieliTietty/sounds/727500/
- **Direct download URL:** https://cdn.freesound.org/previews/727/727500_10486071-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 44,100 Hz, stereo, 34.509819 s, 553,862 B (128 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 727500_10486071-hq.ogg -map_metadata -1 -ar 48000 -c:a pcm_s16le mielitietty_pump_organ_riff_153bpm_cc0.wav`
- **Final audio:** 34.509833 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -6.05 dBFS, RMS -13.84 dBFS, clips 0, 6,625,966 B, 1656472 frames
- **Final SHA-256:** `3d157ef7442c03b1186cb93be76a8767321f9c582f7107887f01afcef3cee40a`
- **Quality notes / limitations:** Real acoustic Finnish Fazer-harmooni (pump/reed organ), solo riff at 153 bpm; tags include pump organ, reed organ, harmooni, urkuharmooni. No trim, no gain. Dense sustained reed-organ tone with some mechanical/key noise; dry close recording.

### 9. `accordion` — [accordion/forsen_fredrikavalsen_smv_cc0.wav](accordion/forsen_fredrikavalsen_smv_cc0.wav)
- **Instrument id:** `accordion`
- **Style:** Swedish folk waltz · solo diatonic button accordion (historical archive recording, 1957)
- **Title / work:** “Fredrikavalsen” — Svenskt visarkiv accession SVA BB 3558_09 (SMV record 705220), recorded 1957 in Meselefors, Västerbotten, Sweden
- **Performer / uploader:** Sven Forsén (performer, Wikidata Q123680832); Swedish Performing Arts Agency — Centre for Swedish Folk Music and Jazz Research (Svenskt visarkiv), Visarkivet cooperation project
- **Source page:** https://commons.wikimedia.org/wiki/File:Fredrikavalsen_-_SMV_-_SVA_BB_3558_09.wav
- **Direct download URL:** https://upload.wikimedia.org/wikipedia/commons/4/40/Fredrikavalsen_-_SMV_-_SVA_BB_3558_09.wav
- **License / evidence:** CC0 1.0 Universal. Commons wikitext: `{{Cc-zero-Musikverket|url=https://urn.kb.se/resolve?urn=urn:nbn:se:statensmusikverk-56467|date=2023-11-17}}`; API `LicenseShortName` = “CC0”, link http://creativecommons.org/publicdomain/zero/1.0/deed.en. Instrument = Q379269 (diatonic button accordion / dragspel); performer Sven Forsén; place Q1008793 Meselefors; performance date 1957.
- **Original format / duration:** WAV, PCM 24-bit, 96,000 Hz, mono, 64.301208 s, 18,526,004 B
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i smv_fredrikavalsen.wav -ss 0.30 -t 54.80 -af "afade=t=in:st=0:d=0.01,afade=t=out:st=54.75:d=0.05" -map_metadata -1 -ar 48000 -c:a pcm_s16le forsen_fredrikavalsen_smv_cc0.wav`
- **Final audio:** 54.800000 s, mono, 48,000 Hz, 16-bit PCM WAV, peak -3.08 dBFS, RMS -15.07 dBFS, clips 0, 5,260,878 B, 2630400 frames
- **Final SHA-256:** `f566eeefdba74fb4efa89c24b3bb92789a761bfec3d101545f74a03179fc9e3e`
- **Quality notes / limitations:** Historic mono reel-to-reel archive recording (1957): audible tape hiss and limited bandwidth, but clearly a solo button accordion and no accompaniment; original 24-bit/96 kHz WAV. Trimmed 0.30 s lead-in and cut at 55.10 s at the phrase gap (energy dip 55.00–55.25 s; the rest of the 64.3 s performance is omitted). Natural mechanical bellows noise. Good for folk-accordion timbre; not a modern dry studio recording.

### 10. `harmonica` — [harmonica/serylis_hohner_harp_blues_cc0.wav](harmonica/serylis_hohner_harp_blues_cc0.wav)
- **Instrument id:** `harmonica`
- **Style:** Blues diatonic harmonica solo (Hohner Silver Star)
- **Title / work:** “Hohner Harp.wav” (Freesound sound 196565) — description: “Harmonica - a great blues instrument. The company manufacturer Hohner, Silverstar.”
- **Performer / uploader:** SeryLis (Freesound uploader)
- **Source page:** https://freesound.org/people/SeryLis/sounds/196565/
- **Direct download URL:** https://cdn.freesound.org/previews/196/196565_1823830-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 96,000 Hz, stereo, 52.559854 s, 964,912 B (146 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 196565_1823830-hq.ogg -ss 0.45 -t 50.05 -af "afade=t=in:st=0:d=0.01,afade=t=out:st=49.85:d=0.20" -map_metadata -1 -ar 48000 -c:a pcm_s16le serylis_hohner_harp_blues_cc0.wav`
- **Final audio:** 50.050000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -9.07 dBFS, RMS -27.10 dBFS, clips 0, 9,609,678 B, 2402400 frames
- **Final SHA-256:** `bb8baa17b4a12c15afd54d0ecf45f9b0ae5e5fbe0d2a41999335825c3c44ce32`
- **Quality notes / limitations:** Solo blues harmonica with several breath-separated phrases (natural 0.45–0.74 s pauses) — not one seamless line. Removed 0.45 s leading silence and the 2.36 s tail silence (source sound ends ≈50.2 s). Peak is only −9.07 dBFS (quiet recording; preserved). Some room noise in the gaps; no accompaniment declared.

### 11. `clavinet` — [clavinet/ekvelika_wah_clavinet_funky_cc0.wav](clavinet/ekvelika_wah_clavinet_funky_cc0.wav)
- **Instrument id:** `clavinet`
- **Style:** Funk / jazz-funk clavinet-with-wah groove
- **Title / work:** “Wah clavinet funky” (Freesound sound 168578) — “Complex funky jazz clavinet groove with wah fx from my Yamaha psr s900”
- **Performer / uploader:** EKVelika (Freesound uploader)
- **Source page:** https://freesound.org/people/EKVelika/sounds/168578/
- **Direct download URL:** https://cdn.freesound.org/previews/168/168578_1137749-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 44,100 Hz, stereo, 26.950703 s, 592,176 B (175 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 168578_1137749-hq.ogg -af volume=-2.0dB -map_metadata -1 -ar 48000 -c:a pcm_s16le ekvelika_wah_clavinet_funky_cc0.wav`
- **Final audio:** 26.950708 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -1.94 dBFS, RMS -21.77 dBFS, clips 0, 5,174,614 B, 1293634 frames
- **Final SHA-256:** `d788be8b38205fed1bc7b6a1b9094dc10f7ed5d616b97d62b7f5a1418d431e8d`
- **Quality notes / limitations:** CAVEAT: the sound is a **Yamaha PSR-S900 arranger-keyboard Clavinet voice with wah FX**, not a physical Hohner Clavinet D6 (stated by the uploader). Real human performance, solo groove, but the timbre is a digital approximation. Only CC0 clavinet phrase found. Single −2.0 dB gain applied for the resample peak (was 0 dBFS with 9 clipped samples at 48 kHz); no trim except 1.75 s of trailing silence remains in the file (natural end + silence).

### 12. `felt_upright` — [felt_upright/szegvari_late_jazz_piano_pure_cc0.wav](felt_upright/szegvari_late_jazz_piano_pure_cc0.wav)
- **Instrument id:** `felt_upright`
- **Style:** Late-night felt piano jazz / ambient solo piano
- **Title / work:** “Late Jazz Piano Pure.wav” (Freesound sound 570349); separate variants exist (“Late Jazz Piano.wav”, “…with Pianist noise.wav”)
- **Performer / uploader:** szegvari (Freesound uploader/performer)
- **Source page:** https://freesound.org/people/szegvari/sounds/570349/
- **Direct download URL:** https://cdn.freesound.org/previews/570/570349_2282212-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 44,100 Hz, stereo, 46.000000 s, 886,398 B (154 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 570349_2282212-hq.ogg -af volume=-2.0dB -map_metadata -1 -ar 48000 -c:a pcm_s16le szegvari_late_jazz_piano_pure_cc0.wav`
- **Final audio:** 46.000000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -1.89 dBFS, RMS -21.36 dBFS, clips 0, 8,832,078 B, 2208000 frames
- **Final SHA-256:** `0e3d5d573dbea689215eec8073f5f3c7e6d5ed5e18f5fe34d825a9c671bb36f3`
- **Quality notes / limitations:** Full 46 s slow solo piano piece; uploader tags include Felt, Piano, Jazz, Ambient, Cinematic, Pianist, Slow. The “Pure” take is supplied separately from the “with Pianist noise” variant, so this is the cleaner one. Actual piano model/recording chain is not stated. −2.0 dB single gain applied (resample peak was 0 dBFS with 6 clipped samples); otherwise untouched.

### 13. `honky_tonk` — [honky_tonk/vdublin_saloon_piano_honky_tonk_cc0.wav](honky_tonk/vdublin_saloon_piano_honky_tonk_cc0.wav)
- **Instrument id:** `honky_tonk`
- **Style:** Western saloon / honky-tonk piano
- **Title / work:** “Saloon piano, honky tonk” (Freesound sound 428149) — “Honky-tonk piano, background for Western saloon scene. Composed by me.”
- **Performer / uploader:** vdublin (Freesound uploader)
- **Source page:** https://freesound.org/people/vdublin/sounds/428149/
- **Direct download URL:** https://cdn.freesound.org/previews/428/428149_4810077-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 48,000 Hz, stereo, 22.161646 s, 395,050 B (142 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 428149_4810077-hq.ogg -map_metadata -1 -ar 48000 -c:a pcm_s16le vdublin_saloon_piano_honky_tonk_cc0.wav`
- **Final audio:** 22.161646 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -2.43 dBFS, RMS -19.66 dBFS, clips 0, 4,255,114 B, 1063759 frames
- **Final SHA-256:** `6523fa5ec2fc2c1eab94aa08ab84d5d241ebfe0ed2d75e1748d8729cf3fae668`
- **Quality notes / limitations:** Complete 22.16 s phrase, no trim, no gain. Description says “Composed by me” and calls it honky-tonk piano; it does not say whether the sound is a real acoustic piano or a sample/VST, nor which piano — treat physical-instrument provenance cautiously. Tags: Honky tonk, Saloon, Western, piano, old.

### 14. `rhodes` — [rhodes/iimar10ii_fender_rhodes_melody_cc0.wav](rhodes/iimar10ii_fender_rhodes_melody_cc0.wav)
- **Instrument id:** `rhodes`
- **Style:** Fender Rhodes electric piano melody (soul/jazz-tinged solo)
- **Title / work:** “Rhodes melody.aif” (Freesound sound 214320) — “A recording of a Fender Rhodes through a Fender reverb amp using a SE tube mic.”
- **Performer / uploader:** iimar10ii (Freesound uploader)
- **Source page:** https://freesound.org/people/iimar10ii/sounds/214320/
- **Direct download URL:** https://cdn.freesound.org/previews/214/214320_3504078-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 44,100 Hz, mono, 75.360000 s, 674,551 B (71 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 214320_3504078-hq.ogg -ss 9.30 -t 54.00 -af "afade=t=in:st=0:d=0.02,afade=t=out:st=53.75:d=0.25" -map_metadata -1 -ar 48000 -c:a pcm_s16le iimar10ii_fender_rhodes_melody_cc0.wav`
- **Final audio:** 54.000000 s, mono, 48,000 Hz, 16-bit PCM WAV, peak -12.54 dBFS, RMS -29.27 dBFS, clips 0, 5,184,078 B, 2592000 frames
- **Final SHA-256:** `ff5d617222a85d947443d713577420c5ec58f41b7a45bb24e13dd1b0800fc5b8`
- **Quality notes / limitations:** Real Fender Rhodes → Fender reverb amp → SE tube mic, solo melodic playing. Leading 9.42 s and trailing 12.47 s silence removed (music 9.42–62.89 s); kept the complete playing at 54.0 s. Mono, 71 kbps public HQ preview; peak is low at −12.54 dBFS (level preserved, no gain). Background hum is low; some natural room noise between phrases.

### 15. `wurlitzer` — [wurlitzer/ekvelika_wurlitzer_theme_cc0.wav](wurlitzer/ekvelika_wurlitzer_theme_cc0.wav)
- **Instrument id:** `wurlitzer`
- **Style:** Wurlitzer electric-piano theme (solo, mellow/old style)
- **Title / work:** “I don't beleve (wurlitzer)” (Freesound sound 411470) — “wurlitzer theme that I play, sound is melow and old”
- **Performer / uploader:** EKVelika (Freesound uploader)
- **Source page:** https://freesound.org/people/EKVelika/sounds/411470/
- **Direct download URL:** https://cdn.freesound.org/previews/411/411470_1137749-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 44,100 Hz, stereo, 56.110612 s, 1,353,299 B (192 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 411470_1137749-hq.ogg -t 52.40 -af "afade=t=out:st=52.20:d=0.20" -map_metadata -1 -ar 48000 -c:a pcm_s16le ekvelika_wurlitzer_theme_cc0.wav`
- **Final audio:** 52.400000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -1.03 dBFS, RMS -13.89 dBFS, clips 0, 10,060,878 B, 2515200 frames
- **Final SHA-256:** `6384561f2a9b0886268deaa5f2faa182c7328b2645c847298aaa15df820e7d38`
- **Quality notes / limitations:** CAVEAT: the uploader does not state whether this is a physical Wurlitzer (e.g. 200A) or a digital keyboard/VST patch; the same uploader uses Yamaha PSR and VST instruments on other sounds, so real-instrument provenance is unconfirmed. Human-played solo theme; 3.71 s trailing silence trimmed, no gain. Tagged wurlitzer, electric, old, piano, theme.

### 16. `dream_ep` — [dream_ep/near_the_atmosphere_msyntherious_keys_excerpt_cc0.wav](dream_ep/near_the_atmosphere_msyntherious_keys_excerpt_cc0.wav)
- **Instrument id:** `dream_ep`
- **Style:** Dreamy/ambient electric-piano-style keys (mellow, 95 bpm)
- **Title / work:** “Mysyntherious Keys” (Freesound sound 702338) — uploader description only “BPM: 95”
- **Performer / uploader:** NearTheAtmoshphere (Freesound uploader)
- **Source page:** https://freesound.org/people/NearTheAtmoshphere/sounds/702338/
- **Direct download URL:** https://cdn.freesound.org/previews/702/702338_2578040-hq.ogg
- **License / evidence:** CC0 1.0 Universal. Freesound sound page shows licence “Creative Commons 0” linking to http://creativecommons.org/publicdomain/zero/1.0/ (standard CC0 permission wording).
- **Original format / duration:** Ogg Vorbis (Freesound HQ preview), 96,000 Hz, stereo, 70.666667 s, 1,728,046 B (195 kbps)
- **Conversion / trim (final delivered command):** `ffmpeg -y -v error -i 702338_2578040-hq.ogg -t 50.00 -af "afade=t=out:st=49.60:d=0.40" -map_metadata -1 -ar 48000 -c:a pcm_s16le near_the_atmosphere_msyntherious_keys_excerpt_cc0.wav`
- **Final audio:** 50.000000 s, stereo, 48,000 Hz, 16-bit PCM WAV, peak -2.70 dBFS, RMS -18.23 dBFS, clips 0, 9,600,078 B, 2400000 frames
- **Final SHA-256:** `9ab5aa5208584eaa77943fcd6a26164b2eb72404a01d087f569cb08aaac3bea3`
- **Quality notes / limitations:** CAVEAT: description is minimal (“BPM: 95”); tags include Rhodes, ambient, cinematic, dream-like, film, piano, organ, sequence. Instrument authenticity is not stated — likely processed/sampled electric keys, not a verified acoustic Rhodes. Use only as a dreamy-EP texture/style reference. Excerpt 0–50.0 s of the 70.67 s loop; 0.4 s fade-out; no gain.

---

## Targets searched but NOT filled (zero accepted files)

- **`bandoneon` — ZERO.** Freesound CC0 queries (`bandoneon`, `bandoneon tango`, `bandoneon solo`, `bandoneón`, `bandonion`, `tango bandoneon`) produced no clean solo CC0 phrase; Wikimedia Commons audio search (14 files) had only CC-BY-SA instruments, synthesized demos, or multi-instrument historic records; Internet Archive CC0-filtered search and Free Music Archive yielded nothing usable. Rejected examples: *San Telmo market in Buenos Aires* (Freesound 90033: street ambience, one piano and one bandoneon plus crowd — not solo/clean); *Bandoneon of a Clown* (855931: generated in a web synth); *Ettore Petrolini “Gastone” (versione strumentale per bandoneon)* (Commons, PD-self: bandoneon + accompaniment realized on a 2014 Musyng Kite soundfont); *Anonimo – Pay Me My Money Down* (Commons PD-self: SoundFont guitars, bandoneon, strings, bass — not solo); *Juan Maglio (Pacho) – La gaucha Manuela (1912)* (Commons PD: bandoneon–guitar–violin–flute quartet, not solo, 1912 acoustic); *Sailin' Tuns!* (Cazazza Dan, 17 pieces for solo bandoneon — CC BY-SA 3.0, not CC0); *Bandoneón.ogg* (CC BY-SA 3.0).
- **`pianet_t` — ZERO.** Freesound CC0 queries (`pianet`, `pianet t`, `hohner pianet`) found just Freesound 465915 “001-Pianet T A1.wav” (15.52 s) — downloaded and checked: a single decaying A1 note (envelope falls −11 → −80 dB over 15 s, 6.75 s tail silence), not a musical phrase. Commons/IA/FMA: no eligible CC0/PD Pianet T phrase found.
- **`fortepiano` — ZERO.** Freesound CC0 `fortepiano` = 0 results; Commons CC0/PD audio search (`fortepiano`, `hammerflügel`, `pianoforte`, `square piano`) = no eligible fortepiano recording. Internet Archive CC0-tagged *Ludovico Giustini: Sonata in A Major No. 8 for Fortepiano* (467 s) is described by its uploader as compiled “from 12 inch Black Vinyl Discs and 10 inch black Shellac Discs” (performers/recording date not given; underlying recording rights unclear, also noisy vinyl) — rejected despite item-level `licenseurl` CC0.

### Lower-confidence coverage (filed, but read the caveat)
- `tonewheel_organ` — the filed phrase is an uploader-labelled “rock organ” chord phrase; **not verified** as Hammond/tonewheel. No CC0 physical tonewheel/Hammond solo phrase was found. (Commons’ Hammond Model A medley and Michael Huber B3 tracks are CC BY 3.0 / CC BY-SA 3.0 — rejected. Freesound Hammond results were single notes, organ start-up noise, a B3 FX pad, or multi-track/drum loops.)
- `clavinet` — filed phrase is **Yamaha PSR-S900 Clavinet voice with wah**, not a physical Hohner Clavinet D6 (stated by the uploader).
- `wurlitzer` — filed phrase is by an uploader who uses Yamaha PSR/VST instruments; the page does not confirm a physical Wurlitzer.
- `dream_ep` — filed ambient electric-keys file; description minimal, instrument authenticity unstated (likely processed/sampled).
- `honky_tonk` — “Saloon piano, honky tonk”: description does not say acoustic vs sampled.
- `felt_upright` — tags say Felt/Piano and a “Pure” take exists, but the piano/model is not stated.

### Other notable rejected candidates
- Freesound 403104 “Harmonica blues.wav” — good solo description, but **peak 0 dBFS with 355 clipped samples** in a quick 8 kHz peak check → rejected.
- Freesound 739035 “Clavicémbalo Melody” — description says made in **MuseScore** (synthesized) → rejected. 686324 harpsichord rhythm = organ+harpsichord+pizzicato+bass multi-instrument; 376650 = harpsichord beat with drums; 627307 = chords on a “broken harpsichord”.
- Freesound 544386 “Pipe Organ Intro” = Yamaha PSR463 sampled organ → not a real pipe organ; 257884 = organ simulator; 477373 “Church organ perfect cadence” = “church pipe organ sound” with no real-instrument statement; 442541 church field recording with tourists/crowd.
- Freesound 520931 “Rogue Strings Rag” = Ableton render with strings/xylophone; 516868 “World of Wurli” = Arturia V Collection; 138163 “Groovy Rhodes 02” = MrRay VSTi; 559841 (rejected raw peak fixed by gain) accepted; 403104 rejected as above.
- Commons 988-vNN Lehman1 Goldberg Variations harpsichord WAVs — Public domain, but not needed (chose the CC0 Couperin harpsichord and a CC0 organ); full set available.
- Freesound 808246 “pump-organ riff” (65.6 s, CC0) — good unprocessed pump-organ; over 60 s and not needed (chose the 34.5 s 153 bpm riff).
- Freesound 570347/570348 Late Jazz Piano variants — same performer/take family as filed “Pure”; not duplicated.
- Freesound 224002 “Blues Harmonica Train Whistles” — assembled multiple takes, not a continuous performance.
- Open Well-Tempered Clavier IA item `OpenWell-TemperedClavier_Book_I` has CC0 metadata but **no audio files** in the item (only metadata/torrent); not used.

## Search scope
- Freesound (CC0 licence filter, `license:"Creative Commons 0"`): `piano solo`, `piano improvisation`, `jazz piano`, `blues piano`, `boogie woogie`, `ragtime piano`, `piano chord progression`, `piano solo jazz`, `harpsichord`, `pipe organ`, `church organ`, `cathedral organ`, `organ chords`, `hammond`, `hammond organ`, `tonewheel`, `b3 organ`, `jazz organ`, `bandoneon`, `bandoneon tango`, `bandonion`, `tango bandoneon`, `harmonica`, `blues harmonica`, `chromatic harmonica`, `harmonium`, `reed organ`, `pump organ`, `accordion`, `accordion melody`, `accordion solo`, `fortepiano`, `clavinet`, `hohner clavinet`, `clav`, `fender rhodes`, `rhodes`, `wurlitzer`, `wurlitzer 200`, `electric piano solo`, `pianet`, `pianet t`, `hohner pianet`, `felt piano`, `honky tonk piano`, `dreamy piano`, `dreamy electric piano`, `soft electric piano`, `ambient electric piano`, `old piano` (plus download-sorted pages for `organ`, `hammond`, `b3 organ`, `pipe organ`).
- Wikimedia Commons: categories *Audio files of harpsichord music* (131 files), *Audio files of organ music* (208), *Audio files of accordion music* (76), *Sounds of accordions* (14), *Hammond organ sounds*, *Hammond B3 organ sounds*, *Sounds of harmonicas*; file-namespace searches `harpsichord`, `pipe organ`, `Hammond organ`, `organ solo`, `bandoneon`, `clavinet`, `harmonica`, `fortepiano`, `hammerflügel`, `wurlitzer`, `electric piano`, `rhodes piano`, `hohner pianet`, `reed organ`, `accordion solo`, etc.
- Internet Archive: `open goldberg variations`, Musopen Chopin complete works, Open Well-Tempered Clavier items, `hammond`, `tonewheel`, `electric organ`, `organ jazz`, `bandoneon` + CC0 licence filters, FMA collection, George Blood 78s (no explicit CC0/PD field on those records → not used).
- Also checked nullrights.com CC0 aggregation and general web search for CC0/PD bandoneon, fortepiano, Hammond and solo phrase recordings.

**Verified-licence count: 16/16 = CC0 1.0 Universal** (11 Freesound CC0 sound pages, 3 Wikimedia Commons CC0 files — `{{cc-zero}}` ×2, incl. the derived fanfare, and `{{Cc-zero-Musikverket}}` ×1 — and 2 Internet Archive items with CC0 `licenseurl`). No other licence was accepted.

# Round 2 — Electric basses + koto (CC0)

Focused round-2 pass for the catalog ids that still had zero continuous CC0/PD solo phrase: `p_bass`, `j_bass`, `musicman`, `fretless`, `violin_bass`, `imperial6`, `koto`, `guzheng`, `oud`.
This file documents only the **round-2 additions**. Round-1 files and their provenance remain in [SOURCES.md](SOURCES.md) and [VALIDATION.json](VALIDATION.json); the 17 round-1 WAVs were not modified.

## Result summary

- **6 new WAVs written** under `ref/cc0_solos/found/strings/` in 4 newly filled ids: **p_bass (2), j_bass (1), fretless (2), koto (1)**.
- **License:** 6 × CC0 1.0 Universal — every one verified on the individual Freesound sound page (its license block says "Creative Commons 0" → `http://creativecommons.org/publicdomain/zero/1.0/`), not merely via the search filter. 0 PD-Mark items this round; 0 CC-BY/SA/NC/unclear.
- **Format check:** all 48,000 Hz / 16-bit PCM WAV (`pcm_s16le`), native channel count kept (mono stays mono, stereo stays stereo), 8.622–40.000 s, 0 clipped samples, peaks -5.22 to -0.92 dBFS, all < 7.7 MB, distinct SHA-256.
- **Speech check:** whisper.cpp 1.9.6 + ggml-tiny.en.bin returned only music labels for all 6 finals — no speech/lyrics detected. (Tiny model sometimes mislabels instruments, e.g. koto as "piano music"; see notes.)
- **Still zero new files:** `musicman`, `violin_bass`, `imperial6`, `guzheng`, `oud` — see the search log / rejections at the bottom.
- **Processing:** excerpts with 30–40 ms boundary fades; dead air trimmed; levels otherwise preserved except one -0.5 dB, one -1.0 dB gain where the source exceeded the peak limit. No resynthesis, extension, denoise, EQ or compression.

### Inventory (relative links)

| Instrument id | File | Style | Dur (s) | Ch | Peak dBFS | Size (B) | SHA-256 |
|---|---|---|---:|---:|---:|---:|---|
| `p_bass` | [`p_bass/josefpres_pbass_disco_loop_110bpm.wav`](p_bass/josefpres_pbass_disco_loop_110bpm.wav) | P-bass — clean disco/funk riff loop 110 bpm | 8.727292 | 2 | -3.17 | 1675718 | `5f7573b338bcdd4f31306c6788ed73cdaf60d0882f0b4cc8bc049726b39a069a` |
| `p_bass` | [`p_bass/fullmetaljedi_precision_punk_preamp_riff.wav`](p_bass/fullmetaljedi_precision_punk_preamp_riff.wav) | P-bass — picked punk riff, overdriven preamp | 14.514125 | 2 | -0.92 | 2786790 | `24aecced172cc58dc09e2de2ef4eff6ded0e3ade14627324ae43ae1713f8e115` |
| `j_bass` | [`j_bass/sandib_fender_jazz_bass_1979.wav`](j_bass/sandib_fender_jazz_bass_1979.wav) | Jazz Bass — funk/jazz line (1979 Fender) | 31.000000 | 1 | -2.62 | 2976078 | `cf0a7c26acf74a648738757a0e8ed0bfccce0e791cb6ce7ca9033770eb6a1ea7` |
| `fretless` | [`fretless/emirdemirel_carvin_fretless_phrase.wav`](fretless/emirdemirel_carvin_fretless_phrase.wav) | fretless — Carvin AC-50f melodic phrase | 8.621979 | 1 | -1.27 | 827788 | `aa3c1ccc18a7059a722605101237a04d6636136e54817ec99c70a076344a3730` |
| `fretless` | [`fretless/itinerantmonk108_fretless_jbass_licks.wav`](fretless/itinerantmonk108_fretless_jbass_licks.wav) | fretless — Squire Jazz Bass licks near 12th fret | 38.000000 | 1 | -1.54 | 3648078 | `58b0f8162112287af2eb87023e71ebdc057d61d66d6d57fd14054f3f02c5a48b` |
| `koto` | [`koto/zacate_the_koto.wav`](koto/zacate_the_koto.wav) | koto — solo phrases | 40.000000 | 2 | -5.22 | 7680078 | `e37e918405083b29a6beac7913297c6c51984f604287f8211a0cc2906a0c7c67` |

## Detailed provenance

### R2-1. `p_bass` — [`p_bass/josefpres_pbass_disco_loop_110bpm.wav`](p_bass/josefpres_pbass_disco_loop_110bpm.wav)
- **Instrument id:** `p_bass`  ·  **Style:** electric P-bass — clean disco/funk riff loop, 110 bpm (precision-bass style)
- **Title:** 25_ED_e__PBASS_LOOP_110bpm.wav
- **Performer / credit:** josefpres (Freesound uploader)
- **Source page URL:** https://freesound.org/people/josefpres/sounds/491753/
- **Direct download URL used:** https://cdn.freesound.org/previews/491/491753_5674468-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" linking to http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / downloaded source:** Uploaded WAV, 44.1 kHz, 16-bit, stereo, 8.727 s, 1.5 MB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz stereo, 8.727279 s, 103,334 B, ~94.7 kbps). Freesound tags: 110, 110bpm, bass, bpm, loop, pbass. Description points to the sample-pack page only.
- **Conversion / trim command:** `ffmpeg -y -v error -i 491753.ogg -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 josefpres_pbass_disco_loop_110bpm.wav  # full loop used, no trim/gain/fade`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 8.727292 s, 1675718 bytes, peak -3.17 dBFS, RMS -14.4 dBFS, clipped samples = 0.
- **Final SHA-256:** `5f7573b338bcdd4f31306c6788ed73cdaf60d0882f0b4cc8bc049726b39a069a`
- **Quality notes / limitations:** Clean repeated P-bass riff (one-bar/loop-style phrase), 8.727 s — just above the 8 s minimum. Solo bass only: tags and description mention no other instrument; whisper.cpp gave only "(upbeat music)". Amplification not documented in the item text; no amp/DI detail beyond "PBASS loop" — likely a direct/clean bass loop. LIMITATIONS: very short, loop-oriented repeated phrase, public HQ preview is ~95 kbps Vorbis (original upload is a 16-bit WAV); no performer name beyond the uploader handle.

### R2-2. `p_bass` — [`p_bass/fullmetaljedi_precision_punk_preamp_riff.wav`](p_bass/fullmetaljedi_precision_punk_preamp_riff.wav)
- **Instrument id:** `p_bass`  ·  **Style:** electric Precision-style P-bass — picked punk-rock riff, distorted/preamp tone
- **Title:** Precision Bass Preamp Picked Punk Rock Riff.wav
- **Performer / credit:** FullMetalJedi (Freesound uploader)
- **Source page URL:** https://freesound.org/people/FullMetalJedi/sounds/348574/
- **Direct download URL used:** https://cdn.freesound.org/previews/348/348574_6035865-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" linking to http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / downloaded source:** Uploaded WAV, 48 kHz, 16-bit, stereo, 14.514 s, 2.7 MB. Downloaded public HQ preview (Ogg Vorbis, 48 kHz stereo, 14.514125 s, 139,928 B, ~77.1 kbps). Tags: Bass, Picked, Preamp, Precision, Punk, Riff, Rock.
- **Conversion / trim command:** `ffmpeg -y -v error -i 348574.ogg -af volume=-0.5dB -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 fullmetaljedi_precision_punk_preamp_riff.wav  # full file; one -0.5 dB gain only (source preview peak was -0.42 dBFS)`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 14.514125 s, 2786790 bytes, peak -0.92 dBFS, RMS -11.9 dBFS, clipped samples = 0.
- **Final SHA-256:** `24aecced172cc58dc09e2de2ef4eff6ded0e3ade14627324ae43ae1713f8e115`
- **Quality notes / limitations:** Full 14.51 s; picked Precision-Bass riff with a clearly saturated/overdriven preamp tone (deliberately dirty style reference, not a clean DI). Amp/DI: "Preamp" picked, overdriven. Solo bass only (no backing described; whisper only "(upbeat music)"). LIMITATIONS: loud/saturated sound, ~77 kbps HQ preview; not suitable as a clean-tone reference, but a valid CC0 solo performance of a Precision-style bass in a rock style.

### R2-3. `j_bass` — [`j_bass/sandib_fender_jazz_bass_1979.wav`](j_bass/sandib_fender_jazz_bass_1979.wav)
- **Instrument id:** `j_bass`  ·  **Style:** electric Jazz Bass — funk/jazz bass line, 1979 Fender Jazz Bass through TL Audio 5050 preamp
- **Title:** bass2.wav
- **Performer / credit:** sandib (Freesound uploader)
- **Source page URL:** https://freesound.org/people/sandib/sounds/475409/
- **Direct download URL used:** https://cdn.freesound.org/previews/475/475409_4116813-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" linking to http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / downloaded source:** Uploaded WAV, 44.1 kHz, 24-bit, mono, 32.219 s, 4.1 MB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz mono, 32.220023 s, 296,556 B, ~73.6 kbps). Description: "Played on Fender jazz bass 1979 thru TL AUdio 5050." Tags: bass, funk, jazz, sample.
- **Conversion / trim command:** `ffmpeg -y -v error -ss 1.0 -i 475409.ogg -t 31.0 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=30.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 sandib_fender_jazz_bass_1979.wav  # excerpt 1.0-32.0 s, trims leading room silence, adds boundary fades`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 31.000000 s, 2976078 bytes, peak -2.62 dBFS, RMS -15.2 dBFS, clipped samples = 0.
- **Final SHA-256:** `cf0a7c26acf74a648738757a0e8ed0bfccce0e791cb6ce7ca9033770eb6a1ea7`
- **Quality notes / limitations:** Excerpt = 1.0–32.0 s of the 32.2 s mono file (performance active from ~1.0 to ~31.95 s). Genuine 1979 Fender Jazz Bass, funk/jazz line; mono, one take; through a TL Audio 5050 valve preamp (outboard preamp; exact DI-vs-mic routing not stated). Whisper only music tags; no speech. LIMITATIONS: ~74 kbps HQ preview; moderate room noise; mono. Gain not changed (peak -2.62 dBFS after trim).

### R2-4. `fretless` — [`fretless/emirdemirel_carvin_fretless_phrase.wav`](fretless/emirdemirel_carvin_fretless_phrase.wav)
- **Instrument id:** `fretless`  ·  **Style:** electric fretless bass — short melodic phrase, semi-hollow Carvin AC-50f fretless
- **Title:** bass-phrase-fretless.wav
- **Performer / credit:** emirdemirel (Freesound uploader)
- **Source page URL:** https://freesound.org/people/emirdemirel/sounds/411903/
- **Direct download URL used:** https://cdn.freesound.org/previews/411/411903_6803295-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" linking to http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / downloaded source:** Uploaded WAV, 44.1 kHz, 16-bit, mono, 8.621 s, 742.7 KB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz mono, 8.621973 s, 91,784 B, ~85.2 kbps). Description: "A short melodic phrase with a semi-hollow fretless bass guitar. Instrument: Carvin AC-50f". Tags: bass, fretless, jazz, monophonic, phrase.
- **Conversion / trim command:** `ffmpeg -y -v error -i 411903.ogg -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 emirdemirel_carvin_fretless_phrase.wav  # full file used, no trim/gain/fade`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 8.621979 s, 827788 bytes, peak -1.27 dBFS, RMS -16.6 dBFS, clipped samples = 0.
- **Final SHA-256:** `aa3c1ccc18a7059a722605101237a04d6636136e54817ec99c70a076344a3730`
- **Quality notes / limitations:** Full 8.622 s single melodic phrase (just over the 8 s minimum). Fretless semi-hollow Carvin AC-50f; solo, mono; no effects stated. Whisper music tags only. Same uploader as the round-1 trumpet/sax phrases (emirdemirel). LIMITATIONS: short (8.62 s), ~85 kbps HQ preview, recording chain (amp/DI) not stated, quiet tail/noise at the end.

### R2-5. `fretless` — [`fretless/itinerantmonk108_fretless_jbass_licks.wav`](fretless/itinerantmonk108_fretless_jbass_licks.wav)
- **Instrument id:** `fretless`  ·  **Style:** electric fretless jazz bass — licks/squacks around the twelfth fret (Fender Squire Jazz Bass converted fretless)
- **Title:** Fretless jBass 8ttva squacks jam.wav
- **Performer / credit:** itinerantmonk108 (Freesound uploader)
- **Source page URL:** https://freesound.org/people/itinerantmonk108/sounds/553046/
- **Direct download URL used:** https://cdn.freesound.org/previews/553/553046_2397507-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" linking to http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / downloaded source:** Uploaded WAV, 44.1 kHz, 24-bit, mono, 85.724 s, 10.8 MB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz mono, 85.724240 s, 862,037 B, ~80.4 kbps). Description: "24 bit 44.1k, mono fretless Fender Squire Jazz bass with retrofit humbucking pickups. recorded using Native Instruments AK-1 interface and Presonus Studio One v5 DAW. playing some licks around twelfth frets". Tags: bass, fretless, jBass, licks.
- **Conversion / trim command:** `ffmpeg -y -v error -ss 2.5 -i 553046.ogg -t 38.0 -af "volume=-1dB,afade=t=in:st=0:d=0.03,afade=t=out:st=37.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 itinerantmonk108_fretless_jbass_licks.wav  # excerpt 2.5-40.5 s; one -1 dB gain to remove source overs (preview peak +0.05 dBFS)`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 38.000000 s, 3648078 bytes, peak -1.54 dBFS, RMS -19.2 dBFS, clipped samples = 0.
- **Final SHA-256:** `58b0f8162112287af2eb87023e71ebdc057d61d66d6d57fd14054f3f02c5a48b`
- **Quality notes / limitations:** Excerpt = 2.5–40.5 s of an 85.7 s fretless-lick session. Recorded via Native Instruments AK-1 audio interface into Studio One v5 — direct interface capture (no amp/cab simulation stated). Genuine fretless Fender Squire Jazz Bass with retrofit humbucking pickups, playing around 12th fret. Solo; whisper gave only "(guitar music)" (fretless bass timbre). LIMITATIONS: low ~80 kbps HQ preview; short gaps between licks; brief source clipping fixed by the -1 dB gain (final peak -1.54 dBFS, 0 clips); mono.

### R2-6. `koto` — [`koto/zacate_the_koto.wav`](koto/zacate_the_koto.wav)
- **Instrument id:** `koto`  ·  **Style:** koto (Japanese 13-string zither) — solo phrases, unaccompanied
- **Title:** The Koto
- **Performer / credit:** zacate (Freesound uploader; performer not separately credited)
- **Source page URL:** https://freesound.org/people/zacate/sounds/714936/
- **Direct download URL used:** https://cdn.freesound.org/previews/714/714936_15508619-hq.ogg
- **License / exact evidence:** CC0 1.0 Universal — individual Freesound page license block "Creative Commons 0" linking to http://creativecommons.org/publicdomain/zero/1.0/ (verified 2026-12-19).
- **Original upload metadata / downloaded source:** Uploaded MP3, 44.1 kHz, stereo, 106.057 s, 1.6 MB. Downloaded public HQ preview (Ogg Vorbis, 44.1 kHz stereo, 106.057143 s, 1,593,058 B, ~120.2 kbps). Description: "The koto (箏) is a Japanese plucked half-tube zither instrument, and the national instrument of Japan." Tags: instrument, japan, stringed-instrument.
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0.4 -i 714936.ogg -t 40.0 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=39.960:d=0.04" -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -sample_fmt s16 zacate_the_koto.wav  # excerpt 0.4-40.4 s; trims leading room tone, adds boundary fades`
- **Final audio properties:** 48,000 Hz, 2 channels, 16-bit PCM WAV (`pcm_s16le`), 40.000000 s, 7680078 bytes, peak -5.22 dBFS, RMS -24.8 dBFS, clipped samples = 0.
- **Final SHA-256:** `e37e918405083b29a6beac7913297c6c51984f604287f8211a0cc2906a0c7c67`
- **Quality notes / limitations:** Excerpt = 0.4–40.4 s of a 106 s koto track (active 0.65–102.05 s; a ~4 s pause exists later in the file). Two-channel (stereo) recording; 137 onsets detected in the whole track; no other instruments described or identified. Whisper gave only "(piano music)" (likely misclassified plucked harmonics); no speech. LIMITATIONS: the uploader gives only a generic Wikipedia-style definition — no performer name, recording date, venue or instrument provenance; MP3 source; whether the recording is unprocessed is unknown. This is the only clean-enough solo koto phrase found; the earlier round missed it because the generic CC0 "koto" search results did not surface it. Moderate confidence.

## Searched but NOT filled — round-2 search log

- **`musicman`** — Freesound CC0 queries `musicman`, `music man bass`, `stingray`, `stingray bass`, `stingray bass guitar`, `musicman stingray`, `MM Stingray`, `Sterling by musicman`, `Ray34`, `Ray4 bass`, `Ernie Ball bass`, `EBMM bass` found no solo Music-Man/StingRay bass phrase (only an animal sound named Stingray, unrelated user "musicman5464" files, and a Music Man forum post via web). Internet Archive title/description searches for musicman/stingray + CC0/PD returned only big-band 78s; the non-licensed items found were irrelevant. Commons `filetype:audio "Music Man" bass` / `"StingRay" bass` returned no CC0/PD audio. **Zero new MusicMan files.**
- **`violin_bass`** — Freesound CC0 queries `violin bass`, `violin bass guitar`, `Beatle bass`, `Hofner bass`, `Höfner 500/1`, `short scale violin bass`, `Hofner electric bass`, `500/1 bass`, `hofner`, `höfner` produced no CC0 solo violin-bass phrase (a 6.3 s eBow guitar file and a 196 s spoken-word composition only). Internet Archive `"violin bass"` / hofner searches found only full-band/live recordings (mostly CC-BY-NC) or unrelated tracks; Commons `filetype:audio "violin bass"` returned 3 non-CC0 files. **Zero new violin-bass files.**
- **`imperial6` (6-string bass)** — Freesound CC0 queries `6 string bass`, `six string bass`, `six string bass guitar`, `6 string bass guitar`, `6 string electric bass`, `6-string fretless`, plus model strings TRB6/TRB6P/BTB6/SR506/Warwick 6 string/Fodera/Yamaha 6 string: no six-string-bass phrase; results were ordinary 4-string basses, synth bass loops, noise, etc. Internet Archive CC0/PD filter returned 0 valid six-string solo items. Non-CC0 leads checked & rejected: litmus0001 `anu010` (license is old CC Public Domain Dedication but the album is a multi-instrument ambient set — 6-string bass, guitar, MC202, loops, tablas — not solo); Alun Vaughan *If* six-string bass solo (Bandcamp metadata says CC BY-NC 4.0); litmus0001 "living the second-past…" (CC BY-NC-ND 3.0); The Keeper of Lost Souls (CC BY-NC-ND 4.0; uses six-string basses plus eBow, etc.). **Zero new imperial6 files.**
- **`guzheng`** — Freesound CC0 `guzheng`, `guzheng music`, `guzheng performance`, `guzheng traditional`, `chinese harp`, `chinese zither`, `zheng music`, `zheng solo`, `pipa` (for completeness) yielded only already-referenced world_plucked material or plugin/synth remixes: neolein 573972/664200/521367 ("made with … plugins"; rejected again), 666269 "lotus guzheng chops Cm" (made from a GarageBand/Logic CC loop, edited; rejected), 847157 single note (already referenced), Pufermufin long files (already referenced). Internet Archive CC0 `guzheng`/`zheng` = 0 hits; Commons `Category:Guzheng` has no audio files. Also checked instrumentsounds.org (its page says "short CC0 / public-domain recording") but its Terms page explicitly "does not grant a separate license to copy, redistribute, sell, or reuse the audio files" → conflicting license, rejected. **Zero new guzheng files.**
- **`oud`** — Freesound CC0 `oud`, `oud solo`, `oud melody`, `oud improvisation`, `oud recording`, `arabic oud`, `turkish oud`, `oud acoustic`, `oud taqsim`, `taqsim` gave only round-1 rejects (386064 reversed/reverb Verbscape; 160461 loop/samples with artificial decay; 424388 includes clarinet; 128355 oud+ney; single-note files) plus 640582 "Oud_Body_Moving_Hits" (percussion body hits, not a phrase). Internet Archive CC0/PD searches found no solo oud; 78rpm collection has "SABAH TAKSIM OUD ILE HRAND" (Perfectaphone, 194 s) but its IA item has **no date and no license metadata**, so public-domain status could not be verified → not used; the 1963 Tak Shindo "KOTO IMPROVISATION" is still in copyright and is not solo anyway. Commons `Category:Audio files of oud music` / `Sounds of ouds` files are all CC BY-SA 3.0 (Oud music by Andy R. Jordan; OUD.ogg; open strings) → not allowed. instrumentsounds.org oud demo rejected as above (terms conflict). **Zero new oud files.**
- **Other rejected / notes:** Freesound 716631 oceansonmars "90_F_ElectricPBass_01" (CC0, 10.67 s, P-bass) — whisper flagged "(drumming)" and the tags are a generic collection; skipped as ambiguous for solo-ness. 271577 anotherotaryfatum `bass_soloRJ.wav` (CC0, 154.8 s) — no bass model stated, 960 clipped samples in preview, model cannot be assigned to a target id → unused. 529718 Logicogonist "4 string bass soloing on the Sigil scale" (CC0, 14.3 s) — tags include MODO/Trilian/AMP, preview has 264 clipped samples and it is not clear whether sampled/DI → skipped. 412144 mrforfs fretless open E only 6.0 s (<8 s) → skipped (single note). 749200/772073/763185/758345/751849/787474 itinerantmonk108 fretless motifs — note these were not used in favour of the cleaner phrase above; 749200 explicitly mentions Waves SuperTap/NI Guitar Rig effects; 787474 uses iPhone. 720267 Fender Precision Bass+Tube Amp 6.9 s and 485087 P-bass slap loop 4.8 s — below 8 s. 562419 Gibson Les Paul Bass, 475409 used for j_bass etc.
- **Search surfaces used:** Freesound CC0-filtered searches (60+ query variants), Freesound individual pages + license block checks; Internet Archive `advancedsearch.php` with CC0/PD license filters and separate unfiltered title/description scans; Wikimedia Commons API categorymembers on `Category:Audio files of oud music`, `Category:Sounds of ouds`, `Category:Guzheng`, `Category:Koto`; OpenGameArt search (Tozan koto items are `.mid`-based renders; Asianoriental1 is "Koto, Sakuhachi, Ensemble Strings" — not solo); web search (Bandcamp/other); 78rpm collection checks. Rate limits on Wikimedia were respected; no logins/paywalls bypassed.
- **Zero-result targets returned for round 2:** `musicman`, `violin_bass`, `imperial6`, `guzheng`, `oud` (5 of the 9 requested zero ids remain unfilled). Filled: `p_bass`, `j_bass`, `fretless`, `koto`.

## Round-1 file integrity

The 17 round-1 WAVs and SHA-256 values are unchanged (see [VALIDATION.json](VALIDATION.json) and [SOURCES.md](SOURCES.md)); this round only adds 6 WAVs in 4 new subdirectories, [ROUND2_VALIDATION.json](ROUND2_VALIDATION.json), this manifest, and a one-line pointer at the top of SOURCES.md. No other repo files touched; no git staging/commit.

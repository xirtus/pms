# Brass Round 2 — euphonium additions (CC0 1.0)

Second-pass sourcing, 2026-12-19, following round 1 (commit `fa45f43`). **3 new WAV files**, all under `ref/cc0_solos/found/brass/euphonium/`; the 17 round-1 brass files, [SOURCES.md](SOURCES.md) and [VALIDATION.json](VALIDATION.json) were left intact. This is the round-2 manifest; machine-readable checks are in [ROUND2_VALIDATION.json](ROUND2_VALIDATION.json).

**Round-2 result: `euphonium` FILLED — 3 files from one Internet Archive CC0 1.0 item.** Everything else that was still missing remains at zero (see coverage table and search log below).

## Source and licence (verified)

- **Internet Archive item:** `EuphoniumByEmmettJordan_83` — page: https://archive.org/details/EuphoniumByEmmettJordan_83
- **Title / creator:** “Euphonium by Emmett Jordan” / Emmett Jordan. Added 2011-07-16; collection: `opensource_movies` (community upload).
- **Licence:** **CC0 1.0 Universal**. IA metadata API (`https://archive.org/metadata/EuphoniumByEmmettJordan_83`) returns `licenseurl: http://creativecommons.org/publicdomain/zero/1.0/`; the item page renders the CC0 badge with the link text “CC0 1.0 Universal” (href `https://creativecommons.org/publicdomain/zero/1.0/`). This is an explicit CC0 dedication by the uploader/creator, not a search-filter inference.
- **Item description (verbatim quote):** “A memorial to some ancestors of Emmett Jordan, Milwaukee US Harbormaster and Ensign Orderly Martin Dooley/Doorley and Nick McGrath/McGraw, who died in the USM Lady Elgin shipwreck Sept 8, 1860, while part of the Milwaukee Union Guards, aka, First Regiment Wisconsin State Militia. Jordan's Euphonium performs the songs On Wisconsin, and the 1860 national anthem Hail Columbia, in replica militia uniform. Jordan is a member of the Sons of the Union Veterans of the Civil War, descended from Civil War 1860s veterans.”
- **Composition rights:** the item description identifies only “On Wisconsin” and “Hail Columbia”. “On Wisconsin” was composed by William T. Purdy in 1909; “Hail Columbia” uses music by Philip Phile (1790, originally “The President’s March”) with Joseph Hopkinson’s 1798 words. Both compositions are long in the public domain (all pre-1931 US publications are PD by 2026). No third composition is named for this item. The delivered clips are untitled excerpts from the item; I did not independently verify which of the two tunes each block is, so they are labelled A/B rather than with a tune name.
- **Performer / solo check:** credited to “Emmett Jordan” (title/creator/description; another upload of the same instrument calls him “Emmett Jordan, Baritone”). Video frames extracted from both files show **one man playing a euphonium, no other performer on screen** (Euphonium2.ogv frame at 12 s: seated player in uniform playing euphonium; Jumpcut-EmmettJordan.ogv frame at 8 s: one man in a hat and green coat playing euphonium). Spectrogram analysis of every delivered excerpt shows one monophonic harmonic series with vibrato and no accompaniment pulse/second pitch stream. The uploader calls it “Jordan’s Euphonium performs…”.
- **Composition/recording provenance caveat:** 2011 community upload; the CC0 grant is the uploader’s. We found no reason to doubt it, and it is an item-level CC0 dedication covering the recording; the compositions are PD as above. The original media are low-resolution web-video files (Theora 400×300, Vorbis 44.1 kHz stereo); audio is lossy and not a studio master.

## Files added

| File | Style | Duration | Ch | Peak dBFS | Size | SHA-256 (prefix) |
|---|---|---:|---:|---:|---:|---|
| [euphonium/emmett_jordan_euphonium_march_a_cc0.wav](euphonium/emmett_jordan_euphonium_march_a_cc0.wav) | solo euphonium — American patriotic march (one of “On Wisconsin” / “Hail Columbia”) | 12.75 s | 2 | -1.54 | 2.33 MiB | `36e3bd7d915f4fe6…` |
| [euphonium/emmett_jordan_euphonium_march_b_cc0.wav](euphonium/emmett_jordan_euphonium_march_b_cc0.wav) | solo euphonium — American patriotic march (the other of “On Wisconsin” / “Hail Columbia”) | 18.65 s | 2 | -1.57 | 3.41 MiB | `d97dda86bb325ad2…` |
| [euphonium/emmett_jordan_euphonium_jumpcut_melody_cc0.wav](euphonium/emmett_jordan_euphonium_jumpcut_melody_cc0.wav) | solo euphonium — short melodic excerpt (item description: the same two PD marches) | 17.78 s | 2 | -8.57 | 3.26 MiB | `93a718baf6624ebc…` |

All three: 48,000 Hz, 16-bit PCM (`pcm_s16le`), stereo, 0 clipped samples, unique SHA-256 (none duplicates any round-1 file).

## Detailed provenance

### R2-1. `emmett_jordan_euphonium_march_a_cc0.wav`

- **Instrument id:** `euphonium`
- **Style / genre:** solo euphonium — American patriotic march (one of “On Wisconsin” / “Hail Columbia”)
- **Title / excerpt identity:** Euphonium by Emmett Jordan — performance block A (Euphonium2.ogv, 7.85–20.60 s)
- **Performer / uploader:** Emmett Jordan (Internet Archive item creator; the description calls the instrument “Jordan’s Euphonium”).
- **Source item page:** https://archive.org/details/EuphoniumByEmmettJordan_83
- **Direct source file (used):** https://archive.org/download/EuphoniumByEmmettJordan_83/Euphonium2.ogv
- **Source format / duration:** Ogg Theora video + Vorbis audio, 400×300 video, 44.1 kHz stereo audio; 91.11 s; 6,536,438 bytes.
- **Licence (verified at the item level):** **CC0 1.0 Universal** — Internet Archive metadata `licenseurl` = `http://creativecommons.org/publicdomain/zero/1.0/`; item page shows the CC0 1.0 Universal badge and link. Item creator: Emmett Jordan; added 2011-07-16.
- **Chosen source span:** 7.85–20.60 s — trimmed to 7.85–20.60 s of the 91.11 s video audio: a complete continuous tune block (12.6 s music) preceded by a 7.7 s silent lead; 0.10 s post-roll retained; single −1.5 dB gain to bring the 32604-count (−0.04 dBFS) source peak under −0.5 dBFS.
- **Conversion command (from original OGV; run in a working directory containing the downloaded file):** `ffmpeg -y -v error -i Euphonium2.ogv -vn -ss 7.85 -t 12.75 -af volume=-1.5dB -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/euphonium/emmett_jordan_euphonium_march_a_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 12.750 s (612,000 frames), peak **-1.54 dBFS** (max 27433), clipped samples **0**, 2,448,078 bytes (2.33 MiB).
- **Final SHA-256:** `36e3bd7d915f4fe6364921c6eaffaaa2397167224e9412b55be817a699a1b569`
- **Quality notes / limitations:** A complete, continuous solo euphonium run of one of the item’s two marches, preceded and followed by silence. Single monophonic harmonic series with vibrato; no accompaniment; room ambience with a modest noise floor. Source excerpt had 0 full-scale samples; final peak is −1.54 dBFS after the single gain change. Video frame at 12 s shows a single seated performer in uniform playing a euphonium; no other players visible. Low-resolution 2011 web video (Theora 400×300, Vorbis audio 44.1 kHz stereo), so the audio is lossy and band-limited but clear.

### R2-2. `emmett_jordan_euphonium_march_b_cc0.wav`

- **Instrument id:** `euphonium`
- **Style / genre:** solo euphonium — American patriotic march (the other of “On Wisconsin” / “Hail Columbia”)
- **Title / excerpt identity:** Euphonium by Emmett Jordan — performance block B (Euphonium2.ogv, 22.35–41.00 s)
- **Performer / uploader:** Emmett Jordan (Internet Archive item creator; the description calls the instrument “Jordan’s Euphonium”).
- **Source item page:** https://archive.org/details/EuphoniumByEmmettJordan_83
- **Direct source file (used):** https://archive.org/download/EuphoniumByEmmettJordan_83/Euphonium2.ogv
- **Source format / duration:** Ogg Theora video + Vorbis audio, 400×300 video, 44.1 kHz stereo audio; 91.11 s; 6,536,438 bytes.
- **Licence (verified at the item level):** **CC0 1.0 Universal** — Internet Archive metadata `licenseurl` = `http://creativecommons.org/publicdomain/zero/1.0/`; item page shows the CC0 1.0 Universal badge and link. Item creator: Emmett Jordan; added 2011-07-16.
- **Chosen source span:** 22.35–41.00 s — trimmed to 22.35–41.00 s of the 91.11 s video audio: the second, longer tune block (18.5 s music), with its internal musical phrase rests retained; single −1.5 dB gain to bring the 32495-count (−0.07 dBFS) source peak under −0.5 dBFS.
- **Conversion command (from original OGV; run in a working directory containing the downloaded file):** `ffmpeg -y -v error -i Euphonium2.ogv -vn -ss 22.35 -t 18.65 -af volume=-1.5dB -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/euphonium/emmett_jordan_euphonium_march_b_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 18.650 s (895,200 frames), peak **-1.57 dBFS** (max 27341), clipped samples **0**, 3,580,878 bytes (3.41 MiB).
- **Final SHA-256:** `d97dda86bb325ad2398934fe2628b7feed0841d3ed6be0add36357a03cd29e1a`
- **Quality notes / limitations:** A different tune block from block A (it matches the repeated block at 66.55–85.1 s); 18.65 s with several internal phrase rests (shortest silent rest c. 0.35 s). One solo euphonium, no accompaniment: single harmonic series; no second pitch stream. Source excerpt had 0 full-scale samples; final peak −1.57 dBFS after the single gain change. Same 2011 Theora/Vorbis web-video source (lossy, 400×300 video), room ambience present.

### R2-3. `emmett_jordan_euphonium_jumpcut_melody_cc0.wav`

- **Instrument id:** `euphonium`
- **Style / genre:** solo euphonium — short melodic excerpt (item description: the same two PD marches)
- **Title / excerpt identity:** Euphonium by Emmett Jordan — “Jumpcut” solo clip (Jumpcut-EmmettJordan.ogv, 0.20–17.98 s)
- **Performer / uploader:** Emmett Jordan (Internet Archive item creator; the description calls the instrument “Jordan’s Euphonium”).
- **Source item page:** https://archive.org/details/EuphoniumByEmmettJordan_83
- **Direct source file (used):** https://archive.org/download/EuphoniumByEmmettJordan_83/Jumpcut-EmmettJordan.ogv
- **Source format / duration:** Ogg Theora video + Vorbis audio, 400×300 video, 44.1 kHz stereo audio; 17.99 s; 1,343,157 bytes.
- **Licence (verified at the item level):** **CC0 1.0 Universal** — Internet Archive metadata `licenseurl` = `http://creativecommons.org/publicdomain/zero/1.0/`; item page shows the CC0 1.0 Universal badge and link. Item creator: Emmett Jordan; added 2011-07-16.
- **Chosen source span:** 0.20–17.98 s — trimmed to 0.20–17.98 s of the 17.99 s clip (0.20 s lead, 0.01 s tail); no gain applied.
- **Conversion command (from original OGV; run in a working directory containing the downloaded file):** `ffmpeg -y -v error -i Jumpcut-EmmettJordan.ogv -vn -ss 0.20 -t 17.78 -ar 48000 -c:a pcm_s16le ref/cc0_solos/found/brass/euphonium/emmett_jordan_euphonium_jumpcut_melody_cc0.wav`
- **Final audio properties:** 48,000 Hz, stereo, 16-bit PCM (`pcm_s16le`), 17.780 s (853,440 frames), peak **-8.57 dBFS** (max 12219), clipped samples **0**, 3,413,838 bytes (3.26 MiB).
- **Final SHA-256:** `93a718baf6624ebc88fe235fc0e8734fcaa202f15ec16a998466380e8e56ebad`
- **Quality notes / limitations:** A third, separately edited solo euphonium clip from the same CC0 item: 17.78 s of continuous, clear playing with no long silence. Single harmonic series, no accompaniment. Peak −8.57 dBFS, zero clipped samples. Video frame at 8 s shows one man in a hat and green coat playing a euphonium alone; no other performer visible. The uploader identifies the item’s songs as On Wisconsin and Hail Columbia, but this clip is not individually titled. Same 400×300 Theora/Vorbis web-video quality.

## Coverage after round 2

| Catalog target | Brass files now | Status |
|---|---:|---|
| `bb_flugelhorn` | 1 | filled round 1 (Taps, outdoor ambience) |
| `french_horn_f` | 8 (+1 adjacent hunting horn) | filled round 1 |
| `tenor_trombone` | 3 | filled round 1 |
| `bass_tuba` | 1 | filled round 1 |
| `bb_trumpet` (covered) | 2 extra (+1 adjacent cornet) | round 1 extras |
| **`euphonium`** | **3** | **NEW — filled in round 2** |
| `c_trumpet` | 0 | still missing |
| `piccolo_trumpet` | 0 | still missing |
| `eb_flugelhorn` | 0 | still missing |
| `french_horn_bb` | 0 | still missing |
| `alto_trombone` | 0 | still missing |
| `tenor_bass_trombone` | 0 | still missing |
| `bass_trombone` | 0 | still missing |
| `double_bass_trombone` | 0 | still missing |
| `contrabass_tuba` | 0 | still missing |

**Cumulative brass total: 20 WAV files, 20 CC0 1.0 source licences** (17 round 1 + 3 round 2). Remaining zero targets after round 2: `c_trumpet`, `piccolo_trumpet`, `eb_flugelhorn`, `french_horn_bb`, `alto_trombone`, `tenor_bass_trombone`, `bass_trombone`, `double_bass_trombone`, `contrabass_tuba` (9).

## Round-2 search log (different sources/strategies vs round 1)

- **Internet Archive advanced search** — searched `licenseurl:*zero*`, `*publicdomain*`, `*mark*`, `rights:"public domain"`, `description:CC0/"public domain"`, title/creator terms, and explicit `unaccompanied` / `without accompaniment` phrases for trombone, tuba, euphonium, flugelhorn, French horn, bass trombone. Found the CC0 euphonium item (`EuphoniumByEmmettJordan_83`) and the PDM item described under rejects. Also checked a second CC0 upload of the same performer/item (`EuphoniumByEmmettJordan_83` vs `EuphoniumByEmmettJordan` which has no licence field).
- **Wikimedia Commons** — multilingual search (`Altposaune`, `Kontrabasstuba`, `Tromba piccola`, `C-Trompete`, `B-Trompete`, `Flügelhorn`, `Posaune Solo`, `Bombardino`, `Flicorno`, etc.), `insource:"cc-zero"` queries, and enumeration of the US Army/Marine/Coast Guard/Air Force/Navy Band audio categories. No unaccompanied solo brass phrase outside already-covered instruments; the German Bundeswehr flag-parade trumpet items and Ovinus mute demos are CC BY-SA 4.0 (rejected), and US military-band categories are full-band/solo-with-band recordings.
- **Freesound CC0** — new spelling/synonym queries (all “awarded” zero qualifying ≥8 s solo phrases): `flicorno`, `bombardino`, `altposaune`, `tromba piccola`, `kontrabasstuba`, `Bb horn`, `posaune`, `basun`, `trombon`, `trompete`, `fluegelhorn`, `trumpet in C`, `piccolo-trumpet`, `C-trumpet`, `Bb horn solo`, `tenor horn solo`, `bass trombone solo`; also paged through the whole CC0 `brass` result set (no new solo phrases). Round-1 `trombone`/`tuba`/`french horn` pages were already exhausted.
- **Free Music Archive** (public-domain filter, `adv=1` search) — only one PD-filtered trombone result (“That Moaning Trombone”, Lieut. Jim Europe’s band — full ensemble) and one tuba result (“Tuba Mirum”, not a solo brass phrase). No euphonium/flugelhorn/French horn PD-filtered results.
- **Zenodo / Hugging Face datasets** — searched for CC0 brass audio/phrase datasets; only isolated-note sets (TinySOL/VSCO/Samulis) or unrelated data. No phrase dataset.
- **US Army Band website / DVIDS** — explored recordings, Tuba-Euphonium Workshop pages, tag RSS feeds; audio is band/chamber performances or talks, not unaccompanied solo files; DVIDS search UI returned 202/no body and was not pursued; RSS tag feed gave no unaccompanied solo audio.
- **Musopen Kickstarter collection** (IA `MusopenCollectionAsFlac`) — file list contains no brass solo items; no new sources found.
- **VCSL (Versilian Community Sample Library) GitHub** — no lip-aerophone brass instruments at all (only edge/reed/free aerophones; no trumpet/trombone/horn/tuba). Songcode licence page only cites already-used CC0 sample libraries; no phrase recordings.
- **IMSLP / flute-tune reference pages** — used only to look up “On Wisconsin” / “Hail Columbia” composition dates (not as audio sources).

### Rejected round-2 candidates

- **IA `PrestiniEuphonium1ByEmmettJordanBaritone`** (Emmett Jordan, Public Domain Mark 1.0, MP3 117.1 s): solo euphonium recording of “On Wisconsin”, “Hail Columbia” and Elvis’s “Love Me Tender”. Not used: (a) the third tune’s composition rights are not clearly PD, and (b) the MP3 decode is heavily clipped (8,763 samples ≥ 0.9999; 3,791 clipping runs, max 23 frames). The CC0 video item above gives clean, PD-composition excerpt material.
- **IA `RecitativeAndCapriccioForUnaccompaniedTuba`** — explicit unaccompanied tuba, but licence is CC BY-NC-ND 3.0 → rejected.
- **IA `FrenchHorn` (“Extended Technique_French Horn_Ivan Clayden”, Public Domain Mark)** — real French horn extended-technique library by a known player, but every file is a gesture/noise study (blowing air, flutter-tongue, detuning, squealing, etc.), not a musical phrase; French horn is already covered → not used.
- **IA `xenakis-keren-for-trombone-solo_…`**, **`NicholasScholl` — “Song of the Turn Key (trombone solo)”** — no licence URL in IA metadata → rejected (cannot verify). IA `DavidReedTubaRecital_201604`, `mcp_1983-04-24_001`, `solo-tuba`, `leahs-tuba-solo-2023`, `the-liberty-bell-tuba-solo-2009-06-19`, `four-sketches-…-for-trombone-alone` — also no licence metadata (and several are recitals with piano) → rejected.
- **IA `csfpal_000751` (“Meet the San Francisco Symphony: Floyd Cooley”, tuba, 1977)** — rights statement says “Copyrighted. Rights are owned by Alan Farley”, access-restricted; also interview → rejected.
- **IA `silbers-*` Felix Silbers Flügelhorn 78s (Public Domain Mark)** — historical flugelhorn but accompanied by orchestra (band/orchestra description) → rejected for accompaniment. **`loc-jukebox-…-trombone`** hits are old full-band recordings. **IA `Trombone_201711` extended technique** already rejected in round 1.
- **Freesound `C Space trumpet.wav` / `F Battle horn.wav` (Kurlyjoe, CC0)** — description “fun horn thing i made”, tags space/pad/atmosphere → no evidence of a real acoustic trumpet performance (sound-design/synth), rejected. **`Trumpet Sound Pack.wav`** (636067) sound pack, not a solo phrase; **`Trumpet with practice mute`** etc. → irrelevant.
- **FMA PD-filter** results as above (band/ensemble) → rejected.
- **`FrenchHorn`/`Euphonium`-like uploads without a licence field** — not usable; the CC0 `_83` item is the only eligible one.
- **DVIDS and Commons CC BY-SA items** (German Bundeswehr Flaggenparade trumpet, Ovinus mute demos) → licence rejected.

## Validation

Every new WAV was checked with `ffprobe` (codec `pcm_s16le`, sample_rate 48000, 2 channels) and Python `wave` (sampwidth 2; non-empty; ≥8 s), peak computed as 20·log10(max|sample|/32768) ≤ −0.5 dBFS, clipped count = number of samples at |value| ≥ 32767 = 0. SHA-256 hashes were computed and checked to be distinct and not colliding with round-1 hashes. Machine-readable rows: `ROUND2_VALIDATION.json`.

| File | Duration | Frames | Ch | Peak dBFS | Max sample | Clipped | Bytes | SHA-256 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| [euphonium/emmett_jordan_euphonium_march_a_cc0.wav](euphonium/emmett_jordan_euphonium_march_a_cc0.wav) | 12.750 s | 612,000 | 2 | -1.54 | 27433 | 0 | 2,448,078 | `36e3bd7d915f4fe6364921c6eaffaaa2397167224e9412b55be817a699a1b569` |
| [euphonium/emmett_jordan_euphonium_march_b_cc0.wav](euphonium/emmett_jordan_euphonium_march_b_cc0.wav) | 18.650 s | 895,200 | 2 | -1.57 | 27341 | 0 | 3,580,878 | `d97dda86bb325ad2398934fe2628b7feed0841d3ed6be0add36357a03cd29e1a` |
| [euphonium/emmett_jordan_euphonium_jumpcut_melody_cc0.wav](euphonium/emmett_jordan_euphonium_jumpcut_melody_cc0.wav) | 17.780 s | 853,440 | 2 | -8.57 | 12219 | 0 | 3,413,838 | `93a718baf6624ebc88fe235fc0e8734fcaa202f15ec16a998466380e8e56ebad` |

**Limitations:** the new files are lossy Theora/Vorbis web-video audio at 44.1 kHz (upsampled to 48 kHz) from a 400×300 2011 video, not studio masters; natural room ambience remains. The exact tune identity per block (On Wisconsin vs Hail Columbia) was not independently verified; both are PD per the sources above. No exhaustive listening by ear was possible — checks were video-frame visual inspection, source description, and harmonic/spectrogram/envelope analysis. 9 catalog targets remain unfilled after this second pass.


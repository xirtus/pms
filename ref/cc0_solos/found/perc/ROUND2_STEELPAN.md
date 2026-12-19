# Round 2 addendum — steelpan (steel drum) fill

**2026-12-19.** One new WAV added under `ref/cc0_solos/found/perc/steelpan/` (plus this manifest and `ROUND2_VALIDATION.json`). Round-1 `SOURCES.md`, `VALIDATION.json` and all Round-1 WAVs are unchanged; the Round-1 “steelpan — ZERO results” note is superseded by this addendum. No staging, commit or push was performed.

## Result

- **New file:** [`steelpan/steelpan_d_major_arpeggio_exercise.wav`](steelpan/steelpan_d_major_arpeggio_exercise.wav)
- **Instrument id:** `steelpan` · **Style:** solo steelpan — D-major arpeggio / chord-tone practice figures
- **Length / format:** 39.700000 s, mono, 48,000 Hz, 16-bit PCM WAV (`pcm_s16le`), 3,811,278 bytes (3.81 MB), peak -6.35 dBFS, RMS -29.6 dBFS, **0 clipped samples**
- **SHA-256:** `2d5d962b404478fd6a016a9a56b48dfa5a8d3f8c8a4cd20e5bb4fe47e4f95000`
- **License:** CC0 1.0 Universal (Freesound individual sound page, verified 2026-12-19)
- **After this addendum:** 47 WAVs under `perc/`; **46 × CC0 1.0 + 1 × Public Domain Mark 1.0**. `steelpan` now has one file.
- **`klank` snare:** not added in this optional pass (see “Not filled” below).

## Provenance — `steelpan/steelpan_d_major_arpeggio_exercise.wav`

- **Title:** Steel Drum
- **Performer / credit:** `sciencewithmike` (Freesound uploader; no separate player name is given)
- **Source page URL:** https://freesound.org/people/sciencewithmike/sounds/742254/
- **Direct download URL used:** https://cdn.freesound.org/previews/742/742254_14629538-hq.mp3
- **License / exact evidence:** **CC0 1.0 Universal.** The individual Freesound sound page was fetched on 2026-12-19; it displays the license block **“Creative Commons 0”** linked to <https://creativecommons.org/publicdomain/zero/1.0/>, and the page HTML contains that license URL. The CC0-only search filter was not used as proof. (The search-page filter was used only to discover candidates.)
- **Original upload metadata / duration:** Wave (.wav), 48 kHz, 24-bit, Mono, 28:25.470, 234.2 MB (Freesound page metadata). Page date: June 19th, 2024; category “Instrument samples > Percussion”; the entire description is **“Various sounds from the steel drum.”**; tags `metaldrum`, `percussion`, `steeldrum`.
- **Downloaded source:** public high-quality preview, MP3, 48 kHz, mono, 180,249 bit/s, 1705.472 s, 38,426,256 B (the original 24-bit WAV requires a Freesound login). This is the lossy-source limitation.
- **Excerpt:** source seconds **1346.500–1386.200** = **39.700 s** (full source 1705.472 s). Selected from a 1-second RMS scan: the continuous phrase is active ≈1347.7–1383.8 s and is preceded and followed by silence. 20 ms fade-in at 0 s and 40 ms fade-out at 39.660 s. No gain adjustment (peak is already below -0.5 dBFS); no EQ, compression, denoise or synthesis.
- **Conversion / trim command:**
  `ffmpeg -y -v error -ss 1346.500 -t 39.700 -i freesound_742254_hq.mp3 -vn -map_metadata -1 -ar 48000 -c:a pcm_s16le -af afade=t=in:st=0:d=0.020,afade=t=out:st=39.660:d=0.040 steelpan_d_major_arpeggio_exercise.wav`
- **Final audio properties:** 48,000 Hz, 1 channel, 16-bit PCM WAV (`pcm_s16le`), 39.700000 s (1,905,600 frames), 3,811,278 B, peak **-6.35 dBFS**, RMS **-29.6 dBFS**, **clipped samples = 0**. Channel count matches the mono original/preview.
- **Final SHA-256:** `2d5d962b404478fd6a016a9a56b48dfa5a8d3f8c8a4cd20e5bb4fe47e4f95000`

### Solo / accompaniment check

- The uploader describes only “the steel drum” (singular) and category is Instrument samples > Percussion; the original is mono.
- A harmonic-product-spectrum pitch track (0.2 s hop, 32k FFT, 60–1000 Hz) over this window gives a single sequential melodic line dominated by D-major chord tones (D–F#–A, with E/B and lower A neighbours), e.g. the arpeggio figure at the start. The 0–5 kHz spectrogram shows struck-idiophone attack/decay partials; I did not find a second sustained instrument line or a separate bass/drum pattern.
- `whisper.cpp` 1.9.6 `ggml-tiny.en.bin` on the final excerpt returns only music tags (`(upbeat music)`) — no words detected.
- Limitation: this is evidence-based inference, not certified source separation. The player is unnamed and the recording is a raw “various sounds” session, not a labelled published solo performance. No accompaniment is apparent in this excerpt.

### Composition-rights check (residual caveat)

- No work title, composer credit or tune name is supplied; the upload page only says “Various sounds from the steel drum.” The excerpt consists of repeated D-major arpeggio / chord-tone figures and scale-neighbour motion — the character of a generic practice exercise (a scale/triad is not copyrightable expression), not an identifiable song. A Shazam audio lookup on this excerpt and on three other 35 s sections of the same recording returned no match.
- No third-party composition is credited or apparent. Authorship/derivation is still not independently documented beyond the uploader's CC0 dedication of the recording. If positive composition-provenance evidence is mandatory for every phrase, treat this as a **caveated fill**; the second pass found no cleaner alternative.

## Round 2 search log (new sources / strategies, not a repeat of Round 1)

- **Freesound tag pages (new strategy).** Enumerated tag pages without and with a CC0 filter: `steelpan`, `steelpan-drum`, `steel-drum`, `steel-drum-solo`, `steelpan-solo`, `tenorpans`, `tenor-pan`, `steeldrum`, `steel-drums`, `pannist`, `double-second`, `steelband`, `steel-band`, `steel-pan`, `steeldrums`, `steel-drum-music`, `steelpanmusic`, `steelpaninstrument`, `pans`, `calypso`, `caribbean`, `trinidad`, `ping-pong`, `panyard`, `pan-yard`, `steel-orchestra`, `tenorpan`. This surfaced **742254** (used here) and several rejected candidates (below).
- **Wikimedia Commons API.** Audio file search for steelpan / steel pan / steel band / steel drum / tenor pan; category search in namespace 14 and full member listing of `Category:Steelpans`, `Category:Steelband`, `Category:Steelpan players`, `Category:Steel bands`. The categories contain images/players only; **no audio files**. Audio search returned only pronunciation clips and unrelated files.
- **Internet Archive (full scan, not top-100).** `mediatype:audio AND (steelpan OR "steel pan" OR "steel drums" OR steelband OR "steel band" OR "tenor pan" OR "double second")` = **462 docs**, of which **17** carry a CC0/PD-Mark license. I reviewed all 17 plus the low-license candidates with likely content:
  - `aporee_40771_46546` (“Gentle Sunday Afternoon Street Ambience with Steel Pan Practice”, 318 s, PD Mark 1.0) — real steel-pan practice audible in a London street recording, but continuous traffic/street ambience, no verified clean unaccompanied section, and unknown practice material → not used (best near-miss).
  - `folka-159-02` (CASYM steel band at Rugby Library, PD Mark 1.0) — ensemble performance + oral history, not solo.
  - `aporee_24580_28518` (Fragment of Steel Band at Highgate Wood, PD Mark 1.0) — ensemble, outdoor.
  - `aporee_55268_63162` / `55269_63163` — Christmas soundwalks passing a steel-pan orchestra; not solo.
  - `StMargaretsBoys5thPanExtravanganza` (CC0, from Round 1) — schoolboys steel-band concert, not solo, no usable audio file (video item only).
  - `sangeet-bank-v21-cc0` (CC0 sample bank; includes Kastendieck steel drum) — single-note sample library, no phrase.
  - other CC0 hits (`daydream2000`, `alpha2000`, etc.) are fractal/synth or radio/remix material, not acoustic solo steelpan.
- **Internet Archive 78 rpm / early calypso (new).** `collection:78rpm AND ("steel band" OR steelband OR "steel pan" OR "steel drums" OR "steel drum")` = 4 hits. The relevant ones are 1953 `Blue Basin Samba` (Sterling Bettancourt / Russell Henderson’s Calypso, 78 rpm) — steelband with vocal/ensemble, **no licenseurl / no explicit PD status** (1953 recording is not simply PD by date) → rejected. `collection:78rpm AND calypso` = 276 hits; pre-1929 steelpan commercial recordings are essentially non-existent, and the 1930s–50s hits are vocal/band material without explicit PD metadata. No usable sole-steelpan PD 78 found.
- **DAHR / Library of Congress.** The DAHR matrix page and LoC National Jukebox page returned HTTP 403/Cloudflare to automated fetch; only search-index snippets were readable. These catalogues concern early vocal/band calypso, not separately licensed solo steelpan, so no candidate was taken from them.
- **CC0 sample-library route (new).** GitHub `jlearman/jSteelDrum1` (explicit CC0 LICENSE; 443 single-note FLACs, hand-made Trinidad pan sampled Sept 2021) and `sfzinstruments/jlearman.SteelDrum` (v2, Unlicense) have **no phrases** — single-note, 5-velocity-layer instrument samples. Each repo contains a 40 s `*-bad-demo.mp3`: both demos look like arpeggio/scale sequences of the instrument, but the onset intervals are quantised to a 0.167 s grid (90 BPM sixteenths: 0.17 / 0.33 / 0.5 / 0.67 s), and the README author says “I am not a percussionist let alone a steel drum player”, so these were treated as **programmed sample demos, not a human solo performance** → not added. Sample libraries are noted only as a possible secondary future route (individual hits, not a phrase).
- **Openverse API / web.** `api.openverse.org` returned HTTP 429 (available in 83,770 s) and the Openverse website was Cloudflare-blocked. Web searches for CC0/PD solo steelpan found no direct recording; Looperman steel-drum loops are royalty-free but not CC0; SASS-E (Zenodo) is CC-BY-NC; Kastendieck steel drum has no license; US Navy Steel Band/Naxos material is commercial/restricted; Tonalics and GOONS steel-drum pages are virtual/synth instruments.
- **University / recital archives.** A University of Washington ResearchWorks CC0 record (“UW Percussion Ensemble and UW Steelband May 23, 2017”, handle 1773/39246) turned out to contain only a concert-program PDF, no audio. General web search for university/recital/Musopen solo steelpan recordings produced no CC0/PD audio candidate.

## Rejected candidates (this pass; representative)

| Source / ID | Candidate | Reason |
|---|---|---|
| Freesound 22587 | LG — Steeldrums01 | CC-BY 4.0; street recording with a train nearby, not CC0. |
| Freesound 120096 | thatjeffcarter — steel drum 5.wav | CC-BY 4.0; band rehearsal. |
| Freesound 29510 / 29511 | robin saville — steeldrum_rice_1/2 | CC-BY 3.0; rice/lentils dropped on a steel drum (SFX). |
| Freesound 54818 | wisslgisse — remix of 29511 | CC-BY 3.0; remix with radio bleed. |
| Freesound 623799 | SoundChemist — SCR.wav | CC-BY 4.0; hitting an industrial exhaust plate. |
| Freesound 728392 | badbear904 — steel drum meets stick | CC0 but isolated stick hits / SFX, no phrase. |
| Freesound 881208 | DontCallMeTwinky — Aloha Chartered Hawaii | CC0, but a multi-element music sample from a web-series; composition/production unclear, not a solo unaccompanied pan performance. |
| Freesound 848145 / 848229 / 848291 | kevp888 — amateur steel band indoor | CC-BY 4.0; full band + sax/trumpet/voices. |
| Freesound 868787 | SignatureSoundsOrg — Steel_Tongue_Drum_SFX_05-2 | steel tongue drum, single strike SFX, not steelpan. |
| Freesound 458524 | animastudios — Steel Drum 105BPM Gm | tagged Electronic; provenance/performance unclear (re-checked, still not usable). |
| GitHub jSteelDrum demos | jSteelDrum-bad-demo.mp3 / jSteelDrum2-bad-demo.mp3 | 40 s, quantised to a 90 BPM sixteenth grid; programmed from samples, not a live human solo. Single-note samples are not phrases. |
| IA aporee_40771_46546 | Gentle Sunday Afternoon … Steel Pan Practice | PD Mark but street ambience throughout; no verified clean, unaccompanied section; composition unknown. Near-miss fallback only. |
| IA folka-159-02; aporee_24580_28518; aporee_55268/55269 | steel band concerts/soundwalks | ensemble/street/voice, not solo. |
| IA 78 rpm `Blue Basin Samba` (1953) etc. | calypso/steelband 78s | no licenseurl/public-domain statement; band + vocals. |
| University of Washington 1773/39246 | UW Steelband concert record | CC0 metadata only; item contains a concert-program PDF, no audio. |
| SASS-E (Zenodo 7803316) | Steelpan Audio Sample Set | CC-BY-NC — not allowed. |
| Looperman steel-drum loops | various | royalty-free licence, not CC0/PD — not used. |

## Not filled

- **`klank` snare (optional):** no new file added this pass. No unambiguous, clearly unaccompanied solo snare *phrase* with a fully verified CC0/PD source was selected; the steelpan priority consumed the pass. (Round-1 snare-adjacent candidates and reasons remain in `SOURCES.md`.)
- No other percussion gap is open from Round 1.

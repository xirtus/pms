# Winds — Round 2 (gap targets): provenance, verification, search log

Round 2 pass: 2026-12-19, after main commit `fa45f43`. Wrote only new files under `ref/cc0_solos/found/winds/`; did not modify existing WAVs or the committed `SOURCES.md`; did not stage/commit/push.

**Outcome: 2 new files, both unaccompanied solo *extended-technique* references — one `english_horn` (Public Domain Mark 1.0) and one `baritone_sax` (CC0 1.0).** No conventional melodic unaccompanied solo phrase with clean recording **and** composition rights was found for any of the eight remaining targets. Still zero files / zero qualifying finds for: `bassoon` (the Osborne Rhapsody candidate was withheld in round 1 for composition rights), `contrabassoon`, `bass_clarinet`, `eb_clarinet`, `alto_flute`, `bass_flute`. The two additions are deliberately flagged **extended technique, not a conventional tune**; the reviewer may choose to treat them as partial coverage or withhold them.

## Files added

| Instrument id | Local file (relative link) | Style | Duration (s) | Ch | Peak (dBFS) | Bytes | License | SHA-256 |
|---|---|---:|---:|---:|---:|---:|---|---|
| `english_horn` | [english_horn/coranglais_annabel_lovatt_flutter_tongue_excerpt_pd.wav](english_horn/coranglais_annabel_lovatt_flutter_tongue_excerpt_pd.wav) | Extended technique — cor anglais flutter-tongue exercise, excerpt | 23.300 | 2 | −10.57 | 4,473,678 | Public Domain Mark 1.0 (IA item metadata) | `c3327fd55ef4d1f7167f12f372f6e77963c9548792de2a6cd079719a5c953893` |
| `baritone_sax` | [baritone_sax/bettywangying_baritone_sax_low_growl_cc0.wav](baritone_sax/bettywangying_baritone_sax_low_growl_cc0.wav) | Extended technique — low baritone-sax growl / multi-tone gesture | 26.657 | 1 | −1.23 | 2,559,104 | CC0 1.0 Universal (Freesound sound page) | `06c9b7134f630f97f92435422aa4d9960a62bad7f80f21e45b07647fdbe74e78` |

Both outputs validated with `ffprobe` + Python `wave`: `pcm_s16le`, 48,000 Hz, 16-bit, original channel layout, 0 clipped samples, file size <15 MiB, duration ≥8 s, unique SHA-256. Tested all 26 WAVs currently under `winds/`: all pass; no duplicate hashes.

---

## 1. `english_horn` — [english_horn/coranglais_annabel_lovatt_flutter_tongue_excerpt_pd.wav](english_horn/coranglais_annabel_lovatt_flutter_tongue_excerpt_pd.wav)

- **Style:** Extended technique — cor anglais flutter-tongue exercise (not a conventional melodic phrase).
- **Title:** Extended Technique_Cor Anglais_Annabel Lovatt — file `CorAnglais_FlutterTongue.ogg`
- **Performer:** Annabel Lovatt (Cor Anglais); sound-library creator/uploader Shayne Ragg.
- **Source page:** https://archive.org/details/CorAnglais
- **Direct download URL:** https://archive.org/download/CorAnglais/CorAnglais_AnnabelLovatt/CorAnglais_FlutterTongue.ogg
- **License / evidence (retrieved 2026-12-19):** Internet Archive item metadata `https://archive.org/metadata/CorAnglais`: `licenseurl` = `http://creativecommons.org/publicdomain/mark/1.0/` (Creative Commons Public Domain Mark 1.0); description “Sound Library of Extended Technique Cor Anglais Performed by Annabel Lovatt”; creator Shayne Ragg. This is an uploader-applied public-domain mark (a status declaration, not a signed CC0 waiver); I am treating the item-level mark as the PD evidence. If a strict waiver is required, withhold this file.
- **Original download:** Ogg Vorbis, 96,000 Hz, stereo, 90.304 s, 778,298 bytes.
- **Conversion / trim command:** `ffmpeg -y -v error -ss 30.9 -t 23.3 -i ia_coranglais_flutter.ogg -vn -af "afade=t=out:st=23.0:d=0.3" -ar 48000 -c:a pcm_s16le english_horn/coranglais_annabel_lovatt_flutter_tongue_excerpt_pd.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, stereo, 23.300000 s, 1,118,400 frames, 4,473,678 bytes, peak −10.57 dBFS, RMS −34.10 dBFS, clipped samples 0, active fraction (50 ms RMS ≥−50 dBFS) 0.73. Leading/trailing dead air trimmed to the excerpt; fade-out at 23.0 s.
- **Final SHA-256:** `c3327fd55ef4d1f7167f12f372f6e77963c9548792de2a6cd079719a5c953893`
- **Quality notes / limitations:** Excerpt 30.9–54.2 s of the 90.3 s file contains four flutter-tongued cor anglais episodes (roughly 3–5 s each) separated by natural breath gaps; ~27% of the excerpt is below the −50 dBFS activity threshold. The source is a quiet, roomy extended-technique library recording (source peak −8.81 dBFS, RMS −33.19 dB; 96 kHz), with an audible noise component typical of flutter tongue. It is **unaccompanied solo cor anglais**, but it is not a melody; no composition is involved (an extended-technique exercise). Other files in the same item (`BlowingAir*`, `FlutterTongue_Speech*`) are only air noise, speech, or pangram speech and were not used. Because it is a PDM-marked 2017 library recording, the legal basis is an uploader declaration rather than a CC0 deed — flagged for reviewer judgement.
- **Why accepted into the folder:** It is the only unambiguous, explicitly PD-marked unaccompanied Cor Anglais performance found; analogous to the soprano-sax multiphonics already committed in round 1.

## 2. `baritone_sax` — [baritone_sax/bettywangying_baritone_sax_low_growl_cc0.wav](baritone_sax/bettywangying_baritone_sax_low_growl_cc0.wav)

- **Style:** Extended technique — continuous low-register growling/multi-tone (“multitromble”) baritone-sax gesture (not a conventional melody).
- **Title:** `Baritonsaxophone-multitromble-2.aif`
- **Performer / uploader:** bettywangying (Freesound uploader; performer not separately named; description: “Baritonsaxophone, low, tiefer. grow...”).
- **Source page:** https://freesound.org/people/bettywangying/sounds/434677/
- **Direct download URL:** https://cdn.freesound.org/previews/434/434677_6683184-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound individual sound-page HTML: license label “Creative Commons 0” with href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal). The sibling sound 434676 (“BaritonSaxophone-multitromble-1.aif”) is **CC BY-NC 4.0** and was rejected; only 434677 is CC0.
- **Original download:** Freesound public HQ MP3 preview, 44,100 Hz, mono, 26.6565 s, 590,961 bytes. Original `.aif` upload not fetched (Freesound download requires login). Public HQ preview is lossy.
- **Conversion / trim command:** `ffmpeg -y -v error -i fs434677.mp3 -vn -af "volume=-1.0dB" -ar 48000 -c:a pcm_s16le baritone_sax/bettywangying_baritone_sax_low_growl_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, mono, 26.656521 s, 1,279,513 frames, 2,559,104 bytes, peak −1.23 dBFS, RMS −16.83 dBFS, clipped samples 0, active fraction 1.00. No trim; full source duration used.
- **Final SHA-256:** `06c9b7134f630f97f92435422aa4d9960a62bad7f80f21e45b07647fdbe74e78`
- **Quality notes / limitations:** Continuous 26.7 s low baritone-sax extended-technique texture; no silence, no audible second instrument reported, no composed tune identified. Freesound description is terse (“low, tiefer. grow...”) and does not name a performer or explain “multitromble”; I interpret this as a low growl/multi-tone/multiphonic gesture. Source HQ MP3 was hot (peak −0.24 dBFS) so one −1.0 dB gain was applied to bring the resampled file to peak −1.23 dBFS with 0 clips. This is **not** a conventional melodic phrase; it is a usable baritone-sax extended-technique timbre reference (consistent with round 1’s multiphonic precedent), and the reviewer may withhold it if a melodic phrase is required.

---

## Search log — what was tried in round 2

### Freesound (CC0 filter, individual licence checked)
- Searched targeted English + multilingual terms: `bass clarinet solo`, `bass clarinet improvisation`, `bass clarinet phrase`, `bass clarinet melody`, `clarinette basse`, `clarinete bajo`, `bassklarinette`, `bassclarinet`; `baritone sax solo`, `baritone saxophone improvisation`, `bari sax`, `baritonsaxophone`, `baritonsaxophon`, `saxofón barítono`, `sax baritone`; `english horn`, `english horn solo`, `english horn improvisation`, `english horn multiphonic`, `cor anglais`, `cor-anglais`, `englischhorn`, `corno ingles`; `contrabassoon`, `contra bassoon`, `contrabassoon solo`, `contrebasson`, `kontrafagott`, `contrafagotto`; `Eb clarinet`, `E-flat clarinet`, `e-flat clarinet`, `eb clarinet multiphonic`, `eb clarinet solo performance`; `alto flute solo`, `alto flute improvisation`, `alto flute multiphonic`, `altflöte`, `flauta alto`, `flûte alto`, `flauto alto`; `bass flute solo`, `bass flute improvisation`, `bass flute multiphonic`, `bassflöte`, `flauto basso`, `flauta contralto`; `bassoon multiphonic`, `bassoon extended technique`, `bassoon improvisation`, `bassoon solo performance`.
- Also enumerated **all** CC0 `bass clarinet` results (138 results / 10 pages), all `bass clarinet`-titled long items, all `baritone saxophone` (2), `baritone sax` (3), `english horn` (9), `alto flute` (5), `bass flute` (23) and `eb clarinet` (2) pages.
- **Only new qualifying-timbre find:** `bettywangying — Baritonsaxophone-multitromble-2.aif` (CC0, 26.7 s). Sibling `434676` is CC BY-NC 4.0 → rejected.
- Rejects / known dead ends rechecked: `Maddy4School — Bass Clarinet Notes` (15.72 s) = four isolated 1.3–1.6 s notes with 1.7–2.3 s silences (not a phrase; active fraction 0.41) → reject; `8-Bit-Crush — Bass Clarinet E2` (11.9 s) / `Bass Clarinet Sustained Db2` (5.0 s) are single-note samples/sub-8 s → reject; `PhonosUPF — bass clarinet sequence …` / `glissando` / `vibrato` / `multiphonic` are all explicitly “processed sample(s) remix” → reject (not clean); `PhoenixKing926 — Bass 09 - Orchestral` (54.9 s) is described as a “Giant bass sample made entirely out of distorted orchestral instruments in FL12” → synthesized/multi-source, not solo; `SeryLis — Flute alto.wav` is an alto recorder, not alto flute; `PhonosUPF — flute bass` (51.6 s) is a processed remix → reject; `b.one — ghg.wav` (12.4 s) says “flute and bass mixed together” → two-part mix, not a solo bass flute; `milo — Resonant bass flute and Viole Air Aayer` (55.2 s) is a duet with another instrument/uncertain part → reject; `szegvari` ethno tracks have drums/electronics → reject; `beate_g — piccolo_01.WAV` synthetic etc. (round-1 rejects unchanged). The `Extended Technique` Freesound/IA libraries for clarinet and sax are **not instrument-subtype specific** (metadata says only “Saxophone”/“Clarinet”), so they were not assigned to baritone sax / bass clarinet / Eb clarinet.
- Alternative general web search (site:freesound etc.) found no further CC0 target phrases. Openverse API returned HTTP 429 “throttled” → no usable data.

### Internet Archive (metadata license filter / full-text)
- Ran CC0/PD-filtered title/subject and full-text searches for all eight targets, including variant spellings and known repertoire words (`bassoon solo`, `solo bassoon`, `bass clarinet solo`, `solo bass clarinet`, `english horn solo`, `cor anglais`, `contrabassoon`, `alto flute solo`, `bass flute solo`, `Eb clarinet solo`, plus `bassclarinets`, `bass-clarinet`, `b-sax`, etc.).
- **Racer Sessions series** — downloaded and searched all 226 CC0/PD-Mark items (`title:"Racer Sessions"` + licence filter). Relevant candidates:
  - **`RacerSessions-EvanSmith112512` — CC0 1.0.** Item description: “Evan Smith presented three pieces: 1. ‘Wobble, Squabble, and Squeal’ -- Evan Smith (bari sax)”. `CuratorPresentation01.ogg` = 457.99 s solo baritone sax, 48 kHz stereo, 0 clipped samples, dynamic phrases. The Racer Sessions site calls it “Wobble, Squabble, and Squeal for Solo Baritone Saxophone — A three movement work … contemporary classical saxophone repertoire”. This is a **contemporary original composition (2012)**; despite the item-level CC0 tag on the recording, composition rights are unclear → **NOT added**, consistent with your composition-rights rule. This would otherwise have been the best normal-phrase baritone-sax candidate; follow up with the composer/series for an explicit composition licence if wanted.
  - **`RacerSessions-JonahParzen-Johnson6814` — Public Domain Mark 1.0.** “Jonah performed four original pieces for solo baritone saxophone and effects” (each 4–7 min). Original contemporary pieces + effects; composition rights unclear and electronics included → **NOT added** (worth noting only).
  - `RacerSessions-PatrickKetter112413` — English horn in “By the Waters of Babylon” is with bass + trombone (trio, accompanied) → reject. Other Racer Sessions mentions of bass clarinet/bassoon/Eb clarinet/flutes were in ensemble improvisations (often 3–8 players), never a solo target-instrument item → reject. Automated scan of all 226 descriptions found only the two baritone-sax solo items above.
  - `RacerSessions-DanielWebbon04172016` mentioned bassoon only in ensemble “Improv” groups; `RacerSessions-DanielWebbon…` solo was drums/electronics → reject.
- `RhapsodyForBassoonSolo` (CC0, Alexander Blank, Osborne) = already withheld in round 1 for composition rights; not re-added.
- Extended-technique libraries by Shayne Ragg (Internet Archive, PD Mark): `CorAnglais` (used — flutter tongue excerpt; other files air/speech); `Oboe` (already known; round-1 not used); `Saxophone` (Frank Talbot, PD Mark) has only subtype-unspecified “Saxophone” recordings (could be tenor/alto) → not assigned to baritone; `Clarinet_201711` (Frank Talbot, PD Mark) is not specifically bass clarinet → not assigned; no `Extended Technique` item exists for bassoon, contrabassoon, alto flute, bass flute, or Eb clarinet (searched creator/title/description).
- Full-text CC0/PD search for `"solo bass clarinet"` / `"solo bassoon"` / `"solo contrabassoon"` / `"solo english horn"` / `"solo alto flute"` / `"solo bass flute"` / `"solo Eb clarinet"` returned 0 useful items (some words matched only unrelated ensemble descriptions). Internet Archive hits for `bass clarinet` (28), `bassoon` (221), `baritone sax` (36) with licence filter were reviewed; all relevant ones were ensembles, contemporary compositions, or already-rejected processed Phonos items.
- `PreludForBassClarinetSolo` — CC BY-NC-ND 3.0 → reject. `hr085`/`lph092` etc. = ensemble/compilation items → reject. `JV-25241` etc. (round-1 rejects) not revisited.
- Other IA full-text finds: `meuser-*` bassoon recordings are PD Mark but accompanied (piano etc., not solo); `Stolzel2` is a bassoon-and-piano arrangement (round-1 reject); `JV-*`/`parso-*` items are ensembles, not unaccompanied solos.

### Library of Congress — National Jukebox (pre-1925 / public-domain-recorded historical)
- Searched LOC Jukebox for `bassoon` (14 results), `english horn` (17), `bass clarinet` (24), `alto flute` (5); `contrabassoon`, `eb clarinet`, `e-flat clarinet` → 0 results.
- Fetched and inspected item summaries for the bassoon/English-horn/bass-clarinet/alto-flute hits. All are vocals + orchestra/band, orchestral selections, or explicitly accompanied solos. Example: Victor 18684, **“Andante e rondo” — “Bassoon solo, with orchestra”** (William Gruner, 1920) → not unaccompanied. Other bassoon hits: “Cecile — Band, with bassoon”; “Indiana lullaby — Female vocal duet, with bassoon and orchestra”; “Badinage — Orchestra, with piccolo, bell, violin, and bassoon solos”; etc. None are unaccompanied. LOC rights note: pre-1923 recordings are PD under the Music Modernization Act, but there is no unaccompanied target solo to use. (Many item fetches returned no summary after concurrent requests; the listing above covers the accessible results.)

### DAHR / web searches / other
- Web search found DAHR entry for **New Music Quarterly Recordings 1314 (1937): “Warm-up for english horn alone” / Gregory Tucker (English horn)**. This is an actual unaccompanied English horn 78rpm item, but recorded/published 1937 → under the Music Modernization Act the recording is protected until 2033, and the composition is a 1937 Robert McBride work. **Not PD → reject.** No pre-1929 unaccompanied English-horn recording found.
- Web search found “Music for Unaccompanied Solo Bassoon” discography (IDRS) but no PD/CC0 audio copies.
- Musopen: `musopen.org/search` returned Cloudflare HTTP 403 to curl (no HTML content retrieved); web-index snippets show bassoon/English-horn works mostly with piano, no candidate unaccompanied PD recording verified. No files taken without verification.
- Wikimedia Commons: round-1 category/API work already found no qualifying audio for these ids; Commons Cirrus search was intermittently “too busy”. Not repeated at length (avoid dead end).
- No qualifying source found for `contrabassoon` anywhere: Freesound CC0 0 results; Internet Archive CC0/PD searches 0; LOC 0; no Extended Technique library.

### Bottom line for each of the eight round-2 ids
| id | round-2 result |
|---|---|
| `english_horn` | 1 extended-technique file added (cor anglais flutter-tongue, PD Mark). No conventional melody. |
| `baritone_sax` | 1 extended-technique file added (low growl/multi-tone, CC0). Best normal-phrase lead (Evan Smith) withheld for composition rights. |
| `bassoon` | **ZERO** (Rhapsody withheld round 1; all other hits accompanied/too-short/processed). |
| `contrabassoon` | **ZERO** (no audio found). |
| `bass_clarinet` | **ZERO** (only isolated notes, processed remixes, accompanied/ensemble, non-CC0). |
| `eb_clarinet` | **ZERO** (only single-note/sample results; no solo phrase). |
| `alto_flute` | **ZERO** (only alto-recorder mislabel; no CC0/PD alto-flute phrase). |
| `bass_flute` | **ZERO** (only processed/duet/ensemble/unrelated). |

*End of Round 2 manifest.*

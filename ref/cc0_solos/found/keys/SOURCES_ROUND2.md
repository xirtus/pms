# Round 2 gap-fill — `bandoneon`, `fortepiano`, `pianet_t`

Date: 2026-12-19. Scope: new files only under `ref/cc0_solos/found/keys/`. The 16 Round-1 WAVs are untouched (only a pointer line was added at the top of [SOURCES.md](SOURCES.md)). This pass targeted the three catalog ids that were at zero continuous solo phrase after Round 1, using different strategies: public-domain 78 rpm / DAHR discography evidence, Wikimedia Commons audio categories, IMSLP/Musopen checks, and further Freesound CC0 terms.

## Outcome

| Instrument id | Result | New file | Duration | Format / peak | Licence |
|---|---|---|---|---|---|
| `bandoneon` | **FILLED — 1 accepted** | [bandoneon/maglio_la_sonambula_1912_pd.wav](bandoneon/maglio_la_sonambula_1912_pd.wav) | 40.300000 s | stereo 48 kHz 16-bit WAV, −2.41 dBFS, 0 clips, 7,737,678 B | **Public domain** (not CC0) |
| `fortepiano` | **ZERO** | — | — | — | — |
| `pianet_t` | **ZERO** | — | — | — | — |

Keys folder totals after Round 2: **17 WAVs — 16 CC0 1.0 + 1 Public Domain**. All 17 validate as 48,000 Hz, 16-bit PCM (`pcm_s16le`), peak ≤ −0.5 dBFS, 0 clipped samples.

---

## 1. `bandoneon` — [bandoneon/maglio_la_sonambula_1912_pd.wav](bandoneon/maglio_la_sonambula_1912_pd.wav)

- **Instrument id:** `bandoneon`
- **Style / era:** Tango (Guardia Vieja) · solo bandoneón · acoustic 78 rpm recording
- **Title / matrix:** **“La sonámbula”** (tango) — Columbia matrix **57173**, issued Columbia **T658**; recorded **1912**, Buenos Aires, Casa Tagini; 10-in., marketing genre Spanish (Argentina)
- **Performer:** **Juan Maglio (“Pacho”) — bandoneón solo**
- **Composer:** Pascual Cardarópoli (DAHR lists him as composer; Commons description says he died in 1929 while the `PD-old-auto-expired` template gives deathyear 1934 — in either case the 1912 composition is long out of copyright)
- **Solo evidence:** DAHR matrix page: “**Description: Bandoneón solo**”, “Juan Maglio (instrumentalist : bandoneón)”, “Pascual Cardaropoli (composer)”. DAHR is the Discography of American Historical Recordings, University of California Santa Barbara. Spanish Wikipedia (Guardia Vieja) calls it the first bandoneón solo recording: “Juan Maglio (Pacho) fue el primero en grabar un solo de bandoneón en 1912 interpretando el tango ‘La sonámbula’.”
- **Source page:** https://commons.wikimedia.org/wiki/File:Juan_Maglio_Pacho_-_La_son%C3%A1mbula.ogg
- **Direct download URL:** https://upload.wikimedia.org/wikipedia/commons/9/9e/Juan_Maglio_Pacho_-_La_son%C3%A1mbula.ogg
- **DAHR evidence pages:** https://adp.library.ucsb.edu/index.php/matrix/detail/2000087688/57173-La_sonambula_ · https://adp.library.ucsb.edu/index.php/mastertalent/detail/307041/Cardaropoli_Pascual · https://adp.library.ucsb.edu/index.php/mastertalent/detail/108610/Maglio_Juan
- **Licence / evidence (Commons API `extmetadata` + page wikitext):**
  - `LicenseShortName` = **“Public domain”**; page licence templates for the recording: **`{{PD-US-record-expired}}`** (“published before January 1, 1926” → public domain in the United States under 17 U.S.C. §1401) and **`{{PD-AR-Music}}`** (Argentina: published before January 1, 1956, Law 11.723 arts. 5/5bis);
  - musical composition: **`{{PD-old-auto-expired|deathyear=1934}}`** — author died 1934 (page Author field says 1929), published before January 1, 1931 → PD in the US and in its country of origin; lyrics also PD-old;
  - page record: “Record in 1912”, Source = “Columbia Record T 658, 1912”, date 31 December 1912.
  - So **both the recording and the composition are public domain**; this is **not** CC0 — it is a genuine Public Domain historical recording.
- **Original format / duration:** Ogg Vorbis, 44,100 Hz, stereo (mono-era transfer), 186.850975 s, 2,636,743 B, 113 kbps; uploaded 2015 by Commons user Roblespepe. Source file SHA-256 `840a7ab2d005521844e5b989762bfe465d9d3a3d94a8422c20ddfb6a5e22d26f`.
- **Conversion / trim (final delivered command):**
  `ffmpeg -y -v error -i maglio_la_sonambula.ogg -ss 10.60 -t 40.30 -af "afade=t=in:st=0:d=0.03,afade=t=out:st=40.10:d=0.20" -map_metadata -1 -ar 48000 -c:a pcm_s16le maglio_la_sonambula_1912_pd.wav`
- **Excerpt rationale:** the full side runs 186.85 s. Fine RMS envelope (0.25 s windows) shows the 1.05 s lead-in and phrase-end dips at 10.25 s (−37 dBFS), 50.25–51.00 s (−31…−35 dBFS), 64.25 s, 135.25 s, 148.5 s. The delivered excerpt is **10.60–50.90 s** of the source: it starts just after the 10.25 s breath and ends inside the 50.25–51.00 s dip, before the next attack at ≈51.25 s. 30 ms fade-in / 200 ms fade-out only; one excerpt of the performance; no other edits and **no gain**.
- **Final audio properties:** 40.300000 s (1,934,400 frames), 48,000 Hz, stereo, PCM 16-bit WAV (`pcm_s16le`), peak **−2.41 dBFS**, RMS −20.53 dBFS, clipped samples **0**, 7,737,678 B.
- **Final SHA-256:** `0a42f70f8ef908201dc4fd2110c68532cf5f8f2e06e689451fe58a419c55c3d0`
- **Quality notes / limitations:** 1912 acoustic-era 78 rpm transfer: audible surface noise and limited acoustic bandwidth (measured mean level above 3 kHz = −41.5 dB, above 5 kHz = −49.0 dB, versus overall mean ≈ −19 dB); quiet gaps sit around −31 to −37 dBFS RMS. It is a historic solo performance, not a modern clean studio recording; no clipping. Delivered channel layout follows the public file (stereo, mono-era transfer). The only public copy found is the 113 kbps Ogg Vorbis; no lossless or higher-bitrate transfer located. Excerpt only (40.3 s of a 186.85 s side). I could not audition by ear; “solo” rests on the DAHR description and the one-instrument metadata plus the continuous single-line waveform.

---

## Targets still at ZERO

### `fortepiano` — ZERO

Round-2 searches:
- **Freesound, CC0 filter:** `fortepiano sonata`, `period piano`, `hammerklavier`, `historical piano` (plus Round-1 `fortepiano`) → no solo fortepiano phrase. `period piano` / `historical piano` results were unrelated free-text hits.
- **Wikimedia Commons:** `Category:Fortepiano` → its only music subcategory, [Category:Fortepiano music](https://commons.wikimedia.org/wiki/Category:Fortepiano_music), has 10 audio files and **all are songs/chamber works** (voice, clarinet, fortepiano: e.g. *Schubert – Der Hirt auf dem Felsen*, *G. Meyerbeer – Hirtenlied*, *L. Spohr – Sei still mein Herz / Wiegenlied*, *P. Gaveaux – Polacca*; one *Schubert D.965 Intro for clarinet & fortepiano – McColl & Levine*) → none is solo fortepiano. Round-1 Commons file search `fortepiano` found no CC0/PD audio.
- **Internet Archive:** advanced search `fortepiano` + `mediatype:audio` + CC0/PD licence filter → only the already-rejected *Ludovico Giustini – Sonata in A Major No. 8 for Fortepiano* (item-level CC0; description says compiled from “12 inch Black Vinyl Discs and 10 inch black Shellac Discs … Pre-1972”, performers/dates not stated → recording rights unverifiable; also vinyl noise). A general `fortepiano` audio search (90 items) found other period-instrument titles (e.g. Mozart sonatas for fortepiano & violin, Devienne bassoon & fortepiano, Clementi) but either **no CC0/PD licence field** or they are chamber works. `BeethovenPianoSonataNo.29` (licence CC public domain) is Artur Schnabel’s 1935 **modern piano** recording — not fortepiano. **Free Music Archive on IA:** one fortepiano hit (`Voice, Clarinet, Fortepiano`) with no CC0 licence.
- **IMSLP:** a Robert Hill “fortepiano” performer credit appears on the BWV 971 page, but IMSLP served a bot-check/captcha page, so the recording licence could not be verified and it was not used (no bypass).
- **Musopen:** its “period” browsing facet is a music-history period, not a period-instrument filter; no solo fortepiano CC0 recording was identified.
- **Web search:** searches for CC0/PD fortepiano recordings surfaced only the above items and unrelated modern-piano results.

**Result: zero qualifying files. No new file written for `fortepiano`.**

### `pianet_t` — ZERO

Round-2 searches:
- **Freesound, CC0 filter:** `pianet`, `pianet t`, `hohner pianet`, `electra piano`, `hohner`, `reed piano` → the only Pianet sound is Freesound **465915 “001-Pianet T A1.wav”** (15.52 s, CC0, uploader tarane468, description “Similar to Fender Rhodes, but less harmonics”). Checked by download: a **single decaying A1 note** (RMS falls monotonically −11 → −80 dBFS over 15.5 s, 6.75 s trailing silence, 0.14 MB mono 74 kbps preview) — **not a musical phrase**, so rejected. `hohner` hits were mostly harmonicas; no other Pianet phrase.
- **Wikimedia Commons:** `Category:Pianets` contains only instrument photos; no CC0/PD Pianet audio was found by search.
- **Internet Archive / Free Music Archive:** Free Music Archive item “Afraid to Go to Sleep” (tagged pianet) is CC BY-NC-ND → not eligible. No CC0/PD Pianet T solo recording found on IA.
- **Web:** Hohner Pianet T demos found were commercial/sample-library or unlicensed; none CC0/PD.

**Result: zero qualifying files. No new file written for `pianet_t`.**

---

## Other Round-2 items reviewed and rejected (bandoneon / historical)

- **Juan Maglio – “La gaucha Manuela” (1912)**, Commons PD: DAHR lists the performing group as a quartet — Maglio (bandoneón), Luciano Ríos (guitar), José “Pepino” Bonano (violin), Carlos “Hernani” Macchi (flute) → **not solo**, rejected.
- **Juan Maglio – “La morocha”** (Columbia 57172, 1912), DAHR description **“Bandoneón solo”** — no public audio file located on Commons/IA in this pass; not used.
- **Carlos Marcucci – “Aires españoles”** (Victor BAVE-44544, 1929), DAHR description **“Bandoneón solo”** — DAHR marks recordings available for online listening, but the matrix page was not retrievable for download (CloudFront 403) and no public file copy was found; not used.
- **Cazazza Dan – *Sailin’ Tuns!*** (IA, 17 short pieces for microtonal solo bandoneón) — **CC BY-SA 3.0**, not CC0/PD → rejected.
- **Ettore Petrolini “Gastone” (versione strumentale per bandoneon)** and **“Pay Me My Money Down”** (Commons PD-self) — realized on Musyng Kite / other SoundFonts, bandoneon + accompaniment & other instruments → not real solo performance, rejected.
- **“Bandoneón.ogg”** (Commons) — CC BY-SA 3.0; **Fundación Joaquín Díaz – ATO 00593 02** — CC BY-SA 3.0 → rejected.
- **San Telmo market, Buenos Aires** (Freesound 90033, CC0) — street ambience with piano + bandoneon + crowd → not clean solo, rejected (Round 1).

## Round-2 search scope summary

- **Wikimedia Commons categories:** *Audio files of tango music* (13 files), *Guardia Vieja Tangos* (20), *Juan Maglio* category (7 files incl. photos), *Fortepiano* → *Fortepiano music* (10), MediaSearch “bandoneon” audio (14)
- **DAHR / UCSB:** matrix 57173, composer/talent pages, “Bandoneón solo” search
- **Internet Archive advanced search:** `fortepiano`, `hammerklavier`, `period piano`, `historical piano`, `square piano` (+licence filters), `fortepiano AND mediatype:audio` (90 items), FMA collection queries, `BeethovenPianoSonataNo.29`
- **Freesound CC0:** `fortepiano sonata`, `period piano`, `hammerklavier`, `historical piano`, `electra piano`, `hohner`, `reed piano`, plus Round-1 `pianet`/`pianet t`/`hohner pianet`/`fortepiano`
- **IMSLP** (bot-check only — not accessed), **Musopen**, **Spanish Wikipedia / Guardia Vieja** context, general web searches

**Round-2 accepted: 1 file (bandoneon, Public Domain). Zero results: fortepiano, pianet_t.**

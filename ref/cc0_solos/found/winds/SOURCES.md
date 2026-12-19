# Winds — verified CC0 / public-domain solo phrase references

> **Round 2 addendum (2026-12-19):** two extended-technique files were added for `english_horn` and `baritone_sax`; conventional melodic phrase gaps remain for those two and all files remain at zero for bassoon, contrabassoon, bass clarinet, Eb clarinet, alto flute and bass flute. See [ROUND2_SOURCES.md](ROUND2_SOURCES.md). Round-1 content below is unchanged except that the bassoon rights-risk candidate was withheld.

Collected 2026-12-19 for the PMS wind-instrument phrase-reference gap. All new files live only under `ref/cc0_solos/found/winds/`. No existing files were changed, and no git staging/commit was done.

**Round 1 result: 24 committed files.** 22 are from individual pages explicitly marked CC0 1.0 Universal (Freesound sound pages or Internet Archive `licenseurl`); 2 are public-domain recordings (U.S. Air Force Bands item and Sarah Searles’ Piccolo Demo, both with Internet Archive CC public-domain-dedication metadata). No CC-BY, CC-BY-SA, CC-BY-NC, or unclear-license audio is included. A 25th candidate — Alexander Blank's performance of Willson Osborne's *Rhapsody for Bassoon* — was withheld by the root reviewer because the 1952 composition (published 1958) may still be protected even though the recording was tagged CC0. Round-1 zero committed recordings for: `bassoon`, `english_horn`, `contrabassoon`, `baritone_sax`, `bass_clarinet`, `eb_clarinet`, `alto_flute`, `bass_flute` (search log and rejects below; round 2 adds extended-technique-only English horn and baritone sax references).

## Method and validation

- **License gate first.** Every Freesound candidate was searched with the CC0 filter, then its individual sound page was fetched and its license label/URL checked (the detail pages read “Creative Commons 0” linking to `http://creativecommons.org/publicdomain/zero/1.0/`). Internet Archive items were checked through `https://archive.org/metadata/<identifier>` (`licenseurl` field plus item description); Wikimedia Commons candidates were checked through `imageinfo`/page licenses (rejected unless public domain/CC0). No candidate was accepted from a search filter alone.
- **Source audio.** For Freesound, the publicly accessible **HQ MP3 preview** (`cdn.freesound.org/previews/...-hq.mp3`) was used because the original upload/download needs a Freesound account. This is documented per entry and is the main lossy limitation. Internet Archive items used the archive’s original Ogg Vorbis file. All are real-player recordings per source descriptions/tags; no synthetic/AI or software-created audio was accepted. Where a source was ambiguous about live vs. sampled origin, that is stated in the entry.
- **Solo/unaccompanied check.** Every included source description/tags were reviewed; only single-instrument performances (or solo pieces explicitly described as such) were kept. Instrument-level descriptions, Freesound tags, 0-clip checks, silence/envelope profiles and RMS/peak measurements were used as a tool-assisted sanity check. No human listening audition was performed in this run; descriptions are the authority for performer/instrument claims. Reverb/room/field ambience is noted where present.
- **Processing.** Final files are 48,000 Hz, 16-bit PCM (`pcm_s16le`), original channel layout kept, mono stays mono, stereo stays stereo. Only leading/trailing silence or a continuous excerpt was trimmed; fades (≤0.45 s) are documented. No time-stretch, pitch-shift, EQ, denoising, synthesis or concatenation. A single gain reduction was applied only where the measured peak/decoded clipping required it (documented per entry); otherwise source level is preserved.
- **Validation.** Each file was checked with `ffprobe` and Python `wave`: codec `pcm_s16le`, 48,000 Hz, 16-bit, channel count, duration, frame count, non-empty, file size ≤15 MiB, peak dBFS, clipped-sample count = 0, SHA-256. All 24 committed files pass: duration 8.25–56.30 s, peak −0.55 to −12.20 dBFS, 0 clipped samples, 0 duplicate SHA-256 digests. Total 107.72 MiB.

## Inventory (all links are relative)

| # | Instrument id | Local file | Style | Duration (s) | Ch | Peak (dBFS) | Size (bytes) | License |
|---|---|---|---|---:|---:|---:|---:|---|
| 1 | `oboe` | [oboe/bevibeldesign_poignant_oboe_cc0.wav](oboe/bevibeldesign_poignant_oboe_cc0.wav) | Contemporary / wistful short solo phrase | 8.250 | 1 | -0.89 | 792,078 | CC0 1.0 |
| 2 | `oboe` | [oboe/piermic_oboe_slow_improvisation_cc0.wav](oboe/piermic_oboe_slow_improvisation_cc0.wav) | Contemporary / slow improvised solo melody | 26.500 | 2 | -2.56 | 5,088,078 | CC0 1.0 |
| 4 | `soprano_sax` | [soprano_sax/fmiramar_felipe_romagna_soprano_sax_multiphonics_cc0.wav](soprano_sax/fmiramar_felipe_romagna_soprano_sax_multiphonics_cc0.wav) | Contemporary extended technique — soprano sax multiphonic sequence | 23.800 | 2 | -1.21 | 4,569,678 | CC0 1.0 |
| 5 | `soprano_sax` | [soprano_sax/uauaua_soprano_sax_multiphonic_083_cc0.wav](soprano_sax/uauaua_soprano_sax_multiphonic_083_cc0.wav) | Contemporary extended technique — single soprano-sax multiphonic (file 083) | 8.272 | 2 | -7.88 | 1,588,298 | CC0 1.0 |
| 6 | `soprano_sax` | [soprano_sax/zinzan_101_soprano_sax_fiddling_excerpt_cc0.wav](soprano_sax/zinzan_101_soprano_sax_fiddling_excerpt_cc0.wav) | Jazz / bluesy improvised solo (close-mic sax noodling) | 30.700 | 2 | -1.07 | 5,894,478 | CC0 1.0 |
| 7 | `piccolo` | [piccolo/sarah_searles_piccolo_demo_pd.wav](piccolo/sarah_searles_piccolo_demo_pd.wav) | Classical/educational solo piccolo demonstration | 18.136 | 2 | -1.43 | 3,482,110 | Public Domain |
| 8 | `variflute` | [variflute/panflutist_minuet_in_g_c_flute_cc0.wav](variflute/panflutist_minuet_in_g_c_flute_cc0.wav) | Baroque/classical tune — Minuet in G, played on C flute (serves as VariFlute/flute-family reference) | 27.300 | 1 | -1.43 | 2,620,878 | CC0 1.0 |
| 9 | `flute` | [flute/jaava73_unprocessed_flute_playing_cc0.wav](flute/jaava73_unprocessed_flute_playing_cc0.wav) | Unprocessed solo flute playing / practice (extra style diversity) | 54.026 | 2 | -1.23 | 10,373,146 | CC0 1.0 |
| 10 | `shakuhachi` | [shakuhachi/iburozan_iwashimizu_honkyoku_excerpt_cc0.wav](shakuhachi/iburozan_iwashimizu_honkyoku_excerpt_cc0.wav) | Japanese traditional — Tozan-ryū honkyoku solo shakuhachi (excerpt) | 42.800 | 2 | -8.63 | 8,217,678 | CC0 1.0 |
| 11 | `pan_flute` | [pan_flute/j008b_panflute_melody_cc0.wav](pan_flute/j008b_panflute_melody_cc0.wav) | World / pan-flute melody | 30.700 | 2 | -5.33 | 5,894,418 | CC0 1.0 |
| 12 | `pan_flute` | [pan_flute/minitauross_panflute_loop_cc0.wav](pan_flute/minitauross_panflute_loop_cc0.wav) | World / simple pan-flute loop | 45.036 | 2 | -0.85 | 8,647,026 | CC0 1.0 |
| 13 | `erhu` | [erhu/hybridkin_chen_erhu_jam_excerpt_cc0.wav](erhu/hybridkin_chen_erhu_jam_excerpt_cc0.wav) | Chinese traditional / erhu jam (excerpt) | 44.800 | 2 | -6.41 | 8,601,678 | CC0 1.0 |
| 14 | `erhu` | [erhu/irzirgpznj_erhu_practice_sample_cc0.wav](erhu/irzirgpznj_erhu_practice_sample_cc0.wav) | Chinese traditional / erhu practice improvisation | 33.222 | 2 | -3.60 | 6,378,694 | CC0 1.0 |
| 15 | `bagpipes` | [bagpipes/air_force_bands_amazing_grace_bagpipes_pd.wav](bagpipes/air_force_bands_amazing_grace_bagpipes_pd.wav) | Traditional Scottish / ceremonial Amazing Grace solo bagpipe | 56.300 | 2 | -11.05 | 10,809,678 | Public Domain |
| 16 | `bagpipes` | [bagpipes/chalicewell_scottish_bagpiper_field_cc0.wav](bagpipes/chalicewell_scottish_bagpiper_field_cc0.wav) | Scottish field recording — solo bagpiper | 33.813 | 1 | -1.27 | 3,246,158 | CC0 1.0 |
| 17 | `bagpipes` | [bagpipes/urkki69_soldier_bagpipe_edinburgh_cc0.wav](bagpipes/urkki69_soldier_bagpipe_edinburgh_cc0.wav) | Scottish street/field recording — solo bagpiper | 16.393 | 2 | -0.95 | 3,147,518 | CC0 1.0 |
| 18 | `didgeridoo` | [didgeridoo/dethrok_eucalyptus_didgeridoo_cc0.wav](didgeridoo/dethrok_eucalyptus_didgeridoo_cc0.wav) | Solo eucalyptus didgeridoo drone (small-room condenser recording) | 20.637 | 2 | -0.69 | 3,962,334 | CC0 1.0 |
| 19 | `didgeridoo` | [didgeridoo/jandre160108_wooden_didgeridoo_drone_cc0.wav](didgeridoo/jandre160108_wooden_didgeridoo_drone_cc0.wav) | Solo wooden didgeridoo — single drone | 10.276 | 2 | -0.55 | 1,973,130 | CC0 1.0 |
| 20 | `didgeridoo` | [didgeridoo/jordir_close_mic_didgeridoo_cc0.wav](didgeridoo/jordir_close_mic_didgeridoo_cc0.wav) | Close-mic solo didgeridoo — long phrase | 41.988 | 1 | -12.20 | 4,030,932 | CC0 1.0 |
| 21 | `didgeridoo` | [didgeridoo/naschkatze1210_didgeridoo_cc0.wav](didgeridoo/naschkatze1210_didgeridoo_cc0.wav) | Solo didgeridoo recording | 16.430 | 2 | -0.89 | 3,154,630 | CC0 1.0 |
| 22 | `didgeridoo` | [didgeridoo/robo9418_didgeridoo_long_drone_cc0.wav](didgeridoo/robo9418_didgeridoo_long_drone_cc0.wav) | Solo didgeridoo — long drone | 9.120 | 2 | -9.17 | 1,751,066 | CC0 1.0 |
| 23 | `didgeridoo` | [didgeridoo/visionari1_mossman_gorge_didgeridoo_cc0.wav](didgeridoo/visionari1_mossman_gorge_didgeridoo_cc0.wav) | Traditional Aboriginal didgeridoo — field recording (Mossman Gorge guide) | 15.650 | 1 | -0.91 | 1,502,502 | CC0 1.0 |
| 24 | `mago_didgeridoo` | [mago_didgeridoo/jappe_hallunken_didgeridoo_1_cc0.wav](mago_didgeridoo/jappe_hallunken_didgeridoo_1_cc0.wav) | Solo didgeridoo phrasing — assigned as mago_didgeridoo engine-variant reference | 12.595 | 2 | -0.76 | 2,418,406 | CC0 1.0 |
| 25 | `acid_didgeridoo` | [acid_didgeridoo/jappe_hallunken_didgeridoo_2_cc0.wav](acid_didgeridoo/jappe_hallunken_didgeridoo_2_cc0.wav) | Solo didgeridoo phrasing — assigned as acid_didgeridoo engine-variant reference | 25.035 | 2 | -0.71 | 4,806,870 | CC0 1.0 |

## Detailed provenance

### 1. `oboe` — [oboe/bevibeldesign_poignant_oboe_cc0.wav](oboe/bevibeldesign_poignant_oboe_cc0.wav)

- **Style:** Contemporary / wistful short solo phrase
- **Title:** Poignant Oboe
- **Performer / uploader:** Megan Dvorak (oboe; credited in upload description); uploaded by bevibeldesign
- **Source page:** https://freesound.org/people/bevibeldesign/sounds/350426/
- **Direct download URL:** https://cdn.freesound.org/previews/350/350426_4557960-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 48 kHz mono, 8.893 s, 194,304 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0.0 -t 8.25 -i fs350426.mp3 -vn -af "afade=t=out:st=7.6:d=0.45" -ar 48000 -c:a pcm_s16le oboe/bevibeldesign_poignant_oboe_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 1 channel(s), 8.250000 s, 396,000 frames, 792,078 bytes, peak -0.89 dBFS, RMS -17.29 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.92.
- **Final SHA-256:** `77e155443622d95b8a58e2318e923638f774b172de57eea2eda76323d08f20fb`
- **Quality notes / limitations:** Only 8.25 s after trim (the source is 8.89 s), so it is at the short end; active audio runs to about 7.65 s and a short fade covers the tail. Description says “A wistful oboe. Thanks to Megan Dvorak for playing the oboe.” No accompaniment mentioned. Mono, close enough to hear the reedy oboe line clearly; no obvious clipping in the source.

### 2. `oboe` — [oboe/piermic_oboe_slow_improvisation_cc0.wav](oboe/piermic_oboe_slow_improvisation_cc0.wav)

- **Style:** Contemporary / slow improvised solo melody
- **Title:** Oboe slow improvisation.wav
- **Performer / uploader:** piermic (Freesound uploader; self-recorded Marigaux oboe, Tascam DR-05, Rome, 2015-09-01)
- **Source page:** https://freesound.org/people/piermic/sounds/323041/
- **Direct download URL:** https://cdn.freesound.org/previews/323/323041_3874114-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 30.000 s, 686,281 bytes. Original upload was not fetched (Freesound download requires login).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0.65 -t 26.5 -i fs323041.mp3 -vn -af "afade=t=out:st=26.15:d=0.35" -ar 48000 -c:a pcm_s16le oboe/piermic_oboe_slow_improvisation_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 26.500000 s, 1,272,000 frames, 5,088,078 bytes, peak -2.56 dBFS, RMS -17.42 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.94.
- **Final SHA-256:** `1018a54b624ba9c52f9cfba63147c9420886e1275e798bc5a6c504ba7c84cfac`
- **Quality notes / limitations:** Solo oboe throughout (performer’s description); slow, breathing, melodic improvisation with warm room/reverb. Uploader explicitly says “a bit of reverb with Logic Pro X” was added. Trimmed 0.65–27.15 s of the 30 s source to remove leading/trailing dead air; one short internal breath pause remains. Lossy HQ MP3 preview is the source, so not lossless; no accompaniment reported by uploader or tags.

### 3. `bassoon` — WITHHELD (composition-rights review)

Alexander Blank's performance of Willson Osborne's *Rhapsody for Bassoon* was tagged CC0 as a recording on the Internet Archive, but the work was composed in 1952 and published in 1958. A CC0 tag on a performance does not clear the composition, so the audio and its SHA-256 were removed from the committed collection. Bassoon remains a coverage gap. Search leads and rejected alternatives are listed under “Searched but not filled”.

### 4. `soprano_sax` — [soprano_sax/fmiramar_felipe_romagna_soprano_sax_multiphonics_cc0.wav](soprano_sax/fmiramar_felipe_romagna_soprano_sax_multiphonics_cc0.wav)

- **Style:** Contemporary extended technique — soprano sax multiphonic sequence
- **Title:** sop_multiphonics 5-140101-001902
- **Performer / uploader:** Felipe Romagna (soprano saxophone; credited in upload description)
- **Source page:** https://freesound.org/people/fmiramar_/sounds/879676/
- **Direct download URL:** https://cdn.freesound.org/previews/879/879676_7576250-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 25.110 s, 569,327 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0.45 -t 23.8 -i fs879676.mp3 -vn -af "afade=t=out:st=23.5:d=0.3" -ar 48000 -c:a pcm_s16le soprano_sax/fmiramar_felipe_romagna_soprano_sax_multiphonics_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 23.800000 s, 1,142,400 frames, 4,569,678 bytes, peak -1.21 dBFS, RMS -17.28 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.93.
- **Final SHA-256:** `26798164d262d880f56692f82283e9592daad753b7b12d3d2216874c70db0739`
- **Quality notes / limitations:** Extended-technique reference rather than a conventional melody: a sequence of sustained soprano-sax multiphonics separated by breath gaps. Solo performance, no accompaniment reported. Uploaded by Felipe Romagna as part of a multiphonics set. Trimmed leading/trailing silence; one quiet gap remains inside. Useful for noisy/multiphonic behaviour, not for normal melodic phrasing.

### 5. `soprano_sax` — [soprano_sax/uauaua_soprano_sax_multiphonic_083_cc0.wav](soprano_sax/uauaua_soprano_sax_multiphonic_083_cc0.wav)

- **Style:** Contemporary extended technique — single soprano-sax multiphonic (file 083)
- **Title:** 083.wav
- **Performer / uploader:** uauaua (Freesound uploader; Yanagisawa soprano sax, Selmer S80 B* mouthpiece, Marca 1½ reed)
- **Source page:** https://freesound.org/people/uauaua/sounds/14348/
- **Direct download URL:** https://cdn.freesound.org/previews/14/14348_37253-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 8.272 s, 189,665 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs14348.mp3 -vn -ar 48000 -c:a pcm_s16le soprano_sax/uauaua_soprano_sax_multiphonic_083_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 8.271979 s, 397,055 frames, 1,588,298 bytes, peak -7.88 dBFS, RMS -18.82 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 1.00.
- **Final SHA-256:** `db3ff8b5e60c9db935b7b7d87af8dd091e4d11d9c657598302dbf846b293c2de`
- **Quality notes / limitations:** A single sustained/held extended-technique multiphonic (file number maps to the fingering table in Daniel Kientzy, *Les sons multiples aux saxophones*); not a melodic phrase. Coincident-cardioid stereo recording; dry and close. Source duration 8.272 s is just over the 8 s minimum; no trim, no gain needed (peak −7.88 dBFS after conversion).

### 6. `soprano_sax` — [soprano_sax/zinzan_101_soprano_sax_fiddling_excerpt_cc0.wav](soprano_sax/zinzan_101_soprano_sax_fiddling_excerpt_cc0.wav)

- **Style:** Jazz / bluesy improvised solo (close-mic sax noodling)
- **Title:** fiddling sop 1.aif
- **Performer / uploader:** An unnamed saxophonist friend of uploader zinzan_101 (SM57, about 3 inches from the bell)
- **Source page:** https://freesound.org/people/zinzan_101/sounds/91779/
- **Direct download URL:** https://cdn.freesound.org/previews/91/91779_1491361-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 49.055 s, 874,658 bytes. Original upload was .aif and was not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 15.0 -t 30.7 -i fs91779.mp3 -vn -af "volume=-1.0dB,afade=t=out:st=30.4:d=0.3" -ar 48000 -c:a pcm_s16le soprano_sax/zinzan_101_soprano_sax_fiddling_excerpt_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 30.700000 s, 1,473,600 frames, 5,894,478 bytes, peak -1.07 dBFS, RMS -13.35 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.98.
- **Final SHA-256:** `37904efcb5ac2719ba5a2ff618058e8c3237c283db22fd6541bdadd7faeb2ac4`
- **Quality notes / limitations:** Excerpt from 15.0–45.7 s that contains several fluid solo phrases and no audible backing; uploader describes it as his sax-player friend “fiddling”. The first 15 s of the source are hot/clipped (the whole source decodes to 0.00 dBFS with 572 clipped samples); this excerpt had 0 clipped samples and only needed a −1.0 dB gain to keep its peak below −0.5 dBFS. Close, dry SM57 feel; slight source-MP3 loss, performer unnamed.

### 7. `piccolo` — [piccolo/sarah_searles_piccolo_demo_pd.wav](piccolo/sarah_searles_piccolo_demo_pd.wav)

- **Style:** Classical/educational solo piccolo demonstration
- **Title:** Piccolo Demo
- **Performer / uploader:** Sarah Searles (piccolo)
- **Source page:** https://archive.org/details/PiccoloDemo
- **Direct download URL:** https://archive.org/download/PiccoloDemo/PiccoloDemo.ogg
- **License / evidence (retrieved 2026-12-19):** Internet Archive item metadata (`https://archive.org/metadata/PiccoloDemo`), retrieved 2026-12-19: `licenseurl` = `http://creativecommons.org/licenses/publicdomain/` (legacy Creative Commons Public Domain Dedication); item creator Sarah Searles.
- **Original download:** Ogg Vorbis, 44.1 kHz stereo, 20.898 s, 244,189 bytes (Internet Archive original).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 1.0 -t 18.15 -i ia_piccolo.ogg -vn -af "volume=-3.0dB,afade=t=out:st=17.85:d=0.3" -ar 48000 -c:a pcm_s16le piccolo/sarah_searles_piccolo_demo_pd.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 18.135583 s, 870,508 frames, 3,482,110 bytes, peak -1.43 dBFS, RMS -15.06 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.96.
- **Final SHA-256:** `1d4182df947f1eab3d4b431b76621a7714eb0a8581df9af3a15a9879126d214a`
- **Quality notes / limitations:** LOW-HEADROOM SOURCE: the original decodes to 0.00 dBFS with 2,570 clipped samples (overload baked into the source). After trimming and −3.0 dB gain the final has peak −1.43 dBFS and 0 clipped samples, but some source clipping distortion may remain audible. Uploader description: “Video of me playing piccolo to demonstrate how an audio clip could be used for educational purposes.” Solo piccolo; no accompaniment described. Trimmed to about 18.14 s (input-side seek produced 18.136 s). Treat as a usable but not pristine piccolo reference.

### 8. `variflute` — [variflute/panflutist_minuet_in_g_c_flute_cc0.wav](variflute/panflutist_minuet_in_g_c_flute_cc0.wav)

- **Style:** Baroque/classical tune — Minuet in G, played on C flute (serves as VariFlute/flute-family reference)
- **Title:** Minuet in G on flute
- **Performer / uploader:** PanFlutist (Freesound uploader; C flute)
- **Source page:** https://freesound.org/people/PanFlutist/sounds/735046/
- **Direct download URL:** https://cdn.freesound.org/previews/735/735046_12501326-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 48 kHz mono, 31.789 s, 721,392 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 2.6 -t 27.3 -i fs735046.mp3 -vn -af "volume=-1.5dB,afade=t=out:st=27.0:d=0.3" -ar 48000 -c:a pcm_s16le variflute/panflutist_minuet_in_g_c_flute_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 1 channel(s), 27.300000 s, 1,310,400 frames, 2,620,878 bytes, peak -1.43 dBFS, RMS -8.68 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.92.
- **Final SHA-256:** `4e55f971296287ca825911300232e52d454069093222f176ae373a66d3c6bcd1`
- **Quality notes / limitations:** This is a real C flute, not a physical VariFlute: assigned to the `variflute` catalog slot only as a flute-family melody reference. Uploader calls the tune “Minuet in G by J.S. Bach”; the familiar G-major Minuet is commonly attributed to Christian Petzold. Trimmed about 2.6 s of room/silence from the front and the trailing silence; −1.5 dB applied because the source peaks at 0.00 dBFS with 2 clipped samples; final peak −1.43 dBFS, 0 clips. Mono, solo, no accompaniment.

### 9. `flute` — [flute/jaava73_unprocessed_flute_playing_cc0.wav](flute/jaava73_unprocessed_flute_playing_cc0.wav)

- **Style:** Unprocessed solo flute playing / practice (extra style diversity)
- **Title:** flute_01.wav
- **Performer / uploader:** jaava73 (Freesound uploader)
- **Source page:** https://freesound.org/people/jaava73/sounds/119157/
- **Direct download URL:** https://cdn.freesound.org/previews/119/119157_359482-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 54.026 s, 1,230,485 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs119157.mp3 -vn -ar 48000 -c:a pcm_s16le flute/jaava73_unprocessed_flute_playing_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 54.026396 s, 2,593,267 frames, 10,373,146 bytes, peak -1.23 dBFS, RMS -18.08 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.96.
- **Final SHA-256:** `a2a4107b6d3b70cbd8eee105d6bb0fdfb1723fbfe1bcc109f126f5be051c8b25`
- **Quality notes / limitations:** Extra clean solo-flute example alongside the existing flute references. Description: “some flute playing, no eq, delay or reverb. Add fx, edit and loop!” Full 54.0 s converted without trim or gain. Natural room sound and breath pauses remain; solo flute, no accompaniment. Uploader calls the recording raw/unprocessed.

### 10. `shakuhachi` — [shakuhachi/iburozan_iwashimizu_honkyoku_excerpt_cc0.wav](shakuhachi/iburozan_iwashimizu_honkyoku_excerpt_cc0.wav)

- **Style:** Japanese traditional — Tozan-ryū honkyoku solo shakuhachi (excerpt)
- **Title:** Iwashimizu (Tozan Ryu Honkyoku)
- **Performer / uploader:** Iburozan (shakuhachi), recorded 2010-11-23
- **Source page:** https://archive.org/details/Iwashimizu
- **Direct download URL:** https://archive.org/download/Iwashimizu/Iwashimizu_Nov2010.ogg
- **License / evidence (retrieved 2026-12-19):** Internet Archive item metadata (`https://archive.org/metadata/Iwashimizu`), retrieved 2026-12-19: `licenseurl` = `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal). Description: “Tozan Ryu Honkyoku, performed by Iburozan on November 23rd. 2010”.
- **Original download:** Ogg Vorbis, 44.1 kHz stereo, 363.416 s, 3,866,252 bytes (Internet Archive original).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 46.7 -t 42.8 -i ia_iwashimizu.ogg -vn -af "afade=t=out:st=42.5:d=0.3" -ar 48000 -c:a pcm_s16le shakuhachi/iburozan_iwashimizu_honkyoku_excerpt_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 42.800000 s, 2,054,400 frames, 8,217,678 bytes, peak -8.63 dBFS, RMS -22.16 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.91.
- **Final SHA-256:** `23ee7531b2b67b6626776fe65267af7c1aa7288233fe1b43eab9117ff3ce44a6`
- **Quality notes / limitations:** Excerpt 46.7–89.5 s: several linked shakuhachi phrases and breaths from a 6:03 solo honkyoku. Performer is named and the recording is solo; hall ambience/reverb and breath noise are part of the traditional sound. Input-side `-ss` was required for this Vorbis file (output-side seek silently returned digital silence in a trial). Real acoustic shakuhachi, no accompaniment reported. Traditional honkyoku composition; recording CC0.

### 11. `pan_flute` — [pan_flute/j008b_panflute_melody_cc0.wav](pan_flute/j008b_panflute_melody_cc0.wav)

- **Style:** World / pan-flute melody
- **Title:** Panflute_j008b.wav
- **Performer / uploader:** j008b (Freesound uploader; performer unnamed)
- **Source page:** https://freesound.org/people/j008b/sounds/84748/
- **Direct download URL:** https://cdn.freesound.org/previews/84/84748_1241962-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 30.700 s, 698,958 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs84748.mp3 -vn -ar 48000 -c:a pcm_s16le pan_flute/j008b_panflute_melody_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 30.699687 s, 1,473,585 frames, 5,894,418 bytes, peak -5.33 dBFS, RMS -19.35 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.97.
- **Final SHA-256:** `44d117aed7c511b111f3a3e972913417b306c93b91d5c4301a87353ad8ce7fc1`
- **Quality notes / limitations:** Description: “A very nice melody wit a panflute”. Full 30.7 s converted; no trim, no gain. Soft pan-flute line with room/reverb; solo (no accompaniment claimed or tagged). Uploader does not name the performer or explicitly say how it was recorded, so treat provenance detail as limited.

### 12. `pan_flute` — [pan_flute/minitauross_panflute_loop_cc0.wav](pan_flute/minitauross_panflute_loop_cc0.wav)

- **Style:** World / simple pan-flute loop
- **Title:** panflute_loop.mp3
- **Performer / uploader:** minitauross (Freesound uploader; performer unnamed)
- **Source page:** https://freesound.org/people/minitauross/sounds/196381/
- **Direct download URL:** https://cdn.freesound.org/previews/196/196381_3654176-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 45.036 s, 1,068,140 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs196381.mp3 -vn -af "volume=-0.8dB" -ar 48000 -c:a pcm_s16le pan_flute/minitauross_panflute_loop_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 45.036187 s, 2,161,737 frames, 8,647,026 bytes, peak -0.85 dBFS, RMS -14.38 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 1.00.
- **Final SHA-256:** `a6ea005e7754f5f3df51eb36add632f6a3dfbfbf5ec91d8d6c37dba17601060f`
- **Quality notes / limitations:** Description: “A simple pan flute loop”. Full 45 s converted; needed −0.8 dB gain because the post-resample peak was −0.05 dBFS. Peak now −0.85 dBFS, 0 clips. Loop is continuous without long silence; no accompaniment claimed. Not a formally notated piece; performer and whether the loop is a recorded performance or sample-derived are not stated by uploader, so this is the weaker of the two pan-flute files.

### 13. `erhu` — [erhu/hybridkin_chen_erhu_jam_excerpt_cc0.wav](erhu/hybridkin_chen_erhu_jam_excerpt_cc0.wav)

- **Style:** Chinese traditional / erhu jam (excerpt)
- **Title:** Erhu 120bpm recording
- **Performer / uploader:** Chen (erhu, friend of uploader Hybridkin)
- **Source page:** https://freesound.org/people/Hybridkin/sounds/748144/
- **Direct download URL:** https://cdn.freesound.org/previews/748/748144_12934733-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 48 kHz stereo, 64.250 s, 1,214,208 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0.4 -t 44.8 -i fs748144.mp3 -vn -af "afade=t=out:st=44.5:d=0.3" -ar 48000 -c:a pcm_s16le erhu/hybridkin_chen_erhu_jam_excerpt_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 44.800000 s, 2,150,400 frames, 8,601,678 bytes, peak -6.41 dBFS, RMS -19.70 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 1.00.
- **Final SHA-256:** `98b460543cfa80bc03f65ca1c6aba03520b648fb808a680ff2eb3143464b67e0`
- **Quality notes / limitations:** Description: “my friend Chen jamming on an Erhu … Recorded on an AT4033SE, in a not so acoustically treated environment.” Solo erhu, 44.8 s excerpt from a continuous 64.25 s jam; mid-phrase fade at 44.5 s, because the jam continues beyond the excerpt. Untreated room reflections likely; no accompaniment reported.

### 14. `erhu` — [erhu/irzirgpznj_erhu_practice_sample_cc0.wav](erhu/irzirgpznj_erhu_practice_sample_cc0.wav)

- **Style:** Chinese traditional / erhu practice improvisation
- **Title:** Erhu sample
- **Performer / uploader:** irzirgpznj (Freesound uploader; performer unnamed)
- **Source page:** https://freesound.org/people/irzirgpznj/sounds/477169/
- **Direct download URL:** https://cdn.freesound.org/previews/477/477169_10194539-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 33.222 s, 639,960 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs477169.mp3 -vn -ar 48000 -c:a pcm_s16le erhu/irzirgpznj_erhu_practice_sample_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 33.221958 s, 1,594,654 frames, 6,378,694 bytes, peak -3.60 dBFS, RMS -20.66 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 1.00.
- **Final SHA-256:** `4eedd5359c450ad95fd64e350be10136c7cc0daed2ff558389c37e6cc71507f7`
- **Quality notes / limitations:** Description: “Sampled from a recording of a practice session with the erhu.” Continuous 33.2 s solo erhu, expressive pitch slides and vibrato, with natural room sound; no accompaniment reported. Full file used (no trim or gain). Could be a practice-room recording and may include room noise.

### 15. `bagpipes` — [bagpipes/air_force_bands_amazing_grace_bagpipes_pd.wav](bagpipes/air_force_bands_amazing_grace_bagpipes_pd.wav)

- **Style:** Traditional Scottish / ceremonial Amazing Grace solo bagpipe
- **Title:** Amazing Grace Bagpipes
- **Performer / uploader:** Air Force Bands Program (U.S. Air Force)
- **Source page:** https://archive.org/details/AmazingGraceBagpipes
- **Direct download URL:** https://archive.org/download/AmazingGraceBagpipes/amazing_grace.ogg
- **License / evidence (retrieved 2026-12-19):** Internet Archive item metadata (`https://archive.org/metadata/AmazingGraceBagpipes`), retrieved 2026-12-19: `licenseurl` = `http://creativecommons.org/licenses/publicdomain/` (legacy Creative Commons Public Domain Dedication). Description adds: “Information presented on Air Force Link is considered public information and may be distributed or copied” and “works created by U.S. Government employees are not eligible for copyright protection in the United States.”
- **Original download:** Ogg Vorbis, 44.1 kHz stereo, 58.463 s, 816,134 bytes (Internet Archive original).
- **Conversion / trim command:** `ffmpeg -y -v error -ss 0.0 -t 56.3 -i ia_amazinggrace.ogg -vn -af "afade=t=out:st=56.0:d=0.3" -ar 48000 -c:a pcm_s16le bagpipes/air_force_bands_amazing_grace_bagpipes_pd.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 56.300000 s, 2,702,400 frames, 10,809,678 bytes, peak -11.05 dBFS, RMS -27.16 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.98.
- **Final SHA-256:** `9eaffa55a0d37d0eef377726f608ac0e6d42c55491306ea16cf1e8e34f69cb17`
- **Quality notes / limitations:** Solo bagpipe “Amazing Grace” file credited to the Air Force Bands Program; no ensemble is identified in the item. Continuous bagpipe line with drones. Trimmed 2.4 s trailing silence and faded; fairly quiet source (peak −11.05 dBFS, RMS −27.16 dB) — source level preserved as instructed. Traditional PD melody. Not dry/close: mild room ambience.

### 16. `bagpipes` — [bagpipes/chalicewell_scottish_bagpiper_field_cc0.wav](bagpipes/chalicewell_scottish_bagpiper_field_cc0.wav)

- **Style:** Scottish field recording — solo bagpiper
- **Title:** bagpipes
- **Performer / uploader:** “a Scottish musician” (unnamed), recorded by uploader ChaliceWell
- **Source page:** https://freesound.org/people/ChaliceWell/sounds/829683/
- **Direct download URL:** https://cdn.freesound.org/previews/829/829683_11309845-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 48 kHz mono, 33.813 s, 783,552 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs829683.mp3 -vn -ar 48000 -c:a pcm_s16le bagpipes/chalicewell_scottish_bagpiper_field_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 1 channel(s), 33.813333 s, 1,623,040 frames, 3,246,158 bytes, peak -1.27 dBFS, RMS -17.05 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 1.00.
- **Final SHA-256:** `935650a549fb9b04c045f103a3b10fa83dc4bf7b4e456d9e5e9798e5fb7d2759`
- **Quality notes / limitations:** Description: “a Scottish musician”; field recording tags. Monophonic, continuous 33.8 s solo bagpipe performance with environment noise likely present (raw field recording). No trim, no gain. Good second bagpipe timbre/space; not dry/close.

### 17. `bagpipes` — [bagpipes/urkki69_soldier_bagpipe_edinburgh_cc0.wav](bagpipes/urkki69_soldier_bagpipe_edinburgh_cc0.wav)

- **Style:** Scottish street/field recording — solo bagpiper
- **Title:** A Soldier Playing Bagpipes in Edinborough
- **Performer / uploader:** A soldier playing bagpipes (unnamed), recorded by uploader Urkki69
- **Source page:** https://freesound.org/people/Urkki69/sounds/588640/
- **Direct download URL:** https://cdn.freesound.org/previews/588/588640_12244617-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 16.393 s, 310,401 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs588640.mp3 -vn -af "volume=-0.7dB" -ar 48000 -c:a pcm_s16le bagpipes/urkki69_soldier_bagpipe_edinburgh_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 16.392917 s, 786,860 frames, 3,147,518 bytes, peak -0.95 dBFS, RMS -14.51 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.97.
- **Final SHA-256:** `d4462b0743b2733a587280db546939152bec520c936766da13836894fd9607a1`
- **Quality notes / limitations:** Field recording: “A soldier plays the bagpipes in Edinborough.” Unaccompanied solo piper but with outdoor/street ambience; not a studio-clean take. Full 16.4 s; −0.7 dB gain was needed (source peak −0.29 dBFS) → final peak −0.95 dBFS. No clipping in the final. Performer unnamed.

### 18. `didgeridoo` — [didgeridoo/dethrok_eucalyptus_didgeridoo_cc0.wav](didgeridoo/dethrok_eucalyptus_didgeridoo_cc0.wav)

- **Style:** Solo eucalyptus didgeridoo drone (small-room condenser recording)
- **Title:** Didgeridoo
- **Performer / uploader:** dethrok (Freesound uploader)
- **Source page:** https://freesound.org/people/dethrok/sounds/272165/
- **Direct download URL:** https://cdn.freesound.org/previews/272/272165_3186672-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 20.637 s, 542,008 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs272165.mp3 -vn -ar 48000 -c:a pcm_s16le didgeridoo/dethrok_eucalyptus_didgeridoo_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 20.636750 s, 990,564 frames, 3,962,334 bytes, peak -0.69 dBFS, RMS -16.32 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.94.
- **Final SHA-256:** `1e43e69196b33d2cae511438e45f3d71bdda0ae7ffddcda676e334afe519a5ad`
- **Quality notes / limitations:** Description: “Droning on eucalyptus didgeridoo, recorded in a small room with a large-diaphragm condenser mic.” Solo, close, warm small-room acoustics; 20.6 s continuous. Final peak −0.69 dBFS, no clipping.

### 19. `didgeridoo` — [didgeridoo/jandre160108_wooden_didgeridoo_drone_cc0.wav](didgeridoo/jandre160108_wooden_didgeridoo_drone_cc0.wav)

- **Style:** Solo wooden didgeridoo — single drone
- **Title:** Didgeridoo.wav
- **Performer / uploader:** Jandre160108 (Freesound uploader)
- **Source page:** https://freesound.org/people/Jandre160108/sounds/437396/
- **Direct download URL:** https://cdn.freesound.org/previews/437/437396_5947177-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 48 kHz stereo, 10.276 s, 222,048 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs437396.mp3 -vn -ar 48000 -c:a pcm_s16le didgeridoo/jandre160108_wooden_didgeridoo_drone_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 10.276312 s, 493,263 frames, 1,973,130 bytes, peak -0.55 dBFS, RMS -16.12 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.71.
- **Final SHA-256:** `321971a5aaf8206e83ccc1f686c4a632854d1c816382d3401c1c3dddd5c52b38`
- **Quality notes / limitations:** Description: “A single drone on a wooden didgeridoo.” Short 10.3 s phrase; about the last 2.6 s is naturally silent decay (kept, so the file stays over the 8 s minimum). Final peak −0.55 dBFS (0 clips), just under the −0.5 dBFS limit. Solo, no accompaniment.

### 20. `didgeridoo` — [didgeridoo/jordir_close_mic_didgeridoo_cc0.wav](didgeridoo/jordir_close_mic_didgeridoo_cc0.wav)

- **Style:** Close-mic solo didgeridoo — long phrase
- **Title:** Didgeridoo.wav
- **Performer / uploader:** jordir (Freesound uploader)
- **Source page:** https://freesound.org/people/jordir/sounds/360573/
- **Direct download URL:** https://cdn.freesound.org/previews/360/360573_501389-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 48 kHz mono, 41.988 s, 1,126,416 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs360573.mp3 -vn -ar 48000 -c:a pcm_s16le didgeridoo/jordir_close_mic_didgeridoo_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 1 channel(s), 41.988062 s, 2,015,427 frames, 4,030,932 bytes, peak -12.20 dBFS, RMS -29.81 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 1.00.
- **Final SHA-256:** `f6ee147e9005eb06ecbe3c5df0d37d5a263f80634cb4a226eb92a77c9d4f7bfa`
- **Quality notes / limitations:** Description: “Recorded with Rode NT1A - 48000Khz - 24bits - Mono”; tags “close, up”. Continuous 42.0 s solo didgeridoo, close-mic, no others. Quiet source (peak −12.20 dBFS, RMS −29.81 dB) preserved untouched; can be gained downstream if desired. No clipping.

### 21. `didgeridoo` — [didgeridoo/naschkatze1210_didgeridoo_cc0.wav](didgeridoo/naschkatze1210_didgeridoo_cc0.wav)

- **Style:** Solo didgeridoo recording
- **Title:** Didgeridoo
- **Performer / uploader:** Naschkatze1210 (Freesound uploader)
- **Source page:** https://freesound.org/people/Naschkatze1210/sounds/671786/
- **Direct download URL:** https://cdn.freesound.org/previews/671/671786_14115020-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 16.430 s, 302,900 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs671786.mp3 -vn -af "volume=-0.7dB" -ar 48000 -c:a pcm_s16le didgeridoo/naschkatze1210_didgeridoo_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 16.429958 s, 788,638 frames, 3,154,630 bytes, peak -0.89 dBFS, RMS -14.48 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.97.
- **Final SHA-256:** `c8398c71580d7bb1f04d71adee2f0d834cc881d4456a8ca31daf6bbab3c47406`
- **Quality notes / limitations:** Description: “Didgeridoo recording”. 16.4 s continuous solo didgeridoo; no accompaniment reported. Source peak was −0.24 dBFS, so a single −0.7 dB gain brings final peak to −0.89 dBFS with 0 clips. Upload quality otherwise unmarked.

### 22. `didgeridoo` — [didgeridoo/robo9418_didgeridoo_long_drone_cc0.wav](didgeridoo/robo9418_didgeridoo_long_drone_cc0.wav)

- **Style:** Solo didgeridoo — long drone
- **Title:** Didgeridoo Long Drone
- **Performer / uploader:** Robo9418 (Freesound uploader)
- **Source page:** https://freesound.org/people/Robo9418/sounds/726861/
- **Direct download URL:** https://cdn.freesound.org/previews/726/726861_15176424-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 9.120 s, 223,523 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs726861.mp3 -vn -ar 48000 -c:a pcm_s16le didgeridoo/robo9418_didgeridoo_long_drone_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 9.119729 s, 437,747 frames, 1,751,066 bytes, peak -9.17 dBFS, RMS -18.59 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.96.
- **Final SHA-256:** `f811b42b80f700b84ae8214fbde02ad200523141575219c678fff63b532e98ec`
- **Quality notes / limitations:** Short 9.12 s “Long Didgeridoo Drone”; minimal description and no performer credit beyond uploader. Solo didgeridoo drone, low level (peak −9.17 dBFS) preserved. No accompaniment reported; usage as a phrase is limited by the single drone texture.

### 23. `didgeridoo` — [didgeridoo/visionari1_mossman_gorge_didgeridoo_cc0.wav](didgeridoo/visionari1_mossman_gorge_didgeridoo_cc0.wav)

- **Style:** Traditional Aboriginal didgeridoo — field recording (Mossman Gorge guide)
- **Title:** Digeridoo16sec.wav
- **Performer / uploader:** An Aboriginal guide at Mossman Gorge (unnamed), recorded by uploader visionari1
- **Source page:** https://freesound.org/people/visionari1/sounds/61505/
- **Direct download URL:** https://cdn.freesound.org/previews/61/61505_82269-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz mono, 15.650 s, 345,245 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs61505.mp3 -vn -ar 48000 -c:a pcm_s16le didgeridoo/visionari1_mossman_gorge_didgeridoo_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 1 channel(s), 15.650250 s, 751,212 frames, 1,502,502 bytes, peak -0.91 dBFS, RMS -13.99 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 0.98.
- **Final SHA-256:** `6147683010fb4720f27dcada4d2e50acc3ba312596337cd2d7bb5fa3dd6b317a`
- **Quality notes / limitations:** Description: “Mini disc recording Mossman Gorge Aboriginal guide.” Authentic live didgeridoo in a field setting; mono MiniDisc quality with natural environment/room noise. 15.65 s continuous solo performance; no accompaniment reported.

### 24. `mago_didgeridoo` — [mago_didgeridoo/jappe_hallunken_didgeridoo_1_cc0.wav](mago_didgeridoo/jappe_hallunken_didgeridoo_1_cc0.wav)

- **Style:** Solo didgeridoo phrasing — assigned as mago_didgeridoo engine-variant reference
- **Title:** didgeridoo 1
- **Performer / uploader:** JappeHallunken (Freesound uploader)
- **Source page:** https://freesound.org/people/JappeHallunken/sounds/501296/
- **Direct download URL:** https://cdn.freesound.org/previews/501/501296_10865671-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 12.595 s, 283,659 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs501296.mp3 -vn -ar 48000 -c:a pcm_s16le mago_didgeridoo/jappe_hallunken_didgeridoo_1_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 12.595458 s, 604,582 frames, 2,418,406 bytes, peak -0.76 dBFS, RMS -6.40 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 1.00.
- **Final SHA-256:** `2469df84f21d8f79722bd835b8fd8a01cb240e601e3f96260ea3b487bfa5a31a`
- **Quality notes / limitations:** Description: “Playing didgeridoo”. Continuous 12.6 s unaccompanied performance. `mago_didgeridoo` is a PMS synth voice, not a distinct acoustic instrument; this is a real didgeridoo recording assigned to that variant slot. Hot recording (RMS −6.40 dB, peak −0.76 dBFS) but no clipping; source level preserved.

### 25. `acid_didgeridoo` — [acid_didgeridoo/jappe_hallunken_didgeridoo_2_cc0.wav](acid_didgeridoo/jappe_hallunken_didgeridoo_2_cc0.wav)

- **Style:** Solo didgeridoo phrasing — assigned as acid_didgeridoo engine-variant reference
- **Title:** didgeridoo 2
- **Performer / uploader:** JappeHallunken (Freesound uploader)
- **Source page:** https://freesound.org/people/JappeHallunken/sounds/501295/
- **Direct download URL:** https://cdn.freesound.org/previews/501/501295_10865671-hq.mp3
- **License / evidence (retrieved 2026-12-19):** Freesound sound page, retrieved 2026-12-19: license label “Creative Commons 0”, link href `http://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0 Universal).
- **Original download:** Freesound public HQ MP3 preview, 44.1 kHz stereo, 25.035 s, 588,858 bytes. Original upload not fetched (login gate).
- **Conversion / trim command:** `ffmpeg -y -v error -i fs501295.mp3 -vn -ar 48000 -c:a pcm_s16le acid_didgeridoo/jappe_hallunken_didgeridoo_2_cc0.wav`
- **Final audio:** 48,000 Hz, 16-bit PCM `pcm_s16le`, 2 channel(s), 25.035375 s, 1,201,698 frames, 4,806,870 bytes, peak -0.71 dBFS, RMS -7.72 dBFS, clipped samples 0, active fraction (50 ms RMS ≥ −50 dBFS) 1.00.
- **Final SHA-256:** `4f7a11a30b3dba24c4a5059daff4e083b6e7b490c6105fc21def2f07864bf48f`
- **Quality notes / limitations:** Description: “Playing didgeridoo”. Continuous 25.0 s unaccompanied performance. `acid_didgeridoo` is a PMS synth voice, not a separate acoustic instrument; this is a different real didgeridoo take assigned to that variant slot (not the same bytes as the mago file). Very loud source (RMS −7.72 dB) but no clipping; source level preserved.

## Searched but not filled — zero accepted recordings

These catalog targets have **no accepted file** in this drop. They were searched on Freesound with CC0 filter (multiple synonyms), Internet Archive with CC0/PD license filters (title and full-text), and Wikidata/Wikimedia Commons audio categories where reachable; Commons’ Cirrus search was intermittently “too busy”, so category listings were used where possible.

- **`english_horn` — ZERO.** Freesound CC0 results: only `bletort — Strange_en_horn.aiff` (description: “English horn revisited by Eventide device” — processed, not a clean phrase), plus unrelated hits. Commons has no usable audio in its English-horn audio categories. Internet Archive: `CorAnglais` (Shayne Ragg, PD Mark) is an extended-technique library containing only blowing-air/flutter-tongue/speech files (no musical phrase); `JV-25241 “Piece For English Horn”` is actually Frank Sinatra’s 1946 vocal/orchestra recording; `78_improvization-for-english-horn-alone…` (Louis Speyer) is an English-horn solo but its item has no explicit CC0/PD license (rejected on licence grounds).
- **`contrabassoon` — ZERO.** No relevant Freesound CC0 hits; no Internet Archive title/subject CC0/PD hits; no Commons audio category. No usable source found.
- **`baritone_sax` — ZERO.** Freesound CC0: `PhonosUPF — sax frullato 18` (4.7–9 s) is described as “baritone sax processed sample” (processed, not clean); `Sax vs Trumpet` is two instruments and is rejected. Commons `Sax growl.ogg` is CC BY 3.0 (not accepted). Internet Archive full-text CC0/PD hits are ensembles/other contexts, not solo baritone-sax phrases.
- **`bass_clarinet` — ZERO accepted.** Freesound `Maddy4School — Bass Clarinet Notes` (15.72 s) consists of four isolated 1.3–1.6 s notes separated by 1.7–2.3 s of silence — not a continuous phrase and too sparse for the brief. The many `PhonosUPF — bass clarinet …` files are labelled “processed samples remix” (not clean); other hits are single notes, multiphonics, hits or loops. No clean solo bass-clarinet phrase found on Internet Archive/Commons with a verified CC0/PD licence.
- **`eb_clarinet` — ZERO.** Freesound CC0 had only isolated note samples (e.g. `8-Bit-Crush — Clarinet Sustained Eb3`, 2.6 s); no solo phrase. No Internet Archive/Commons match with explicit CC0/PD.
- **`alto_flute` — ZERO.** Freesound `177244 — Flute alto.wav` is actually an **alto recorder** (Yamaha YRA-302BIII per description), not an alto flute. `PhonosUPF — flute bass` is a processed remix. No clean CC0/PD alto-flute phrase found in Commons/Internet Archive.
- **`bass_flute` — ZERO.** Freesound CC0 returned only unrelated/processed items (e.g. `PhonosUPF — flute bass`, a processed remix) and synthetic ethno productions; no solo bass-flute phrase. No Internet Archive title/subject CC0/PD match.

### Other rejected or noted candidates

- **Oboe:** `Ferling Oboe Study No 28 — Aaron Hill` (Wikimedia Commons) was rejected: the composition is PD-old, but the recording is **CC BY 3.0** (the page’s licence templates show both). `mysticvoices — ScheherazadesampleOboearp` is oboe + harp (accompaniment); `blackrider11 — Breathless Oboe Eerie` is a Logic MIDI/synth soundscape; `internauta070 — SKoboeC3` is one sustained note; PhonosUPF oboe sequence files are explicitly “processed sample remix”.
- **Bassoon:** `elettroedo — bassoon_2.wav` is 5.47 s (below 8 s minimum); Commons `Bassoon-technical-*.ogg` and bassoon excerpts by Mezzofortist are CC BY-SA 3.0/GFDL; `Mastersoundboy2005 — High pitched Bassoon Music Sample #2 trilled` has an unclear MIDI/synth-sounding description; `LauraSon — mezcla de recursos` is processed/electronic.
- **Soprano sax:** the first 15 s of `zinzan_101 — fiddling sop 1.aif` are clipped and were excluded; only the clean later excerpt is included. The other soprano-sax results were multiphonics (included as extended-technique references), 192 s sketches/loops (too long/uncertain), or unrelated.
- **Piccolo:** Freesound `beate_g — piccolo_01.WAV` says “made with electronic music-software” (synthetic, rejected); `code_box — A little bird shows the way` is an Ableton-composed MIDI-style fragment (synthetic); the selected `PiccoloDemo` is the only real-player CC0/PD piccolo solo found, despite its source clipping caveat.
- **Alto/bass flute:** `SeryLis — Flute alto.wav` is an alto recorder; `milo — Resonant bass flute…` is longer than the target, a duo setting/uncertain part; the szegvari “ethno” items are multitrack productions (drums/vocals/electronic), not solo acoustic phrases.
- **Pan flute:** `Matthewsnatalie17 — Pan flute Edit` is described as a game (Animal Crossing) edit; `AxelTheCocker02 — Pan flutes and calliope…` is horror sound design; only the two accepted CC0 items were kept.
- **Erhu:** `tarane468 — 006-Erhu-F5.wav` comes from a free VST instrument (synthetic); `neolein — A ride through chinese valley` and `rosegoldglitch — Ale Brider` are plugin/multinstrument productions; `Lenguaverde — Chinese Violin…` is a street recording with audible transit/crowd noise; `Ehved — Erhu Melodic Loop` (30.4 s) and `Jandre…` were not used in favour of the two included real takes.
- **Bagpipes:** `qubodup — Bagpipes Amazing Grace…` and `Jimmie’s Didgeridoo` were avoided because the upload descriptions mention “See profile for CC BY attribution requirements”, ambiguous against the CC0 field. `rivermagic321 — bagpipe-victory.mp3` says “synth”; `trader_one — Amazing grace - Morse Bagpipes` is FM OPL2 synth + Morse code; `IowaSpaceWizard — Bagpipe Chanter - Low G` is only a single Low-G chanter note. `PiperOfTheMilitaryOrder…` (Emmett Jordan, CC0, 8:26 bagpipe medley) was considered but its 44.1 k Ogg is clipped throughout (~1,000 clipped samples per 5 s); heavy attenuation would still leave baked-in distortion, so it was rejected. Rejected candidates were not used to pad counts.
- **Didgeridoo:** `Thanra — Didgeridoo` is explicitly a voice imitation (rejected); `GammaSintesi — Didgeridoo & singing bowls` has accompaniment; `qubodup — Jimmie’s Didgeridoo` has the same CC-BY-profile ambiguity noted above; `olliehahn12 — Didge_Shower` has intentionally “crazy” shower reverb; short loops/effects and binaural/meditation mixes were not used.
- **Shakuhachi:** Freesound CC0 returned mostly `PhonosUPF — shakuhachi …` files described as processed “sample remix” plus only a transient; the accepted Iwashimizu honkyoku was found on Internet Archive. `ExtendedShakuhachi` is live sensor/processing electronics, not clean acoustic.
- **World extras (not in the PMS catalog list, therefore not added):** Freesound CC0 has `CarlosCarty — DIZI FLUTE 02.wav` (25.9 s), `iluppai — Chinese flute Hulusi` (15.2 s), and `aliaref — Ankara-110-Amin - Ney.wav` (17.5 s, but ~60% silence at −45 dB and only short breathy fragments). These might be useful if the catalog later adds dizi/hulusi/ney; they were not filed under non-catalog ids here.

## Notes for the reviewer

- The strongest normal-phrase references are `oboe/piermic…`, `soprano_sax/zinzan_101…`, `variflute/panflutist…`, `shakuhachi/iburozan…`, `pan_flute/j008b…`, `erhu/hybridkin…`, `bagpipes/air_force_bands…`, and the didgeridoo files with close-mic detail (`didgeridoo/dethrok…`, `didgeridoo/jordir…`).
- The weakest/most-caveated files are `piccolo/sarah_searles…` (source clipping), `soprano_sax/uauaua…` and the two `fmiramar` multiphonic files (extended technique, not conventional phrases), and the two “loop/field” variants where uploader descriptions are terse (`pan_flute/minitauross…`, `bagpipes/chalicewell…`).
- Where a composition may still have separate rights (notably the Osborne bassoon excerpt, which was withheld), re-check before redistribution. For all other items the source descriptions indicate PD/traditional or improvised material.
- Freesound’s HQ previews are lossy MP3s; if lossless is mandatory, the original uploads would need an account-authenticated Freesound download (not attempted). Licence terms were verified from the public song pages, not from the search filter alone.
- Didgeridoo family: `didgeridoo` contains six unrelated real performances; `mago_didgeridoo` and `acid_didgeridoo` each hold a different real didgeridoo take (not byte-identical) because those are PMS synth voice names, not separate acoustic instruments. `yidaki` is covered under the `didgeridoo` files (the catalog has no separate yidaki id).

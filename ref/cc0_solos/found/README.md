# Found CC0 / Public-Domain Solo Phrase References

Added 2026-12-19 from five family-focused sourcing passes (brass, keys, strings/plucked, winds, percussion).
These are real solo-instrument recordings intended for phrase extraction and comparison against the PMS
instruments that had no continuous reference phrase in `ref/cc0_solos/`.

## Inventory

| Family | WAVs | Instrument directories | Provenance | Machine validation |
|---|---:|---:|---|---|
| Brass | 17 | 5 | [SOURCES.md](brass/SOURCES.md) | [VALIDATION.json](brass/VALIDATION.json) |
| Keys / organs / free reeds | 16 | 13 | [SOURCES.md](keys/SOURCES.md) | per-entry stats in manifest |
| Strings / plucked | 17 | 13 | [SOURCES.md](strings/SOURCES.md) | [VALIDATION.json](strings/VALIDATION.json) |
| Winds | 24 | 12 | [SOURCES.md](winds/SOURCES.md) | per-entry stats in manifest |
| Percussion / mallets | 46 | 18 | [SOURCES.md](perc/SOURCES.md) | [VALIDATION.json](perc/VALIDATION.json) |

**Total: 120 WAVs, 550.3 MiB, 61 catalog instrument ids.** All are 48,000 Hz, 16-bit PCM
(`pcm_s16le`), 8.0–56.3 seconds, peak ≤ −0.5 dBFS, with zero clipped samples and distinct SHA-256
digests. Mono and genuine stereo sources kept their channel layout. No synthetic extension,
resynthesis, time-stretch, or pitch shift was used.

The manifests record the per-file source page, download URL, licence evidence, performer/title,
source format, conversion command, final audio statistics, final SHA-256, and candid limitations.
Almost all sources are CC0 1.0; a few are Public Domain / Public Domain Mark. Freesound originals
need a login, so those files used the publicly available high-quality preview (Ogg or MP3) and are
therefore lossy sources. Some Internet Archive/Commons originals are lossless.

## Curation notes

Format checks and licence identification were automated plus description/spectral checks, **not a
by-ear audition of all 120 files**. Many are clean primary references; the following should not be
treated as clean calibration references without listening and further review. The individual
manifests contain the full caveat text.

### Not the target instrument

- `brass/french_horn_f/alondelon_natural_hunting_horn_call_cc0.wav` — natural hunting horn, not a
  valved French horn.
- `brass/bb_trumpet/composingatnight_rotary_cornet_large_church_cc0.wav` — rotary-valved cornet in a
  church, not a B♭ trumpet.
- `winds/variflute/panflutist_minuet_in_g_c_flute_cc0.wav` — ordinary C flute, not the custom
  Borealis/VariFlute voice.
- `winds/mago_didgeridoo/jappe_hallunken_didgeridoo_1_cc0.wav` and
  `winds/acid_didgeridoo/jappe_hallunken_didgeridoo_2_cc0.wav` — ordinary didgeridoo takes assigned to
  catalog voice variants, not distinct acoustic instruments.

### Uncertain authenticity, source, or quality

- Keys: `clavinet/ekvelika_wah_clavinet_funky_cc0.wav` is a digital PSR voice;
  `tonewheel_organ/henkonen_rock_organ_chords_cc0.wav` is not confirmed to be a Hammond/tonewheel;
  `wurlitzer/ekvelika_wurlitzer_theme_cc0.wav` and
  `dream_ep/near_the_atmosphere_msyntherious_keys_excerpt_cc0.wav` do not confirm a physical
  instrument; `honky_tonk/vdublin_saloon_piano_honky_tonk_cc0.wav` may be sampled/acoustic and
  `felt_upright/szegvari_late_jazz_piano_pure_cc0.wav` does not state the piano model.
- Winds: two soprano-sax files are extended-technique multiphonics rather than conventional melodies;
  `piccolo/sarah_searles_piccolo_demo_pd.wav` has baked-in source clipping despite the gain fix.
- Strings: `solo_viola/austin_larkin_racer_sessions_viola.wav` is a live audience recording with an
  audible noise floor; `twelve_string_guitar/dan_dust_and_scratches_blues.wav` came from an 8 kHz
  source; `sitar/zozzy_sitarscape.wav` is an ambient/processed soundscape;
  `celtic_harp/rhamby_harp_for_cc.wav` had source clipping. Some credits (e.g. solo bass, historical
  guitar, sitar) rely on item metadata rather than an explicit performer name.
- Brass: `tenor_trombone/phanormethtrodex_stoplight_trombone_jam_cc0.wav` is a 16 kHz flip-phone
  field recording; `tenor_trombone/pepetrombone_warmup_exercises_cc0.wav` had a clipped source
  transient; `bb_flugelhorn/composingatnight_taps_memorial_flugelhorn_cc0.wav` is outdoor memorial
  ambience and `bass_tuba/growingup_chris_bacon_tuba_mixdown_cc0.wav` is a short sample-pack
  mixdown.
- Percussion: the two `metal_kit` loops and `extreme_kit/metal_machine_blastbeat_170bpm.wav` do not
  state whether the kit is acoustic or programmed; the brush loop and several kits/loops are
  processed or have unknown recording method. Several mallet entries are outdoor, student/toy, or
  non-Western instruments rather than concert models; the only celesta is a noisy 1915 acoustic
  78 rpm transfer; the only vibraphone files are outdoor/public instruments; tubular bells metadata
  is sparse; `handpan_e_akebono_dry.wav` is a library sample.

Lack of confirmation is a caution for timbre calibration, not a licence problem: the source pages
still mark these recordings CC0/Public Domain and their provenance is in the manifests.

### Withheld on rights grounds

A bassoon candidate (Alexander Blank performing Willson Osborne's *Rhapsody for Bassoon*, IA item
`RhapsodyForBassoonSolo`, tagged CC0) was deliberately **not committed**: the composition dates
from 1952 and was published in 1958, so a CC0 recording tag may not cover the composition right.
`bassoon` therefore remains unfilled. The source/reject record is in
[winds/SOURCES.md](winds/SOURCES.md).

## Coverage snapshot

Including the earlier `continuous/`, `varied/`, `iowa_mis/`, `vsco2_ce/` references, the collection
now has at least one continuous solo recording for **65 of 107** `CATALOG` ids. The following still
have no continuous CC0/PD solo phrase in `ref/cc0_solos/`:

`c_trumpet`, `piccolo_trumpet`, `eb_flugelhorn`, `alto_trombone`, `tenor_bass_trombone`,
`bass_trombone`, `double_bass_trombone`, `french_horn_bb`, `euphonium`, `contrabass_tuba`,
`eb_clarinet`, `bass_clarinet`, `baritone_sax`, `english_horn`, `bassoon`, `contrabassoon`,
`alto_flute`, `bass_flute`, `p_bass`, `j_bass`, `musicman`, `fretless`, `violin_bass`,
`imperial6`, `fortepiano`, `bandoneon`, `steelpan`, `koto`, `guzheng`, `oud`, `pianet_t`, `klank`,
`sec_violin`, `sec_viola`, `sec_cello`, `sec_bass`, `soprano_pop`, `alto_soul`, `tenor_rock`,
`opera_diva`, `choir_ensemble`, `chimera_vocal`.

`sec_*` are sections and the last six are vocal/ensemble voices; the other gaps are individual
instruments. Each family manifest has a search log and rejected candidates; some gaps reflect
strict CC0/PD and unaccompanied-solo rules rather than a lack of web pages.

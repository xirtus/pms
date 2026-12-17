# *Concertino for Physical Models* — Showcase Composition Plan & Verification Blueprint

**Status:** Held in reserve (composition & verification blueprint only; no MIDI rendering or Rust engine edits until every cast instrument clears its CC0 Reference & Uncanny-Valley Readiness Gate).  
**Target Ensemble:** Modern 20th-century jazz-chamber orchestra (29 core catalog tracks across 10 instrument families, plus 2 optional spatial halo colors).  
**Total Form:** 116 bars across 5 continuous tableaux (`I`–`V`).  
**Exact Duration:** **4 min 23.45 sec** (`263.45 s`) active score + `~3.5 s` final resonance & air tail (**~4 min 27 sec** total).

---

## 1. Aesthetic Conception & Harmonic Language

*Concertino for Physical Models* bridges four complementary 20th-century orchestral and jazz idioms, each chosen specifically to expose acoustic physics rather than mask them behind dense reverb or synthetic pads:

1. **Maurice Ravel (*Daphnis et Chloé*, *Piano Concerto in G*):** Luminous modal-quartal spacing (`E Lydian #9`, upper-structure triads over open fifths), breathy low-register flute soliloquy, exposed harp harmonics, and crystalline orchestration where every voice can be heard breathing.
2. **Igor Stravinsky (*Ebony Concerto*, *Symphony in Three Movements*, *L'Histoire du soldat*):** Dry, percussive woodwind/brass syncopation, chalumeau-to-altissimo clarinet leaps, slap-tongue accents, asymmetric `7/8` (`2+2+3`) ostinato cells, and crisp *spiccato* string bowings.
3. **Gil Evans (*Miles Ahead*, *Sketches of Spain*, *Porgy and Bess*):** Warm, shifting inner brass harmonies (`bb_flugelhorn`, `french_horn_f`, `bass_trombone`, `bass_tuba`) cradling *pp* reed subtone and an unmuted trumpet voice that arcs from intimate lyricism to *ff* brass flare.
4. **Maria Schneider (*Concert in the Garden*, *Data Lords*):** Long-form dynamic pyramids, metric modulations (`♩ = 78 → 144 → 72`), wide-interval soaring melodies over polyrhythmic bass/mallet undercurrents, and seamless handovers between chamber intimacy and full-band *tutti* power.

### Tonal Polarity & Microtuning Plan
- **Primary Tonal Center:** `E` (`E Lydian / E Major #11` framing `E Dorian` and `E Octatonic (0,1,3,4,6,7,9,10)` inner sections).
- **Just-Intonation Chord Locks (`CC 111 = 1` / `MicroTuningPreset::JustMajor`):** Applied in **Section I.a (Prologue, mm. 1–4)**, **Section I.c (Solo Cello open-fifth lock, mm. 13–20)**, and **Section V.b (Just-Intonation Chorale Coda, mm. 111–116)**. On sustained chords, the PMS universal temperament offset `[0.0, -29.3, 3.9, 15.6, -13.7, -2.0, -9.8, 2.0, 13.7, -15.6, 17.6, -11.7]` cents removes equal-tempered third/seventh beating so strings, horns, and reeds lock acoustically.
- **Equal Temperament (`CC 111 = 0` / `MicroTuningPreset::Equal`):** Engaged smoothly at bar 21 (`upright` entrance) through bar 110 (`Tutti` climax) to accommodate chromatic jazz extensions, modulations (`Fmaj9#11`, `Abmaj13#11`, `G13sus4`), and Stravinskian octatonic shifts.

---

## 2. Ensemble Cast (Exact `src/suite.rs` Catalog IDs)

Every instrument ID and sounding MIDI range below is taken verbatim from `CATALOG` in `src/suite.rs`. Each player track receives a unique deterministic wear seed (`CC 108`) so unison/section doublings exhibit authentic player-to-player micro-variation.

| Role | PMS Catalog ID (`src/suite.rs`) | Display Name | Family | Sounding MIDI Range | Stage Azimuth (`CC 10`) / Perspective |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **Spotlight 1** | `flute` | Concert Flute | `flutes` | `59–98` (`B3–D7`) | `-0.22` (center-left front, solo focus) |
| **Spotlight 2** | `solo_cello` | Solo Cello | `strings` | `36–84` (`C2–C6`) | `+0.25` (center-right front, solo focus) |
| **Spotlight 3** | `upright` | Upright Bass | `basses` | `28–67` (`E1–G4`) | `-0.12` (center-left rhythm anchor) |
| **Spotlight 4** | `bb_clarinet` | Bb Clarinet | `reeds` | `50–94` (`D3–Bb6`) | `-0.35` (left woodwind arc) |
| **Spotlight 5a** | `marimba` | Rosewood Marimba | `mallets` | `45–96` (`A2–C7`) | `+0.48` (right percussion terrace) |
| **Spotlight 5b** | `jazz_kit` | Jazz Bop Kit | `drums` | `35–59` (`B1–B3`) | `+0.10` (center-right rhythm pocket) |
| **Spotlight 6** | `concert_grand` | Concert Grand | `pianos` | `21–108` (`A0–C8`) | `-0.42` (left-center keyboard wing) |
| **Spotlight 7** | `tenor_sax` | Tenor Sax | `reeds` | `44–78` (`Ab2–F#5`) | `-0.18` (front-left sax line) |
| **Spotlight 8** | `bb_trumpet` | Bb Trumpet | `brass` | `52–86` (`E3–D6`) | `+0.15` (front-right brass solo spot) |
| **Spotlight 9** | `alto_sax` | Alto Sax | `reeds` | `49–83` (`Db3–B5`) | `-0.28` (front-left sax lead) |
| **Spotlight 10** | `solo_violin` | Solo Violin | `strings` | `55–103` (`G3–G7`) | `-0.15` (concertmaster front-left) |
| **Strings Section** | `sec_violin`, `sec_viola`, `sec_cello`, `sec_bass` | Violin/Viola/Cello/Bass Sections | `strings` | `55–103`, `48–91`, `36–84`, `28–67` | Wide horseshoe (`-0.65` to `+0.65`) |
| **Brass Choir** | `bb_flugelhorn`, `french_horn_f`, `tenor_trombone`, `bass_trombone`, `bass_tuba` | Flugelhorn, Horn in F, Trombones, Eb Tuba | `brass` | `52–84`, `35–77`, `34–74`, `29–70`, `24–65` | Back-right & center-back brass tier |
| **Woodwind Choir** | `alto_flute`, `oboe`, `english_horn`, `bass_clarinet`, `baritone_sax` | Alto Flute, Double Reeds, Low Reeds | `flutes`, `reeds` | `55–91`, `58–91`, `52–84`, `34–79`, `36–71` | Mid-left to center reed semicircle |
| **Plucked & Color** | `concert_harp`, `classical_guitar`, `vibraphone`, `timpani` | Concert Harp, Classical Guitar, Vibraphone, Timpani | `plucked`, `mallets`, `historic_keys` | `23–103`, `40–83`, `53–89`, `36–57` | Harp `-0.58`, Guitar `+0.38`, Vibes `+0.55`, Timpani `-0.30` |
| **Optional World Halo** | `handpan`, `shakuhachi` *(optional coloristic echo)* | Handpan / Japanese Shakuhachi | `historic_keys`, `world_winds` | `50–74`, `60–91` | Prologue/Coda spatial halo (`±0.72`, `pp` only) |

---

## 3. Movement / Section Map

### Timing Summary

| Section | Title | Bars | Meter | Tempo | Bar Dur | Elapsed Time | Section Dur | Harmonic Palette & Dynamic Arc | Featured Spotlight(s) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **I.a** | *Dawn Chorale (Prologue)* | 1–4 | `4/4` | `♩ = 84` | `2.857 s` | `0:00.00 – 0:11.43` | `11.43 s` | `E Lydian #9` (`CC 111 = JustMajor`), *pp → mp* | `concert_grand`, `concert_harp`, `classical_guitar`, `sec_*` |
| **I.b** | *Glass Air* | 5–12 | `4/4` | `♩ = 84` | `2.857 s` | `0:11.43 – 0:34.29` | `22.86 s` | `E Lydian` / `F#maj7/E` modal mist, *pp → mf → pp* | **1. Concert Flute (`flute`)** |
| **I.c** | *Resin & Fifths* | 13–20 | `4/4` | `♩ = 84` | `2.857 s` | `0:34.29 – 0:57.14` | `22.86 s` | `E Dorian / C#m9`, `JustMajor` fifth lock, *mp → f → pp* | **2. Solo Cello (`solo_cello`)** |
| **II.a** | *Wood & Fingerboard* | 21–28 | `4/4` | `♩ = 132` | `1.818 s` | `0:57.14 – 1:11.69` | `14.55 s` | `E Minor` blues-Dorian (`CC 111 = Equal`), *mp → mf* | **3. Upright Bass (`upright`)** (+ `jazz_kit` mm. 25–28) |
| **II.b** | *Ebony Break* | 29–38 | `4/4` | `♩ = 132` | `1.818 s` | `1:11.69 – 1:29.87` | `18.18 s` | Stravinsky `E` octatonic / `Bb7#11` shifts, *p → f* | **4. Bb Clarinet (`bb_clarinet`)** |
| **II.c** | *Rosewood & Wire* | 39–50 | `4/4` | `♩ = 132` | `1.818 s` | `1:29.87 – 1:51.69` | `21.82 s` | Quartal `A–D–G–C#` ostinato → percussive break, *mf → ff → p* | **5a. Marimba (`marimba`, 39–46)** & **5b. Jazz Bop Kit (`jazz_kit`, 47–50)** |
| **III.a** | *Damper Mist* | 51–58 | `4/4` | `♩ = 78` | `3.077 s` | `1:51.69 – 2:16.30` | `24.62 s` | `Fmaj9(#11) → Em11 → Abmaj13(#11)`, *pp → mf* | **6. Grand Piano (`concert_grand`)** |
| **III.b** | *Subtone Nocturne* | 59–66 | `4/4` | `♩ = 78` | `3.077 s` | `2:16.30 – 2:40.92` | `24.62 s` | `C#m11 → F#13sus → Fmaj7#11`, *pp → f → pp* | **7. Tenor Sax (`tenor_sax`)** |
| **III.c** | *Evans Brass Horizon* | 67–74 | `4/4` | `♩ = 78` | `3.077 s` | `2:40.92 – 3:05.53` | `24.62 s` | `G13sus4 → Bbmaj9#11 → B7alt`, *p → ff → mp* | **8. Bb Trumpet (`bb_trumpet`)** |
| **IV.a** | *Asymmetric Reed Drive* | 75–84 | `7/8` (6b) + `4/4` (4b) | `♩ = 144` (`♪ = 288`) | `1.458 / 1.667 s` | `3:05.53 – 3:20.95` | `15.42 s` | `E` Mixolydian-b6 / `F#` polychordal riff, *mf → ff* | **9. Alto Sax (`alto_sax`)** |
| **IV.b** | *Spiccato Flight* | 85–94 | `7/8` (4b) + `4/4` (6b) | `♩ = 144` (`♪ = 288`) | `1.458 / 1.667 s` | `3:20.95 – 3:36.78` | `15.83 s` | Ascending `B–E–F#–G#–D` moto perpetuo, *f → ff* | **10. Solo Violin (`solo_violin`)** |
| **V.a** | *Solaris Tutti* | 95–110 | `4/4` | `♩ = 144` | `1.667 s` | `3:36.78 – 4:03.45` | `26.67 s` | Stacked `F#/E`, `Dmaj7/E`, `C#7#9` climax, *ff → fff* | **Full Ensemble Tutti** |
| **V.b** | *Just-Intonation Coda* | 111–116 | `4/4` | `♩ = 72` (exact 2:1) | `3.333 s` | `4:03.45 – 4:23.45` *(+~3.5 s tail)* | `20.00 s` | `E Maj13(#11)` (`CC 111 = JustMajor`), *f → ppp al niente* | **Full Choir → Piano/Flute/String Resonance** |

---

## 4. Per-Instrument Solo Spotlights & Expressive Techniques

Each spotlight is engineered around specific physical behaviors in the PMS engines so that an isolated solo listen immediately distinguishes physical modeling from sample playback.

### Spotlight 1 — Concert Flute (`flute`, mm. 5–12, 8 bars, `♩ = 84`)
- **Musical & Register Design:** Exposed entry on `B3` (59) and `C4` (60) over sparse `concert_harp` open fifths and `sec_cello` *sul tasto* pedal; climbs via sweeping Ravelian 32nd-note arabesques (`E4–F#4–A4–B4–D#5–E5–A5–C6–G6`, MIDI `64–91`) before descending to `F#4` (66).
- **Physical Realism Techniques & PMS Controls:**
  - **Low-register *pp* breathiness:** High `air_tone` (`CC 12` = 0.72 → 0.35 as line ascends) and `breath_noise` (`CC 23` = 0.65), modulated via `jet_angle` (`CC 13`) and `aperture` (`CC 14`).
  - **Authentic catch-breaths:** Explicit `180–260 ms` phrase rests between mm. 6–7 and mm. 10–11 allow `LungTankState` depletion and trigger `non_note::trigger_breath_intake` (`>= 120 ms` gap threshold in `src/flute.rs`).
  - **Articulation & vibrato bloom:** `tongue` (`CC 73`) alternates soft legato air attacks with crisp double-tongued figures in m. 9; `vibrato_depth` (`CC 1`) and `vibrato_rate` (`CC 76`) swell organically only after 250 ms on sustained `E5`/`A5` tones; subtle `jet_whistle` (`CC 19` = 0.25) colors the opening `B3` breathy swell; Class V `taper_air_tail` lingers cleanly at the m. 12 cadence.

### Spotlight 2 — Solo Cello (`solo_cello`, mm. 13–20, 8 bars, `♩ = 84`)
- **Musical & Register Design:** Picks up the flute's dying `F#4` (66) on the A string, drops to an open `C2–G2` (`36–43`) double-stop fifth, and sings a contrapuntal Bach-meets-Schneider arc through `D3–A3–B3–F#4–A4` (`50–69`). Ends in m. 20 with two resonant *pizzicato* eighth notes (`E2–B2`) setting up the upright bass tempo transition.
- **Physical Realism Techniques & PMS Controls:**
  - **Just-Intonation double stops:** `polyphony` (`CC 31` = `AutoPoly`) with `CC 111 = JustMajor` locks the open `C2–G2` and `D3–A3` fifths and `E–G#` third (`-13.7 c`) without equal-tempered beating.
  - **Audible bow reversals:** Long sustained phrases force automatic bow-direction reversals in `BowedString`, exposing bow-coast deceleration and rosin catch transients (`bow_catch` `CC 16` = 0.60, `bow_noise` `CC 14` = 0.55).
  - **Contact point & pressure sweeps:** `bow_position` (`CC 24`) sweeps from warm *sul tasto* (`0.25`) into intense *sul ponticello* (`0.78`) at the m. 17 climax, accompanied by `bow_pressure` (`CC 22`) and `finger_damping` (`CC 13`) shifts during `portamento_time` (`CC 23`) slides; `articulation` (`CC 27`) switches cleanly to *pizzicato* on beat 3 of m. 20.

### Spotlight 3 — Upright Bass (`upright`, mm. 21–28, 8 bars, `♩ = 132`)
- **Musical & Register Design:** Bars 21–24 are **100% unaccompanied** in `E` Dorian (`E1–G1–B1–D2–E2–F#2–G2–A2–D3–F#3–G3`, MIDI `28–55`), blending a driving quarter-note walking line with double-stop syncopations and a high melodic turn in m. 24. In mm. 25–28, `jazz_kit` enters with feather-light ride and hi-hat chick.
- **Physical Realism Techniques & PMS Controls:**
  - **Woody body & pluck physics:** High `pluck_width` (`CC 17`) and moderate `pluck_hardness` (`CC 16`) combined with `finger_scatter` (`CC 18`) produce non-uniform pizzicato finger pulls and bridge-body knock.
  - **Fingerboard mwah & hand position:** `lh_position` (`CC 4`) shifts string/fret assignments realistically while low `action` (`CC 24`) and `legato_slide` (`CC 65`) elicit subtle fingerboard contact buzz on `E2 → G2` slides.
  - **Harmonic node & release damping:** Bar 24 beats 3–4 showcase a ringing `harmonic_node` (`CC 15`) touch on `B3` followed by `release_damping` (`CC 23`) left-hand mute before dropping back to the open `E1` walking groove.

### Spotlight 4 — Bb Clarinet (`bb_clarinet`, mm. 29–38, 10 bars, `♩ = 132`)
- **Musical & Register Design:** Stravinsky *Ebony Concerto* meets Jimmy Giuffre over walking `upright`, `jazz_kit`, and dry muted `bb_flugelhorn`/`bass_clarinet` punctuations. Begins in dark, woody chalumeau (`D3–F3–G#3–B3`, MIDI `50–59`), leaps repeatedly across the throat/register break (`Bb4–B4` to clarion `D5–F#5–A5`), and crests on altissimo `C6–D6` (`84–86`).
- **Physical Realism Techniques & PMS Controls:**
  - **Clarinet-specific CC map (`CONTROLS_CLARINET` in `src/reed.rs`):** Uses `CC 88` (`subtone`) at 0.70 in mm. 29–31 for hollow, odd-harmonic *pp* warmth, then opens `CC 11` (`expression`) and `CC 19` (`overblow`) across the chalumeau-to-clarion break.
  - **Percussive key & tongue artifacts:** `slap_tongue` (`CC 72` = 0.55) spikes percussive low `D3`/`E3` hits in m. 32; `key_noise` (`CC 78`) and `pad_noise` (`CC 79`) highlight fast chromatic runs in mm. 35–36; `portamento` (`CC 5`) adds a brief 35 ms jazz smear into the m. 37 `D6` peak.

### Spotlight 5 — Marimba (`marimba`, mm. 39–46, 8 bars) & Jazz Bop Kit (`jazz_kit`, mm. 47–50, 4-bar solo break, `♩ = 132`)
- **Musical & Register Design:**
  - **Marimba (mm. 39–46):** Exposed 4-mallet polyrhythmic 3-against-4 ostinato (`A2–E3–G3–B3–D4–F#4–A4–C#5–E5–A5`, MIDI `45–81`) over sparse upright bass downbeats, culminating in a rolled minor-11th chorale swell in mm. 45–46.
  - **Jazz Bop Kit (mm. 47–50):** Entire ensemble drops out for a 4-bar exposed drum break trading syncopated snare/tom figures, dynamic hi-hat pedal splashes, and ride-bell accents, ending on a choked crash (`note 58`) into the slow ballad.
- **Physical Realism Techniques & PMS Controls:**
  - **Marimba (`src/mallet.rs`):** Showcases arch-cut rosewood bar tuning (`1 : 4.0 : 8.4`) and aluminum `resonator` (`CC 21`) warmth; `mallet_hardness` (`CC 70`) and `soft_mallet` (`CC 27`) sweep from yarn-muffled *pp* rolls (`0.18`) to crisp *f* rhythmic attacks (`0.78`), while `strike_pos` (`CC 74`) shifts from bar-center fundamental to off-center overtone bite.
  - **Jazz Bop Kit (`src/drums.rs`):** `CC 4` (`hihat_open`) smoothly opens/closes `note 46` around `note 44` pedal chicks; `CC 1` (`strike_pos`) sweeps snare (`note 38`) and ride (`notes 51/59/56/53`) from center punch to shimmering edge; `snare_wires` (`CC 31`) and `snare_buzz` (`CC 85`) couple sympathetically with kick (`note 36`) and tom (`41/43/45/47/48/50`) tension-glide fills; `humanize` (`CC 16`) and `ghost` (`CC 15`) articulate delicate inner-beat drags before the m. 50 `note 58` cymbal choke.

### Spotlight 6 — Grand Piano (`concert_grand`, mm. 51–58, 8 bars, `♩ = 78`)
- **Musical & Register Design:** Exposed harmonic ballad bridge (`Fmaj9#11 → Em11 → Abmaj13#11 → G13sus4`, `E1–G6` / MIDI `28–91`) inspired by Bill Evans's work with Gil Evans and Ravel's *G major Concerto* slow movement. Combines deep `sostenuto` pedal points with crystalline treble arabesques and dense inner-voice harmonic clusters.
- **Physical Realism Techniques & PMS Controls:**
  - **Damper-lift whoosh & felt mechanics:** Rapid and half-pedal `sustain_pedal` (`CC 64`) lifts across chord changes (`0.0 → 1.0 → 0.25 → 1.0`) directly drive `non_note::trigger_damper_whoosh` (`src/piano.rs:1916`), exposing the acoustic felt-off-strings air rush alongside `damper_noise` and `key_release_noise`.
  - **Triple-pedal & soundboard coupling:** `sostenuto_pedal` (`CC 66`) captures the `E1/B1` low anchor while upper triads clear cleanly; `una_corda` (`CC 67`) shifts hammer strike coloration in mm. 51–54; `sympathetic_resonance`, `duplex_scale`, and `blooming_energy` create living upper-partial shimmer on held chord tails.

### Spotlight 7 — Tenor Sax (`tenor_sax`, mm. 59–66, 8 bars, `♩ = 78`)
- **Musical & Register Design:** Intimate ballad melody (`Ab2–Bb2–C3–Eb3–G3–D4–F4–G4–Bb4–D5–F5`, MIDI `44–77`) over soft `concert_grand`, `upright`, `vibraphone` (`motor_speed` slow), and subtle `jazz_kit` rim/cymbal whispers. Opens in whisper-quiet low *subtone* (`Ab2–Eb3`), swells into a passionate *f* upper-register cry (`D5–F5`) in mm. 63–64, and subsides back to breathy *pp*.
- **Physical Realism Techniques & PMS Controls:**
  - ***pp* Subtone & Breath Turbulence:** High `subtone` (`CC 23` = 0.80) paired with gentle `expression` (`CC 11` = 0.28), relaxed `embouchure` (`CC 14`), and elevated `breath_noise` (`CC 22` = 0.68) at phrase starts/ends.
  - **Catch-breaths & Growl inflection:** Deliberate `200–350 ms` rests between ballad phrases trigger `non_note::trigger_breath_intake` in `src/reed.rs`; the m. 64 *f* peak introduces subtle `growl` (`CC 21` = 0.28) and `vibrato_type` (`CC 77`) transitioning from steady diaphragm support into warm jaw vibrato (`CC 1`).

### Spotlight 8 — Bb Trumpet (`bb_trumpet`, mm. 67–74, 8 bars, `♩ = 78`)
- **Musical & Register Design:** Gil Evans brass showcase (`F3–G3–C4–E4–G4–A4–D5–F#5–A5–C6`, MIDI `53–84`) supported by shifting `bb_flugelhorn`, `french_horn_f`, `tenor_trombone`, `bass_trombone`, and `sec_violin`/`sec_viola`/`sec_cello` swells. Opens *p* with half-open `mute_wah` (`CC 28` = 0.45 → 1.0 open by m. 69), executes exposed harmonic **lip slurs**, and soars to a dramatic *ff* **brass bloom** on sustained `A5–C6` (`81–84`) in mm. 71–72 before tapering cleanly.
- **Physical Realism Techniques & PMS Controls:**
  - ***ff* Brass Bloom & Nonlinear Bore:** Sweeping `expression` (`CC 11` = 0.35 → 0.98) coupled with `brassiness` (`CC 29` = 0.72) drives nonlinear shockwave steepening (*cuivré* harmonic bloom) while `dynamic_pitch` (`CC 89`) models realistic player ear-compensated lip pull.
  - **Lip Slurs & Valve Gestures:** `gesture` (`CC 25`) selects `PipeGesture::LipSlur` across harmonic partials on fixed tubing (`C4 → G4 → C5 → E5` in m. 70) and a brief `HornRip` flare into m. 71, accompanied by audible `valve_noise` (`CC 31`), `scoop` (`CC 87`) on m. 68, `shake` (`CC 86`) at the m. 72 climax, and `non_note` catch-breaths before phrase entries.

### Spotlight 9 — Alto Sax (`alto_sax`, mm. 75–84, 10 bars: 6b `7/8` + 4b `4/4`, `♩ = 144`)
- **Musical & Register Design:** Metric jump (`♩ = 78 → 144`) into a jagged Maria Schneider / Stravinsky `7/8` (`2+2+3`) groove anchored by `bass_clarinet`, `baritone_sax`, `upright`, and `jazz_kit`. Explores `E3` to `A5` (`52–81`) with crisp syncopated runs, octave jumps, and biting high-register phrasing that hands baton directly to the Solo Violin.
- **Physical Realism Techniques & PMS Controls:**
  - **Crisp Reed Transient & Register Pops:** `tongue` (`CC 18` = 0.75) and `staccato` (`CC 81`) sharpen rhythmic stabs, while `overblow` (`CC 19`) and `alt_fingering` (`CC 70`) articulate sudden octave/twelfth pops.
  - **Dynamic Textural Contrast:** Brief `subtone` (`CC 23` = 0.50) snap on low `E3/G3` off-beats contrasts against bright *ff* `flutter` (`CC 20` = 0.35) / `growl` (`CC 21` = 0.25) bursts on mm. 83–84 sustained peaks, framed by `key_noise` (`CC 78`) and `pad_noise` (`CC 79`).

### Spotlight 10 — Solo Violin (`solo_violin`, mm. 85–94, 10 bars: 4b `7/8` + 6b `4/4`, `♩ = 144`)
- **Musical & Register Design:** High-wire concertmaster cadenza over pulsing `sec_viola`/`sec_cello` pizzicato and `marimba` propulsion (`G3–D4–A4–E5–B5–D6–F#6–A6`, MIDI `55–93`). Opens with percussive flying *spiccato* 16ths in `7/8`, transitions smoothly in m. 89 (`4/4`) into sweeping *legato* double stops, and drives skyward to `A6` (`93`) to ignite the Ensemble Tutti.
- **Physical Realism Techniques & PMS Controls:**
  - **Spiccato-to-Legato Morph:** `bounce` (`CC 18`) ramps dynamically from `1.0` (thrown bow leaving the string after 60 ms in mm. 85–88) down to `0.0` (continuous on-string *legato* in mm. 89–94), paired with `bow_lift` (`CC 26`) transitions and velocity `accent` (`CC 17`).
  - **Double Stops, Bow Reversals & Expressive Timbre:** `polyphony` (`CC 31` = `AutoPoly`) engages multi-string double stops in mm. 90–92; rapid alternating strokes trigger `bow_catch` (`CC 16`) & `bow_noise` (`CC 14`); `bow_position` (`CC 24`) sweeps from *ordinario* to *sul ponticello* edge as the line climbs to `A6`; `vibrato_onset` (`CC 20`) and `vibrato_depth` (`CC 1`) blossom on top-note holds.

### Section V — Full Ensemble Tutti (`mm. 95–110`, 16 bars, `♩ = 144`) & Just-Intonation Coda (`mm. 111–116`, 6 bars, `♩ = 72`)
- **Ensemble Tutti (mm. 95–110):**
  - **Architecture:** Stacked Maria Schneider / Stravinsky polychordal brass & reed pyramid (`E1` pedal in `upright`/`sec_bass`/`bass_tuba`/`bass_trombone`/`baritone_sax`/`timpani`, `F#` triad shout in `bb_trumpet`/`bb_flugelhorn`/`french_horn_f`/`tenor_trombone`, rapid `Dmaj7` woodwind & `sec_violin`/`sec_viola` counterpoint, `concert_harp` glissandi, `marimba` & `concert_grand` percussive doubling, and explosive `jazz_kit` fills).
  - **Acoustic Separation Without EQ Crutches:** Distinct `CC 108` wear seeds, natural `CC 10` stage azimuths, `sec_*` `divisi_anti_phase` (`CC 85–87`), and brass `unison_anti_phasing` keep the full 29-track ensemble transparent and coherent.
- **Just-Intonation Chorale Coda (mm. 111–116):**
  - **Metric & Harmonic Lock:** Exact 2:1 drop (`♩ = 144 → 72 BPM`) at m. 111 triggers `CC 111 = 1` (`JustMajor`) across all sustained orchestral voices on a monumental `E Maj13(#11)` pyramid.
  - **Al Niente Dissolve (mm. 114–116):** Voices peel away from brass → strings → reeds (`tenor_sax` *pp* subtone taper) → `flute` breathy `B4` air tail, leaving `concert_grand` sustaining an open `E1–B1–G#3–D#4–F#4` chord whose `CC 64` damper release triggers a final natural felt-and-soundboard **damper whoosh** fading into room air.

---

## 5. Production & Verification Readiness Gate

**Rule:** *No instrument may be unlocked for final showcase MIDI rendering until it passes all four verification tiers below on dry/reference physics—with zero score-side EQ, reverb, or compressor workarounds masking engine defects.*

### Tier 1 — Structural Playability & Uncanny-Valley Gate (All 29 Core + 2 Optional Cast IDs)
Must exit `0` (`issues: 0`) across every cast instrument:
1. **Playability Gate (`python3 tools/bench/gate.py <ids> -v`):**
   - Zero `NaN`s, zero clicks (`clk == 0`), zero mute/clipped notes (`pk <= 0.999`, `rms >= -75.0 dBFS`) across every 3rd semitone at `pp` / `mf` / `ff`.
   - Pitch accuracy `<= 10.0 cents` across range (and strict stretched-octave accuracy on `concert_grand`); zero wrong-register octave jumps (`sub <= -3.0 dB`).
   - Zero inert controls (`mel >= 0.02`), zero mid-note ramp clicks (`rampclk == 0`), and click-free `wear` sweeps at `0.3 / 0.6 / 1.0` (`wearbad == 0`).
2. **Uncanny-Valley Gate (`python3 tools/bench/uncanny_gate.py <ids> -v`):**
   - Zero `machine_gun` (`atk_var >= -50.0 dB` across 3 seeds), zero `pre_phon_loud` (`pre_db <= -35.0 dB`), zero `unpitched_sus`.
   - Sustained winds/strings (`strings`, `brass`, `reeds`, `flutes`): zero `flatline` (`sus_std >= 0.15 c`), zero `no_bloom` (`early_std <= sus_std * 1.15` when `sus_std > 4.0 c`), zero `lockstep_harm` (`harm_corr <= 0.985` when `h1_std > 0.15`), and `abs(onset_c) <= 35.0 c`.

### Tier 2 — Single-Note CC0 / Public Domain Calibration Gate (`tools/bench/bench.py`)
Measured against clean CC0 / Public Domain single-note libraries (`ref/cc0_solos/iowa_mis`, `ref/cc0_solos/vsco2_ce`, and newly curated clean CC0 replacements for defective captures listed in `tools/bench/README.md`) and benchmarked against `tools/bench/floor.json`:
- **Spectral Match (`harm` & held-out `harm_ho`):** `<= 2.5 dB` average (target: within `+1.0 dB` of `floor.json` self-variation floor).
- **Log-Mel & Matched-Note Score (`spec` / `spec_ho`):** `<= 3.0 dB` (`bench.py`) and **100% of matched notes `< 0.02`** (`tone_distance.py`).
- **Tuning, Attack & Envelope (`cents`, `atk`, `env`, `noise`):** `abs(cents) <= 5.0 c` (post-`tune` offset), `atk <= 3.0 dB`, `env <= 3.0 dB`, `noise <= 3.5 dB`.
- **Struck / Plucked Physics (`marimba`, `concert_grand`, `upright`, `concert_harp`, `classical_guitar`, `jazz_kit`, `timpani`, `vibraphone`):** `sharp`, `line`, `beat`, `knock` within `+1.5 dB` of `floor.json`, zero stick/onset click flags (`clk == 0`), using `--strict-holdout` where supported (`marimba`).

### Tier 3 — Continuous CC0 Phrase & Non-Note Realism Gate (`duplicate_cc0_solo.py` + `non_note_isolate.py`)
Each spotlight soloist must pass a continuous 15–45 s dry CC0 / Public Domain phrase comparison:
1. **`python3 tools/bench/duplicate_cc0_solo.py <id> <cc0_wav> --out-dir <dir>`:**
   - RMS-matched `log_mel_db <= 3.5 dB` across the continuous solo excerpt.
2. **`python3 tools/bench/non_note_isolate.py compare <cc0_wav> <pms_wav> --out-dir <dir>`:**
   - `dead_digital_gap == false` (`interstitial_floor_db > -100 dB`).
   - `residual_to_harmonic_db` within `±3.0 dB` of the CC0 performer's natural bow/breath/key floor (e.g., `-14.28 dB` violin, `-9.07 dB` cello, `-13.46..-14.25 dB` flute, `-14.61 dB` trumpet, `-12.35 dB` sax).
   - `taper_air_lag_ms >= 30 ms` and within `±40%` of real release taper; `resonator_l1_db <= 3.5 dB`.
   - `brightness_bloom_db_per_db > 0` and within `±0.15 dB/dB` of the CC0 take.
   - Pass 3 transitions (`>= 0.6 st`): `median_glide_ms` within `±50%` of real performer (`~5.7 ms` violin, `~10.4 ms` cello, `~17.9–27.8 ms` flute, `~3.8 ms` trumpet, `~13.7 ms` sax), `median_amp_dip_db` and `median_residual_spike_db` within `±3.0 dB`, plus smooth `phrase_compare.py` slur continuity without erasing detached accents.

### Tier 4 — Ensemble Integration & Unlock Sign-Off
1. **Per-Instrument Lock Matrix:**

| Cast Group / Soloist | Existing CC0 / PD Assets (`ref/cc0_solos` & `ref/`) | Known Gaps / Required CC0 Acquisitions Before Unlock |
| :--- | :--- | :--- |
| **`bb_trumpet`** | Iowa MIS (`pp/mf/ff`), VSCO2 CE (`sus/stac`), PD `usaf_taps_solo.wav` | Close matched-note gap in `docs/measurements/phrase-programs.csv` (`1/8` under `0.02`, mean `0.045`) and validate *ff* `brassiness` bloom & lip-slur transitions against CC0. |
| **`solo_violin`** | Iowa MIS (`pp/mf/ff`), VSCO2 CE (`ArcoVib` + `spic`), CC0 `bach_partita2_allemande_u87.wav` | Bring `dyn-pp` (`0.034`) into `< 0.02` (`15/17 → 17/17`); verify `bounce` spiccato-to-legato ramp & bow reversals via `non_note_isolate.py`. |
| **`solo_cello`** | CC0 `bach_suite1_bwv1007_prelude.wav` *(not in VSCO2 CE)* | Acquire clean CC0 single-note dynamic grid (`pp/mf/ff` across `C2–C5`) to replace non-CC0 baseline & clear `14/17 → 17/17` (`note-D3` `0.040`). |
| **`flute`** | Iowa MIS (`pp/mf/ff`), VSCO2 CE (`susNV/susvib/stac`), CC0 `taffanel_gaubert_ex05.wav` & `ex25.wav` | Resolve upper-register `g5` miss (`7/9 → 9/9` under `0.02`) and validate catch-breath intake + Class V `taper_air_tail` on `ex05`/`ex25`. |
| **`bb_clarinet`** | VSCO2 CE (`susLong` + `stac`) *(already `14/14` `< 0.02` on matched notes)* | Curate a continuous unaccompanied CC0 clarinet phrase (`chalumeau` to `clarion`) for Tier 3 `duplicate_cc0_solo.py` & `non_note_isolate.py` validation. |
| **`alto_sax`** | Iowa MIS (`pp/mf/ff`), CC0 `sax_solo_dry.wav` | Resolve `vel-soft` & low/subtone misses (`10/14 → 14/14` under `0.02`); verify subtone/breath floor against `sax_solo_dry.wav`. |
| **`tenor_sax`** | CC0 `sax_solo_dry.wav` *(already `10/10` `< 0.02` on matched notes)* | Confirm dedicated CC0 tenor single-note `pp` subtone & *f* growl references plus clean continuous tenor phrase for Tier 3. |
| **`upright`** | `ref/bass/studio_upright` *(commercial capture, not CC0)* | Acquire clean CC0 / PD unaccompanied upright bass pizzicato & solo phrase captures (covering `E1–G3`, harmonics, fingerboard slide/mwah). |
| **`concert_grand`** | `ref/piano/steinway_d` *(flagged in `tools/bench/README.md` as wornout 45–107 c flat)* | Acquire clean in-tune CC0 concert grand multi-dynamic notes + continuous solo phrase with audible sustain-pedal damper lifts (`CC 64` whoosh). |
| **`marimba`** | CC0 1.0 VCSL (`ref/marimba/`, 21 clips `note048..084` at `v040/v080/v115`) | Pass `--strict-holdout` early-decay `floor.json` parity (`tools/bench/README.md`) and add a 4-mallet continuous CC0 test phrase for Tier 3. |
| **`jazz_kit`** | `ref/drums/studio_kit` *(non-bop reference)* | Acquire CC0/PD jazz bop kit individual piece hits (`kick`, `snare` wires, `hihat` open/chick, `ride` bell/bow/edge, `toms`) + 4-bar solo break reference. |
| **Tutti Supporting Cast** | `sec_*`, `bb_flugelhorn`, `french_horn_f`, `tenor_trombone`, `bass_trombone`, `bass_tuba`, `bass_clarinet`, `baritone_sax`, `oboe`, `english_horn`, `alto_flute`, `concert_harp`, `classical_guitar`, `vibraphone`, `timpani` | Re-capture `sec_violin` and `sec_cello` at true octave & polyphonic divisi (fixing defects in `tools/bench/README.md`), close `bb_flugelhorn`/`bass_clarinet`/`alto_flute` misses, and pass Tiers 1–2 across all supporting voices. |

2. **Final Multi-Track Mix & Intonation Sign-Off (post-unlock):**
   - Dry multi-track alignment check verifying `CC 111 = JustMajor` chord lock in mm. 1–4, 13–20, and 111–116 (zero unintended beating on open fifths/thirds).
   - Full 116-bar render at 48 kHz stereo with deterministic per-track seeds, peak headroom `<= -1.0 dBFS`, zero digital overs, and audible non-note breathing/damper/bow-reversal transitions across every spotlight boundary.

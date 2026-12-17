# Varied Unaccompanied Solo CC0 1.0 / Public Domain Reference Audio

Curated multi-phrase unaccompanied solo acoustic instrument recordings in `/Users/xmacbookm5/Projects/pms-education/ref/cc0_solos/varied/<instrument>/`, selected to cover contrasting expressions, dynamic swells, register/valve/key changes, staccato/spiccato, legato/cantabile, wide leaps, and ceremonial brass calls.

Every track was verified by full audio playback (`read_file` listening check), upstream license inspection via Wikimedia Commons API / Freesound HTML / Internet Archive Metadata API (strictly **CC0 1.0 Universal** or **Public Domain**; zero CC-BY or copyrighted works), and sample-accurate Python `wave`/`ffprobe` inspection (all 48 kHz 16-bit `pcm_s16le` WAV, `0` clipped samples, `peak < -0.5 dBFS`, no accompaniment).

## Track Inventory

| Instrument | Local File | Duration | Format | Peak (dBFS) | License |
|---|---|---|---|---|---|
| `trumpet` | `trumpet/usmc_tattoo_bugle_pd.wav` | 50.000000 s | 48 kHz stereo `pcm_s16le` | -2.17 dBFS | Public Domain (`PD-USGov-Military-Marines`) |
| `trumpet` | `trumpet/usaf_to_the_colors_pd.wav` | 39.053063 s | 48 kHz stereo `pcm_s16le` | -6.38 dBFS | Public Domain (`PD-USGov-Military-Air Force`) |
| `trumpet` | `trumpet/emirdemirel_trumpet_solo_cc0.wav` | 38.550042 s | 48 kHz mono `pcm_s16le` | -8.34 dBFS | CC0 1.0 Universal |
| `trumpet` | `trumpet/emirdemirel_trumpet_natmin_cc0.wav` | 48.000000 s | 48 kHz mono `pcm_s16le` | -9.05 dBFS | CC0 1.0 Universal |
| `sax` | `sax/emirdemirel_tenor_sax_major_cc0.wav` | 43.200000 s | 48 kHz mono `pcm_s16le` | -5.81 dBFS | CC0 1.0 Universal |
| `sax` | `sax/emirdemirel_tenor_sax_natmin_cc0.wav` | 49.500000 s | 48 kHz mono `pcm_s16le` | -3.26 dBFS | CC0 1.0 Universal |
| `sax` | `sax/henkonen_tenor_sax_improv_cc0.wav` | 28.551729 s | 48 kHz mono `pcm_s16le` | -6.81 dBFS | CC0 1.0 Universal |
| `violin` | `violin/qmul_paganini_caprice20_spiccato_cc0.wav` | 47.450000 s | 48 kHz mono `pcm_s16le` | -9.77 dBFS | CC0 1.0 Universal |
| `violin` | `violin/qmul_bach_sonata1_adagio_cantabile_cc0.wav` | 42.300000 s | 48 kHz mono `pcm_s16le` | -20.28 dBFS | CC0 1.0 Universal |
| `clarinet` | `clarinet/debudding_clarinet_ortf_cc0.wav` | 46.000000 s | 48 kHz stereo `pcm_s16le` | -2.61 dBFS | CC0 1.0 Universal |
| `clarinet` | `clarinet/insemt_clarinet_lyrical_cc0.wav` | 37.302875 s | 48 kHz stereo `pcm_s16le` | -11.55 dBFS | CC0 1.0 Universal |
| `clarinet` | `clarinet/jorgensmann_basset_clarinet_pd.wav` | 39.500062 s | 48 kHz stereo `pcm_s16le` | -1.82 dBFS | Public Domain (`pd-author`) |

---

## Detailed Provenance & Verification

### 1. Trumpet — `trumpet/usmc_tattoo_bugle_pd.wav`
- **Title:** Tattoo (U.S. Marine Corps Ceremonial Bugle Call)
- **Performer / Author:** Sgt. Codie Lynn Williams, U.S. Marine Corps (ceremonial bugler for Marine Barracks Washington, on Soprano bugle in G per Marine Corps Band Manual, 2012)
- **Notes:** Unaccompanied ceremonial bugle call featuring wide open-harmonic brass leaps, brisk fanfare articulations, sustained phrases, and natural dynamic swells (`-1.5 dB` trim and `0.5 s` fade-out applied to trim 51.41 s source cleanly to 50.00 s).
- **Page URL:** `https://commons.wikimedia.org/wiki/File:Tattoo_bugle_call.ogg` (original source: `http://marineband.usmc.mil/audio_resources/ceremonial_music/index.htm`)
- **Direct Download URL:** `https://upload.wikimedia.org/wikipedia/commons/4/4b/Tattoo_bugle_call.ogg`
- **License:** Public Domain (`{{PD-USGov-Military-Marines}}`)
- **Raw Source:** `vorbis`, 44,100 Hz, stereo, 51.412494 s (2,328,095 bytes)
- **Conversion:** `ffmpeg -y -v error -i usmc_tattoo.ogg -vn -ss 0.0 -t 50.0 -af volume=-1.5dB,afade=t=out:st=49.5:d=0.5 -ar 48000 -c:a pcm_s16le usmc_tattoo_bugle_pd.wav`
- **Delivered Verification:** 48,000 Hz stereo `pcm_s16le`, 50.000000 s (2,400,000 frames), peak `-2.17 dBFS` (`max=25513`), `clips=0`
- **Delivered Size / SHA-256:** 9,600,078 bytes / `a81d8017a94433357da41571ce33e862277cad2f08daeb1f80d60ad77962f821`

### 2. Trumpet — `trumpet/usaf_to_the_colors_pd.wav`
- **Title:** To the Colors
- **Performer / Author:** United States Air Force Heritage of America Band, Concert Band (track 20, disc 1 of *Ceremonial Music*, 2005; unaccompanied bugle/trumpet call)
- **Notes:** Crisp triple-tongued/sixteenth-note bugle call motifs, bright brass transients, and sustained octave holds.
- **Page URL:** `https://commons.wikimedia.org/wiki/File:To_the_Colors_-_Concert_Band_-_United_States_Air_Force_Heritage_of_America_Band.mp3` (original source: `https://www.music.af.mil/Multimedia/Music/Public-Domain-Music/`)
- **Direct Download URL:** `https://upload.wikimedia.org/wikipedia/commons/4/4a/To_the_Colors_-_Concert_Band_-_United_States_Air_Force_Heritage_of_America_Band.mp3`
- **License:** Public Domain (`{{PD-USGov-Military-Air Force}}` for performance and recording)
- **Raw Source:** `mp3`, 44,100 Hz, stereo, 39.063813 s (893,626 bytes)
- **Conversion:** `ffmpeg -y -v error -i usaf_to_the_colors.mp3 -vn -ar 48000 -c:a pcm_s16le usaf_to_the_colors_pd.wav`
- **Delivered Verification:** 48,000 Hz stereo `pcm_s16le`, 39.053063 s (1,874,547 frames), peak `-6.38 dBFS` (`max=15726`), `clips=0`
- **Delivered Size / SHA-256:** 7,498,466 bytes / `ec3d5432a63095302b3cbcc426af957163b8e63de6432f1d0dafd98c5ce79d92`

### 3. Trumpet — `trumpet/emirdemirel_trumpet_solo_cc0.wav`
- **Title:** trumpetsolo0_hikmet.aiff
- **Performer / Uploader:** Hikmet Altunbaşlıer (performer), uploaded by `emirdemirel` (2018-01-21)
- **Notes:** Dry close-mic studio recording (Zoom H6, 10 m² sound-proof studio) of a valved jazz trumpet solo improvisation spanning agile valve runs, wide interval leaps, crisp staccato bursts, legato phrasing, and dynamic shading.
- **Page URL:** `https://freesound.org/people/emirdemirel/sounds/416026/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/416/416026_6803295-hq.ogg`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, mono, 38.550023 s (419,113 bytes)
- **Conversion:** `ffmpeg -y -v error -i fs416026_emirdemirel_trumpetsolo0.ogg -vn -ar 48000 -c:a pcm_s16le emirdemirel_trumpet_solo_cc0.wav`
- **Delivered Verification:** 48,000 Hz mono `pcm_s16le`, 38.550042 s (1,850,402 frames), peak `-8.34 dBFS` (`max=12549`), `clips=0`
- **Delivered Size / SHA-256:** 3,700,882 bytes / `571f51e60204c8feb3e475757d9dbc42a6725af38750a5fa72241b6cff8ed2e5`

### 4. Trumpet — `trumpet/emirdemirel_trumpet_natmin_cc0.wav`
- **Title:** hikmet_naturalmin.aiff
- **Performer / Uploader:** Hikmet Altunbaşlıer (performer), uploaded by `emirdemirel` (2018-02-12)
- **Notes:** Dry close-mic studio recording (Zoom H6, 10 m² sound-proof studio) of a minor-scale valved trumpet improvisation featuring expressive dynamic swells, vibrato, legato phrasing, and articulated valve-change turns (trimmed from `2.0 s` for 48.00 s).
- **Page URL:** `https://freesound.org/people/emirdemirel/sounds/417963/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/417/417963_6803295-hq.ogg`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, mono, 77.026916 s (819,161 bytes)
- **Conversion:** `ffmpeg -y -v error -i fs417963_emirdemirel_natmin_trumpet.ogg -vn -ss 2.0 -t 48.0 -ar 48000 -c:a pcm_s16le emirdemirel_trumpet_natmin_cc0.wav`
- **Delivered Verification:** 48,000 Hz mono `pcm_s16le`, 48.000000 s (2,304,000 frames), peak `-9.05 dBFS` (`max=11562`), `clips=0`
- **Delivered Size / SHA-256:** 4,608,078 bytes / `1e9d65f9ae8aead85d2acb233e8082fe6d9af9a8a9793f6cd98ff9e3ac997d1b`

### 5. Saxophone — `sax/emirdemirel_tenor_sax_major_cc0.wav`
- **Title:** toprak_major1.aiff
- **Performer / Uploader:** Toprak Barut (performer), uploaded by `emirdemirel` (2018-02-12)
- **Notes:** Dry close-mic studio recording (Zoom H6, 15 m² sound-proof studio `@Yüzen Oda`, Ankara, Turkey) of a Bb-major scale jazz tenor saxophone improvisation featuring fast runs, wide leaps spanning down to low Bb2 (`~98 Hz`), staccato punctuation, and crisp breath pauses.
- **Page URL:** `https://freesound.org/people/emirdemirel/sounds/417962/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/417/417962_6803295-hq.ogg`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, mono, 52.983900 s (582,497 bytes)
- **Conversion:** `ffmpeg -y -v error -i fs417962_emirdemirel_toprak_major1_sax.ogg -vn -ss 0.0 -t 43.2 -ar 48000 -c:a pcm_s16le emirdemirel_tenor_sax_major_cc0.wav`
- **Delivered Verification:** 48,000 Hz mono `pcm_s16le`, 43.200000 s (2,073,600 frames), peak `-5.81 dBFS` (`max=16795`), `clips=0`
- **Delivered Size / SHA-256:** 4,147,278 bytes / `89db356a4dd19fa0d7b16ecdfa59cd265f4913da37bf2796493bb4b8a52338e7`

### 6. Saxophone — `sax/emirdemirel_tenor_sax_natmin_cc0.wav`
- **Title:** toprak_natmin.aiff
- **Performer / Uploader:** Toprak Barut (performer), uploaded by `emirdemirel` (2018-02-12)
- **Notes:** Dry close-mic studio recording (Zoom H6, 15 m² sound-proof studio `@Yüzen Oda`, Ankara, Turkey) of a Bb-minor scale jazz tenor saxophone improvisation featuring expressive dynamic swells, low-register richness (`~92 Hz`), legato bends, and staccato/legato contrast (`0.4 s` fade-out at `49.1 s`).
- **Page URL:** `https://freesound.org/people/emirdemirel/sounds/417961/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/417/417961_6803295-hq.ogg`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, mono, 52.265828 s (580,740 bytes)
- **Conversion:** `ffmpeg -y -v error -i fs417961_emirdemirel_toprak_natmin_sax.ogg -vn -ss 1.1 -t 49.5 -af afade=t=out:st=49.1:d=0.4 -ar 48000 -c:a pcm_s16le emirdemirel_tenor_sax_natmin_cc0.wav`
- **Delivered Verification:** 48,000 Hz mono `pcm_s16le`, 49.500000 s (2,376,000 frames), peak `-3.26 dBFS` (`max=22514`), `clips=0`
- **Delivered Size / SHA-256:** 4,752,078 bytes / `30b000f5248b321d8cdf382898986932514d8c7bb0249936c8266904b9435f54`

### 7. Saxophone — `sax/henkonen_tenor_sax_improv_cc0.wav`
- **Title:** Sax improvisation 3.aif
- **Performer / Uploader:** `HenKonen` (2023-04-03; pack *Sounds and Scapes 3 - Instruments*)
- **Notes:** Clean studio tenor saxophone ballad improvisation featuring lyrical vibrato, warm sustained phrasing, grace-note turns, and smooth ascending/descending scalar runs.
- **Page URL:** `https://freesound.org/people/HenKonen/sounds/682310/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/682/682310_10938187-hq.ogg`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, mono, 28.551723 s (348,981 bytes)
- **Conversion:** `ffmpeg -y -v error -i fs682310_henkonen_sax_improv3.ogg -vn -ar 48000 -c:a pcm_s16le henkonen_tenor_sax_improv_cc0.wav`
- **Delivered Verification:** 48,000 Hz mono `pcm_s16le`, 28.551729 s (1,370,483 frames), peak `-6.81 dBFS` (`max=14954`), `clips=0`
- **Delivered Size / SHA-256:** 2,741,044 bytes / `3ab1bd6850951fa4effa399a6f729ece3cc7d97b6dacec29bec95bdb9a7df2b1`

### 8. Violin — `violin/qmul_paganini_caprice20_spiccato_cc0.wav`
- **Title:** Paganini's 20th Caprice - QMUL Listening Room 18th Apr 2013 (`U87 Take 1`)
- **Notes:** Dry studio close-mic (Neumann U87) recording in the MAT Listening Room, QMUL, London, UK (2013-04-18). Excerpt (`66.65 s`–`114.10 s`) isolates the fast detached/spiccato middle section with brisk bow rebounds, string-crossing arpeggios, and a clean held cadence.
- **Page URL:** `https://archive.org/details/PaganiniCaprice20_QMUL_ListeningRoom2`
- **Direct Download URL:** `https://archive.org/download/PaganiniCaprice20_QMUL_ListeningRoom2/Raw%20Tracks/Take%201/U87Take1.aiff`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `pcm_s24be`, 48,000 Hz, mono, 196.500000 s (28,296,054 bytes)
- **Conversion:** `ffmpeg -y -v error -i qmul_paganini_caprice20_u87.aiff -vn -ss 66.65 -t 47.45 -ar 48000 -c:a pcm_s16le qmul_paganini_caprice20_spiccato_cc0.wav`
- **Delivered Verification:** 48,000 Hz mono `pcm_s16le`, 47.450000 s (2,277,600 frames), peak `-9.77 dBFS` (`max=10644`), `clips=0`
- **Delivered Size / SHA-256:** 4,555,278 bytes / `339b8736d33110a4fe6b773519b622de7e809a68f096bd733dbb1d6ec25cdaad`

### 9. Violin — `violin/qmul_bach_sonata1_adagio_cantabile_cc0.wav`
- **Title:** Bach 1st Violin Sonata - William Goodenough House - Nov 2014 (BWV 1001, 1st Movement: Adagio, Oktava MK012 L)
- **Notes:** Close-mic solo violin recording (Oktava MK012 L) captured at William Goodenough House, Goodenough College, London, UK (2014-11-09). Excerpt (`0.40 s`–`42.70 s`) captures lyrical cantabile bowing, resonant polyphonic double/triple/quadruple stops, baroque trills, and wide dynamic headroom preserved directly from raw mic levels.
- **Page URL:** `https://archive.org/details/Bach1stViolinSonata_112014`
- **Direct Download URL:** `https://archive.org/download/Bach1stViolinSonata_112014/Raw%20Tracks/Bach1stViolinSonata-1stMovement-OktavaMk012L1.aiff`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `pcm_s24be`, 96,000 Hz, mono, 238.000000 s (68,544,054 bytes)
- **Conversion:** `ffmpeg -y -v error -i qmul_bach_sonata1_adagio_mk012.aiff -vn -ss 0.40 -t 42.30 -ar 48000 -c:a pcm_s16le qmul_bach_sonata1_adagio_cantabile_cc0.wav`
- **Delivered Verification:** 48,000 Hz mono `pcm_s16le`, 42.300000 s (2,030,400 frames), peak `-20.28 dBFS` (`max=3173`), `clips=0`
- **Delivered Size / SHA-256:** 4,060,878 bytes / `fae64cd617385f59c367071453c118dccfedc71ad18fed943c58ac4e672ed4c2`

### 10. Clarinet — `clarinet/debudding_clarinet_ortf_cc0.wav`
- **Title:** Clarinet- ORTF Stereo Pair (NT-5's)-01.wav
- **Performer / Uploader:** Gareth Stuart (performer), uploaded by `debudding` (2007-11-28; pack *Clarinet- Rode NT5 stereo techniques*)
- **Notes:** Close ORTF stereo pair (Røde NT5) solo clarinet phrases testing wide chalumeau-to-clarion leaps, staccato repeated-note motifs, trills, dynamic swells, and subtle acoustic key/breath detail.
- **Page URL:** `https://freesound.org/people/debudding/sounds/44361/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/44/44361_62250-hq.ogg`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, stereo, 46.000000 s (1,126,262 bytes)
- **Conversion:** `ffmpeg -y -v error -i fs44361_debudding_clarinet_ortf.ogg -vn -ar 48000 -c:a pcm_s16le debudding_clarinet_ortf_cc0.wav`
- **Delivered Verification:** 48,000 Hz stereo `pcm_s16le`, 46.000000 s (2,208,000 frames), peak `-2.61 dBFS` (`max=24264`), `clips=0`
- **Delivered Size / SHA-256:** 8,832,078 bytes / `ec33327ac52cc1afef8aa04eca2003aa727dcf5a1836796cc50e356fd36db7d0`

### 11. Clarinet — `clarinet/insemt_clarinet_lyrical_cc0.wav`
- **Title:** Clarinetist at Josep Maria Ruera.wav
- **Performer / Uploader:** `InsEMT` (2018-03-22; Conservatori Escola Josep Maria Ruera, Granollers)
- **Notes:** Lyrical legato solo clarinet melody recorded in light natural conservatory room acoustics, curving smoothly across chalumeau and clarion registers with gentle expressive inflection.
- **Page URL:** `https://freesound.org/people/InsEMT/sounds/422998/`
- **Direct Download URL:** `https://cdn.freesound.org/previews/422/422998_8448018-hq.ogg`
- **License:** CC0 1.0 Universal (`http://creativecommons.org/publicdomain/zero/1.0/`)
- **Raw Source:** `vorbis`, 44,100 Hz, stereo, 37.302857 s (735,906 bytes)
- **Conversion:** `ffmpeg -y -v error -i fs422998_insemt_clarinetist.ogg -vn -ar 48000 -c:a pcm_s16le insemt_clarinet_lyrical_cc0.wav`
- **Delivered Verification:** 48,000 Hz stereo `pcm_s16le`, 37.302875 s (1,790,538 frames), peak `-11.55 dBFS` (`max=8671`), `clips=0`
- **Delivered Size / SHA-256:** 7,162,230 bytes / `eceaae138988060317e132682a19d2e08b24d86aae5d1bb028702827ae412b4b`

### 12. Clarinet — `clarinet/jorgensmann_basset_clarinet_pd.wav`
- **Title:** "Cool in Rhythmn" (dedicated to Stan Kenton) — basset clarinet solo improvisation 2008
- **Performer / Author:** Theo Jörgensmann (basset clarinet; recorded live in Hamburg, Germany, 2008-07; Ogg conversion by Herbert Weisrock)
- **Notes:** Contrasting contemporary/free-jazz solo basset clarinet improvisation featuring agile bebop leaps, crisp staccato bursts, altissimo pops, and subtle key/slap texture (`-2.0 dB` headroom trim and `0.05 s` fade-in applied from `55.48 s` to end).
- **Page URL:** `https://commons.wikimedia.org/wiki/File:Cool_in_Rhythmn_basset_clarinet_solo_improvisation_2008.ogg`
- **Direct Download URL:** `https://upload.wikimedia.org/wikipedia/commons/7/7e/Cool_in_Rhythmn_basset_clarinet_solo_improvisation_2008.ogg`
- **License:** Public Domain (`{{pd-author|Theo Jörgensmann}}`, Wikimedia OTRS `{{PermissionTicket|id=2009122710016046}}`)
- **Raw Source:** `vorbis`, 44,100 Hz, stereo, 94.980045 s (1,570,629 bytes)
- **Conversion:** `ffmpeg -y -v error -i jorgensmann_cool_in_rhythmn.ogg -vn -ss 55.48 -af volume=-2.0dB,afade=t=in:st=0:d=0.05 -ar 48000 -c:a pcm_s16le jorgensmann_basset_clarinet_pd.wav`
- **Delivered Verification:** 48,000 Hz stereo `pcm_s16le`, 39.500062 s (1,896,003 frames), peak `-1.82 dBFS` (`max=26561`), `clips=0`
- **Delivered Size / SHA-256:** 7,584,090 bytes / `541f81b5ef4fbc99f38257a05d657c86339bf03510b743a5faa9cfb9cf50e0b7`

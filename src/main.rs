#![allow(dead_code)]

use std::path::Path;

use pms_education::{
    analyze, smf, wav, Articulation, BowLift, BrassKind, BrassSynth, Ensemble, FluteSynth, HarmonicsMode,
    InstrumentDef, InstrumentKind, MuteType, PipeGesture, PipeModel, ReedKind, ReedSynth, Suite, TrumpetSynth, TubeType,
    ViolinEnsemble, ViolinParams, Wear, CATALOG,
};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        print_usage();
        return;
    }

    match args[1].as_str() {
        "render" => cmd_render(&args[2..]),
        "demo" => cmd_demo(&args[2..]),
        "showcase" => cmd_showcase(&args[2..]),
        "features" => cmd_features(&args[2..]),
        "flute" => cmd_flute(&args[2..]),
        "trumpet" => cmd_trumpet(&args[2..]),
        "brass" => cmd_brass(&args[2..]),
        "reed" => cmd_reed(&args[2..]),
        "analyze" => cmd_analyze(&args[2..]),
        "compare" => cmd_compare(&args[2..]),
        "list" => cmd_list(),
        "controls" => cmd_controls(&args[2..]),
        "schema" => cmd_schema(&args[2..]),
        "play" => cmd_play(&args[2..]),
        "audit" => cmd_audit(&args[2..]),
        _ => print_usage(),
    }
}

fn print_usage() {
    eprintln!(
        "pms-edu — Clean-room physical modeling strings (Violin, Viola, Cello, Bass) in Rust\n\
         Usage:\n\
           pms-edu render [--instrument violin|viola|cello|bass] --note 60 --dur 3.0 [--players 1] [--expr 0.72] [--pres 0.48] [--pos 0.125] [--bright 0.55] [--vib 12] [--sordino 0.0] [--ambience 0.50] [--art arco|spiccato|pizz] --out out.wav\n\
           pms-edu demo [--out-dir out]\n\
           pms-edu showcase [--out-dir out/showcase]\n\
           pms-edu list                            every instrument id, range and program number\n\
           pms-edu controls <id>                   its controls with CC and NRPN numbers\n\
           pms-edu schema <id|all>                 export adaptive Easy/Pro UI JSON schema for SYMP/Moan\n\
           pms-edu play song.mid --inst <id>[,<channel>:<id>...] [--wear 0..1] [--seed N] [--tail 4] --out out.wav\n\
           pms-edu play song.mid --ensemble ChamberStringsMed   (or OrchestralBrassFull, CinematicFlutePad, PastoralLead, MidnightBrass)\n\
           pms-edu audit [<id> ... | --all] [--strict] [--max-jump-db 6.0]\n\
           pms-edu analyze file.wav\n\
           pms-edu compare ref.wav cand.wav"
    );
}

fn cmd_render(args: &[String]) {
    let mut kind = InstrumentKind::Violin;
    let mut note = 60.0_f64;
    let mut dur = 3.0_f64;
    let mut players = 1usize;
    let mut params = ViolinParams::default();
    let mut out_path = String::from("out/violin.wav");

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--instrument" | "--inst" => {
                i += 1;
                kind = InstrumentKind::from_name(&args[i]);
            }
            "--note" => {
                i += 1;
                note = args[i].parse().unwrap_or(60.0);
            }
            "--dur" => {
                i += 1;
                dur = args[i].parse().unwrap_or(3.0);
            }
            "--players" => {
                i += 1;
                players = args[i].parse().unwrap_or(1);
            }
            "--expr" => {
                i += 1;
                params.expression = args[i].parse().unwrap_or(0.72);
            }
            "--pres" => {
                i += 1;
                params.bow_pressure = args[i].parse().unwrap_or(0.48);
            }
            "--pos" => {
                i += 1;
                params.bow_position = args[i].parse().unwrap_or(0.125);
            }
            "--bright" => {
                i += 1;
                params.brightness = args[i].parse().unwrap_or(0.55);
            }
            "--vib" => {
                i += 1;
                params.vibrato_depth = args[i].parse().unwrap_or(12.0);
            }
            "--sordino" => {
                i += 1;
                params.sordino = args[i].parse().unwrap_or(0.0);
            }
            "--ambience" => {
                i += 1;
                params.ambience = args[i].parse().unwrap_or(0.50);
            }
            "--tune-hz" => {
                i += 1;
                params.tuning_hz = args[i].parse().unwrap_or(440.0);
            }
            "--raw-bridge" => {
                params.raw_bridge = true;
                params.ambience = 0.0;
            }
            "--art" => {
                i += 1;
                params.articulation = match args[i].as_str() {
                    "spiccato" => Articulation::Spiccato,
                    "pizz" | "pizzicato" => Articulation::Pizzicato,
                    _ => Articulation::Arco,
                };
            }
            "--out" => {
                i += 1;
                out_path = args[i].clone();
            }
            _ => {}
        }
        i += 1;
    }

    let fs = 48000u32;
    let total = ((dur + 0.45) * fs as f64) as usize;
    let off_sample = (dur * fs as f64) as usize;

    let mut ens = ViolinEnsemble::new(kind, fs as f64, players, 0x504D_5356_494F_4C49);
    ens.params = params;
    ens.note_on(note, 0.82);

    let mut l = vec![0.0_f32; total];
    let mut r = vec![0.0_f32; total];

    ens.render_stereo(&mut l[..off_sample], &mut r[..off_sample]);
    ens.note_off();
    ens.render_stereo(&mut l[off_sample..], &mut r[off_sample..]);

    if let Some(parent) = Path::new(&out_path).parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    wav::write_wav_stereo_f32(Path::new(&out_path), fs, &l, &r).expect("write wav");
    println!("Wrote {}", out_path);
}

fn cmd_demo(args: &[String]) {
    let mut out_dir = String::from("out");
    if args.len() >= 2 && args[0] == "--out-dir" {
        out_dir = args[1].clone();
    }
    let _ = std::fs::create_dir_all(&out_dir);
    let fs = 48000u32;

    // Expressive solo violin phrase (D4 -> A4 -> B4 -> G4 -> E4 -> D4)
    // with crisp finger-drop legato (11 ms), bow-weight easing, re-bowing,
    // dynamic bow-speed arching, and delayed-onset organic vibrato.
    let mut solo = ViolinEnsemble::new(InstrumentKind::Violin, fs as f64, 1, 42);
    solo.params.vibrato_rate = 5.3;
    solo.params.portamento_ms = 11.0; // crisp finger drop, no theremin swoop!
    solo.params.bow_noise = 0.48;
    solo.params.fullness = 0.58;
    solo.params.brightness = 0.50;
    solo.params.ambience = 0.58;

    let phrase: &[(f64, f64, f64, bool, bool)] = &[
        // (midi_note, duration_s, peak_expression, legato_from_prev, is_ending_diminuendo)
        (62.0, 0.95, 0.68, false, false), // D4
        (69.0, 0.95, 0.76, true, false),  // A4 string-crossing legato
        (71.0, 0.55, 0.78, true, false),  // B4 same-string finger drop
        (67.0, 0.80, 0.72, false, false), // G4 clean fresh bow stroke
        (64.0, 0.55, 0.66, true, false),  // E4 string-crossing legato
        (62.0, 1.35, 0.64, true, true),   // D4 warm diminuendo ending
    ];

    let total_s: f64 = phrase.iter().map(|p| p.1).sum::<f64>() + 0.85;
    let total = (total_s * fs as f64) as usize;
    let mut l = vec![0.0_f32; total];
    let mut r = vec![0.0_f32; total];

    let block = 128usize;
    let mut cursor = 0usize;
    for &(n, dur, peak_expr, legato, is_ending) in phrase {
        let len = (dur * fs as f64) as usize;
        if legato {
            solo.glide_to(n);
        } else {
            // Fresh bow stroke (no rebow+glide collision!)
            solo.note_on(n, 0.78);
        }
        let mut pos = 0usize;
        while pos < len && cursor + pos < total {
            let chunk = block.min(len - pos).min(total - (cursor + pos));
            let t_sec = pos as f64 / fs as f64;
            let frac = pos as f64 / len as f64;
            // Natural bow-speed arch; ending note tapers smoothly into a warm diminuendo
            let arch = if is_ending {
                let swell = 0.85 + 0.15 * (std::f64::consts::PI * (frac * 1.4).min(1.0)).sin();
                let taper = if frac > 0.35 {
                    1.0 - 0.68 * ((frac - 0.35) / 0.65).powf(1.3)
                } else {
                    1.0
                };
                swell * taper
            } else {
                0.78 + 0.22 * (std::f64::consts::PI * frac).sin()
            };
            solo.params.expression = (peak_expr * arch).clamp(0.14, 0.95);
            // Delayed-onset solo vibrato (blooms in smoothly after ~180 ms, softens on diminuendo)
            let vib_in = ((t_sec - 0.18) / 0.28).clamp(0.0, 1.0);
            let vib_out = if is_ending && frac > 0.65 {
                1.0 - 0.6 * ((frac - 0.65) / 0.35)
            } else {
                1.0
            };
            solo.params.vibrato_depth = 12.5 * vib_in * vib_in * vib_out;
            solo.render_stereo(
                &mut l[cursor + pos..cursor + pos + chunk],
                &mut r[cursor + pos..cursor + pos + chunk],
            );
            pos += chunk;
        }
        cursor = (cursor + len).min(total);
    }
    solo.note_off();
    if cursor < total {
        solo.render_stereo(&mut l[cursor..], &mut r[cursor..]);
    }

    let solo_path = format!("{}/solo-violin-phrase.wav", out_dir);
    wav::write_wav_stereo_f32(Path::new(&solo_path), fs, &l, &r).expect("write solo phrase");
    println!("Wrote {}", solo_path);

    // 8-player violin section sustained C4 (MIDI 60) and D5 (MIDI 74) for SWAM comparison
    for &(label, note) in &[("c4", 60.0), ("d5", 74.0)] {
        let mut sec = ViolinEnsemble::new(InstrumentKind::Violin, fs as f64, 8, 1337);
        sec.params.vibrato_depth = 10.0;
        sec.params.expression = 0.72;
        sec.params.bow_pressure = 0.48;
        let dur = 2.8_f64;
        let off = (dur * fs as f64) as usize;
        let tot = ((dur + 0.5) * fs as f64) as usize;
        let mut sl = vec![0.0_f32; tot];
        let mut sr = vec![0.0_f32; tot];
        sec.note_on(note, 0.82);
        sec.render_stereo(&mut sl[..off], &mut sr[..off]);
        sec.note_off();
        sec.render_stereo(&mut sl[off..], &mut sr[off..]);
        let path = format!("{}/violin-section-{}.wav", out_dir, label);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &sl, &sr).expect("write section");
        println!("Wrote {}", path);
    }
}

fn cmd_showcase(args: &[String]) {
    let mut out_dir = String::from("out/showcase");
    if args.len() >= 2 && args[0] == "--out-dir" {
        out_dir = args[1].clone();
    }
    let _ = std::fs::create_dir_all(&out_dir);
    let fs = 48000u32;

    // Render all 4 string-section instruments across multiple SWAM-style settings:
    // arco (normal), sul_tasto, sul_ponticello, sordino, and pizzicato.
    let instruments: &[(InstrumentKind, f64, &str)] = &[
        (InstrumentKind::Violin, 69.0, "a4"), // A4 (440 Hz)
        (InstrumentKind::Viola, 62.0, "d4"),  // D4 (293.7 Hz)
        (InstrumentKind::Cello, 48.0, "c3"),  // C3 (130.8 Hz)
        (InstrumentKind::Bass, 33.0, "a1"),   // A1 (55.0 Hz)
    ];

    let presets: &[(&str, f64, f64, f64, Articulation)] = &[
        // (label, bow_pos, bow_pres, sordino, articulation)
        ("arco", 0.125, 0.48, 0.0, Articulation::Arco),
        ("sultasto", 0.24, 0.36, 0.0, Articulation::Arco),
        ("ponticello", 0.065, 0.56, 0.0, Articulation::Arco),
        ("sordino", 0.13, 0.44, 0.85, Articulation::Arco),
        ("pizz", 0.16, 0.48, 0.0, Articulation::Pizzicato),
    ];

    for &(kind, note, note_lbl) in instruments {
        let players = kind.default_section_players();
        for &(preset_lbl, pos, pres, sord, art) in presets {
            let mut ens = ViolinEnsemble::new(kind, fs as f64, players, 2026);
            ens.params.bow_position = pos;
            ens.params.bow_pressure = pres;
            ens.params.sordino = sord;
            ens.params.articulation = art;
            ens.params.expression = 0.74;
            ens.params.vibrato_depth = if art == Articulation::Pizzicato { 0.0 } else { 9.0 };
            ens.params.ambience = 0.52;

            let dur = if art == Articulation::Pizzicato { 1.4 } else { 2.4 };
            let off = (dur * fs as f64) as usize;
            let tot = ((dur + 0.6) * fs as f64) as usize;
            let mut l = vec![0.0_f32; tot];
            let mut r = vec![0.0_f32; tot];

            ens.note_on(note, 0.82);
            ens.render_stereo(&mut l[..off], &mut r[..off]);
            ens.note_off();
            ens.render_stereo(&mut l[off..], &mut r[off..]);

            let path = format!("{}/{}-{}-{}.wav", out_dir, kind.name(), note_lbl, preset_lbl);
            wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write showcase");
            println!("Wrote {}", path);
        }
    }
}

fn cmd_features(args: &[String]) {
    let mut out_dir = String::from("out/features");
    if args.len() >= 2 && args[0] == "--out-dir" {
        out_dir = args[1].clone();
    }
    let _ = std::fs::create_dir_all(&out_dir);
    let fs = 48000u32;

    // 1. Harmonics (1st octave flageolet on G4 -> G5, and 2nd twelfth on G4 -> D6)
    for &(lbl, mode) in &[
        ("harmonics-octave", HarmonicsMode::Octave),
        ("harmonics-twelfth", HarmonicsMode::Twelfth),
    ] {
        let mut ens = ViolinEnsemble::new(InstrumentKind::Violin, fs as f64, 6, 701);
        ens.params.harmonics = mode;
        ens.params.vibrato_depth = 6.0;
        ens.params.ambience = 0.58;
        let off = (2.2 * fs as f64) as usize;
        let tot = (3.0 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        ens.note_on(67.0, 0.78);
        ens.render_stereo(&mut l[..off], &mut r[..off]);
        ens.note_off();
        ens.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 2. True physical alternating-bow orchestral Tremolo
    {
        let mut ens = ViolinEnsemble::new(InstrumentKind::Violin, fs as f64, 8, 702);
        ens.params.tremolo_depth = 0.92;
        ens.params.tremolo_rate = 9.5;
        ens.params.expression = 0.78;
        ens.params.ambience = 0.55;
        let off = (2.5 * fs as f64) as usize;
        let tot = (3.2 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        ens.note_on(69.0, 0.85);
        ens.render_stereo(&mut l[..off], &mut r[..off]);
        ens.note_off();
        ens.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/tremolo-physical.wav", out_dir);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 3. BowLift: OffString (ringing release) vs OnString (damped bow-stop)
    for &(lbl, lift) in &[
        ("bowlift-offstring", BowLift::OffString),
        ("bowlift-onstring", BowLift::OnString),
    ] {
        let mut ens = ViolinEnsemble::new(InstrumentKind::Violin, fs as f64, 1, 703);
        ens.params.bow_lift = lift;
        ens.params.ambience = 0.25;
        let off = (1.1 * fs as f64) as usize;
        let tot = (2.1 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        ens.note_on(69.0, 0.85);
        ens.render_stereo(&mut l[..off], &mut r[..off]);
        ens.note_off();
        ens.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 4. Divisi / Polyphonic chord (G major: G3 + D4 + B4 + G5 across 8 violins)
    {
        let mut ens = ViolinEnsemble::new(InstrumentKind::Violin, fs as f64, 8, 704);
        ens.params.vibrato_depth = 10.0;
        ens.params.fullness = 0.65;
        ens.params.ambience = 0.60;
        let off = (2.8 * fs as f64) as usize;
        let tot = (3.8 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        ens.chord_on(&[55.0, 62.0, 71.0, 79.0], 0.80);
        ens.render_stereo(&mut l[..off], &mut r[..off]);
        ens.note_off();
        ens.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/divisi-chord-gmaj.wav", out_dir);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 5. Expressive Pitch Bend (+/- 2 semitones smooth glide)
    {
        let mut ens = ViolinEnsemble::new(InstrumentKind::Violin, fs as f64, 6, 705);
        ens.params.vibrato_depth = 8.0;
        ens.params.ambience = 0.55;
        let off = (2.8 * fs as f64) as usize;
        let tot = (3.5 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        ens.note_on(69.0, 0.82);
        let blk = 128usize;
        let mut pos = 0;
        while pos < off {
            let ch = blk.min(off - pos);
            let t = pos as f64 / off as f64;
            ens.params.pitch_bend = 2.0 * (2.0 * std::f64::consts::PI * t).sin();
            ens.render_stereo(&mut l[pos..pos + ch], &mut r[pos..pos + ch]);
            pos += ch;
        }
        ens.params.pitch_bend = 0.0;
        ens.note_off();
        ens.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/pitch-bend-2st.wav", out_dir);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }
}

fn cmd_flute(args: &[String]) {
    let mut out_dir = String::from("out/flute");
    if args.len() >= 2 && args[0] == "--out-dir" {
        out_dir = args[1].clone();
    }
    let _ = std::fs::create_dir_all(&out_dir);
    let fs = 48000u32;

    // 1. 6-note 3-octave calibration grid matching ref/variflute/{c4,g4,c5,g5,c6,g6}.wav
    for &(lbl, midi) in &[
        ("c4", 60u8),
        ("g4", 67),
        ("c5", 72),
        ("g5", 79),
        ("c6", 84),
        ("g6", 91),
    ] {
        let mut fl = FluteSynth::new(fs as f64, 5150);
        fl.params.expression = 0.76;
        fl.params.vibrato_depth = 0.0;
        let off = (1.6 * fs as f64) as usize;
        let tot = (2.1 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        fl.note_on(midi, 100);
        fl.render_stereo(&mut l[..off], &mut r[..off]);
        fl.note_off(midi);
        fl.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 2. Flutter tongue, Panpipe (ClosedCylinder), and Baroque Traverso (Conical) demos
    for &(lbl, tube, flutter, absrb) in &[
        ("c5-flutter", TubeType::OpenCylinder, 0.85, 0.50),
        ("c5-panpipe", TubeType::ClosedCylinder, 0.0, 0.75),
        ("c5-traverso", TubeType::Conical, 0.0, 0.80),
    ] {
        let mut fl = FluteSynth::new(fs as f64, 5151);
        fl.params.tube_type = tube;
        fl.params.flutter_tongue = flutter;
        fl.params.material_absrb = absrb;
        fl.params.vibrato_depth = 10.0;
        let off = (2.0 * fs as f64) as usize;
        let tot = (2.6 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        fl.note_on(72, 100);
        fl.render_stereo(&mut l[..off], &mut r[..off]);
        fl.note_off(72);
        fl.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 3. Lyrical solo flute phrase with real breath gap between sub-phrases
    //    (C5 -> E5 -> G5 -> A5 -> G5 [breath] E5 -> D5 -> C5 diminuendo)
    {
        let mut fl = FluteSynth::new(fs as f64, 5152);
        fl.params.vibrato_rate = 5.4;
        fl.params.ambience = 0.68;
        // (midi_note, duration_s, peak_expr, legato_from_prev, breath_gap_before_s, is_ending)
        let phrase: &[(u8, f64, f64, bool, f64, bool)] = &[
            (72, 0.65, 0.68, false, 0.00, false),
            (76, 0.55, 0.76, true,  0.00, false),
            (79, 0.70, 0.82, true,  0.00, false),
            (81, 0.50, 0.85, true,  0.00, false),
            (79, 0.60, 0.76, true,  0.00, false),
            (76, 0.48, 0.74, false, 0.14, false), // real 140ms flutist breath before 2nd sub-phrase!
            (74, 0.48, 0.66, true,  0.00, false),
            (72, 1.25, 0.62, true,  0.00, true),  // warm diminuendo ending
        ];
        let total_s: f64 = phrase.iter().map(|x| x.1 + x.4).sum::<f64>() + 1.5;
        let tot = (total_s * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        let blk = 128usize;
        let mut cur = 0usize;
        let mut prev: Option<u8> = None;
        for &(n, dur, pk_e, leg, gap_s, is_end) in phrase {
            if gap_s > 0.0 {
                if let Some(p) = prev.take() {
                    fl.note_off(p);
                }
                let gap_len = (gap_s * fs as f64) as usize;
                let end_g = (cur + gap_len).min(tot);
                fl.render_stereo(&mut l[cur..end_g], &mut r[cur..end_g]);
                cur = end_g;
            }
            let len = (dur * fs as f64) as usize;
            if !leg {
                if let Some(p) = prev {
                    fl.note_off(p);
                }
            }
            fl.note_on(n, if leg { 96 } else { 104 });
            if leg {
                if let Some(p) = prev {
                    fl.note_off(p);
                }
            }
            prev = Some(n);
            let mut pos = 0;
            while pos < len && cur + pos < tot {
                let ch = blk.min(len - pos).min(tot - (cur + pos));
                let t = pos as f64 / fs as f64;
                let frac = pos as f64 / len as f64;
                let arch = if is_end {
                    let swell = 0.84 + 0.16 * (std::f64::consts::PI * (frac * 1.4).min(1.0)).sin();
                    let taper = if frac > 0.35 {
                        1.0 - 0.72 * ((frac - 0.35) / 0.65).powf(1.25)
                    } else {
                        1.0
                    };
                    swell * taper
                } else {
                    0.76 + 0.24 * (std::f64::consts::PI * frac).sin()
                };
                fl.params.expression = (pk_e * arch).clamp(0.14, 0.95);
                let vib_in = ((t - 0.14) / 0.25).clamp(0.0, 1.0);
                fl.params.vibrato_depth = 12.0 * vib_in * vib_in;
                fl.render_stereo(&mut l[cur + pos..cur + pos + ch], &mut r[cur + pos..cur + pos + ch]);
                pos += ch;
            }
            cur = (cur + len).min(tot);
        }
        if let Some(p) = prev {
            fl.note_off(p);
        }
        if cur < tot {
            fl.render_stereo(&mut l[cur..], &mut r[cur..]);
        }
        let path = format!("{}/solo-flute-phrase.wav", out_dir);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }
}

fn cmd_trumpet(args: &[String]) {
    let mut out_dir = String::from("out/trumpet");
    if args.len() >= 2 && args[0] == "--out-dir" {
        out_dir = args[1].clone();
    }
    let _ = std::fs::create_dir_all(&out_dir);
    let fs = 48000u32;

    // 1. All 5 Trumpet/Flugelhorn family comparison notes
    let grid: &[(&str, BrassKind, u8, f64)] = &[
        ("bb-f3", BrassKind::BbTrumpet, 53, 0.75),
        ("bb-bb3", BrassKind::BbTrumpet, 58, 0.75),
        ("bb-f4", BrassKind::BbTrumpet, 65, 0.75),
        ("bb-bb4", BrassKind::BbTrumpet, 70, 0.75),
        ("bb-d5", BrassKind::BbTrumpet, 74, 0.75),
        ("bb-g5", BrassKind::BbTrumpet, 79, 0.75),
        ("c-g4", BrassKind::CTrumpet, 67, 0.75),
        ("piccolo-g5", BrassKind::PiccoloTrumpet, 79, 0.75),
        ("flugelhorn-f4", BrassKind::BbFlugelhorn, 65, 0.75),
        ("flugelhorn-eb-bb4", BrassKind::EbFlugelhorn, 70, 0.75),
    ];

    for &(lbl, kind, midi, expr) in grid {
        let mut tr = TrumpetSynth::new(kind, fs as f64, 9001);
        tr.params.expression = expr;
        tr.params.vibrato_depth = 0.0;
        let off = (1.5 * fs as f64) as usize;
        let tot = (2.9 * fs as f64) as usize; // +1.4s full release & hall tail
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        tr.note_on(midi, 100);
        tr.render_stereo(&mut l[..off], &mut r[..off]);
        tr.note_off(midi);
        tr.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 2. Classic Mutes + Growl + Flutter + Half-Valve showcase on Bb Trumpet F4
    for &(lbl, mute, growl, flutter, hv) in &[
        ("bb-f4-straight", MuteType::Straight, 0.0, 0.0, 0.0),
        ("bb-f4-cup", MuteType::Cup, 0.0, 0.0, 0.0),
        ("bb-f4-harmon", MuteType::HarmonStemOut, 0.0, 0.0, 0.0),
        ("bb-f4-bucket", MuteType::Bucket, 0.0, 0.0, 0.0),
        ("bb-f4-growl", MuteType::Open, 0.85, 0.0, 0.0),
        ("bb-f4-flutter", MuteType::Open, 0.0, 0.82, 0.0),
        ("bb-f4-halfvalve", MuteType::Open, 0.0, 0.0, 0.75),
    ] {
        let mut tr = TrumpetSynth::new(BrassKind::BbTrumpet, fs as f64, 9002);
        tr.params.mute = mute;
        tr.params.growl = growl;
        tr.params.flutter_tongue = flutter;
        tr.params.half_valve = hv;
        tr.params.vibrato_depth = 10.0;
        let off = (1.7 * fs as f64) as usize;
        let tot = (3.1 * fs as f64) as usize; // +1.4s full release & hall tail
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        tr.note_on(65, 102);
        tr.render_stereo(&mut l[..off], &mut r[..off]);
        tr.note_off(65);
        tr.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 3. Expressive Solo Bb Trumpet phrase (F4 -> Bb4 -> C5 -> D5 -> C5 -> Bb4 -> G4 -> F4)
    {
        let mut tr = TrumpetSynth::new(BrassKind::BbTrumpet, fs as f64, 9003);
        tr.params.vibrato_rate = 5.3;
        tr.params.ambience = 0.62;
        let phrase: &[(u8, f64, f64, bool, f64, bool)] = &[
            (65, 0.55, 0.70, false, 0.00, false),
            (70, 0.60, 0.80, true,  0.00, false),
            (72, 0.45, 0.85, true,  0.00, false),
            (74, 0.75, 0.90, true,  0.00, false),
            (72, 0.45, 0.82, false, 0.12, false), // real breath pause
            (70, 0.45, 0.76, true,  0.00, false),
            (67, 0.45, 0.70, true,  0.00, false),
            (65, 1.15, 0.68, true,  0.00, true),
        ];
        let total_s: f64 = phrase.iter().map(|x| x.1 + x.4).sum::<f64>() + 1.5;
        let tot = (total_s * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        let blk = 128usize;
        let mut cur = 0usize;
        let mut prev: Option<u8> = None;
        for &(n, dur, pk_e, leg, gap_s, is_end) in phrase {
            if gap_s > 0.0 {
                if let Some(p) = prev.take() {
                    tr.note_off(p);
                }
                let end_g = (cur + (gap_s * fs as f64) as usize).min(tot);
                tr.render_stereo(&mut l[cur..end_g], &mut r[cur..end_g]);
                cur = end_g;
            }
            let len = (dur * fs as f64) as usize;
            if !leg {
                if let Some(p) = prev {
                    tr.note_off(p);
                }
            }
            tr.note_on(n, if leg { 96 } else { 108 });
            if leg {
                if let Some(p) = prev {
                    tr.note_off(p);
                }
            }
            prev = Some(n);
            let mut pos = 0;
            while pos < len && cur + pos < tot {
                let ch = blk.min(len - pos).min(tot - (cur + pos));
                let t = pos as f64 / fs as f64;
                let frac = pos as f64 / len as f64;
                let arch = if is_end {
                    let taper = if frac > 0.4 {
                        1.0 - 0.68 * ((frac - 0.4) / 0.6).powf(1.2)
                    } else {
                        1.0
                    };
                    (0.85 + 0.15 * (std::f64::consts::PI * frac).sin()) * taper
                } else {
                    0.78 + 0.22 * (std::f64::consts::PI * frac).sin()
                };
                tr.params.expression = (pk_e * arch).clamp(0.18, 0.96);
                let vib_in = ((t - 0.16) / 0.28).clamp(0.0, 1.0);
                tr.params.vibrato_depth = 13.0 * vib_in * vib_in;
                tr.render_stereo(&mut l[cur + pos..cur + pos + ch], &mut r[cur + pos..cur + pos + ch]);
                pos += ch;
            }
            cur = (cur + len).min(tot);
        }
        if let Some(p) = prev {
            tr.note_off(p);
        }
        if cur < tot {
            tr.render_stereo(&mut l[cur..], &mut r[cur..]);
        }
        let path = format!("{}/solo-trumpet-phrase.wav", out_dir);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 4. Flugelhorn Eb user-setup matches (Flutter Tongue 0.81 + Breath 0.50, and Growl + Flutter)
    for &(lbl, flutter, growl) in &[
        ("flugelhorn-eb-user-match", 0.81, 0.0),
        ("flugelhorn-eb-growl", 0.45, 0.82),
    ] {
        let mut tr = TrumpetSynth::new(BrassKind::EbFlugelhorn, fs as f64, 9005);
        tr.params.expression = 0.75;
        tr.params.flutter_tongue = flutter;
        tr.params.growl = growl;
        tr.params.growl_freq = 78.3;
        tr.params.breath_noise = 0.50;
        tr.params.ambience = 0.58;
        let notes: &[(u8, f64, bool)] = &[
            (63, 0.75, false), // Eb4 (matches user-setup-phrase.wav start!)
            (70, 0.70, true),  // Bb4
            (72, 0.80, true),  // C5
            (75, 0.70, true),  // Eb5
            (72, 0.65, true),  // C5
            (70, 1.00, true),  // Bb4
        ];
        let tot = ((notes.iter().map(|x| x.1).sum::<f64>() + 1.5) * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        let mut cur = 0usize;
        let mut prev: Option<u8> = None;
        for &(n, dur, leg) in notes {
            let len = (dur * fs as f64) as usize;
            tr.note_on(n, 100);
            if leg {
                if let Some(p) = prev {
                    tr.note_off(p);
                }
            }
            prev = Some(n);
            let end = (cur + len).min(tot);
            tr.render_stereo(&mut l[cur..end], &mut r[cur..end]);
            cur = end;
        }
        if let Some(p) = prev {
            tr.note_off(p);
        }
        if cur < tot {
            tr.render_stereo(&mut l[cur..], &mut r[cur..]);
        }
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }
}

fn cmd_brass(args: &[String]) {
    let mut out_dir = String::from("out/brass");
    if args.len() >= 2 && args[0] == "--out-dir" {
        out_dir = args[1].clone();
    }
    let _ = std::fs::create_dir_all(&out_dir);
    let fs = 48000u32;

    // 1. All 5 Trombones + French Horns + Euphonium + Tubas reference notes (+1.5s full hall tail)
    let grid: &[(&str, BrassKind, u8, f64, f64)] = &[
        ("alto-eb3", BrassKind::AltoTrombone, 51, 0.75, 0.0),
        ("tenor-bb2", BrassKind::TenorTrombone, 46, 0.75, 0.0),
        ("tenor-bb2-ff", BrassKind::TenorTrombone, 46, 1.00, 0.0),
        ("tenor-bass-bb2", BrassKind::TenorBassTrombone, 46, 0.75, 0.0),
        ("bass-bb1", BrassKind::BassTrombone, 34, 0.75, 0.0),
        ("bass-bb1-ff", BrassKind::BassTrombone, 34, 1.00, 0.0),
        ("double-bass-bb2", BrassKind::DoubleBassTrombone, 46, 0.75, 0.0),
        ("horn-f-f3", BrassKind::FrenchHornF, 53, 0.75, 0.0),
        ("horn-f-stopped", BrassKind::FrenchHornF, 53, 0.85, 1.0),
        ("horn-bb-bb3", BrassKind::FrenchHornBb, 58, 0.75, 0.0),
        ("euphonium-bb2", BrassKind::Euphonium, 46, 0.75, 0.0),
        ("bass-tuba-eb2", BrassKind::BassTuba, 39, 0.75, 0.0),
        ("contrabass-tuba-c1", BrassKind::ContrabassTuba, 24, 0.80, 0.0),
    ];

    for &(lbl, kind, midi, expr, stop) in grid {
        let mut br = BrassSynth::new(kind, fs as f64, 9100);
        br.params.expression = expr;
        br.params.hand_stop = stop;
        br.params.vibrato_depth = 0.0;
        let off = (1.5 * fs as f64) as usize;
        let tot = (3.0 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        br.note_on(midi, 102);
        br.render_stereo(&mut l[..off], &mut r[..off]);
        br.note_off(midi);
        br.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 2. Tenor Trombone continuous Slide glissando & pedal phrase
    {
        let mut tb = BrassSynth::new(BrassKind::TenorTrombone, fs as f64, 9101);
        tb.params.pipe_model = PipeModel::Slide;
        tb.params.portamento_ms = 75.0;
        tb.params.expression = 0.82;
        let notes: &[(u8, f64, bool)] = &[
            (41, 0.75, false), // F2
            (46, 0.75, true),  // Bb2
            (50, 0.65, true),  // D3
            (53, 0.90, true),  // F3
            (46, 0.75, true),  // Bb2
            (34, 1.10, true),  // Pedal Bb1
        ];
        let tot = ((notes.iter().map(|x| x.1).sum::<f64>() + 1.5) * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        let mut cur = 0usize;
        let mut prev: Option<u8> = None;
        for &(n, dur, leg) in notes {
            let len = (dur * fs as f64) as usize;
            tb.note_on(n, 104);
            if leg {
                if let Some(p) = prev {
                    tb.note_off(p);
                }
            }
            prev = Some(n);
            let end = (cur + len).min(tot);
            tb.render_stereo(&mut l[cur..end], &mut r[cur..end]);
            cur = end;
        }
        if let Some(p) = prev {
            tb.note_off(p);
        }
        if cur < tot {
            tb.render_stereo(&mut l[cur..], &mut r[cur..]);
        }
        let path = format!("{}/tenor-slide-phrase.wav", out_dir);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // 3. French Horn F orchestral Horn Rip phrase
    {
        let mut fh = BrassSynth::new(BrassKind::FrenchHornF, fs as f64, 9102);
        fh.params.pipe_gesture = PipeGesture::HornRip;
        fh.params.portamento_ms = 95.0;
        fh.params.expression = 0.85;
        let notes: &[(u8, f64, bool)] = &[
            (48, 0.75, false), // C3
            (60, 0.95, true),  // Rip up octave to C4
            (65, 0.85, true),  // Rip to F4
            (60, 0.70, true),  // C4
            (53, 1.10, true),  // F3
        ];
        let tot = ((notes.iter().map(|x| x.1).sum::<f64>() + 1.5) * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        let mut cur = 0usize;
        let mut prev: Option<u8> = None;
        for &(n, dur, leg) in notes {
            let len = (dur * fs as f64) as usize;
            fh.note_on(n, 104);
            if leg {
                if let Some(p) = prev {
                    fh.note_off(p);
                }
            }
            prev = Some(n);
            let end = (cur + len).min(tot);
            fh.render_stereo(&mut l[cur..end], &mut r[cur..end]);
            cur = end;
        }
        if let Some(p) = prev {
            fh.note_off(p);
        }
        if cur < tot {
            fh.render_stereo(&mut l[cur..], &mut r[cur..]);
        }
        let path = format!("{}/horn-f-rip-phrase.wav", out_dir);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }
}

fn cmd_reed(args: &[String]) {
    let mut out_dir = String::from("out/woodwinds");
    if args.len() >= 2 && args[0] == "--out-dir" {
        out_dir = args[1].clone();
    }
    let _ = std::fs::create_dir_all(&out_dir);
    let fs = 48000u32;

    let grid: &[(&str, ReedKind, u8, f64)] = &[
        ("clarinet-g3", ReedKind::BbClarinet, 55, 0.75),
        ("clarinet-c4", ReedKind::BbClarinet, 60, 0.75),
        ("clarinet-a4", ReedKind::BbClarinet, 69, 0.75),
        ("clarinet-g5", ReedKind::BbClarinet, 79, 0.75),
        ("bass-clarinet-c3", ReedKind::BassClarinet, 48, 0.75),
        ("soprano-sax-bb4", ReedKind::SopranoSax, 70, 0.75),
        ("alto-sax-a3", ReedKind::AltoSax, 57, 0.75),
        ("tenor-sax-c4", ReedKind::TenorSax, 60, 0.75),
        ("baritone-sax-a3", ReedKind::BaritoneSax, 57, 0.75),
        ("oboe-a4", ReedKind::Oboe, 69, 0.75),
        ("english-horn-d4", ReedKind::EnglishHorn, 62, 0.75),
        ("bassoon-c3", ReedKind::Bassoon, 48, 0.75),
        ("contrabassoon-c1", ReedKind::Contrabassoon, 24, 0.80),
    ];

    for &(lbl, kind, midi, expr) in grid {
        let mut rw = ReedSynth::new(kind, fs as f64, 9200);
        rw.params.expression = expr;
        let off = (1.5 * fs as f64) as usize;
        let tot = (3.0 * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        rw.note_on(midi, 100);
        rw.render_stereo(&mut l[..off], &mut r[..off]);
        rw.note_off(midi);
        rw.render_stereo(&mut l[off..], &mut r[off..]);
        let path = format!("{}/{}.wav", out_dir, lbl);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }

    // Clarinet legato phrase crossing throat -> clarion register break (matches SWAM legato-break-phrase.wav)
    {
        let mut cl = ReedSynth::new(ReedKind::BbClarinet, fs as f64, 9201);
        cl.params.expression = 0.76;
        cl.params.vibrato_depth = 8.0;
        let notes: &[(u8, f64, bool)] = &[
            (60, 0.55, false), (67, 0.55, true), (69, 0.55, true), (71, 0.55, true),
            (72, 0.65, true),  (76, 0.65, true), (72, 0.55, true), (67, 0.55, true),
            (60, 1.00, true),
        ];
        let tot = ((notes.iter().map(|x| x.1).sum::<f64>() + 1.5) * fs as f64) as usize;
        let (mut l, mut r) = (vec![0.0_f32; tot], vec![0.0_f32; tot]);
        let mut cur = 0usize;
        let mut prev: Option<u8> = None;
        for &(n, dur, leg) in notes {
            let len = (dur * fs as f64) as usize;
            cl.note_on(n, 98);
            if leg { if let Some(p) = prev { cl.note_off(p); } }
            prev = Some(n);
            let end = (cur + len).min(tot);
            cl.render_stereo(&mut l[cur..end], &mut r[cur..end]);
            cur = end;
        }
        if let Some(p) = prev { cl.note_off(p); }
        if cur < tot { cl.render_stereo(&mut l[cur..], &mut r[cur..]); }
        let path = format!("{}/clarinet-break-phrase.wav", out_dir);
        wav::write_wav_stereo_f32(Path::new(&path), fs, &l, &r).expect("write");
        println!("Wrote {}", path);
    }
}

fn cmd_analyze(args: &[String]) {
    if args.is_empty() {
        print_usage();
        return;
    }
    let w = wav::read_wav(Path::new(&args[0])).expect("read wav");
    let rep = analyze::analyze(&w);
    analyze::print_report(&args[0], &rep);
}

fn cmd_compare(args: &[String]) {
    if args.len() < 2 {
        print_usage();
        return;
    }
    let w_ref = wav::read_wav(Path::new(&args[0])).expect("read ref");
    let w_cand = wav::read_wav(Path::new(&args[1])).expect("read cand");
    let r_ref = analyze::analyze(&w_ref);
    let r_cand = analyze::analyze(&w_cand);

    analyze::print_report(&format!("REF: {}", args[0]), &r_ref);
    analyze::print_report(&format!("CAND: {}", args[1]), &r_cand);

    let cents = if r_ref.f0_hz > 20.0 && r_cand.f0_hz > 20.0 {
        1200.0 * (r_cand.f0_hz / r_ref.f0_hz).log2()
    } else {
        0.0
    };
    let mut h_mae = 0.0;
    for i in 0..8 {
        h_mae += (r_cand.harmonics_db[i] - r_ref.harmonics_db[i]).abs();
    }
    h_mae /= 8.0;

    println!("=== DIFF (CAND - REF) ===");
    println!(
        "  f0 diff: {:+.1} cents   centroid diff: {:+.0} Hz   H1..H8 MAE: {:.1} dB",
        cents,
        r_cand.centroid_hz - r_ref.centroid_hz,
        h_mae
    );
}

fn cmd_list() {
    for (i, d) in CATALOG.iter().enumerate() {
        println!("{i:3}  {:22} {:22} {:8} MIDI {}-{}", d.id, d.name, d.family, d.range.0, d.range.1);
    }
}

fn cmd_schema(args: &[String]) {
    let target = args.first().map(|s| s.as_str()).unwrap_or("all");
    if target == "all" {
        print!("[");
        for (i, def) in CATALOG.iter().enumerate() {
            if i > 0 {
                print!(",");
            }
            let s = Suite::new(def.id, 48_000.0, 1).unwrap();
            print!("{}", pms_education::build_ui_schema(&s).to_json());
        }
        println!("]");
    } else {
        let Some(s) = Suite::new(target, 48_000.0, 1) else {
            eprintln!("unknown instrument '{target}'; see `pms-edu list`");
            std::process::exit(2);
        };
        println!("{}", pms_education::build_ui_schema(&s).to_json());
    }
}

fn cmd_controls(args: &[String]) {
    let Some(s) = args.first().and_then(|id| Suite::new(id, 48_000.0, 1)) else {
        eprintln!("unknown instrument; see `pms-edu list`");
        std::process::exit(2);
    };
    println!("{:>4} {:>4}  {:26} {:12} {:>7}  name", "NRPN", "CC", "id", "group", "value");
    for (i, c) in s.engine().controls().iter().enumerate() {
        let cc = c.cc.map_or("-".into(), |x| x.to_string());
        let v = s.engine().get_control(c.id).unwrap_or(f64::NAN);
        println!("{i:4} {cc:>4}  {:26} {:12} {v:7.3}  {}{}", c.id, format!("{:?}", c.group), c.name, if c.bipolar { " (bipolar)" } else { "" });
    }
}

fn cmd_play(args: &[String]) {
    let opt = |k: &str| args.iter().position(|a| a == k).and_then(|i| args.get(i + 1));
    let num = |k: &str, d: f64| opt(k).map_or(d, |v| v.parse().unwrap_or_else(|_| fail(&format!("bad value for {k}"))));
    let file = args.first().unwrap_or_else(|| fail("play: which .mid file?"));
    let bytes = std::fs::read(file).unwrap_or_else(|e| fail(&format!("{file}: {e}")));
    let song = smf::parse(&bytes).unwrap_or_else(|e| fail(&format!("{file}: {e}")));
    let find = |id: &str| InstrumentDef::find(id).unwrap_or_else(|| fail(&format!("unknown instrument {id}"))).id;
    let (mut all, mut map) = ("concert_grand", [None; 16]);
    for part in opt("--inst").map_or("", |s| s).split(',').filter(|p| !p.is_empty()) {
        match part.split_once(':') {
            Some((ch, id)) => {
                let c: usize = ch.parse().ok().filter(|c| (1..=16).contains(c)).unwrap_or_else(|| fail("channels are 1-16"));
                map[c - 1] = Some(find(id));
            }
            None => all = find(part),
        }
    }
    let pick = |ch: u8| map[ch as usize].unwrap_or(if ch == 9 { "studio_kit" } else { all });
    let wear = Wear::new(num("--wear", 0.0), num("--seed", 1.0) as u64);
    let (mut l, mut r) = match opt("--ensemble") {
        Some(name) => {
            let names: Vec<_> = Ensemble::presets().iter().map(|p| p.name).collect();
            let p = Ensemble::find_preset(name).unwrap_or_else(|| fail(&format!("unknown ensemble {name}; one of {}", names.join(", "))));
            let mut e = Ensemble::new(p, 48_000.0, 2026);
            if !wear.is_mint() {
                e.set_wear(wear.amount, wear.seed);
            }
            smf::render_ensemble(&song, &mut e, 48_000.0, num("--tail", 4.0))
        }
        None => smf::render(&song, pick, wear, 48_000.0, num("--tail", 4.0)),
    };
    let pk = l.iter().chain(&r).fold(0f32, |a, x| a.max(x.abs()));
    if pk > 0.89 {
        l.iter_mut().chain(&mut r).for_each(|x| *x *= 0.89 / pk);
    }
    let out = opt("--out").map_or("out/play.wav", |s| s);
    if let Some(p) = Path::new(out).parent() {
        let _ = std::fs::create_dir_all(p);
    }
    wav::write_wav_stereo_f32(Path::new(out), 48_000, &l, &r).unwrap_or_else(|e| fail(&e));
    println!("Wrote {out}");
}

fn cmd_audit(args: &[String]) {
    let mut strict = false;
    let mut all = false;
    let mut max_jump_db = 6.0_f64;
    let mut ids: Vec<&str> = Vec::new();
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--strict" => strict = true,
            "--all" => all = true,
            "--max-jump-db" => {
                i += 1;
                if let Some(v) = args.get(i) {
                    max_jump_db = v.parse().unwrap_or(6.0);
                }
            }
            s if !s.starts_with('-') => ids.push(s),
            _ => {}
        }
        i += 1;
    }

    let targets: Vec<&InstrumentDef> = if all || ids.is_empty() {
        CATALOG.iter().filter(|d| d.family != "drums").collect()
    } else {
        ids.iter()
            .map(|id| InstrumentDef::find(id).unwrap_or_else(|| fail(&format!("unknown instrument {id}"))))
            .collect()
    };

    let fs = 48_000.0;
    let block = 240usize;
    let n_note = (0.80 * fs) as usize / block * block;
    let n_hold = (0.60 * fs) as usize / block * block;
    let measure_start = (0.12 * fs) as usize;
    let measure_end = (0.55 * fs) as usize;

    let mut total_flags = 0usize;
    for def in targets {
        let (lo, hi) = def.range;
        let mut rms_dbs: Vec<(u8, f64)> = Vec::new();
        let mut flags: Vec<String> = Vec::new();
        let mut max_peak = 0.0_f32;

        // 1. Detached sweep at mf (vel 96) across full range + soft/loud sanity checks
        for note in lo..=hi {
            let mut s = Suite::new(def.id, fs, 7).unwrap();
            s.note_on(note, 96);
            let (mut l, mut r) = (vec![0.0_f32; n_note], vec![0.0_f32; n_note]);
            let mut pos = 0;
            while pos < n_note {
                if pos == n_hold {
                    s.note_off(note);
                }
                let m = block.min(n_note - pos);
                s.render(&mut l[pos..pos + m], &mut r[pos..pos + m]);
                pos += m;
            }
            let mut sum_sq = 0.0_f64;
            let mut non_finite = false;
            for k in measure_start..measure_end {
                let v = 0.5 * (l[k] + r[k]);
                if !v.is_finite() {
                    non_finite = true;
                } else {
                    max_peak = max_peak.max(l[k].abs()).max(r[k].abs());
                    sum_sq += (v as f64) * (v as f64);
                }
            }
            if non_finite {
                flags.push(format!("note {note}: NaN/Inf"));
            }
            let rms = (sum_sq / (measure_end - measure_start) as f64).sqrt();
            let db = 20.0 * rms.max(1e-6).log10();
            if db < -70.0 {
                flags.push(format!("note {note}: silent ({db:.1} dB)"));
            }
            rms_dbs.push((note, db));
        }

        // Neighbor-note level jump check
        let mut worst_jump = 0.0_f64;
        for w in rms_dbs.windows(2) {
            let jump = (w[1].1 - w[0].1).abs();
            worst_jump = worst_jump.max(jump);
            if jump > max_jump_db {
                flags.push(format!(
                    "jump {}->{}: {:+.1} dB ({:.1} -> {:.1} dB)",
                    w[0].0,
                    w[1].0,
                    w[1].1 - w[0].1,
                    w[0].1,
                    w[1].1
                ));
            }
        }

        if max_peak > 0.995 {
            flags.push(format!("clipping peak={max_peak:.3}"));
        }

        // 2. Quick 3-velocity dynamic spread check on midpoint note
        let mid = lo + (hi - lo) / 2;
        let mut vel_dbs = [0.0_f64; 3];
        for (vi, &vel) in [40u8, 88, 120].iter().enumerate() {
            let mut s = Suite::new(def.id, fs, 7).unwrap();
            s.note_on(mid, vel);
            let (mut l, mut r) = (vec![0.0_f32; n_note], vec![0.0_f32; n_note]);
            let mut pos = 0;
            while pos < n_note {
                if pos == n_hold {
                    s.note_off(mid);
                }
                let m = block.min(n_note - pos);
                s.render(&mut l[pos..pos + m], &mut r[pos..pos + m]);
                pos += m;
            }
            let sum_sq: f64 = (measure_start..measure_end)
                .map(|k| {
                    let v = 0.5 * (l[k] + r[k]) as f64;
                    v * v
                })
                .sum();
            vel_dbs[vi] = 20.0 * (sum_sq / (measure_end - measure_start) as f64).sqrt().max(1e-6).log10();
        }

        let min_db = rms_dbs.iter().map(|x| x.1).fold(f64::INFINITY, f64::min);
        let max_db = rms_dbs.iter().map(|x| x.1).fold(f64::NEG_INFINITY, f64::max);
        println!(
            "== {} [{}] {} notes | rms {:.1}..{:.1} dB | max_jump {:.1} dB | vel(40/88/120) {:.1}/{:.1}/{:.1} dB | flags: {}",
            def.id,
            def.family,
            rms_dbs.len(),
            min_db,
            max_db,
            worst_jump,
            vel_dbs[0],
            vel_dbs[1],
            vel_dbs[2],
            flags.len()
        );
        for f in flags.iter().take(6) {
            println!("    {f}");
        }
        if flags.len() > 6 {
            println!("    ... +{} more", flags.len() - 6);
        }
        total_flags += flags.len();
    }

    if strict && total_flags > 0 {
        fail(&format!("audit failed with {total_flags} flag(s)"));
    }
}

fn fail(msg: &str) -> ! {
    eprintln!("{msg}");
    std::process::exit(2)
}

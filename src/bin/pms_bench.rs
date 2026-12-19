//! Batch renderer for the reference bench: plays timed MIDI scripts through the
//! suite and writes 48 kHz float WAVs. Driven by `tools/bench/bench.py`.
//!
//! Script (stdin or file): one directive per line, clips separated by `clip`.
//!   clip <instrument_id> <duration_s> <out.wav> [seed]
//!   <t_seconds> on <note> <vel> | off <note> | cc <n> <v> | pb <0..16383>
//!   <t_seconds> ap <v> | pp <note> <v> | set <control_id> <0..1>
//!   <t_seconds> inhale <phrase_gap_seconds> <intensity> (tenor sax)
//!   <t_seconds> wear <amount> [seed]
//!   <t_seconds> action <0..7> <0|1>      (ensembles only)
//! `ensemble:<PresetName>` in place of an instrument id plays an ensemble preset.

use pms_education::{Ensemble, Suite, Wear};
use std::io::{Read, Write};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;

const FS: f64 = 48_000.0;
const BLOCK: usize = 48;

struct Clip {
    inst: String,
    dur: f64,
    out: String,
    seed: u64,
    events: Vec<(usize, Vec<String>)>,
}

fn parse(text: &str) -> Vec<Clip> {
    let mut clips: Vec<Clip> = Vec::new();
    for (ln, line) in text.lines().enumerate() {
        let w: Vec<&str> = line.split_whitespace().collect();
        if w.is_empty() || w[0].starts_with('#') {
            continue;
        }
        if w[0] == "clip" {
            clips.push(Clip {
                inst: w[1].into(),
                dur: w[2].parse().expect("duration"),
                out: w[3].into(),
                seed: w.get(4).map_or(20_26, |s| s.parse().expect("seed")),
                events: Vec::new(),
            });
            continue;
        }
        let t: f64 = w[0].parse().unwrap_or_else(|_| panic!("line {}: bad time", ln + 1));
        let c = clips.last_mut().expect("event before clip");
        c.events.push(((t.max(0.0) * FS) as usize, w[1..].iter().map(|s| s.to_string()).collect()));
    }
    for c in &mut clips {
        c.events.sort_by_key(|e| e.0);
    }
    clips
}

fn apply(s: &mut Suite, e: &[String]) {
    let f = |i: usize| e.get(i).map_or(0.0, |x| x.parse::<f64>().expect("number"));
    let b = |i: usize| f(i).round().clamp(0.0, 127.0) as u8;
    match e[0].as_str() {
        "on" => s.note_on(b(1), b(2)),
        "off" => s.note_off(b(1)),
        "inhale" => s.engine_mut().breath_intake(f(1), f(2)),
        "cc" => s.midi(&[0xB0, b(1), b(2)]),
        "pb" => s.pitch_bend(f(1).clamp(0.0, 16383.0) as u16),
        "ap" => s.midi(&[0xD0, b(1)]),
        "pp" => s.midi(&[0xA0, b(1), b(2)]),
        "set" => {
            if !s.engine_mut().set_control(&e[1], f(2)) {
                eprintln!("unknown control {} on {}", e[1], s.def().id);
            }
        }
        "wear" => s.set_wear(Wear::new(f(1), if e.len() > 2 { f(2) as u64 } else { 1 })),
        other => panic!("unknown event {other}"),
    }
}

enum Player {
    One(Box<Suite>),
    Many(Box<Ensemble>),
}

fn apply_many(s: &mut Ensemble, e: &[String]) {
    let b = |i: usize| e.get(i).map_or(0, |x| x.parse::<f64>().expect("number").round().clamp(0.0, 127.0) as u8);
    match e[0].as_str() {
        "on" => s.midi(&[0x90, b(1), b(2)]),
        "off" => s.midi(&[0x80, b(1), 64]),
        "cc" => s.midi(&[0xB0, b(1), b(2)]),
        "action" => s.engine.set_action(b(1) as usize, b(2) > 0),
        "wear" => s.set_wear(e[1].parse().expect("number"), 1),
        other => panic!("{other} does not apply to an ensemble"),
    }
}

fn render(c: &Clip) -> Result<f64, String> {
    let mut s = match c.inst.strip_prefix("ensemble:") {
        Some(p) => Player::Many(Box::new(Ensemble::new(Ensemble::find_preset(p).ok_or(format!("unknown preset {p}"))?, FS, c.seed))),
        None => Player::One(Box::new(Suite::new(&c.inst, FS, c.seed).ok_or(format!("unknown instrument {}", c.inst))?)),
    };
    let n = (c.dur * FS) as usize;
    let (mut l, mut r) = (vec![0f32; n], vec![0f32; n]);
    let t0 = std::time::Instant::now();
    let (mut pos, mut ei) = (0, 0);
    while pos < n {
        while ei < c.events.len() && c.events[ei].0 <= pos {
            match &mut s {
                Player::One(s) => apply(s, &c.events[ei].1),
                Player::Many(s) => apply_many(s, &c.events[ei].1),
            }
            ei += 1;
        }
        let next = c.events.get(ei).map_or(n, |e| e.0.min(n));
        let end = (pos + BLOCK).min(next).max(pos + 1);
        let (a, b) = (&mut l[pos..end], &mut r[pos..end]);
        match &mut s {
            Player::One(s) => s.render(a, b),
            Player::Many(s) => s.render(a, b),
        }
        pos = end;
    }
    let cpu = t0.elapsed().as_secs_f64() / c.dur;
    let mut b = Vec::with_capacity(58 + n * 8);
    let data = (n * 8) as u32;
    b.extend(b"RIFF");
    b.extend((50 + data).to_le_bytes());
    b.extend(b"WAVEfmt ");
    b.extend(18u32.to_le_bytes());
    b.extend(3u16.to_le_bytes());
    b.extend(2u16.to_le_bytes());
    b.extend((FS as u32).to_le_bytes());
    b.extend((FS as u32 * 8).to_le_bytes());
    b.extend(8u16.to_le_bytes());
    b.extend(32u16.to_le_bytes());
    b.extend(0u16.to_le_bytes());
    b.extend(b"data");
    b.extend(data.to_le_bytes());
    for i in 0..n {
        b.extend(l[i].to_le_bytes());
        b.extend(r[i].to_le_bytes());
    }
    std::fs::File::create(&c.out)
        .and_then(|mut f| f.write_all(&b))
        .map_err(|e| format!("{}: {e}", c.out))?;
    Ok(cpu)
}

fn main() {
    let mut text = String::new();
    match std::env::args().nth(1) {
        Some(p) if p != "-" => text = std::fs::read_to_string(p).expect("read script"),
        _ => {
            std::io::stdin().read_to_string(&mut text).expect("stdin");
        }
    }
    let clips = parse(&text);
    let next = AtomicUsize::new(0);
    let failed = AtomicUsize::new(0);
    let out = Mutex::new(());
    let threads = std::env::var("PMS_THREADS")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or_else(|| std::thread::available_parallelism().map_or(2, |n| n.get()));
    std::thread::scope(|sc| {
        for _ in 0..threads {
            sc.spawn(|| loop {
                let i = next.fetch_add(1, Ordering::Relaxed);
                let Some(c) = clips.get(i) else { break };
                let res = render(c);
                let _g = out.lock().unwrap();
                match res {
                    // realtime fraction of one core
                    Ok(cpu) => println!("{} {:.4}", c.out, cpu),
                    Err(e) => {
                        failed.fetch_add(1, Ordering::Relaxed);
                        eprintln!("{e}");
                    }
                }
            });
        }
    });
    if failed.load(Ordering::Relaxed) > 0 {
        std::process::exit(1);
    }
}

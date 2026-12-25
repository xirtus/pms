//! Sounds Andreas has listened to and approved. This pins how they sound, so tuning toward a score,
//! or work on a shared engine, can't change them without his ear.
//!
//! When this test fails, either undo the change to the sound, or:
//!   1. render a short clip, reference first and new version second, and let Andreas listen
//!   2. when he says yes, record it with the date and his words:
//!      APPROVE="flute|2026-12-22|these sounds good" cargo test --release --test approved_sounds
//! Never record an approval he has not given. A better score is not an approval.

use pms_education::instrument::PmsInstrument;
use pms_education::suite::InstrumentDef;

const FS: f64 = 48_000.0;
const FILE: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/approved_sounds.txt");
/// Band edges in Hz.
const EDGES: [f64; 9] = [60.0, 200.0, 500.0, 1000.0, 2000.0, 4000.0, 7000.0, 11_000.0, 18_000.0];
const N: usize = 4096;
/// How far a number may move, in dB. Two computers differ by far less.
const SLACK: f64 = 1.0;
/// Quieter than this next to the whole note, nobody hears the difference.
const FLOOR: f64 = -75.0;

fn power(x: &[f64]) -> Vec<f64> {
    let mut a: Vec<(f64, f64)> = (0..N)
        .map(|i| {
            let j = (i as u32).reverse_bits() as usize >> (32 - N.trailing_zeros());
            (x[j] * (0.5 - 0.5 * (std::f64::consts::TAU * j as f64 / N as f64).cos()), 0.0)
        })
        .collect();
    let mut len = 2;
    while len <= N {
        for s in (0..N).step_by(len) {
            for k in 0..len / 2 {
                let (sn, cs) = (-std::f64::consts::TAU * k as f64 / len as f64).sin_cos();
                let (p, q) = (a[s + k], a[s + k + len / 2]);
                let t = (q.0 * cs - q.1 * sn, q.0 * sn + q.1 * cs);
                a[s + k] = (p.0 + t.0, p.1 + t.1);
                a[s + k + len / 2] = (p.0 - t.0, p.1 - t.1);
            }
        }
        len *= 2;
    }
    a[..N / 2].iter().map(|v| v.0 * v.0 + v.1 * v.1).collect()
}

fn play(inst: &mut dyn PmsInstrument, n: usize) -> [Vec<f64>; 2] {
    let (mut l, mut r) = (vec![0.0_f32; n], vec![0.0_f32; n]);
    for (l, r) in l.chunks_mut(128).zip(r.chunks_mut(128)) {
        inst.render(l, r);
    }
    [l, r].map(|c| c.into_iter().map(f64::from).collect())
}

/// Three notes across the range. For each: how loud the note is, how loud its tail is, how much of
/// it lies in each band, and how much lies between the overtones (breath, bow, hiss).
fn picture(id: &str) -> Vec<f64> {
    let def = InstrumentDef::find(id).unwrap_or_else(|| panic!("no instrument {id}"));
    let (lo, hi) = (def.range.0 as f64, def.range.1 as f64);
    let mut out = Vec::new();
    for (at, velocity) in [(0.25, 100), (0.5, 60), (0.7, 100)] {
        let note = (lo + (hi - lo) * at).round() as u8;
        let mut inst = def.build(FS, 2026);
        inst.control_change(11, 96);
        inst.note_on(note, velocity);
        let held = play(&mut *inst, 48_000);
        inst.note_off(note);
        let tail = play(&mut *inst, 24_064);
        let mut p = vec![0.0; N / 2];
        for c in &held {
            for s in (0..c.len() - N).step_by(N / 2) {
                p.iter_mut().zip(power(&c[s..s + N])).for_each(|(a, b)| *a += b);
            }
        }
        let f0 = 440.0 * 2f64.powf((note as f64 - 69.0) / 12.0);
        let sum = |want: &dyn Fn(f64) -> bool| -> f64 {
            p.iter().enumerate().filter(|(i, _)| want(*i as f64 * FS / N as f64)).map(|(_, v)| v).sum()
        };
        let all = sum(&|_| true) + 1e-20;
        let db = |x: f64| 10.0 * (x + 1e-20).log10();
        let mean = |x: &mut dyn Iterator<Item = f64>| {
            let (s, n) = x.fold((0.0, 0), |(s, n), v| (s + v * v, n + 1));
            db(s / n as f64)
        };
        let level = mean(&mut held.iter().flatten().copied());
        out.push(level);
        out.push((mean(&mut tail.iter().flatten().copied()) - level).max(FLOOR));
        for e in EDGES.windows(2) {
            out.push(db(sum(&|f| f >= e[0] && f < e[1]) / all).max(FLOOR));
        }
        let between = |f: f64| ((f / f0 + 0.5).rem_euclid(1.0) - 0.5).abs() > 0.3;
        for (a, b) in [(1.0 * f0, 2000.0_f64.max(4.0 * f0)), (2000.0_f64.max(4.0 * f0), 12_000.0)] {
            out.push(db(sum(&|f| f >= a && f < b && between(f)) / all).max(FLOOR));
        }
    }
    out
}

#[test]
fn approved_sounds_are_as_andreas_heard_them() {
    let mut lines: Vec<String> = std::fs::read_to_string(FILE).unwrap().lines().map(String::from).collect();
    if let Ok(new) = std::env::var("APPROVE") {
        for entry in new.split(';') {
            let f: Vec<&str> = entry.split('|').map(str::trim).collect();
            assert!(f.len() == 3 && f.iter().all(|x| !x.is_empty()), "APPROVE=\"id|date|his words\"");
            let nums: Vec<String> = picture(f[0]).iter().map(|v| format!("{v:.1}")).collect();
            lines.retain(|l| l.split('|').next() != Some(f[0]));
            lines.push(format!("{}|{}|{}|{}", f[0], f[1], f[2], nums.join(" ")));
        }
        std::fs::write(FILE, lines.join("\n") + "\n").unwrap();
    }
    let entries: Vec<&String> = lines.iter().filter(|l| !l.starts_with('#') && !l.is_empty()).collect();
    let moved: Vec<String> = std::thread::scope(|s| {
        let jobs: Vec<_> = entries
            .iter()
            .map(|l| {
                s.spawn(move || {
                    let f: Vec<&str> = l.split('|').collect();
                    let was: Vec<f64> = f[3].split(' ').map(|v| v.parse().unwrap()).collect();
                    let now = picture(f[0]);
                    assert_eq!(was.len(), now.len());
                    let far = was.iter().zip(&now).map(|(a, b)| (a - b).abs()).fold(0.0, f64::max);
                    (far > SLACK).then(|| format!("{} moved by up to {far:.1} dB; approved {}: \"{}\"", f[0], f[1], f[2]))
                })
            })
            .collect();
        jobs.into_iter().filter_map(|j| j.join().unwrap()).collect()
    });
    assert!(
        moved.is_empty(),
        "{} approved sounds changed. Undo it, or let Andreas listen first (see the top of tests/approved_sounds.rs):\n{}",
        moved.len(),
        moved.join("\n")
    );
}

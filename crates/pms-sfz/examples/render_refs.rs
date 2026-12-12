//! Renders CC0 SFZ reference notes to WAV files for the PMS re-fit. Writes files only;
//! nothing is played.
//!
//! cargo run --release --example render_refs -- <instrument.sfz> <out dir> [vel] [hold s] [notes...]
//! Without notes, every third key in the instrument's range is rendered.

use std::io::Write;
use std::path::Path;

fn write_wav(path: &Path, l: &[f32], r: &[f32], fs: u32) -> std::io::Result<()> {
    let mut b = Vec::with_capacity(44 + l.len() * 8);
    let data_len = (l.len() * 8) as u32;
    b.extend_from_slice(b"RIFF");
    b.extend_from_slice(&(36 + data_len).to_le_bytes());
    b.extend_from_slice(b"WAVEfmt ");
    b.extend_from_slice(&16u32.to_le_bytes());
    b.extend_from_slice(&3u16.to_le_bytes());
    b.extend_from_slice(&2u16.to_le_bytes());
    b.extend_from_slice(&fs.to_le_bytes());
    b.extend_from_slice(&(fs * 8).to_le_bytes());
    b.extend_from_slice(&8u16.to_le_bytes());
    b.extend_from_slice(&32u16.to_le_bytes());
    b.extend_from_slice(b"data");
    b.extend_from_slice(&data_len.to_le_bytes());
    for (a, c) in l.iter().zip(r) {
        b.extend_from_slice(&a.to_le_bytes());
        b.extend_from_slice(&c.to_le_bytes());
    }
    std::fs::File::create(path)?.write_all(&b)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.len() < 2 {
        eprintln!("usage: render_refs <instrument.sfz> <out dir> [vel=100] [hold=2.0] [notes...]");
        std::process::exit(2);
    }
    let mut s = pms_sfz::Sampler::load(Path::new(&args[0])).unwrap_or_else(|e| {
        eprintln!("{e}");
        std::process::exit(1)
    });
    let out = Path::new(&args[1]);
    std::fs::create_dir_all(out).expect("out dir");
    let vel: u8 = args.get(2).and_then(|v| v.parse().ok()).unwrap_or(100);
    let hold: f64 = args.get(3).and_then(|v| v.parse().ok()).unwrap_or(2.0);
    let mut notes: Vec<u8> = args.iter().skip(4).filter_map(|n| pms_sfz::parse::note(n)).map(|n| n as u8).collect();
    if notes.is_empty() {
        let (lo, hi) = s.instrument.key_range().unwrap_or((60, 60));
        notes = (lo..=hi).step_by(3).collect();
    }
    let fs = 48_000.0;
    for n in notes {
        let (l, r) = s.render_note(n, vel, hold, hold + 2.0, fs, 0.5);
        let p = out.join(format!("note{n:03}_v{vel:03}.wav"));
        write_wav(&p, &l, &r, fs as u32).expect("write");
        println!("{}", p.display());
    }
}

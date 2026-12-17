//! Measure the full PMS engine's real-time factor on the machine it runs on.
//!
//! This is deliberately a throughput harness, not a simplified model: every
//! instrument is built through `Suite`, uses the normal render path, and plays
//! a worst-case held chord. Use it on the MiSTer's ARM/Linux side to find out
//! whether the full engine fits in real time before writing any HDL.

use std::env;
use std::hint::black_box;
use std::process::ExitCode;
use std::time::Instant;

use pms_education::{Suite, CATALOG};

const FS: f64 = 48_000.0;

struct Config {
    seconds: f64,
    block: usize,
    voices: usize,
    seed: u64,
    only: Option<Vec<String>>,
}

fn usage() -> ! {
    eprintln!(
        "pms-bench — full-engine real-time benchmark\n\
         \n\
         USAGE:\n\
           pms-bench [OPTIONS]\n\
         \n\
         OPTIONS:\n\
           --seconds N     audio rendered per instrument (default 1.0)\n\
           --block N       frames per render call (default 256)\n\
           --voices N      held notes per instrument, 1..=16 (default 16)\n\
           --seed N        PMS deterministic seed (default 1)\n\
           --only A,B,C    benchmark only these instrument ids\n\
           -h, --help      show this help\n\
         \n\
         Example: pms-bench --seconds 2 --only concert_grand,tonewheel_organ,pipe_organ\n\
         \n\
         The reported real-time factor is audio-seconds / wall-seconds. It must\n\
         exceed 1.0 to run faster than real time; allow headroom for audio I/O,\n\
         MIDI handling and the host's other work."
    );
    std::process::exit(2);
}

fn parse_args() -> Result<Config, String> {
    let mut cfg = Config {
        seconds: 1.0,
        block: 256,
        voices: 16,
        seed: 1,
        only: None,
    };
    let args: Vec<String> = env::args().skip(1).collect();
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "-h" | "--help" => usage(),
            "--seconds" => {
                i += 1;
                cfg.seconds = args
                    .get(i)
                    .ok_or("--seconds needs a value")?
                    .parse()
                    .map_err(|_| "--seconds must be a number")?;
            }
            "--block" => {
                i += 1;
                cfg.block = args
                    .get(i)
                    .ok_or("--block needs a value")?
                    .parse()
                    .map_err(|_| "--block must be an integer")?;
            }
            "--voices" => {
                i += 1;
                cfg.voices = args
                    .get(i)
                    .ok_or("--voices needs a value")?
                    .parse()
                    .map_err(|_| "--voices must be an integer")?;
            }
            "--seed" => {
                i += 1;
                cfg.seed = args
                    .get(i)
                    .ok_or("--seed needs a value")?
                    .parse()
                    .map_err(|_| "--seed must be an integer")?;
            }
            "--only" => {
                i += 1;
                let list = args.get(i).ok_or("--only needs a comma-separated id list")?;
                cfg.only = Some(
                    list.split(',')
                        .map(str::trim)
                        .filter(|s| !s.is_empty())
                        .map(str::to_owned)
                        .collect(),
                );
            }
            other => return Err(format!("unknown argument: {other}")),
        }
        i += 1;
    }
    if !(cfg.seconds.is_finite() && cfg.seconds > 0.0) {
        return Err("--seconds must be > 0".into());
    }
    if cfg.block == 0 {
        return Err("--block must be > 0".into());
    }
    if !(1..=16).contains(&cfg.voices) {
        return Err("--voices must be in 1..=16".into());
    }
    Ok(cfg)
}

struct Row {
    id: &'static str,
    rtf: f64,
    wall_s: f64,
    audio_s: f64,
}

fn main() -> ExitCode {
    let cfg = match parse_args() {
        Ok(cfg) => cfg,
        Err(e) => {
            eprintln!("pms-bench: {e}\n");
            usage();
        }
    };

    let mut ids: Vec<&'static str> = Vec::new();
    match &cfg.only {
        Some(list) => {
            for id in list {
                if let Some(def) = CATALOG.iter().find(|d| d.id == id) {
                    ids.push(def.id);
                } else {
                    eprintln!("pms-bench: unknown instrument id: {id}");
                    return ExitCode::FAILURE;
                }
            }
        }
        None => ids.extend(CATALOG.iter().map(|d| d.id)),
    }

    println!(
        "PMS full-engine benchmark | arch={} os={} | {} Hz | {} frame blocks | {} held voices | {} s per instrument",
        env::consts::ARCH,
        env::consts::OS,
        FS as u32,
        cfg.block,
        cfg.voices,
        cfg.seconds
    );
    println!("This runs the same Suite::render path used by the application; no DSP is disabled.\n");
    println!(
        "{:<22} {:<14} {:>8} {:>9} {:>9} {:>6}",
        "instrument", "family", "xrealtime", "wall_s", "audio_s", "notes"
    );

    let frames = (cfg.seconds * FS).round() as usize;
    let mut rows = Vec::with_capacity(ids.len());

    for (index, id) in ids.iter().enumerate() {
        let def = CATALOG
            .iter()
            .find(|d| d.id == *id)
            .expect("ids were validated above");
        let mut suite = match Suite::new(id, FS, cfg.seed) {
            Some(s) => s,
            None => {
                eprintln!("pms-bench: failed to construct {id}");
                return ExitCode::FAILURE;
            }
        };

        let (lo, hi) = def.range;
        let span = (hi - lo) as usize;
        let mut l = vec![0.0_f32; cfg.block];
        let mut r = vec![0.0_f32; cfg.block];
        for v in 0..cfg.voices {
            let note = if cfg.voices == 1 || span == 0 {
                lo
            } else {
                lo + ((v * span) / (cfg.voices - 1)) as u8
            };
            suite.note_on(note, 100);
        }

        let start = Instant::now();
        let mut done = 0usize;
        while done < frames {
            let n = (frames - done).min(cfg.block);
            suite.render(&mut l[..n], &mut r[..n]);
            // Make it impossible for the optimizer to drop the buffer writes.
            black_box(&l[..n]);
            black_box(&r[..n]);
            done += n;
        }
        let wall_s = start.elapsed().as_secs_f64();
        let audio_s = frames as f64 / FS;
        let rtf = audio_s / wall_s.max(f64::MIN_POSITIVE);
        rows.push(Row {
            id,
            rtf,
            wall_s,
            audio_s,
        });
        println!(
            "{:<22} {:<14} {:>8.2} {:>9.3} {:>9.3} {:>6}",
            id, def.family, rtf, wall_s, audio_s, cfg.voices
        );
        if (index + 1) % 16 == 0 {
            eprintln!("  ... {} / {} instruments", index + 1, ids.len());
        }
        drop(suite);
    }

    rows.sort_by(|a, b| a.rtf.total_cmp(&b.rtf));
    println!("\nSlowest instruments:");
    for row in rows.iter().take(10) {
        println!(
            "  {:<22} x{:.2} real time  ({:.2} s for {:.2} s audio)",
            row.id, row.rtf, row.wall_s, row.audio_s
        );
    }
    let worst = rows.first().map(|r| r.rtf).unwrap_or(0.0);
    let median_idx = rows.len() / 2;
    let median = rows.get(median_idx).map(|r| r.rtf).unwrap_or(0.0);
    println!(
        "\nSummary: {} instruments, {} held voices each; worst x{:.2}, median x{:.2} real time.",
        rows.len(),
        cfg.voices,
        worst,
        median
    );
    if worst < 1.0 {
        println!("VERDICT: FAIL — at least one full engine cannot run faster than real time with this configuration.");
    } else if worst < 2.0 {
        println!("VERDICT: MARGINAL — faster than real time, but little headroom for I/O, MIDI, and host work. Target >= 2.0.");
    } else {
        println!("VERDICT: PASS — worst engine is faster than real time with the configured headroom. Still verify with the actual audio path.");
    }
    println!(
        "\nNote: this measures DSP throughput only. It does not include audio-device latency, MIDI handling, UI work, power management, or the MiSTer core/audio transport."
    );

    ExitCode::SUCCESS
}

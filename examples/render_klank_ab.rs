use std::fs::File;
use std::io::Write;
use std::path::Path;

use pms_education::instrument::PmsInstrument;
use pms_education::klank::{Klank, KlankPreset};

fn write_wav_stereo_16(path: &Path, fs: u32, l: &[f32], r: &[f32]) {
    let n = l.len().min(r.len());
    let mut peak = 1e-6_f32;
    for i in 0..n {
        peak = peak.max(l[i].abs()).max(r[i].abs());
    }
    let scale = 0.7079_f32 / peak; // -3 dBFS peak loudness match
    let data_bytes = (n * 4) as u32;
    let mut f = File::create(path).expect("create wav");
    f.write_all(b"RIFF").unwrap();
    f.write_all(&(36 + data_bytes).to_le_bytes()).unwrap();
    f.write_all(b"WAVEfmt ").unwrap();
    f.write_all(&16u32.to_le_bytes()).unwrap();
    f.write_all(&1u16.to_le_bytes()).unwrap();
    f.write_all(&2u16.to_le_bytes()).unwrap();
    f.write_all(&fs.to_le_bytes()).unwrap();
    f.write_all(&(fs * 4).to_le_bytes()).unwrap();
    f.write_all(&4u16.to_le_bytes()).unwrap();
    f.write_all(&16u16.to_le_bytes()).unwrap();
    f.write_all(b"data").unwrap();
    f.write_all(&data_bytes.to_le_bytes()).unwrap();
    let mut buf = Vec::with_capacity(n * 4);
    for i in 0..n {
        let sl = (l[i] * scale).clamp(-1.0, 1.0);
        let sr = (r[i] * scale).clamp(-1.0, 1.0);
        buf.extend_from_slice(&((sl * 32767.0).round() as i16).to_le_bytes());
        buf.extend_from_slice(&((sr * 32767.0).round() as i16).to_le_bytes());
    }
    f.write_all(&buf).unwrap();
}

fn render_hit(preset: KlankPreset, note: u8, vel: u8, secs: f64, roll8: bool) -> (Vec<f32>, Vec<f32>) {
    let fs = 48_000.0;
    let total = (secs * fs) as usize;
    let mut eng = Klank::new(preset, fs, 2026);
    let mut l = vec![0.0_f32; total];
    let mut r = vec![0.0_f32; total];
    let blk = 256usize;
    let mut pos = 0usize;
    let mut next_hit = 0usize;
    let hit_spacing = (0.100 * fs) as usize;
    let max_hits = if roll8 { 8 } else { 1 };
    let mut hits = 0usize;
    while pos < total {
        if hits < max_hits && pos >= next_hit {
            eng.note_on(note, vel);
            hits += 1;
            next_hit += hit_spacing;
        }
        let end = (pos + blk).min(total);
        eng.render(&mut l[pos..end], &mut r[pos..end]);
        pos = end;
    }
    (l, r)
}

fn main() {
    let out_dir = Path::new("/Users/xmacbookm5/Projects/pms-education/docs/pms-studio/ab_clips");
    std::fs::create_dir_all(out_dir).unwrap();
    let cases: &[(&str, KlankPreset, u8, u8, f64, bool)] = &[
        ("pd_snare_1", KlankPreset::MapleSnare, 60, 100, 2.4, false),
        ("pd_snare_brush", KlankPreset::WireBrushSnare, 60, 100, 2.8, false),
        ("pd_kick_808", KlankPreset::SubKick808, 36, 100, 2.4, false),
        ("pd_big_drum", KlankPreset::ConcertBassDrum, 48, 100, 2.8, false),
        ("pd_hi_bongo", KlankPreset::HighBongo, 60, 100, 1.8, false),
        ("pd_conga_1", KlankPreset::StudioConga, 60, 100, 2.2, false),
        ("pd_hi_tabla", KlankPreset::DayanTabla, 60, 100, 2.2, false),
        ("pd_mid_tabla", KlankPreset::MidTabla, 60, 100, 2.2, false),
        ("pd_darbuka_1", KlankPreset::GobletDarbuka, 60, 100, 2.2, false),
        ("pd_mallet_taiko", KlankPreset::OdaikoTaiko, 48, 100, 2.8, false),
        ("pd_hihat_electro", KlankPreset::TightHiHat, 60, 100, 1.8, false),
        ("pd_crash", KlankPreset::BronzeCrash, 60, 100, 3.6, false),
        ("pd_bell_2", KlankPreset::CathedralBell, 60, 100, 3.6, false),
        ("pd_cowbell_1", KlankPreset::IronCowbell, 60, 100, 2.0, false),
        ("pd_claps_1", KlankPreset::StudioClap, 60, 100, 1.8, false),
        ("pd_cabasa_shaker", KlankPreset::BeadCabasa, 60, 100, 1.4, false),
        ("pd_synth_bass_90s", KlankPreset::PluckSynthBass, 48, 100, 2.4, false),
        ("pd_crash_roll8", KlankPreset::BronzeCrash, 60, 100, 3.8, true),
        ("pd_snare_roll8", KlankPreset::MapleSnare, 60, 100, 2.8, true),
    ];
    for &(slug, preset, note, vel, secs, roll8) in cases {
        let (l, r) = render_hit(preset, note, vel, secs, roll8);
        let p = out_dir.join(format!("{slug}_pms.wav"));
        write_wav_stereo_16(&p, 48_000, &l, &r);
        println!("[OK] {slug}");
    }
}

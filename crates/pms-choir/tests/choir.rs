//! Renders are checked numerically and never played: test audio stays muted.
use pms_choir::*;
use pms_education::PmsInstrument;

fn rms(x: &[f32]) -> f32 {
    (x.iter().map(|v| v * v).sum::<f32>() / x.len().max(1) as f32).sqrt()
}

/// Rough pitch by autocorrelation over 60-1000 Hz.
fn pitch(x: &[f32], fs: f64) -> f64 {
    let (lo, hi) = ((fs / 1000.0) as usize, (fs / 60.0) as usize);
    let mut best = (0usize, f32::MIN);
    for lag in lo..hi {
        let c: f32 = x.iter().zip(&x[lag..]).map(|(a, b)| a * b).sum();
        if c > best.1 {
            best = (lag, c);
        }
    }
    fs / best.0 as f64
}

fn render(s: &mut ChoirSynth, secs: f64) -> (Vec<f32>, Vec<f32>) {
    let n = (s.sample_rate() * secs) as usize;
    let (mut l, mut r) = (vec![0.0; n], vec![0.0; n]);
    for (cl, cr) in l.chunks_mut(256).zip(r.chunks_mut(256)) {
        s.render(cl, cr);
    }
    (l, r)
}

#[test]
fn solo_soprano_sings_a4_at_44k1() {
    let fs = 44_100.0;
    let mut s = ChoirSynth::new(ChoirKind::Section(PartSel::Soprano, 1), fs, 7);
    s.set_control("vibrato", 0.0);
    s.note_on(69, 100);
    let (l, _) = render(&mut s, 1.2);
    let tail = &l[(0.6 * fs) as usize..];
    assert!(rms(tail) > 1e-3, "silent: {}", rms(tail));
    assert!(l.iter().all(|v| v.is_finite() && v.abs() < 4.0));
    let f = pitch(tail, fs);
    assert!((f - 440.0).abs() < 12.0, "pitch {f}");
    s.note_off(69);
    let (l2, _) = render(&mut s, 1.5);
    assert!(rms(&l2[l2.len() - 4800..]) < rms(tail) * 0.05, "does not release");
}

#[test]
fn a4_tuning_moves_pitch() {
    let fs = 48_000.0;
    let mut s = ChoirSynth::new(ChoirKind::Section(PartSel::Tenor, 1), fs, 3);
    s.set_control("vibrato", 0.0);
    s.set_tuning_hz(415.0);
    s.note_on(57, 100); // A3
    let (l, _) = render(&mut s, 1.0);
    let f = pitch(&l[24_000..], fs);
    assert!((f - 207.5).abs() < 8.0, "pitch {f}");
}

#[test]
fn satb_deals_a_chord_to_four_sections_with_lyrics() {
    let fs = 48_000.0;
    let mut s = ChoirSynth::new(ChoirKind::Satb(4), fs, 11);
    s.set_lyrics("glo ri A");
    for n in [48u8, 55, 64, 72] {
        s.note_on(n, 90);
    }
    let (l, r) = render(&mut s, 1.0);
    assert!(rms(&l[24_000..]) > 1e-3 && rms(&r[24_000..]) > 1e-3);
    // Stereo spread: the channels are not identical.
    assert!(l.iter().zip(&r).any(|(a, b)| (a - b).abs() > 1e-4));
}

#[test]
fn seeded_renders_repeat() {
    let run = || {
        let mut s = ChoirSynth::new(ChoirKind::Section(PartSel::Alto, 4), 48_000.0, 5);
        s.note_on(60, 100);
        render(&mut s, 0.3).0
    };
    // The engine seeds from a counter that each constructor resets, so the same seed
    // gives the same singers.
    assert_eq!(run(), run());
}

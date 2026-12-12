//! Loader tests against small synthetic instruments written to a temp folder. Nothing plays.
use pms_sfz::*;
use std::path::PathBuf;

fn tmpdir(name: &str) -> PathBuf {
    let d = std::env::temp_dir().join(format!("pms-sfz-test-{name}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&d);
    std::fs::create_dir_all(d.join("samples dir")).unwrap();
    d
}

/// A 16-bit mono sine WAV at `rate`.
fn sine_wav(freq: f64, rate: u32, secs: f64) -> Vec<u8> {
    let n = (rate as f64 * secs) as usize;
    let mut data = Vec::with_capacity(n * 2);
    for i in 0..n {
        let v = (2.0 * std::f64::consts::PI * freq * i as f64 / rate as f64).sin() * 0.5;
        data.extend_from_slice(&((v * 32767.0) as i16).to_le_bytes());
    }
    let mut b = Vec::new();
    b.extend_from_slice(b"RIFF");
    b.extend_from_slice(&(36 + data.len() as u32).to_le_bytes());
    b.extend_from_slice(b"WAVEfmt ");
    b.extend_from_slice(&16u32.to_le_bytes());
    b.extend_from_slice(&1u16.to_le_bytes());
    b.extend_from_slice(&1u16.to_le_bytes());
    b.extend_from_slice(&rate.to_le_bytes());
    b.extend_from_slice(&(rate * 2).to_le_bytes());
    b.extend_from_slice(&2u16.to_le_bytes());
    b.extend_from_slice(&16u16.to_le_bytes());
    b.extend_from_slice(b"data");
    b.extend_from_slice(&(data.len() as u32).to_le_bytes());
    b.extend_from_slice(&data);
    b
}

fn zero_crossing_freq(x: &[f32], fs: f64) -> f64 {
    let c = x.windows(2).filter(|w| w[0] <= 0.0 && w[1] > 0.0).count();
    c as f64 * fs / x.len() as f64
}

#[test]
fn parses_hierarchy_defines_names_and_spaces() {
    let d = tmpdir("parse");
    std::fs::write(d.join("inc.sfz"), "<group> lovel=1 hivel=63 amp_veltrack=0\n<region> sample=soft one.wav key=$K\n").unwrap();
    let main = r#"
// a comment
#define $K c4
<control> default_path=samples dir/
<global> volume=-6 /* block
comment */ ampeg_release=0.5
#include "inc.sfz"
<group> lovel=64 hivel=127
<region> sample=loud one.wav lokey=c#4 hikey=e4 pitch_keycenter=d4 seq_length=2 seq_position=1
<region> sample=loud two.wav lokey=c#4 hikey=e4 pitch_keycenter=d4 seq_length=2 seq_position=2
<region> sample=rel.wav key=61 trigger=release
"#;
    std::fs::write(d.join("main.sfz"), main).unwrap();
    let inst = Instrument::load(&d.join("main.sfz")).unwrap();
    assert_eq!(inst.regions.len(), 4);
    let r0 = &inst.regions[0];
    assert_eq!((r0.lokey, r0.hikey, r0.hivel), (60, 60, 63));
    assert_eq!(r0.sample, d.join("samples dir").join("soft one.wav"));
    assert_eq!(r0.volume_db, -6.0);
    assert_eq!(r0.ampeg.release, 0.5);
    assert_eq!(r0.velocity_gain(10), 1.0, "veltrack 0 means flat");
    let r1 = &inst.regions[1];
    assert_eq!((r1.lokey, r1.hikey, r1.pitch_keycenter, r1.lovel), (61, 64, 62, 64));
    assert_eq!(inst.regions[3].trigger, Trigger::Release);

    // Round robin alternates; release regions only on release.
    let mut st = PlayState::new(&inst);
    let a = st.select(&inst, 61, 100, 0.5, Trigger::Attack);
    let b = st.select(&inst, 61, 100, 0.5, Trigger::Attack);
    assert_eq!((a, b), (vec![1], vec![2]));
    assert_eq!(st.select(&inst, 61, 100, 0.5, Trigger::Release), vec![3]);
}

#[test]
fn refuses_paths_out_of_the_folder() {
    let d = tmpdir("escape");
    let err = Instrument::parse("<region> sample=../../etc/passwd", &d).unwrap_err();
    assert!(matches!(err, Error::Path(_)));
    assert!(Instrument::parse("<region> sample=/etc/passwd", &d).is_err());
}

#[test]
fn sfizz_velocity_curve_and_crossfades() {
    let d = tmpdir("vel");
    let inst = Instrument::parse(
        "<region> sample=a.wav amp_velcurve_64=0.25 xfin_lovel=0 xfin_hivel=100 xf_velcurve=gain",
        &d,
    )
    .unwrap();
    let r = &inst.regions[0];
    assert!((r.velocity_gain(127) - 1.0).abs() < 1e-6);
    assert!((r.velocity_gain(64) - 0.25).abs() < 1e-6);
    // xfin with the gain curve: linear.
    assert!((r.note_gain(60, 50) / r.velocity_gain(50) - 0.5).abs() < 1e-6);
    let plain = Instrument::parse("<region> sample=a.wav", &d).unwrap();
    assert!((plain.regions[0].velocity_gain(64) - (64.0f32 / 127.0).powi(2)).abs() < 1e-6);
}

#[test]
fn renders_pitch_shifted_resampled_note() {
    let d = tmpdir("render");
    std::fs::write(d.join("samples dir/a.wav"), sine_wav(440.0, 44_100, 2.0)).unwrap();
    std::fs::write(
        d.join("i.sfz"),
        "<control> default_path=samples dir/\n<region> sample=a.wav pitch_keycenter=69 ampeg_release=0.2\n",
    )
    .unwrap();
    let mut s = Sampler::load(&d.join("i.sfz")).unwrap();
    // One octave up, rendered at 48 kHz.
    let (l, _) = s.render_note(81, 127, 0.5, 1.0, 48_000.0, 0.5);
    let f = zero_crossing_freq(&l[4_800..24_000], 48_000.0);
    assert!((f - 880.0).abs() < 5.0, "freq {f}");
    // Released after 0.5 s with a 0.2 s release: silent by 0.75 s.
    assert!(l[36_000..].iter().all(|v| *v == 0.0));
    assert!(l[1000..20_000].iter().any(|v| v.abs() > 0.3));
}

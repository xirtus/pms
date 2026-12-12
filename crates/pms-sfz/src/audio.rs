//! Sample decoding: WAV (PCM 8/16/24/32, float 32/64, with the `smpl` loop) and FLAC.

use std::path::Path;

use crate::Error;

/// Decoded audio, deinterleaved to at most two channels, as `f32`.
#[derive(Debug, Clone)]
pub struct SampleData {
    pub rate: f64,
    pub left: Vec<f32>,
    /// Same as `left` for mono files.
    pub right: Vec<f32>,
    /// First loop from a WAV `smpl` chunk, in frames (end inclusive as SFZ writes it).
    pub loop_points: Option<(u64, u64)>,
}

impl SampleData {
    pub fn frames(&self) -> usize {
        self.left.len()
    }

    /// The frame at `i`, or silence past the end.
    #[inline]
    pub fn frame(&self, i: usize) -> (f32, f32) {
        match (self.left.get(i), self.right.get(i)) {
            (Some(&a), Some(&b)) => (a, b),
            _ => (0.0, 0.0),
        }
    }
}

pub fn load(path: &Path) -> Result<SampleData, Error> {
    let err = |e: String| Error::Audio(path.display().to_string(), e);
    let bytes = std::fs::read(path).map_err(|e| err(e.to_string()))?;
    let ext = path.extension().and_then(|e| e.to_str()).unwrap_or("").to_ascii_lowercase();
    if ext == "flac" || bytes.starts_with(b"fLaC") {
        flac(&bytes).map_err(err)
    } else {
        wav(&bytes).map_err(err)
    }
}

fn le16(b: &[u8]) -> u16 {
    u16::from_le_bytes([b[0], b[1]])
}
fn le32(b: &[u8]) -> u32 {
    u32::from_le_bytes([b[0], b[1], b[2], b[3]])
}

pub fn wav(b: &[u8]) -> Result<SampleData, String> {
    if b.len() < 12 || &b[0..4] != b"RIFF" || &b[8..12] != b"WAVE" {
        return Err("not a RIFF/WAVE file".into());
    }
    let mut fmt: Option<(u16, u16, u32, u16)> = None;
    let mut data: Option<&[u8]> = None;
    let mut loop_points = None;
    let mut p = 12;
    while p + 8 <= b.len() {
        let id = &b[p..p + 4];
        let len = le32(&b[p + 4..p + 8]) as usize;
        let body = &b[p + 8..(p + 8 + len).min(b.len())];
        match id {
            b"fmt " if body.len() >= 16 => {
                let mut tag = le16(&body[0..2]);
                let bits = le16(&body[14..16]);
                if tag == 0xFFFE && body.len() >= 26 {
                    tag = le16(&body[24..26]); // WAVE_FORMAT_EXTENSIBLE sub-format
                }
                fmt = Some((tag, le16(&body[2..4]), le32(&body[4..8]), bits));
            }
            b"data" => data = Some(body),
            b"smpl" if body.len() >= 36 + 24 && le32(&body[28..32]) > 0 => {
                let l = &body[36..60];
                loop_points = Some((le32(&l[8..12]) as u64, le32(&l[12..16]) as u64));
            }
            _ => {}
        }
        p += 8 + len + (len & 1);
    }
    let (tag, ch, rate, bits) = fmt.ok_or("no fmt chunk")?;
    let data = data.ok_or("no data chunk")?;
    let ch = ch.max(1) as usize;
    let bps = (bits as usize).div_ceil(8);
    if bps == 0 {
        return Err("zero bits per sample".into());
    }
    let frames = data.len() / (bps * ch);
    let read = |i: usize| -> f32 {
        let s = &data[i * bps..i * bps + bps];
        match (tag, bits) {
            (1, 8) => (s[0] as f32 - 128.0) / 128.0,
            (1, 16) => i16::from_le_bytes([s[0], s[1]]) as f32 / 32768.0,
            (1, 24) => ((i32::from_le_bytes([0, s[0], s[1], s[2]])) >> 8) as f32 / 8_388_608.0,
            (1, 32) => i32::from_le_bytes([s[0], s[1], s[2], s[3]]) as f32 / 2_147_483_648.0,
            (3, 32) => f32::from_le_bytes([s[0], s[1], s[2], s[3]]),
            (3, 64) => f64::from_le_bytes([s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7]]) as f32,
            _ => 0.0,
        }
    };
    if !matches!((tag, bits), (1, 8) | (1, 16) | (1, 24) | (1, 32) | (3, 32) | (3, 64)) {
        return Err(format!("unsupported WAV format {tag} at {bits} bits"));
    }
    let mut left = Vec::with_capacity(frames);
    let mut right = Vec::with_capacity(frames);
    for f in 0..frames {
        let a = read(f * ch);
        left.push(a);
        right.push(if ch > 1 { read(f * ch + 1) } else { a });
    }
    Ok(SampleData { rate: rate as f64, left, right, loop_points })
}

pub fn flac(b: &[u8]) -> Result<SampleData, String> {
    let mut r = claxon::FlacReader::new(std::io::Cursor::new(b)).map_err(|e| e.to_string())?;
    let info = r.streaminfo();
    let ch = info.channels as usize;
    let scale = 1.0 / (1u64 << (info.bits_per_sample - 1)) as f32;
    let mut left = Vec::new();
    let mut right = Vec::new();
    for (i, s) in r.samples().enumerate() {
        let v = s.map_err(|e| e.to_string())? as f32 * scale;
        match i % ch {
            0 => {
                left.push(v);
                if ch == 1 {
                    right.push(v);
                }
            }
            1 => right.push(v),
            _ => {}
        }
    }
    Ok(SampleData { rate: info.sample_rate as f64, left, right, loop_points: None })
}

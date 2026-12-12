// Copyright 2025 by Peter Eastman
//
// Modified for PMS (pms-choir), 2026: this file stands in for the original crate root.
// Redistributed under LGPL-2.1-or-later terms, combined into a GPL-3.0-or-later crate.
//
// This file is part of Chorus Ex Machina, <https://github.com/peastman/ChorusExMachina>.
// Chorus Ex Machina is free software under the GNU Lesser General Public License, version 2.1
// or (at your option) any later version. See LICENSE in this crate.

//! The Chorus Ex Machina vocal engine: a Kelly-Lochbaum waveguide vocal tract per singer,
//! driven by a Rd-parameterised glottal source, with recorded consonant noise and a
//! "director" that turns SAMPA syllables into timed shape, envelope and pitch transitions.

pub mod voice;
pub mod phonemes;
pub mod director;
pub mod syllable;
pub mod random;
pub mod resampler;
pub mod filter;
pub mod exciter;

/// The rate the engine runs at internally; other rates go through [`resampler::Resampler`].
pub const SAMPLE_RATE: i32 = 48000;

#[derive(Copy, Clone, Debug, PartialEq)]
pub enum VoicePart {
    Soprano,
    Alto,
    Tenor,
    Bass
}

"""Chapter 10 of the atlas: how to get from a reference recording to a physical model that sounds like it."""
import html, json
from pathlib import Path

HERE = Path(__file__).parent

# what a listener says, what to measure, what we found (reference / ours), why, what fixed it
EARS = [
    ("Like a synth saw; a hair over the line", "crest of one averaged cycle", "alto sax 5.9 / 8.5 dB, tenor trombone 8.0 / 11.4", "All harmonics leave a bore or string in step. Several openings and a room spread them.", "Dispersion (three short all-passes), per instrument", "clone.py player"),
    ("Blurred, out of focus", "pitch waver and common swell against waver of single harmonics", "alto: pitch 0.6 / 2.5 cents, common 0.2 / 1.5 dB", "The unsteadiness sat in the source. In the reference the pitch is rock steady and each harmonic moves alone.", "Sway: weak early reflections that slide slowly", "clone.py player"),
    ("Dead, sterile", "flutter of single harmonics, 2-40 Hz", "horns 1.0 / 0.1-0.2 dB", "Nothing in the model moves after the attack.", "Sway", "clone.py player"),
    ("Dizzy, wobbly", "common swell, and waver below 2 Hz", "alto 0.2 / 1.5 dB", "Whole regions of the spectrum breathing together.", "Never modulate regions. Keep reflection drift above 2.5 Hz and under 0.5 ms", "anatomy.py"),
    ("Right colour, wrong character", "level of every single harmonic, per note", "reeds 4.4 dB off, now about 0.7", "Each fingering opens other tone holes. A smooth curve cannot describe that.", "Minimum-phase filter per note, harmonics 1-32, plus a soft and a loud part", "clone.py harm"),
    ("No punch", "onset in three bands, lined up where the note speaks", "alto jumps 5 dB over its steady level for 50 ms; ours did not", "The tongue releases a pressure that was already there.", "Onset gains, timed from the moment the note speaks", "clone.py onset"),
    ("Transitions smear", "milliseconds to -10 dB after the key is let go", "bassoon 16 / 114 ms, alto 21 / 70 ms", "The resonator rang on, and some reeds even got louder while the pressure fell.", "Release gains", "clone.py stop"),
    ("Hissy cymbals", "share of energy in the sharpest 1% of FFT bins", "ride -1.4 / -6.3 dB in 0.8-3 kHz", "Filtered noise instead of modes.", "Up to 1,024 measured modes; noise only for what they leave over, and less of it", "drums/modal.py"),
    ("Blunt hits", "crest of the first 30 ms", "metal snare 14.7 / 7.6 dB", "Modes started with random phase.", "One blow adds momentum to all modes at once, in measured phase", "drums/modal.py"),
    ("Guitar or harp too clean", "ripple of each partial around its own decay", "guitar h2 4.2 / 0.1 dB", "One vibration per partial. Real strings move in two planes that beat.", "Second polarization with its own level, decay, detune and phase", "plucked/partials.py"),
    ("No wood in the pluck", "energy between partials in the first 170 ms", "guitar E4 -13 / -28 dB", "The body was only heard through the string.", "Body modes struck by the release itself", "plucked/partials.py"),
    ("Pluck too spiky", "10% to 70% rise time", "5-9 ms in every reference", "The string was let go within a sample.", "Fingertip slip of about 12 ms; every partial in its measured phase", "plucked/partials.py"),
    ("Violin filtered, no rosin", "frequency below which half the non-note residual lies", "violin 3.4 kHz / 1.1 kHz (Dec 16), 2.9-3.1 kHz (Dec 19)", "The bow hiss path sat 5-10 dB low at 4-8 kHz and stopped at 7.2 kHz.", "Solo violin hiss_scale 0.29 -> 2.0, hiss corner 7.2 -> 11 kHz; HNR 27.4-27.8 against 27.6-27.8 (RESIDUE_FIXES.md)", "residue.py"),
    ("Bowing too smooth", "kurtosis of the 1-10 kHz residual in the sustain", "violin f 62 / 3.3", "Real bowing has about ten 20 ms scrape bursts per held note; the model has only steady hiss.", "Not fixed yet: rare, pressure-dependent slip events", "residue.py"),
    ("Piano has no hammer", "attack burst of the residual over the sustained tone", "upright 7.8-14.3 dB / grand 0.4 dB", "Knock grows 1.4 dB per dB of tone in the reference, but its level in the model is too low.", "Direct keybed/hammer knock (piano.rs Knock): upright 8.0-13.8 dB, grand 4.6-8.6 dB. Sustain noise still missing (RESIDUE_FIXES.md)", "residue.py"),
    ("Trumpet gets hissy when loud", "dB of residual per dB of harmonics between p and f", "1.05 / 2.48", "Turbulence grows too fast with flow and sits too high (half power 1.3-1.6 / 3.0 kHz).", "Measured again Dec 19 with DC removed: the forte was too clean, not too hissy. bb_trumpet X_NOISE 0.55, X_NOISE_Q 0.8, X_NOISE_LP 1000; HNR 32.6-35.4 against 33.6-34.0 (RESIDUE_FIXES.md)", "residue.py"),
    ("Sub-audio drift", "share of energy under 20 Hz in the sustain", "none / violin -13 to -20 dB, trumpet -22 to -32 dB re total", "Mean bore flow and slow bow drift reached the output; it inflated every noise measure by up to 16 dB.", "Two cascaded 12 Hz DC blockers on the violin-family and brass outputs (RESIDUE_FIXES.md)", "residue.py"),
    ("Winds too pure", "harmonics over everything else in the sustain", "flute 32-38 / 41-48 dB", "Breath sits about 10 dB low at 2-4 kHz.", "Not fixed yet: air_gain, air_fc, breath_noise, clarinet noise_sync", "residue.py"),
]

EDGE = [
    ("Cymbals, bells, gongs", "Modes are dense and come in near-equal pairs. A crash starts 30 dB below its peak and swells for 200 ms as energy climbs to high modes.", "Subband ESPRIT with poles shared by both channels, then one exact least-squares solve for all amplitudes. Weigh the quiet first milliseconds up, or the fit ignores them."),
    ("Hi-hat", "Four different instruments: closed, half open, open, foot.", "Analyse each state. Fade between neighbours on the pedal; add damping to whatever was ringing more openly."),
    ("Snare", "The wires really are noise; the head, hoop and crack are not.", "Modes for everything, measured at three strengths. Keep the hand-over between strengths short, or two attacks smear."),
    ("Plucked strings", "The finger touches the string up to 100 ms before it lets go. An onset detector finds the touch.", "Find the release in the band above three times the fundamental. Wood has Q below about 80: anything sharper in the knock is string."),
    ("Harp", "All other strings answer: the halo.", "Fit levels with the halo on; it changes measured decays of its own octave partials."),
    ("Bass guitar", "Most of what is missing is above 1-2 kHz and 20 dB down.", "Balance study first. Boosts over 9 dB also boost fret pops."),
    ("Reeds", "Every fingering is its own instrument. Breath is strongest in bursts inside the cycle.", "Single-harmonic table per note, then breath level last: the filters change it."),
    ("Double reeds", "Formants are narrow, so neighbouring harmonics differ by 10 dB or more.", "Regions of two-thirds of an octave are far too wide; only single harmonics work."),
    ("Saxes", "Too bright at the bottom, too dull in the middle. The average looks perfect.", "Always look at error per note and per dynamic before trusting a mean."),
    ("Brass", "Brightness grows with level, and the references are less brassy in the attack than the physics.", "Negative onset gains above 2.6 kHz. Refit harmonics after changing brassiness."),
    ("Bowed strings", "Stick-slip is sensitive: small parameter moves jump register.", "Leave the engine alone, correct in the voicing stage."),
    ("Sections", "Waver of 2-3 dB is real there: it comes from many players.", "Do not compare section numbers with solo targets."),
    ("Drums in a groove", "Wrong notes sound like wrong drums.", "Transcribe with the kit's own single hits as templates, on an exact tempo grid, then make the pattern musical."),
    ("Noisy captures", "Flutter and pitch jitter cannot be told from tape noise.", "Borrow those numbers from a clean sibling. Four old trumpet captures are in this class."),
]

TRAPS = [
    ("Interpolating strings", "Between two recorded notes a string's overtones do not interpolate: every string has its own pluck point and its own coupling. Strings without a recording were off by 6 dB per overtone and up to 16 dB. Read them out of the phrases instead."),
    ("One filter over a chord", "A per-note correction on the summed output re-colours every ringing string at each new note. In polyphony corrections belong inside the voice."),
    ("Counting only the first overtones", "The first 24 were measured, the rest followed a trend: low strings were 13 to 23 dB too bright above 2 kHz. Check the top octaves separately."),
    ("Trusting transcribed strengths", "Strengths estimated with a wrong string model absorb its errors (B3 at 127 next to A4 at 36). Solve strings and strengths together: strokes vary smoothly, a string's error repeats."),
    ("Stopping the fit at the first decay", "Strings have a slow second stage (4 to 5 dB/s on the harps). A fit that calls it noise sounds muted and dry."),
    ("Movement tied to the buffer", "Slow modulation stepped once per render block misbehaves at large host buffers. Let it keep its own clock and test with 32 and 4800 samples."),
    ("Trusting averages", "Tone error per family looked fine while drums were the worst thing in the suite. Each new complaint needs its own metric, checked against a clip where the fault is audible."),
    ("Modulating regions of the spectrum", "It matched a waver statistic and sounded seasick. Measure common swell separately from single-harmonic flutter."),
    ("Timing from the key press", "An onset correction timed from note-on made attacks 3 dB worse. Time it from when the engine speaks."),
    ("Noise as filler", "Steady noise under a ringing cymbal is heard as hiss even at the right level. Leave some energy out."),
    ("Fitting a click", "A static string load removed in one sample clicks. It looked like 'too much attack'."),
    ("One-sided fits", "Keep a quarter of the notes out (--hold). Single-harmonic tables passed that test: unseen reed notes improved by 1.1 dB."),
    ("Keeping every knob the search moved", "Most did nothing. clone.py prune puts each one back and keeps it only if the score needs it."),
    ("Extrapolating", "Corrections fade out beyond the lowest and highest measured note."),
]

METHODS = [
    ("Built", "Follow one overtone (follow.py)", "Window of four periods, shifted to 0 Hz, fitted with two decays and a small detune. Recorded strings land within 0.2 dB per overtone on average."),
    ("Built", "Glean strings from phrases (glean.py)", "Every note of every phrase measures its string where no other overtone covers it. Held-out phrase: balance error 4.0 to 1.8 dB on the arpeggio guitar; the celtic harp gained less (7.0 to 4.9)."),
    ("Built", "Room from what is left (room.py)", "After a stop, or in the octaves below a high note, only the room sounds. Gives decay of lows, mids and highs, level and drift."),
    ("Built", "Paths to two microphones (follow.py --width)", "Left-minus-right share of each overtone as a complex number; the engine's response is found with one small push."),
    ("Built", "Whole-phrase judge (phrase.py)", "Spectrogram distance, octave balance, waver and width. Never fitted to."),
    ("Built", "Note finder (transcribe.py)", "Explains a phrase with the instrument's own strings. Reliable for onsets; octaves and fifths still need a look at the exact partial pitches."),
    ("Built", "Subband ESPRIT + exact least squares", "Anything struck or plucked. Gives frequency, decay, level and phase of hundreds of modes."),
    ("Built", "Phase-tracked single harmonics", "Anything sustained. Level, flutter, pitch waver, averaged cycle (crest, skew)."),
    ("Built", "Modulation spectrum in three bands", "Tells a moving player (2-15 Hz) from a rough source (15-40 Hz)."),
    ("Built", "Breath folded onto the cycle", "Shows whether noise comes in bursts. Measured, not yet modelled."),
    ("Built", "Evolution search on the real engine (CMA-ES)", "For the few settings that have no formula."),
    ("Next", "Capture grid", "Biggest win available: every third note, four dynamics, three lengths, two slurs, one dry take. Reference density now limits accuracy, not the method."),
    ("Next", "Dry and wet takes of the same note", "Separates room from instrument, which no blind estimate does reliably."),
    ("Next", "Breath synchronous to the reed", "Our noise is too even inside the cycle (bassoon 0.9 / 0.4)."),
    ("Next", "Blind listening test", "A/B page that hides which is which and logs the choice. The only metric that cannot be fooled."),
    ("Later", "LPC, true envelope, reassigned spectrograms", "Useful for looking. Single-harmonic levels already hold what they would add for steady notes."),
    ("Later", "Differentiable copy of the reed and bore", "Worth it to recover reed stiffness or bore shape. It can drift from the Rust engine, and gradients through long feedback loops are fragile."),
    ("Later", "Small neural net on what is left over", "Only after the grid: today the remainder is mostly missing reference notes."),
    ("Not useful here", "Neural codecs and voice cloners as a reference", "They invent plausible audio. A physical fit needs true phase, decay and noise, and would learn the codec's artefacts."),
]


def table(head, rows, cls=""):
    e = html.escape
    return f'<div class="table-wrap {cls}"><table><thead><tr>' + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{'<strong>' if k == 0 else ''}{e(str(c))}{'</strong>' if k == 0 else ''}</td>" for k, c in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table></div>"


def anatomy_rows():
    p = HERE / "anatomy.json"
    if not p.exists(): return []
    d = json.loads(p.read_text()); f = lambda x: "–" if x is None or x != x else f"{x:g}"; out = []
    for i, o in d.items():
        if "flut" not in o: continue
        pair = lambda m: f"{f(o[m][0])} / {f(o[m][1])}" if m in o else "–"; tri = lambda m: " ".join(map(f, o[m][0])) + " / " + " ".join(map(f, o[m][1]))
        out.append((i.replace("_", " "), " ".join(map(f, o["harm"])), tri("flut"), pair("slow"), tri("pitch"), pair("crest"), pair("rt")))
    return out


def rooms(text):
    """Puts the rooms in use into the preset table."""
    store = json.loads((HERE / "../../tools/bench/voicing.json").read_text())
    for k, v in store.items():
        r = v.get("room")
        if r: text = text.replace(f"ROOM_{k}</td>", f"{r[1]:.1f}</td><td>{r[0]:.2f}</td><td>&times;{r[2]:.2f} / &times;{r[3]:.2f}</td>")
    return text


def section():
    steps = "".join(f"<li><strong>{a}</strong> {b}</li>" for a, b in [
        ("Capture.", "Single notes every few semitones, soft to loud, one slur, one short note. Keep the exact MIDI next to the audio."),
        ("Manifest.", "<code>bench.py manifest</code> writes one script per clip. Wrong note times poison every later step, so check a phrase by ear against its script."),
        ("Report.", "<code>clone.py report &lt;id&gt;</code> prints reference and engine side by side. Match what you hear to the first table below."),
        ("Source first.", "If register, tuning or overblowing is wrong, fix the physics. No stage after it can."),
        ("Struck or plucked.", "<code>drums/modal.py</code> or <code>plucked/partials.py analyse</code>, then <code>step</code> until the level error stops falling."),
        ("Blown or bowed.", "<code>clone.py auto &lt;id&gt;</code> runs regions, harmonics, player search, pruning, onset and release, and rolls back an instrument that did not improve."),
        ("Prove it.", "<code>clone.py harm --hold</code> for unseen notes, <code>gate.py</code> for every note, control and wear level, <code>cargo test</code>."),
        ("Noise.", "<code>residue.py split</code> takes the notes out and measures what is left: breath, bow, tonguing, knock and room. Method and findings: <code>docs/pms-atlas/RESIDUE.md</code>."),
        ("Listen.", "<code>listen.py</code> builds the page. One sentence from a listener is worth more than another decimal: turn it into a metric and start again.")])
    return rooms(f"""
<section id="sec-clone">
  <div class="sec-kicker">10 · From a recording to a physical model</div>
  <h2>Cloning field guide</h2>
  <p>The engines were already physically sound when they still sounded synthetic. What was missing was never in the average spectrum.
  It was in single harmonics, in the first and last 50 milliseconds, and in how the sound moves while nothing is played.
  This chapter is the method that closed that gap, in the order that worked, with the mistakes.</p>
  <h3>The recipe</h3>
  <ol style="padding-left:22px;display:grid;gap:8px;max-width:88ch">{steps}</ol>
  <h3>From what you hear to what you fix</h3>
  <p>Figures are reference / engine before the fix.</p>
  {table(("You hear", "Measure", "What we found", "Why", "What fixed it", "Tool"), EARS)}
  <h3>Edge cases by instrument</h3>
  {table(("Instrument", "What is special", "What to do"), EDGE)}
  <h3>Traps</h3>
  {table(("Trap", "What happened"), TRAPS)}
  <h3>Plucked strings: the model in equations</h3>
  <p>Per sample, for every sounding string and partial <i>k</i>; all state is in fixed arrays.</p>
  <pre>z_k[n+1] = p_k z_k[n] + g_k u[n] e^(j phi_k)        p_k = 10^(-L_k/(20 fs)) e^(j 2 pi f_k/fs)
f_k      = k f0 2^(c_k/1200)                        c_k measured; unmeasured partials use c_k = b k^2
second plane: L'_k = q_k L_k,  f'_k = f_k (1 + d_k),  level r_k      (two-stage decay and beating)
g_k      = sin(k pi beta) T(v)^(log2 k)             beta: pluck point, T: strength tilt, dB per octave
w_k      = 10^(A_k/20) / (|sin(k pi beta0)| |E0(f_k)|)   A_k: level at the bridge for an ordinary pluck
u[n]     = -dF/dn, F = (1-r) flesh(fc) + r nail     force let go by the finger
bridge   = fade(12 ms) sum_k w_k Im z_k
side     = fade(12 ms) sum_k w_k (a_k Im z_k + b_k Re z_k)           left += side, right -= side
out      = body(bridge) +- side + knock(128 wood modes) + sympathetic strings
room     : 8 delays x_i, x = H(g_i x) + in, H = I - 1/4 (all ones), g_i from T60 in three bands,
           lengths drift by 0.3 to 0.4 ms at 0.1 to 0.45 Hz</pre>
  <table><thead><tr><th>Preset</th><th>Pluck point</th><th>Force law</th><th>Tilt soft / loud, dB per octave</th><th>Room decay, s</th><th>Room level</th><th>Lows / highs</th></tr></thead><tbody>
  <tr><td>Concert harp</td><td>0.31 to 0.49</td><td>v^1.49</td><td>+0.3 / +0.7</td><td>ROOM_concert_harp</td></tr>
  <tr><td>Celtic harp</td><td>0.16 to 0.36</td><td>v^1.24</td><td>+1.4 / +0.9</td><td>ROOM_celtic_harp</td></tr>
  <tr><td>Classical guitar</td><td>0.18 to 0.23</td><td>v^1.10</td><td>-0.9 / +0.5</td><td>ROOM_classical_guitar</td></tr>
  <tr><td>Fingerpicked guitar</td><td>0.17 to 0.23</td><td>v^1.10</td><td>-0.7 / +0.5</td><td>ROOM_guitar_arpeggios</td></tr></tbody></table>
  <p>Real-time checklist: no allocation, locks or files in <code>render</code>; state in fixed arrays sized at construction;
  partials summed four at a time for the vectoriser; coefficients only recomputed when pitch or damping moves; slow modulation
  on its own 32-sample clock; tiny offsets against denormals; output limited, never wrapped. Sixty ringing harp notes cost about
  5% of one core.</p>
  <h3>Analysis methods, and what to build next</h3>
  {table(("Status", "Method", "What it is good for"), METHODS)}
  <h3>Anatomy of every sustained instrument</h3>
  <p>Reference / engine today, from <code>tools/bench/anatomy.py</code>. Harmonics: error of harmonics 1-6, 7-12 and 13-24 in dB.
  Flutter: waver of single harmonics at 2-6, 6-15 and 15-40 Hz, dB. Slow: waver below 2 Hz, dB. Pitch: cents in the same three bands.
  Crest: peak of one averaged cycle, dB. Room: decay time, s.</p>
  {table(("Instrument", "Harmonics", "Flutter", "Slow", "Pitch", "Crest", "Room"), anatomy_rows())}
</section>
""")

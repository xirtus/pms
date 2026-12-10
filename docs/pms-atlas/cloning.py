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


def section():
    steps = "".join(f"<li><strong>{a}</strong> {b}</li>" for a, b in [
        ("Capture.", "Single notes every few semitones, soft to loud, one slur, one short note. Keep the exact MIDI next to the audio."),
        ("Manifest.", "<code>bench.py manifest</code> writes one script per clip. Wrong note times poison every later step, so check a phrase by ear against its script."),
        ("Report.", "<code>clone.py report &lt;id&gt;</code> prints reference and engine side by side. Match what you hear to the first table below."),
        ("Source first.", "If register, tuning or overblowing is wrong, fix the physics. No stage after it can."),
        ("Struck or plucked.", "<code>drums/modal.py</code> or <code>plucked/partials.py analyse</code>, then <code>step</code> until the level error stops falling."),
        ("Blown or bowed.", "<code>clone.py auto &lt;id&gt;</code> runs regions, harmonics, player search, pruning, onset and release, and rolls back an instrument that did not improve."),
        ("Prove it.", "<code>clone.py harm --hold</code> for unseen notes, <code>gate.py</code> for every note, control and wear level, <code>cargo test</code>."),
        ("Listen.", "<code>listen.py</code> builds the page. One sentence from a listener is worth more than another decimal: turn it into a metric and start again.")])
    return f"""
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
  <h3>Analysis methods, and what to build next</h3>
  {table(("Status", "Method", "What it is good for"), METHODS)}
  <h3>Anatomy of every sustained instrument</h3>
  <p>Reference / engine today, from <code>tools/bench/anatomy.py</code>. Harmonics: error of harmonics 1-6, 7-12 and 13-24 in dB.
  Flutter: waver of single harmonics at 2-6, 6-15 and 15-40 Hz, dB. Slow: waver below 2 Hz, dB. Pitch: cents in the same three bands.
  Crest: peak of one averaged cycle, dB. Room: decay time, s.</p>
  {table(("Instrument", "Harmonics", "Flutter", "Slow", "Pitch", "Crest", "Room"), anatomy_rows())}
</section>
"""

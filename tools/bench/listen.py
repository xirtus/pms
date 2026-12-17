#!/usr/bin/env python3
"""Builds a self-contained listening page: reference / v1 / now for each clip, switchable
while playing, plus the same phrase at rising wear. Needs ffmpeg.

  listen.py OUT_DIR --v1 <v1 pms_bench> [--bin family=pms_bench:manifest.json ...] [--wip family ...]"""
import argparse, base64, html, json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B

PICKS = [
 ("Harps and guitars", "plucked", [("concert_harp", "17_phrase_glissando_C3_C6_up_down", "Concert harp, glissando"), ("celtic_harp", "10_phrase_celtic_dorian_arpeggio", "Celtic harp, Dorian arpeggio"),
   ("classical_guitar", "19_phrase_arpeggio_Em_fingerpicking", "Classical guitar, E minor fingerpicking"), ("guitar_arpeggios", "08_arp_fast_spanish_pimami", "Fingerpicked guitar, fast Spanish pattern")]),
 ("Pianos", "pianos", [("concert_grand", "24_phrase_classical_dynamic", "Concert grand, worn to match the capture"), ("concert_grand", "05_grid_C4_m60_v90", "Concert grand, single C4"), ("honky_tonk", "17_phrase_ragtime_saloon_stride", "Honky-tonk, ragtime stride")]),
 ("Drums", "drums", [("studio_kit", "28_studio_drum_groove_2bar", "Studio kit, two-bar groove"), ("metal_kit", "30_metal_doublekick_china_groove", "Metal kit, double kick and china"), ("extreme_kit", "30_extreme_blastbeat_doublekick_groove", "Extreme kit, blast beat"), ("studio_kit", "22_cymbal_crash1_m49_v110", "Studio kit, crash")]),
 ("Basses", "basses", [("fretless", "37_finger_walking_funk_phrase", "Fretless, walking funk"), ("j_bass", "20_70sjbass_slap_pop_funk_phrase", "J-bass, slap and pop"), ("upright", "23_upright_jazz_walking_phrase", "Upright, jazz walking line"), ("imperial6", "21_imperial6_fusion_slap_pop_phrase", "6-string, fusion slap")]),
 ("Flutes", "flutes", [("flute", "legato-phrase", "Concert flute, legato"), ("bass_flute", "legato-phrase", "Bass flute, legato"), ("piccolo", "staccato", "Piccolo, staccato")]),
 ("Strings", "strings", [("solo_violin", "legato-phrase", "Solo violin, legato"), ("solo_cello", "legato-phrase", "Solo cello, legato"), ("sec_viola", "legato-phrase", "Viola section, legato")]),
 ("Brass", "brass", [("bass_trombone", "master-phrase", "Bass trombone, full phrase"), ("french_horn_bb", "legato-phrase", "French horn, legato"), ("eb_flugelhorn", "ff_full-expressive-master", "Eb flugelhorn, full phrase")]),
 ("Reeds", "reeds", [("bb_clarinet", "legato-break-phrase", "Clarinet, across the break"), ("alto_sax", "legato-phrase", "Alto sax, legato"), ("bassoon", "legato-phrase", "Bassoon, legato")]),
]
WEAR = [("concert_grand", "24_phrase_classical_dynamic", "Concert grand"), ("classical_guitar", "19_phrase_arpeggio_Em_fingerpicking", "Classical guitar"),
        ("j_bass", "20_70sjbass_slap_pop_funk_phrase", "J-bass"), ("studio_kit", "28_studio_drum_groove_2bar", "Studio kit"), ("flute", "legato-phrase", "Concert flute")]


def render(exe, inst, clip, setup, out, seed=2026):
    txt = [f"clip {inst} {clip['dur']} {out} {seed}"] + ["0 " + " ".join(map(str, e)) for e in setup] + [" ".join(map(str, e)) for e in clip["events"]]
    r = subprocess.run([exe], input="\n".join(txt), text=True, capture_output=True)
    if r.returncode: sys.exit(r.stderr)
    return B.load(out)


def level(a):
    """Loudness of the parts that are actually sounding, dB."""
    e = np.convolve((a ** 2).mean(1), np.ones(4800) / 4800, "same")[::480]
    return float(B.db(e[e > e.max() * 1e-4].mean()))


def encode(a, gain, stem):
    x = np.clip(a * 10 ** (gain / 20), -1, 1).astype("<f4").tobytes()
    p = stem + ".mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", "-", "-c:a", "libmp3lame", "-b:a", "128k", p], input=x, check=True)
    return p


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--v1", required=True); ap.add_argument("--bin", action="append", default=[]); ap.add_argument("--wip", nargs="*", default=[]); a = ap.parse_args()
    os.makedirs(a.out + "/clips", exist_ok=True); tmp = a.out + "/clips/_tmp.wav"
    here = os.path.join(os.environ.get("CARGO_TARGET_DIR", B.ROOT + "/target"), "release", "pms_bench")
    exe, man = {}, B.manifests()
    for s in a.bin:
        fam, rest = s.split("=", 1); e, m = rest.split(":"); exe[fam] = e; man.update(json.load(open(m)))
    data = []
    def emit(title, takes, wip=False):
        """takes: [(label, audio)], all matched to one loudness with a shared headroom."""
        base = level(takes[0][1]); g = [base - level(x) for _, x in takes]
        pk = max(float(np.abs(x).max()) * 10 ** (k / 20) for (_, x), k in zip(takes, g)); room = min(20 * np.log10(0.89 / pk), 26)
        n = len(data); src = []
        for (lab, x), k in zip(takes, g):
            p = encode(x, k + room, f"{a.out}/clips/{n:02d}_{''.join(c if c.isalnum() else '_' for c in title)[:40]}_{lab.replace(' ', '_').replace('.', '')}")
            src.append([lab, base64.b64encode(open(p, "rb").read()).decode()])
        data.append({"t": title, "w": wip, "s": src}); return n
    groups = []
    for name, fam, clips in PICKS:
        ix = []
        for i, f, title in clips:
            c = man[i][f]; setup = man[i].get("_setup", {}).get("events", [])
            ix.append(emit(title, [("Reference", B.load(os.path.join(B.REF, c["ref"]))), ("v1", render(a.v1, i, c, [], tmp)), ("Now", render(exe.get(fam, here), i, c, setup, tmp))], fam in a.wip))
            print(title, flush=True)
        groups.append((name, ix, fam in a.wip))
    wear = [emit(t + ", wear", [(lab, render(here, i, man[i][f], [["wear", w, 3]] if w else [], tmp)) for lab, w in (("Mint", 0), ("0.3", .3), ("0.6", .6), ("1.0", 1))]) for i, f, t in WEAR]
    os.unlink(tmp)
    row = lambda n: f'<li data-n="{n}"><button class="play" aria-label="Play {html.escape(data[n]["t"])}"></button><span class="t">{html.escape(data[n]["t"].replace(", wear", ""))}</span><span class="sw" role="group" aria-label="Version">' + "".join(f'<button data-k="{k}">{html.escape(s[0])}</button>' for k, s in enumerate(data[n]["s"])) + '</span><input type="range" min="0" max="1000" value="0" aria-label="Position"></li>'
    body = "".join(f'<section><h2>{html.escape(n)}{" <em>still in progress</em>" if w else ""}</h2><ul>{"".join(map(row, ix))}</ul></section>' for n, ix, w in groups)
    body += f'<section><h2>Wear</h2><p>The same performance on the same instrument as it ages. Mint is the default sound.</p><ul>{"".join(map(row, wear))}</ul></section>'
    page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "listen.html")).read()
    open(a.out + "/listen.html", "w").write(page.replace("<!--BODY-->", body).replace("/*DATA*/", json.dumps([[s[1] for s in d["s"]] for d in data])))


if __name__ == "__main__": main()

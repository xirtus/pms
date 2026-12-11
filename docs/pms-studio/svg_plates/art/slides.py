"""Trombones: besides the plate, the bell section without its outer slide (.body.svg) and the outer slide alone (.slide.svg)."""
import sys, os
from studio import Art
import brass, finishes
IDS = ["alto_trombone", "tenor_trombone", "tenor_bass_trombone", "bass_trombone", "double_bass_trombone"]
def split(fn, path):
    a = Art(); fn(a); i0, i1 = a.slide_chunk; full = a.out; a.save(path + ".svg"); a.out = full[:i0] + full[i1:]; a.save(path + ".body.svg"); a.out = full[i0:i1]; a.save(path + ".slide.svg"); return a.anchor
if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out + "/finishes", exist_ok=True)
    for i in IDS:
        split(getattr(brass, i), f"{out}/{i}")
        for e in finishes.V.get(i, [])[1:]: split(e[2], f"{out}/finishes/{i}.{e[0]}")
    print("ok")

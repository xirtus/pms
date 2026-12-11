import sys, importlib, os, json
from studio import Art
MODS = [m for m in ("bowed", "brass", "reeds", "flutes", "guitars", "keys", "freereeds", "drums", "mallets", "didge", "sections") if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), m + ".py"))]
def catalog():
    c = {}
    for m in MODS: c.update(importlib.import_module(m).ALL)
    return c
if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); want = sys.argv[2:]; C = catalog(); man = {}
    for k, fn in C.items():
        if want and k not in want and fn.__module__ not in want: continue
        a = Art(); fn(a); n = a.save(f"{out}/{k}.svg"); man[k] = a.anchor; print(k, n // 1024, "KB", end="  ")
    if not want: json.dump(man, open(f"{out}/manifest.json", "w"), indent=1)
    print()
    if not want or "parts" in want:
        import parts; os.makedirs(out + "/parts", exist_ok=True); parts.build(out + "/parts")

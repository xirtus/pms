"""Finishes: the same instrument repainted, replated or left to tarnish. Each is drawn again in full, not tinted."""
import contextlib, os, sys
from studio import *
import studio, bowed, brass, reeds, flutes, guitars, keys, freereeds, drums, mallets, sections

BNIK = Metal("#020203", "#0c0d10", "#1f2227", "#3a3f46", "#5c626b", "#8b929c", "#c9ced5", "#ffffff", rough=.08)
RAWB = Metal("#0b0603", "#2a1909", "#54370f", "#7c5a28", "#9b7a43", "#b69862", "#d2ba8a", "#eee1c0", rough=.28)
TARN = Metal("#0a0806", "#28221a", "#524737", "#80725d", "#a49781", "#c0b5a0", "#dbd3c2", "#f3efe5", rough=.3)
COPR = Metal("#100503", "#37140a", "#7a3318", "#b25a30", "#d98655", "#f0b48b", "#fddfc8", "#fff8f2")
ROSW = Coat("#6a2c17", "#180604", .58, .1); COCO = Coat("#8a4a1e", "#260f05", .5, .12); BOXW = Coat("#c8964e", "#4c2c0c", .42, .14)
IVRY = Coat("#f1ece0", "#8f8775", .62, .08); BLUE = Coat("#17408a", "#040c20", .62, .07); GRNP = Coat("#0f5a43", "#03150f", .62, .07); ONYX = Coat("#17181c", "#020203", .66, .06)
CHRY = Coat("#7a2d16", "#1e0703", .46, .1); CHRY.grain, CHRY.grainop = "flame", .4


@contextlib.contextmanager
def swap(mods, **kw):
    """Let a module see other materials under the names it already uses."""
    old = [(m, k, getattr(m, k)) for m in mods for k in kw if hasattr(m, k)]
    for m, k, _ in old: setattr(m, k, kw[k])
    try: yield
    finally: [setattr(m, k, v) for m, k, v in old]


def mat(mod, fn, *also, **kw):
    def go(a):
        with swap((mod, *also), **kw): fn(a)
    return go


def wrap(mod, name, fn, change):
    """Redraw fn while one of its helpers receives altered arguments."""
    def go(a):
        real = getattr(mod, name)
        def alt(*p, **k): p, k = change(list(p), dict(k)); return real(*p, **k)
        with swap((mod,), **{name: alt}): fn(a)
    return go


def tone(fn, t, mod=bowed): return wrap(mod, "fiddle", fn, lambda p, k: (p, {**k, "tone": t}))
def tinted(fn, t):
    """Every carved wooden plate in another timber."""
    def go(a): real = a.wood; a.wood = lambda d, tn, *p, **k: real(d, t, *p, **k); fn(a)
    return go
def body(fn, fin, guard=None):
    def ch(p, k):
        p[2] = fin
        if guard and k.get("guard"): k["guard"] = (guard, k["guard"][1])
        return p, k
    return wrap(guitars, "electric", fn, ch)
def solid(c0, c1, c2, c3, c4): return ((c0, c1, c2, c3, c4), c2, c3, "spruce", 0, 0)
def kit(fn, m, **f_):
    def ch(p, k):
        F = p[1]; n = drums.Finish(m, f_.get("grain", F.grain), f_.get("gop", F.gop), f_.get("speck", 0), f_.get("hoop", F.hoop), f_.get("kickhoop", F.kh), f_.get("front", F.front), f_.get("hw", F.hw), f_.get("inlay", F.inlay)); p[1] = n; return p, k
    return wrap(drums, "kit", fn, ch)
def barrels(fn, m): return wrap(mallets, "barrel", fn, lambda p, k: (p[:7] + [m] + p[8:], k))
def barset(fn, m, res): return wrap(mallets, "bars", fn, lambda p, k: (p[:3] + [m, res] + p[5:], k))

H = dict; S = bowed; sil = H(LACQ=SILV, GOLD=SILV, OLDG=SILV, ROSE=SILV, SILV=LACQ); B_, R_, F_, G_ = brass, reeds, flutes, guitars
def metal(mod, fn, body_, trim=None): names = ("LACQ", "GOLD", "OLDG", "ROSE"); return mat(mod, fn, *((brass,) if mod is reeds else ()), **{n: body_ for n in names}, **({"SILV": trim} if trim else {}))
def silver(mod, fn, body_): return mat(mod, fn, SILV=body_, NICK=body_)
def strings(fn, own, *pick, mod=bowed):
    T = dict(red=("Cremona red", S.RED), amber=("Golden amber", S.HONEY), chestnut=("Chestnut", S.CHEST), walnut=("Old walnut", S.WALNUT), blonde=("Blonde spruce", S.BLOND), ebony=("Black lacquer", S.NOIR)); return [("", own)] + [(k, T[k][0], tone(fn, T[k][1], mod)) for k in pick]
SUN2 = (("#f2b23c", "#d8862a", "#9c3f12", "#2a0d05", "#080302"), "#6a1f0a", "#0a0403", "spruce", .4, .1); NAT = (("#dca868", "#c08745", "#8d5823", "#4d2a0d", "#1d0e04"), "#8d5823", "#5a3212", "walnut", .5, .2); CAR = solid("#d0262a", "#a31218", "#6b070d", "#300205", "#120002"); SURF = solid("#bfe3cf", "#9ccbb2", "#6c9c84", "#36584a", "#12221b"); OLYM = solid("#f4efe2", "#e2dbc8", "#bcb39b", "#7e7660", "#2a261c"); JET = solid("#3a3c42", "#1e2025", "#101115", "#060608", "#010102"); LPB = solid("#9cc3dc", "#74a3c2", "#487491", "#213f54", "#0a1822"); GTOP = solid("#e8c878", "#cda552", "#9a7630", "#553d14", "#1f1506")
TORT, WHTG, BLKG = guitars.TORT, guitars.WHTG, guitars.BLKG

# first entry names the finish the plain <id>.svg already wears; an optional number adds grime on screen
V = {
 "solo_violin": strings(bowed.solo_violin, "Golden amber", "red", "walnut", "ebony"), "solo_viola": strings(bowed.solo_viola, "Cremona red", "amber", "walnut"), "solo_cello": strings(bowed.solo_cello, "Chestnut", "red", "blonde", "ebony"), "solo_bass": strings(bowed.solo_bass, "Old walnut", "red", "blonde"),
 "upright": strings(guitars.upright, "Jazz blonde", "chestnut", "ebony", mod=guitars),
 "sec_violin": [("", "Golden amber"), ("red", "Cremona red", tone(sections.sec_violin, S.RED))], "sec_viola": [("", "Cremona red"), ("walnut", "Old walnut", tone(sections.sec_viola, S.WALNUT))], "sec_cello": [("", "Chestnut"), ("blonde", "Blonde spruce", tone(sections.sec_cello, S.BLOND))], "sec_bass": [("", "Old walnut"), ("red", "Cremona red", tone(sections.sec_bass, S.RED))],
 "flute": [("", "Polished silver"), ("gold", "Solid gold", silver(F_, flutes.flute, GOLD)), ("rose", "Rose gold", silver(F_, flutes.flute, ROSE)), ("tarnished", "Tarnished silver", silver(F_, flutes.flute, TARN), .5)],
 "piccolo": [("", "Grenadilla"), ("rosewood", "Rosewood, gold keys", mat(F_, flutes.piccolo, GREN=ROSW, SILV=LACQ)), ("silver", "All silver", mat(F_, flutes.piccolo, GREN=SILV))],
 "alto_flute": [("", "Nickel, gold lip"), ("rose", "Rose gold", silver(F_, flutes.alto_flute, ROSE)), ("tarnished", "Tarnished silver", silver(F_, flutes.alto_flute, TARN), .45)],
 "bass_flute": [("", "Gold lacquer"), ("silver", "Silver plate", metal(F_, flutes.bass_flute, SILV)), ("raw", "Raw brass", metal(F_, flutes.bass_flute, RAWB), .5)],
 "variflute": [("", "Silver"), ("copper", "Copper", silver(F_, flutes.variflute, COPR)), ("black", "Black nickel", silver(F_, flutes.variflute, BNIK))],
 "bb_clarinet": [("", "Grenadilla"), ("rosewood", "Rosewood, gold keys", mat(R_, reeds.bb_clarinet, GREN=ROSW, SILV=LACQ)), ("boxwood", "Boxwood", mat(R_, reeds.bb_clarinet, GREN=BOXW))], "eb_clarinet": [("", "Grenadilla"), ("cocobolo", "Cocobolo", mat(R_, reeds.eb_clarinet, GREN=COCO)), ("ebonite", "Ebony, black keys", mat(R_, reeds.eb_clarinet, SILV=BNIK))],
 "bass_clarinet": [("", "Grenadilla"), ("rosewood", "Rosewood, gold keys", mat(R_, reeds.bass_clarinet, GREN=ROSW, SILV=LACQ))], "oboe": [("", "Grenadilla"), ("rosewood", "Rosewood, gold keys", mat(R_, reeds.oboe, GREN=ROSW, SILV=LACQ)), ("boxwood", "Baroque boxwood", mat(R_, reeds.oboe, GREN=BOXW, SILV=RAWB))],
 "english_horn": [("", "Grenadilla"), ("cocobolo", "Cocobolo, gold keys", mat(R_, reeds.english_horn, GREN=COCO, SILV=LACQ))], "bassoon": [("", "Maple, silver keys"), ("gold", "Maple, gold keys", mat(R_, reeds.bassoon, SILV=LACQ)), ("tarnished", "Old orchestra horn", mat(R_, reeds.bassoon, SILV=TARN), .5)], "contrabassoon": [("", "Maple, silver keys"), ("tarnished", "Old orchestra horn", mat(R_, reeds.contrabassoon, SILV=TARN), .5)],
 "accordion": [("", "Red pearl"), ("black", "Black pearl", mat(freereeds, freereeds.accordion, PEARL=ONYX)), ("blue", "Midnight blue", mat(freereeds, freereeds.accordion, PEARL=BLUE)), ("ivory", "Ivory, gold trim", mat(freereeds, freereeds.accordion, PEARL=IVRY, CHRM=LACQ))],
 "bandoneon": [("", "Rosewood, nickel"), ("gold", "Rosewood, brass", mat(freereeds, freereeds.bandoneon, NICK=LACQ, SILV=LACQ))], "harmonica": [("", "Chrome"), ("gold", "Gold plate", mat(freereeds, freereeds.harmonica, CHRM=LACQ)), ("black", "Black nickel", mat(freereeds, freereeds.harmonica, CHRM=BNIK)), ("tarnished", "Pocket-worn", mat(freereeds, freereeds.harmonica, CHRM=TARN), .6)],
 "reed_organ": [("", "Walnut"), ("oak", "Golden oak", mat(freereeds, freereeds.reed_organ, WALN=keys.OAK)), ("cherry", "Cherry", mat(freereeds, freereeds.reed_organ, WALN=CHRY))], "tonewheel_organ": [("", "Walnut"), ("cherry", "Red cherry", mat(freereeds, freereeds.tonewheel_organ, WALN=CHRY)), ("black", "Stage black", mat(freereeds, freereeds.tonewheel_organ, WALN=ONYX))],
 "pipe_organ": [("", "Oak and tin"), ("copper", "Oak and copper", mat(freereeds, wrap(freereeds, "P", freereeds.pipe_organ, lambda p, k: (p, k)), GOLD=GOLD))],
 "concert_grand": [("", "Polished ebony"), ("white", "Ivory white", lambda a: keys.grand(a, IVRY)), ("walnut", "Walnut", lambda a: keys.grand(a, keys.WALN)), ("red", "Bordeaux", lambda a: keys.grand(a, Coat("#6a0f17", "#180204", .62, .07)))], "fortepiano": [("", "Walnut"), ("cherry", "Cherry", mat(keys, keys.fortepiano, WALN=CHRY))],
 "felt_upright": [("", "Mahogany"), ("black", "Black satin", lambda a: keys.upright_(a, Coat("#1d1e22", "#050506", .3, .2), felt=True)), ("white", "Chalk white", lambda a: keys.upright_(a, Coat("#dcd6c8", "#6e6857", .2, .3), felt=True))], "honky_tonk": [("", "Saloon oak"), ("walnut", "Dark walnut", lambda a: keys.upright_(a, keys.WALN, honky=True))],
 "rhodes": [("", "Black tolex"), ("red", "Red tolex", mat(keys, keys.rhodes, TOLX=Coat("#7c1a1a", "#1c0404", .2, .45)))],
 "studio_kit": [("", "Natural maple"), ("blue", "Ocean burst", kit(drums.studio_kit, Coat("#1f6fa8", "#041626", .6, .08), gop=.35, kickhoop=Coat("#0c2f4c", "#030a12", .5))), ("cherry", "Cherry", kit(drums.studio_kit, Coat("#8a2413", "#1f0502", .55, .1), gop=.5)), ("white", "Pearl white", kit(drums.studio_kit, Coat("#ece8de", "#807a6b", .55, .1), grain=None, kickhoop=IVRY, front="white"))],
 "rock_kit": [("", "Cherry birch"), ("black", "Piano black", kit(drums.rock_kit, ONYX, grain=None)), ("orange", "Amber fire", kit(drums.rock_kit, Coat("#d0651a", "#3a1403", .6, .08), gop=.55))], "metal_kit": [("", "Brushed steel"), ("black", "Black chrome", kit(drums.metal_kit, Coat("#2b2f36", "#040506", .8, .05), hoop=BNIK, hw=BNIK)), ("purple", "Purple haze", kit(drums.metal_kit, Coat("#4a1f86", "#0d0420", .7, .06)))],
 "jazz_kit": [("", "Champagne sparkle"), ("teal", "Teal sparkle", kit(drums.jazz_kit, Coat("#1b7f83", "#032022", .6, .12), speck=.85)), ("silver", "Silver sparkle", kit(drums.jazz_kit, Coat("#b9c0c8", "#2c3036", .6, .12), speck=.9)), ("burgundy", "Burgundy sparkle", kit(drums.jazz_kit, Coat("#7c1426", "#1a0207", .6, .12), speck=.8))], "extreme_kit": [("", "Matte black"), ("blood", "Blood red", kit(drums.extreme_kit, Coat("#7d0f12", "#170102", .5, .12))), ("green", "Toxic green", kit(drums.extreme_kit, Coat("#3f7d1c", "#0a1803", .5, .12)))],
 "p_bass": [("", "Three-tone sunburst"), ("red", "Candy red", body(guitars.p_bass, CAR, WHTG)), ("white", "Vintage white", body(guitars.p_bass, OLYM)), ("black", "Black", body(guitars.p_bass, JET, WHTG))], "j_bass": [("", "Ice blue"), ("surf", "Seafoam green", body(guitars.j_bass, SURF)), ("sunburst", "Two-tone sunburst", body(guitars.j_bass, SUN2, TORT)), ("gold", "Gold top", body(guitars.j_bass, GTOP))],
 "musicman": [("", "Vintage cream"), ("natural", "Natural ash", body(guitars.musicman, NAT)), ("blue", "Lake blue", body(guitars.musicman, LPB, WHTG))], "fretless": [("", "Walnut"), ("natural", "Natural ash", body(guitars.fretless, NAT)), ("black", "Black", body(guitars.fretless, JET))], "imperial6": [("", "Amber burl"), ("red", "Candy red", body(guitars.imperial6, CAR)), ("blue", "Lake blue", body(guitars.imperial6, LPB))],
 "violin_bass": [("", "Antique sunburst"), ("walnut", "Walnut", tinted(guitars.violin_bass, S.WALNUT)), ("red", "Cherry", tinted(guitars.violin_bass, S.RED))],
 "classical_guitar": [("", "Spruce top"), ("cedar", "Cedar top", lambda a: guitars.acoustic(a, guitars.CEDR)), ("black", "Flamenco black", lambda a: guitars.acoustic(a, ("#45474e", "#26282d", "#141519", "#08090a", "#020203")))], "guitar_arpeggios": [("", "Cedar cutaway"), ("sunburst", "Honey burst", lambda a: guitars.acoustic(a, ("#f3b54a", "#d98a2c", "#8f3f12", "#2d0f05", "#0d0402"), True, True)), ("blonde", "Blonde spruce", lambda a: guitars.acoustic(a, guitars.SPRU, True, True))],
 "concert_harp": [("", "Gilt and mahogany"), ("silver", "Silver leaf", mat(guitars, guitars.concert_harp, GOLD=SILV, LACQ=SILV)), ("walnut", "Gilt and walnut", tinted(guitars.concert_harp, S.WALNUT))], "celtic_harp": [("", "Cherry"), ("walnut", "Walnut", tinted(guitars.celtic_harp, S.WALNUT))],
 "marimba": [("", "Rosewood, gold tubes"), ("padauk", "Padauk, black tubes", barset(mallets.marimba, Coat("#c2502a", "#3a0f05", .5, .1), BNIK)), ("synthetic", "Dark synthetic, chrome", barset(mallets.marimba, Coat("#3a2622", "#0a0504", .6, .08), CHRM))], "vibraphone": [("", "Silver bars"), ("gold", "Gold bars", barset(mallets.vibraphone, LACQ, GOLD))], "celesta": [("", "Pale oak"), ("cherry", "Cherry", mat(mallets, mallets.celesta, BLOND=CHRY)), ("walnut", "Walnut", mat(mallets, mallets.celesta, BLOND=keys.WALN))], "tubular_bells": [("", "Brass"), ("chrome", "Chrome", mat(mallets, mallets.tubular_bells, LACQ=CHRM))],
 "bongos": [("", "Oak"), ("black", "Black lacquer", barrels(mallets.bongos, ONYX)), ("red", "Cherry red", barrels(mallets.bongos, Coat("#9c1f12", "#2a0402", .6, .07)))], "congas": [("", "Mahogany red"), ("natural", "Natural ash", barrels(mallets.congas, Coat("#c98f4c", "#472408", .5, .1))), ("black", "Black lacquer", barrels(mallets.congas, ONYX)), ("blue", "Havana blue", barrels(mallets.congas, Coat("#1c5f9c", "#041526", .6, .07)))],
}
V["pipe_organ"] = [("", "Oak and tin"), ("copper", "Oak and copper", None)]
def _cop(a): real = freereeds.pipe_organ; real.__defaults__; t = freereeds.TIN.__dict__.copy(); freereeds.TIN.__dict__.update(COPR.__dict__); real(a); freereeds.TIN.__dict__.clear(); freereeds.TIN.__dict__.update(t)
V["pipe_organ"][1] = ("copper", "Oak and copper", _cop)
GOLDS = dict(bb_trumpet="Gold lacquer", bb_flugelhorn="Gold lacquer", alto_trombone="Gold lacquer", tenor_trombone="Gold lacquer", tenor_bass_trombone="Gold lacquer", double_bass_trombone="Aged gold", french_horn_f="Gold lacquer", bass_tuba="Gold lacquer", contrabass_tuba="Gold lacquer", eb_flugelhorn="Rose brass", bass_trombone="Rose brass"); extra = dict(bb_trumpet=("silver", "black", "raw"), bb_flugelhorn=("copper", "raw"), alto_trombone=("silver", "raw"), tenor_trombone=("rose", "raw"), tenor_bass_trombone=("silver", "copper"), double_bass_trombone=("silver", "raw"), french_horn_f=("rose", "raw"), bass_tuba=("silver", "raw"), contrabass_tuba=("silver", "copper"), eb_flugelhorn=("silver", "gold"), bass_trombone=("gold", "black"), alto_sax=("silver", "black", "rose", "raw"), tenor_sax=("silver", "rose", "raw"), baritone_sax=("silver", "raw"), soprano_sax=("silver", "black"))
MET = dict(silver=("Silver plate", SILV), gold=("Gold lacquer", LACQ), rose=("Rose brass", ROSE), black=("Black nickel", BNIK), copper=("Copper", COPR), raw=("Raw brass, played in", RAWB, .55))
for i, own in {**GOLDS, "alto_sax": "Gold lacquer", "tenor_sax": "Vintage gold", "baritone_sax": "Gold lacquer", "soprano_sax": "Gold lacquer"}.items(): mod = reeds if "sax" in i else brass; V[i] = [("", own)] + [(k, MET[k][0], metal(mod, getattr(mod, i), MET[k][1]), *MET[k][2:]) for k in extra[i]]
for i, t in (("c_trumpet", "Silver plate"), ("piccolo_trumpet", "Silver, gold trim"), ("french_horn_bb", "Nickel silver"), ("euphonium", "Silver plate")): V[i] = [("", t)] + [(k, n, mat(brass, getattr(brass, i), SILV=m), *g) for k, n, m, *g in (("gold", "Gold lacquer", LACQ), ("tarnished", "Tarnished silver", TARN, .5))]


def build(out, want=()):
    os.makedirs(out + "/finishes", exist_ok=True); n = 0
    for i, L in V.items():
        if want and i not in want: continue
        for e in L[1:]: a = Art(); e[2](a); n += a.save(f"{out}/finishes/{i}.{e[0]}.svg")
    print(n // 1024, "KB")
def listing(): return {i: [dict(key=e[0], name=e[1], **({"grime": e[3]} if len(e) > 3 else {})) for e in L] for i, L in V.items()}
if __name__ == "__main__": build(sys.argv[1], sys.argv[2:])

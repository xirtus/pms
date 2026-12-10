"""Drum kits seen from the front row: shells, hoops, lugs, lathed bronze and chrome stands."""
from studio import *

BRZ = Metal("#120b05", "#35230e", "#70501f", "#a98240", "#d0ab66", "#ecd29a", "#fbf0cf", "#fffdf3", rough=.2)
DARKB = Metal("#0b0704", "#231709", "#4a3416", "#76572a", "#a07e46", "#c8a973", "#ead8ac", "#fffaea", rough=.24)
WOODH = Coat("#b8762f", "#3b1c08", .4)


class Finish:
    def __init__(s, mat, grain=None, gop=.5, speck=0, hoop=CHRM, kickhoop=None, front="black", hw=CHRM, inlay=None): s.mat, s.grain, s.gop, s.speck, s.hoop, s.kh, s.front, s.hw, s.inlay = mat, grain, gop, speck, hoop, kickhoop, front, hw, inlay


def sparkle(a): return "url(#%s)" % a.define('<filter id="@" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="9"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 .95  0 0 0 0 .8  9 0 0 0 -5.4"/></filter>')


def skin(a, F, d, box):
    a.group('clip-path="%s"' % a.clip(d)); x, y, w, h = box
    if F.grain: a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity="%s"/>' % (*map(f, box), a.grain(F.grain), f(F.gop)))
    if F.speck: a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity="%s"/>' % (*map(f, box), sparkle(a), f(F.speck)))
    a.end()


def band(x, y, rx, ry, h, n=40):
    lo = arc(x, y, rx, 0, 180, n, ry); return lo + [(u, v + h) for u, v in lo[::-1]]


def shell(a, F, x, y, rx, h, k=.30, lugs=8, head="#f3f1ea", depthlugs=True, wires=False):
    """One drum from slightly above."""
    ry = rx * k; a.ell(x + 4, y + h + ry * .6, rx * 1.15, ry * 1.1, "#000", opacity=.5, filter=a.blur(6)); d = P(band(x, y, rx, ry, h)); st = a.across(F.mat, (0, 1)); a.path(d, a.lin(x - rx, y, x + rx, y, st)); skin(a, F, d, (x - rx, y, 2 * rx, h + ry + 2))
    a.path(P([(x - rx * .62, y + ry * .7), (x - rx * .40, y + ry * .85), (x - rx * .40, y + h + ry * .8), (x - rx * .62, y + h + ry * .66)]), "#fff", opacity=.22, filter=a.blur(rx * .04))
    if F.inlay: a.path(P([(u, v + h * .44) for u, v in band(x, y, rx, ry, h * .12)]), F.inlay, opacity=.9)
    hh = max(4, h * .10)
    for yy in (y + h - hh * .5,): a.path(P(band(x, yy, rx * 1.03, ry * 1.03, hh)), a.lin(x - rx, y, x + rx, y, a.across(F.hoop, (0, 1)))); a.line(arc(x, yy, rx * 1.03, 0, 180, 40, ry * 1.03), "#fff", .7, .55)
    for i in range(lugs):
        t = math.pi * (i + .5) / lugs; px, py = x + rx * 1.0 * math.cos(t), y + ry * math.sin(t); w = max(1.6, rx * .062 * (.45 + .55 * math.sin(t))); m = h * .5 if h < rx * 1.0 else h * .28
        a.wire([(px, py), (px, py + h)], max(1, w * .42), F.hw)
        for q in ((m,) if h < rx * 1.0 else (m, h - m)): a.tube([(px, py + q - h * .10 - 3), (px, py + q + h * .10 + 3)], [w * .7, w, w, w * .7], F.hw, .4, step=2)
        a.dome(px, py + 1.4, w * .62, F.hw)
    if wires: [a.line([(x - rx * .22 + q * 3, y + h + ry * .98), (x + rx * .1 + q * 3, y + h + ry * .98)], "#cfd5db", .6, .7) for q in range(3)]
    a.path(P(band(x, y - hh * .62, rx * 1.035, ry * 1.035, hh)), a.lin(x - rx, y, x + rx, y, a.across(F.hoop, (0, 1)))); a.ell(x, y - hh * .62, rx * 1.035, ry * 1.035, a.lin(x - rx, y - ry, x + rx, y + ry, a.across(F.hoop, (0, 1))))
    a.ell(x, y - hh * .35, rx * .985, ry * .985, "#26282c"); hy = y - hh * .2; a.ell(x, hy, rx * .97, ry * .965, a.rad(x - rx * .25, hy - ry * .2, rx * 1.2, [(0, "#ffffff"), (.5, head), (.82, hexc(mix(head, "#8a8a88", .35))), (1, hexc(mix(head, "#4a4a4a", .6)))], tr="translate(0 %s) scale(1 %s)" % (f(hy * (1 - k)), f(k)))); a.ell(x + rx * .05, hy + ry * .1, rx * .6, ry * .6, "#b9b6ad", opacity=.16, filter=a.blur(4)); a.ell(x, hy, rx * .93, ry * .93, "none", stroke="#777", stroke_width=.5, opacity=.4); a.line(arc(x, y - hh * .62, rx * 1.035, 185, 300, 30, ry * 1.035), "#fff", 1.1, .9)


def kick(a, F, x, y, r, dep=(-.10, -.16), logo=None):
    bx, by = x + r * dep[0], y + r * dep[1]; a.ell(x, y + r * 1.02, r * 1.2, r * .13, "#000", opacity=.7, filter=a.blur(6)); t0 = math.atan2(dep[1], dep[0]); up = [(bx + r * math.cos(t), by + r * math.sin(t)) for t in np.linspace(t0 - math.pi / 2, t0 + math.pi / 2, 50)] + [(x + r * math.cos(t), y + r * math.sin(t)) for t in np.linspace(t0 + math.pi / 2, t0 - math.pi / 2, 50)]; d = P(up); a.path(d, a.lin(x - r, y - r, x + r, y, a.across(F.mat, (0, 1)))); skin(a, F, d, (x - 1.3 * r, y - 1.3 * r, 2.6 * r, 1.6 * r))
    kh = F.kh or F.mat
    for i in range(8): t = math.radians(22.5 + 45 * i); px, py = x + r * 1.0 * math.cos(t), y + r * 1.0 * math.sin(t); a.wire([(px, py), (px + r * dep[0] * .9, py + r * dep[1] * .9)], 1.6, F.hw) if math.sin(t) < .3 else None
    n = 40; R0, R1 = r * .93, r * 1.045
    for i in range(n): t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1.08) / n; tm = (t0 + t1) / 2; nn = np.array([[math.cos(tm) * .5, -math.sin(tm) * .5, .85]]); a.path(P([(x + R0 * math.cos(t0), y + R0 * math.sin(t0)), (x + R1 * math.cos(t0), y + R1 * math.sin(t0)), (x + R1 * math.cos(t1), y + R1 * math.sin(t1)), (x + R0 * math.cos(t1), y + R0 * math.sin(t1))]), hexc(kh.shade(nn)[0]))
    a.ell(x, y, R1, R1, "none", stroke="#fff", stroke_width=.7, opacity=.4); a.ell(x, y, R0, R0, "none", stroke="#000", stroke_width=2, opacity=.7)
    hd = {"black": ("#2b2e34", "#16181c", "#08090b"), "white": ("#f4f0e4", "#dcd6c6", "#9c9686"), "smoke": ("#5b6068", "#34383e", "#17191c")}[F.front]; a.ell(x, y, R0, R0, a.rad(x - r * .3, y - r * .4, r * 1.5, [(0, hd[0]), (.5, hd[1]), (1, hd[2])])); [a.ell(x, y, r * q, r * q, "none", stroke="#fff" if F.front != "white" else "#000", stroke_width=.6, opacity=.10) for q in (.86, .62)]
    a.group('clip-path="%s"' % a.clip("M%s %sa%s %s 0 1 0 %s 0a%s %s 0 1 0 %s 0Z" % tuple(map(f, (x - R0, y, R0, R0, 2 * R0, R0, R0, -2 * R0))))); a.path(P(bez((x - r, y - r * .1), (x - r * .7, y - r * .9), (x + r * .1, y - r), (x + r * .5, y - r * .9), (x, y - r * .75), (x - r * .5, y - r * .5), (x - r, y - r * .1))), "#fff", opacity=.16 if F.front != "white" else .4, filter=a.blur(r * .05)); a.end()
    if F.front != "white": a.ell(x + r * .42, y + r * .42, r * .17, r * .17, "#050506"); a.ell(x + r * .42, y + r * .42, r * .18, r * .18, "none", stroke="#9aa1a9", stroke_width=1.4)
    for i in range(8): t = math.radians(22.5 + 45 * i); px, py = x + r * 1.0 * math.cos(t), y + r * 1.0 * math.sin(t); qx, qy = x + r * .90 * math.cos(t), y + r * .90 * math.sin(t); a.tube([(qx, qy), (px + (px - qx) * .45, py + (py - qy) * .45)], [r * .022, r * .042, r * .05], F.hw, .5, step=1.4); a.dome(px, py, r * .028, F.hw)
    for s in (-1, 1): a.tube([(x + s * r * .86, y + r * .40), (x + s * r * 1.22, y + r * 1.04)], [2.6, 2.2], F.hw, .5, step=6); a.ball(x + s * r * 1.22, y + r * 1.04, 3, RUBR)


def cymbal(a, x, y, rx, k=.30, tilt=0, mat=BRZ, china=False, rivets=0, holes=0, seed=1):
    """Spun bronze: lathe grooves, hammer marks, and the two fans of light every cymbal throws."""
    ry = rx * k; a.ell(x + 3, y + ry * .55, rx, ry, "#000", tilt, opacity=.35, filter=a.blur(5)); a.group('transform="rotate(%s %s %s)"' % (f(tilt), f(x), f(y))); sh = lambda nx, ny, nz: hexc(mat.shade(np.array([[nx, ny, nz]]))[0]); mid, lo, hi = mat.ramp(np.array([.42])), mat.ramp(np.array([.20])), mat.ramp(np.array([.78])); mid, lo, hi = (hexc(v[0]) for v in (mid, lo, hi))
    a.ell(x, y + 1.5, rx, ry, lo); a.ell(x, y, rx, ry, a.rad(x, y, rx, [(0, mid), (.35, lo), (.62, mid), (.9, mid), (1, hi)], tr="translate(0 %s) scale(1 %s)" % (f(y * (1 - k)), f(k)))); a.group('clip-path="%s"' % a.clip("M%s %sa%s %s 0 1 0 %s 0a%s %s 0 1 0 %s 0Z" % tuple(map(f, (x - rx, y, rx, ry, 2 * rx, rx, ry, -2 * rx)))))
    for ang, w, o, c in ((-118, 16, .95, "#fffaf0"), (-118, 34, .42, hi), (62, 18, .85, "#fff6dc"), (62, 40, .36, hi), (-28, 26, .42, "#1c1005"), (152, 26, .42, "#1c1005"), (-75, 5, .4, "#fff"), (28, 4, .3, "#fff")): t0, t1 = math.radians(ang - w / 2), math.radians(ang + w / 2); R = rx * 1.3; a.path(P([(x, y), (x + R * math.cos(t0), y + R * math.sin(t0) * k), (x + R * math.cos(t1), y + R * math.sin(t1) * k)]), c, opacity=o, filter=a.blur(rx * .035))
    for q in np.linspace(.26, .985, max(9, int(rx / 3.6))): a.ell(x, y, rx * q, ry * q, "none", stroke="#1a0f04", stroke_width=.5, opacity=.34); a.ell(x, y + .6, rx * q, ry * q, "none", stroke="#fff3cf", stroke_width=.35, opacity=.4)
    rg = np.random.default_rng(seed)
    for _ in range(int(rx * .7)): q, t = math.sqrt(rg.uniform(.1, .92)), rg.uniform(0, 6.28); a.ell(x + rx * q * math.cos(t), y + ry * q * math.sin(t), rx * .028, ry * .032, "#000" if rg.random() < .5 else "#fff", opacity=.10)
    a.end()
    if china: a.ell(x, y, rx * .80, ry * .80, "none", stroke="#1b0f04", stroke_width=2.2, opacity=.6); a.ell(x, y - 1, rx * .80, ry * .80, "none", stroke="#fff0c4", stroke_width=.9, opacity=.7)
    for i in range(rivets): t = .5 + i * .35; a.dome(x + rx * .86 * math.cos(t), y + ry * .86 * math.sin(t), 1.3, CHRM)
    for i in range(holes): t = 2 * math.pi * i / holes; a.ell(x + rx * .60 * math.cos(t), y + ry * .60 * math.sin(t), rx * .085, ry * .085, "#06070a"); a.ell(x + rx * .60 * math.cos(t), y + ry * .60 * math.sin(t) + .7, rx * .085, ry * .085, "none", stroke="#ffe9b8", stroke_width=.6, opacity=.6)
    a.ell(x, y, rx, ry, "none", stroke="#fff4d4", stroke_width=.8, opacity=.75); br = rx * .18; a.ell(x, y - br * .1, br * 1.1, br * k * 1.35, "#000", opacity=.35, filter=a.blur(1.6)); a.path(P(bez((x - br, y), (x - br * .9, y - br * .62), (x + br * .9, y - br * .62), (x + br, y), (x + br * .6, y + br * k * 1.1), (x - br * .6, y + br * k * 1.1), (x - br, y))), a.rad(x - br * .3, y - br * .4, br * 1.4, [(0, "#fffbe9"), (.3, hi), (.7, mid), (1, lo)]))
    a.tube([(x, y - br * .40), (x, y - br * .40 - 9)], 1.5, CHRM, step=3); a.ell(x, y - br * .44, 4, 1.8, "#7a1f1c"); a.dome(x, y - br * .44 - 6, 2.6, CHRM); a.end()


def stand(a, x, y, gx, gy, hw=CHRM, boom=None, spread=26, w=2.2):
    """Tripod; boom = height at which the arm turns towards the cymbal."""
    if boom: a.tube([(x, y), (gx, boom)], w * .72, hw, .3, step=20); a.dome(gx, boom, w * 1.9, hw); top = boom
    else: top = y
    a.tube([(gx, top), (gx, gy - 34)], w, hw, .4, step=20); a.ring(gx, (top + gy) / 2, 90, w * 1.8, 5, hw); a.dome(gx + w * 2.6, (top + gy) / 2, w * 1.2, hw); a.tube([(gx, gy - 36), (gx, gy - 12)], w * 1.35, hw, step=9)
    for s in (-1, .15, 1): e = (gx + spread * s, gy + (4 if s == .15 else 0)); a.tube([(gx, gy - 32), e], w * .72, hw, .4, step=20); a.tube([(gx, gy - 13), ((gx + e[0]) / 2, (gy - 32 + e[1]) / 2)], w * .45, hw, step=20); a.ball(e[0], e[1], 2.6, RUBR)


def legs(a, x, y, rx, h, hw):
    for t in (200, 340, 90): c, s = math.cos(math.radians(t)), math.sin(math.radians(t)); px, py = x + rx * 1.05 * c, y + h * .55 + rx * .3 * s; a.tube([(px, py), (px + 2 * c, py + h * .45 + 16), (px + 8 * c, py + h * .45 + 22)], 1.8, hw, .4, step=8); a.ball(px + 8 * c, py + h * .45 + 22, 2.8, RUBR); a.dome(px, py + 8, 3.4, hw)


def kit(a, F, kicks, toms, floors, snare, hats, crash, ride, extra=(), cym=BRZ, china=None):
    """Back to front: cymbals on their stands, toms, kick, then snare and floor toms."""
    A = {}; a.ground(400, 300, 350, 14, .8)
    for (x, y, rx, tl, gx, gy, *o) in extra: stand(a, x, y, gx, gy, F.hw, boom=y + 46); cymbal(a, x, y, rx, .27, tl, o[1] if len(o) > 1 else cym, china="c" in (o[0] if o else ""), holes=7 if "h" in (o[0] if o else "") else 0, seed=int(x))
    for nme, q in (("crash", crash), ("ride", ride)): x, y, rx, tl, gx, gy = q; stand(a, x, y, gx, gy, F.hw, boom=y + (52 if nme == "crash" else 40)); A[nme] = [x, y, rx, round(rx * .3, 1)]
    x, y, rx, gy = hats; stand(a, x, y, x, gy, F.hw, spread=24); A["hihat"] = [x, y - 4, rx, round(rx * .26, 1)]
    for nme, (x, y, rx, h) in zip(("tom1", "tom2", "tom3"), toms): A[nme] = [x, y, rx, round(rx * .3, 1)]
    mx = sum(t[0] for t in toms) / len(toms)
    for x, y, rx, h in toms: a.tube([(x + (mx - x) * .35, y + h * .5), (mx + (x - mx) * .2, y + h + 30)], 2.4, F.hw, .4, step=12)
    for t in toms: shell(a, F, *t, lugs=6)
    for i, (x, y, r) in enumerate(kicks): kick(a, F, x, y, r, ((-.06 if x < 390 else .06) if len(kicks) > 1 else -.05, -.2))
    A["kick"] = [kicks[0][0], kicks[0][1], round(kicks[0][2] * .9, 1), round(kicks[0][2] * .9, 1)]
    for i, (x, y, rx, h) in enumerate(floors): legs(a, x, y, rx, h, F.hw); shell(a, F, x, y, rx, h, lugs=6); A["floortom" if i == 0 else "floortom2"] = [x, y, rx, round(rx * .3, 1)]
    x, y, rx, h = snare; stand(a, x, y + h, x, 296, F.hw, spread=24, w=2.4); a.tube([(x - rx * .9, y + h + 4), (x, y + h + 16), (x + rx * .9, y + h + 4)], 2, F.hw, step=8); shell(a, F, x, y, rx, h, lugs=7, wires=True); A["snare"] = [x, y, rx, round(rx * .3, 1)]
    x, y, rx, gy = hats; cymbal(a, x, y + 4, rx, .26, 0, cym, seed=5); cymbal(a, x, y - 3, rx, .26, -2, cym, seed=6); cymbal(a, *crash[:3], .29, crash[3], cym, seed=2); cymbal(a, *ride[:3], .30, ride[3], cym, rivets=8 if F.front == "white" else 0, seed=3)
    a.anchor.update(pieces={k: [round(float(q), 1) for q in v] for k, v in A.items()})


def studio_kit(a): kit(a, Finish(Coat("#d59a52", "#5a3210", .46, .12), "flame", .42, kickhoop=WOODH, front="black"), [(400, 212, 76)], [(350, 92, 41, 40), (446, 92, 43, 42)], [(268, 186, 52, 66)], (530, 178, 45, 26), (612, 138, 46, 292), (292, 52, 60, -9, 222, 290), (170, 108, 74, -12, 138, 292), [(514, 48, 56, 9, 576, 288)])
def rock_kit(a): kit(a, Finish(Coat("#a3141b", "#2c0306", .62, .08), "flame", .5, front="black"), [(400, 204, 86)], [(348, 78, 45, 46), (452, 78, 47, 48)], [(270, 178, 54, 72), (166, 186, 56, 78)], (540, 180, 46, 30), (632, 132, 48, 292), (282, 44, 62, -9, 222, 284), (126, 96, 74, -14, 92, 292), [(526, 44, 62, 10, 590, 284), (694, 92, 46, 14, 716, 290)])
def metal_kit(a): kit(a, Finish(Coat("#aeb6c0", "#20242a", .75, .06), None, 0, front="smoke"), [(336, 214, 74), (484, 214, 74)], [(322, 92, 36, 36), (404, 86, 38, 38), (488, 92, 40, 40)], [(214, 186, 52, 70)], (590, 188, 44, 24), (668, 140, 45, 292), (272, 48, 56, -9, 196, 286), (136, 104, 70, -14, 100, 292), [(540, 46, 56, 10, 612, 286), (716, 76, 54, 16, 742, 290, "c"), (404, 34, 30, 0, 404, 200)])
def jazz_kit(a): kit(a, Finish(Coat("#c9a44e", "#4a330c", .6, .12), None, 0, speck=.85, kickhoop=Coat("#26262b", "#050506", .5), front="white"), [(404, 226, 60)], [(392, 106, 38, 34)], [(284, 188, 46, 60)], (524, 186, 43, 22), (610, 146, 44, 292), (516, 76, 58, 10, 574, 290), (268, 88, 72, -10, 196, 292), cym=DARKB)
def extreme_kit(a): kit(a, Finish(Coat("#2a2c31", "#060608", .22, .5), None, 0, front="black", hoop=EBON, hw=Metal("#050506", "#141518", "#24262b", "#3b3e45", "#5b5f68", "#8b9099", "#c9ccd2", "#f4f5f7"), inlay="#e0641c", kickhoop=Coat("#d95a16", "#4a1704", .4)), [(336, 214, 76), (486, 214, 76)], [(310, 92, 35, 36), (392, 84, 37, 38), (476, 88, 39, 40)], [(212, 186, 52, 70), (116, 194, 50, 72)], (594, 190, 44, 26), (674, 142, 45, 292), (254, 46, 56, -10, 184, 286), (82, 104, 62, -14, 50, 292), [(536, 44, 56, 10, 612, 286), (720, 72, 52, 16, 744, 290, "c", DARKB), (404, 36, 34, 4, 404, 200, "h"), (632, 66, 36, 8, 648, 286, "h", DARKB)], cym=DARKB)


ALL = dict(studio_kit=studio_kit, rock_kit=rock_kit, metal_kit=metal_kit, jazz_kit=jazz_kit, extreme_kit=extreme_kit)

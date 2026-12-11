"""Didgeridoos: termite-hollowed yidaki, flared mago, black lacquered acid didge."""
import math
from studio import *

EUC = Coat("#c27a3c", "#3b1a08", .32, .18); MAGO = Coat("#8c3418", "#250703", .45, .12); LAQ = Coat("#1b1d24", "#020203", .85, .05)
WAX = Coat("#3a2412", "#0a0503", .55, .1)


def log(a, x0, x1, cy, r0, r1, mat, grain="walnut", gop=.6, flare=0.0, bend=6.0, seed=3, knots=True, bands=()):
    rnd = __import__("random").Random(seed); bumps = [(rnd.uniform(.02, .07), rnd.uniform(2, 9), rnd.uniform(0, 6.3)) for _ in range(5)]
    def R(u): return (r0 + (r1 - r0) * u ** 1.5) * (1 + sum(b * math.sin(2 * math.pi * k * u + p) for b, k, p in bumps) * .35) * (1 + flare * max(0, (u - .72) / .28) ** 2.4)
    def Y(u): return cy - bend * math.sin(math.pi * u) + 3 * math.sin(5 * u)
    n = 90; us = [i / n for i in range(n + 1)]; X = lambda u: x0 + (x1 - x0) * u
    top = [(X(u), Y(u) - R(u)) for u in us]; bot = [(X(u), Y(u) + R(u)) for u in us]
    a.ground((x0 + x1) / 2, cy + r1 + 16, (x1 - x0) * .55, 12, .8)
    d = P(top + bot[::-1])
    st = a.across(mat, (1, 0))
    for i in range(n):  # shaded in short lengths so the light follows the swelling log
        u, v = us[i], us[i + 1]; q = [(X(u) - .6, Y(u) - R(u)), (X(v) + .6, Y(v) - R(v)), (X(v) + .6, Y(v) + R(v)), (X(u) - .6, Y(u) + R(u))]
        a.path(P(q), a.lin(X(u), Y(u) - R(u), X(u), Y(u) + R(u), st))
    a.group('clip-path="%s"' % a.clip(d))
    a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity="%s"/>' % (f(x0 - 10), f(cy - r1 * 2.5), f(x1 - x0 + 20), f(r1 * 5), a.grain(grain), f(gop)))
    if knots:
        for _ in range(6):
            u = rnd.uniform(.12, .9); y = Y(u) + R(u) * rnd.uniform(-.55, .45); w = rnd.uniform(5, 11)
            a.ell(X(u), y, w, w * .45, "#1a0b04", opacity=.55, filter=a.blur(1.2)); a.ell(X(u) + .8, y - .6, w * .55, w * .22, "#5a2e12", opacity=.6)
        for _ in range(3):
            u = rnd.uniform(.2, .85); L = rnd.uniform(.04, .1); pts = [(X(u + L * t), Y(u + L * t) + R(u) * (.1 + .2 * t) + rnd.uniform(-1, 1)) for t in [k / 8 for k in range(9)]]
            a.line(pts, "#140802", 1.2, .7); a.line([(x, y + 1) for x, y in pts], "#e9b07a", .6, .35)
    for u0, u1, col in bands:
        q = [(X(u), Y(u) - R(u) - 1) for u in us if u0 <= u <= u1] + [(X(u), Y(u) + R(u) + 1) for u in us if u0 <= u <= u1][::-1]; a.path(P(q), col, opacity=.9)
    hl = [(X(u), Y(u) - R(u) * .55) for u in us[2:-2]]; a.line(hl, "#fff", 5, .16, filter=a.blur(3)); a.line(hl, "#fff", 1.4, .22, filter=a.blur(.8))
    a.path(d, a.lina(0, cy - r1 * 2, 0, cy + r1 * 2, [(0, "#000", 0), (.62, "#000", 0), (1, "#000", .45)]))
    a.end()
    a.path(d, stroke="#000", stroke_width=1.2, opacity=.5)
    # bell: open end with the dark bore inside
    rb, yb = R(1), Y(1); a.ell(x1, yb, rb * .34, rb, a.lin(x1, yb - rb, x1, yb + rb, st)); a.ell(x1 + 1, yb, rb * .27, rb * .84, a.rad(x1 + 1, yb, rb, [(0, "#000"), (.7, "#0b0503"), (1, "#2c160a")]))
    a.line(arc(x1, yb, rb * .34, 270, 400, 24, rb), "#fff", 1.2, .55)
    # beeswax mouthpiece
    rm, ym = R(0), Y(0); a.ell(x0 - 2, ym, rm * .42, rm * 1.1, a.lin(x0, ym - rm, x0, ym + rm, a.across(WAX, (1, 0)))); a.ell(x0 - 4, ym, rm * .3, rm * .9, a.rad(x0 - 4, ym, rm * 1.1, [(0, "#2b1a0e"), (.55, "#5a3a1c"), (.8, "#7a5326"), (1, "#3a2412")])); a.ell(x0 - 4, ym, rm * .14, rm * .45, "#050302")
    a.line(arc(x0 - 4, ym, rm * .3, 110, 250, 16, rm * .9), "#f3d39c", 1, .55)
    a.anchor.update(mouth_x=round(x0 - 4, 1), mouth_y=round(ym, 1), bell_x=round(x1, 1), bell_y=round(yb, 1), bell_r=round(rb, 1), bell_dir=[1, 0], mid=[round(X(.5), 1), round(Y(.5), 1)], body=[round(x0, 1), round(x1, 1)])


def didgeridoo(a): log(a, 62, 748, 156, 22, 40, EUC, "walnut", .65, flare=.18, seed=5)
def mago_didgeridoo(a): log(a, 140, 700, 152, 22, 34, MAGO, "flame", .45, flare=1.15, bend=3, seed=9, bands=((.04, .07, "#f0c27a"), (.09, .11, "#2a1208")))
def acid_didgeridoo(a): log(a, 70, 742, 156, 21, 38, LAQ, "walnut", .1, flare=.35, bend=2, seed=2, knots=False, bands=((.03, .05, "#39ff88"), (.95, .97, "#39ff88")))

ALL = dict(didgeridoo=didgeridoo, mago_didgeridoo=mago_didgeridoo, acid_didgeridoo=acid_didgeridoo)

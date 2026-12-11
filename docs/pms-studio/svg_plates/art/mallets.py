"""Tuned bars, bells and hand drums."""
from keys import *
from drums import Finish, band, stand, BRZ

ROSE_B = Coat("#8c3a1e", "#260805", .5, .1); ALU = Metal("#15171a", "#3c4147", "#737a81", "#a6adb3", "#cfd4d8", "#e8ebed", "#fafbfb", "#ffffff", rough=.2)
BLOND = Coat("#c9975a", "#50300f", .34, .14); BLOND.grain, BLOND.grainop = "walnut", .4
SH = (1, 3, 6, 8, 10)


def bars(a, lo, hi, mat, res, wide, L0, L1, scale, cxy, frame, rail, motor=False, pitch=27):
    """Marimba or vibraphone: naturals in front, accidentals behind and above, tubes hanging below."""
    nat = [m for m in range(lo, hi + 1) if m % 12 not in SH]; N = len(nat); W = N * wide; c = Cam(a, -13, pitch, scale, *cxy, at=(W / 2, 62, 20), dist=900); floor(c, [(-8, -10), (W + 8, -10), (W + 4, 56), (4, 56)], .75, 10)
    X = {m: (i + .5) * wide for i, m in enumerate(nat)}; acc = [m for m in range(lo + 1, hi) if m % 12 in SH]; X.update({m: (X[m - 1] + X[m + 1]) / 2 for m in acc}); u = lambda x: x / W; Ln = lambda x: L0 + (L1 - L0) * u(x) ** .8; R = lambda x: 44 - 30 * u(x) ** .7
    for x, t in ((1, 34), (W - 1, 24)):  # back legs
        a.tube(c([(x, 72, 22 + t * .7), (x, 5, 22 + t * .7)]), 2.1 * c.k, frame, .5, step=14); a.ball(*c([(x, 3, 22 + t * .7)])[0], 2.6 * c.k, RUBR)
    a.tube(c([(1, 18, 34), (W - 1, 18, 34)]), 1.5 * c.k, frame, .4, step=20)
    def tubes(ms, z, top):
        if res is None: return
        [(a.tube(c([(X[m], top, z), (X[m], top - R(X[m]) * (1.0 if m in nat else .92), z)]), wide * .36 * c.k, res, .6, step=24), a.ell(*c([(X[m], top - R(X[m]) * (1.0 if m in nat else .92), z)])[0], wide * .36 * c.k, wide * .12 * c.k, "#000", opacity=.55)) for m in ms]
    tubes(acc, 33, 69); c.box(0, W, 70, 73, 43, 45, rail, .3, "lft"); c.box(0, W, 70, 73, 23, 25, rail, .3, "lft")
    def bar(m, z0, z1, y):
        x, w = X[m], wide * .44; q = c([(x - w, y, z0), (x + w, y, z0), (x + w, y, z1), (x - w, y, z1)]); a.path(P([(p[0] + 3, p[1] + 7) for p in q]), "#000", opacity=.45, filter=a.blur(1.6)); c.box(x - w, x + w, y - 2.2, y, z0, z1, mat, .3, "lft")
        n = (0, 1, 0); t = np.linspace(0, 1, 9); cr = c.light(mat, (0, 1, 0), [(x, y, z0 + (z1 - z0) * k) for k in t]); a.path(P(q), a.lin(*c([(x - w, y, z0)])[0], *c([(x + w, y, z0)])[0], [(0, mix(cr[4], "#000", .42)), (.16, mix(cr[4], "#fff", .42)), (.34, mix(cr[4], "#fff", .1)), (.75, mix(cr[4], "#000", .18)), (1, mix(cr[4], "#000", .55))]))
        if isinstance(mat, Coat): a.group('clip-path="%s"' % a.clip(P(q))); xs, ys = [p[0] for p in q], [p[1] for p in q]; a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".55"/>' % (f(min(xs)), f(min(ys)), f(max(xs) - min(xs)), f(max(ys) - min(ys)), a.grain("flame"))); a.end()
        g = c([(x - w * .7, y, z0 + (z1 - z0) * .42), (x + w * .7, y, z0 + (z1 - z0) * .42), (x + w * .7, y, z0 + (z1 - z0) * .6), (x - w * .7, y, z0 + (z1 - z0) * .6)]); a.path(P(g), "#fff", opacity=.24 if isinstance(mat, Coat) else .4, filter=a.blur(1.8))
        for k in (.17, .83): p = c([(x, y, z0 + (z1 - z0) * k)])[0]; a.ell(*p, wide * .13 * c.k, wide * .085 * c.k, "#0a0605"); a.line([(p[0] - wide * .5 * c.k, p[1] + .6), (p[0] - wide * .13 * c.k, p[1])], "#e9e1cf", .9, .8)
    for m in reversed(acc): bar(m, 23, 23 + Ln(X[m]) * .86, 77)
    tubes(nat, 4, 66); ln = c([(0, 60, -3), (W, 60, -3)])
    for z in (-6, 15): c.box(0, W, 66, 69, z, z + 2, rail, .35, "lft")
    if motor: c.box(W - 2, W + 11, 56, 70, 6, 20, Coat("#2a2d33", "#08090b", .5), .4, "lft"); p = c([(W + 4, 63, 5.5)])[0]; a.dome(*p, 9, CHRM); a.dome(*p, 5, BLACK); a.tube(c([(1, 66.5, 4), (W, 66.5, 4)]), .9 * c.k, CHRM, .3, step=30)
    for m in reversed(nat): bar(m, 12 - Ln(X[m]) * .62, 12 + Ln(X[m]) * .38, 71)
    for x, zf in ((1, 12 - L0 * .55), (W - 1, 12 - L1 * .7)):
        c.box(x - 2.6, x + 2.6, 60, 74, zf, 44, rail, .35, "lft"); a.tube(c([(x, 62, zf + 3), (x, 5, zf + 3)]), 2.3 * c.k, frame, .6, step=14); a.ball(*c([(x, 3, zf + 3)])[0], 2.8 * c.k, RUBR); a.ring(*c([(x, 34, zf + 3)])[0], 90, 3 * c.k, 5, CHRM)
    if motor:
        c.box(W * .38, W * .62, 4, 7, -20, -8, STEEL, .5, "lft"); a.tube(c([(W * .5, 8, -8), (W * .5, 62, 6)]), .9 * c.k, CHRM, .3, step=20); a.tube(c([(1, 14, -2), (W - 1, 14, 4)]), 1.4 * c.k, frame, .4, step=20)
    k = lambda m, z, y: [round(v, 1) for v in c([(X[m], y, z)])[0]]; a.anchor.update(bars=[[m, *k(m, 12 - Ln(X[m]) * .12, 71)] if m in nat else [m, *k(m, 23 + Ln(X[m]) * .43, 77)] for m in range(lo, hi + 1)], bar_w=round(wide * c.k * .44, 1), bar_h=round(abs(k(nat[0], 12 - L0 * .62, 71)[1] - k(nat[0], 12 + L0 * .38, 71)[1]) / 2, 1), bar_h1=round(abs(k(nat[0], 12 - L1 * .62, 71)[1] - k(nat[0], 12 + L1 * .38, 71)[1]) / 2, 1), resonator=k(nat[2], 4, 42), motor=[round(v, 1) for v in c([(W + 4, 63, 5.5)])[0]])


def marimba(a): bars(a, 45, 96, ROSE_B, GOLD, 7.4, 48, 20, 2.3, (398, 130), BLACK, EBON)
def vibraphone(a): bars(a, 53, 89, ALU, CHRM, 8.2, 38, 18, 2.42, (392, 126), CHRM, BLACK, motor=True)


def celesta(a):
    W, D, H = 112, 46, 104; c = Cam(a, -24, 15, 2.15, 398, 158, at=(W / 2, H * .5, D * .4), dist=860); floor(c, [(-12, -30), (W + 8, -30), (W + 16, D + 6), (-2, D + 10)], .8, 9); M = BLOND
    c.box(0, W, 4, 60, 8, D, M, .25, "lft"); c.box(-2, W + 2, 0, 6, 4, D, M, .35, "lft")
    for x0, x1 in ((6, W / 2 - 3), (W / 2 + 3, W - 6)): r = c([(x0, 14, 7.8), (x1, 14, 7.8), (x1, 54, 7.8), (x0, 54, 7.8)]); a.path(P(r), "#3a1f08", opacity=.28); a.path(P(r), stroke="#3a1f08", stroke_width=1.8, opacity=.8); a.path(P([(u + .8, v + 1.2) for u, v in r]), stroke="#ffe3ae", stroke_width=.8, opacity=.8)
    a.tube(c([(W * .56, 5, 6), (W * .56, 4, -8)]), [2.4 * c.k, 3.4 * c.k], LACQ, .6, step=2)
    for x in (3, W - 3): a.tube(c([(x, 4, -10), (x, 60, -10)]), [7, 6, 5, 5.4, 6, 6.4, 6.8, 6, 7.4], M, .5, step=1.8); c.box(x - 3.6, x + 3.6, 0, 4, -14, 8, M, .35, "lft")
    c.box(-1, W + 1, 59, 64, -15, D, M, .4, "lft"); manual(c, 6, W - 6, -12, 8, 67, 29, first=5)
    for x0, x1 in ((-1, 6), (W - 6, W + 1)): c.box(x0, x1, 64, 72, -15, 10, M, .4, "lft")
    c.box(0, W, 64, H - 4, 10, D, M, .25, "lft"); c.box(5, W - 5, 68, 70, 8.8, 10, Coat("#7a1b1f", "#2a0608", .04, .8), 0, "ft")
    g = c([(x, y, 9.8) for x, y in rounded([(10, 76), (W - 10, 76), (W - 10, 96), (10, 96)], 4)]); a.path(P(g), "#1b0f07"); a.group('clip-path="%s"' % a.clip(P(g)))
    for k in range(48): x = 12 + k * (W - 24) / 47; a.tube(c([(x, 74, 12), (x, 92 - k * .24, 12)]), .72 * c.k, ALU, step=40)
    for k in range(13): x = 10 + k * (W - 20) / 12; s = smooth([(x - 4, 76, 0)[:2], (x, 86)[:2], (x + 4, 96)[:2]], 6); a.line(c([(u, v, 9.6) for u, v in s]), "#b58345", 2.2, .95); a.line(c([(2 * x - u, v, 9.6) for u, v in s]), "#8a5c28", 2.2, .95)
    a.end(); a.path(P(g), stroke="#3a1f08", stroke_width=2); a.path(P([(u + .7, v + 1.1) for u, v in g]), stroke="#ffe3ae", stroke_width=.9, opacity=.8); c.box(-2, W + 2, H - 4, H, 7, D + 1, M, .5, "lft")
    ends(a, c, 6, W - 6, -7, 67, (W / 2, 86, 10))


def tubular_bells(a):
    """Eighteen brass chimes on a chrome frame, accidentals hung behind."""
    x0, x1, top, bot = 262, 540, 26, 292; a.ground(400, 300, 190, 10, .8)
    for x in (x0 - 4, x1 + 16): a.tube([(x + 10, top + 4), (x + 10, bot - 14)], 4, CHRM, .4, step=40)
    a.tube([(x0 + 2, top - 4), (x1 + 30, top - 4)], 4.4, CHRM, .4, step=60); nat = [m for m in range(60, 80) if m % 12 not in SH]; acc = [m for m in range(60, 80) if m % 12 in SH]; dx = (x1 - x0 - 26) / (len(nat) - 1); X = {m: x0 + 13 + i * dx for i, m in enumerate(nat)}; X.update({m: (X[m - 1] + X.get(m + 1, X[m - 1] + dx)) / 2 + 5 for m in acc}); L = lambda m: 222 - (m - 60) * 4.6; out = {}
    def chime(m, y, r): x = X[m]; l = L(m); a.line([(x - 2, y - 13), (x - 2, y + 4)], "#d9c9a0", 1, .8); a.line([(x + 2, y - 13), (x + 2, y + 4)], "#d9c9a0", 1, .8); a.tube([(x, y), (x, y + l)], r, LACQ, .7, step=80); a.ell(x, y + l, r * .98, r * .3, "#080502"); a.line(arc(x, y + l, r * .98, 0, 180, 12, r * .3), "#f2d692", .8, .9); a.tube([(x, y - 3), (x, y + 7)], [r * .8, r * 1.18, r * 1.18, r * 1.12], LACQ, step=1.5); a.ell(x, y - 3, r * .8, r * .25, "#fbe9b8"); out[m] = [m, round(x, 1), round(y, 1), round(y + l, 1)]
    [chime(m, top + 10, 4.3) for m in acc]; a.path(P([(x0, top + 14), (x1 + 20, top + 14), (x1 + 20, top + 120), (x0, top + 120)]), "#05070b", opacity=.2, filter=a.blur(8))
    a.tube([(x0 - 8, top + 8), (x1 + 22, top + 8)], 5.2, CHRM, .7, step=60); [chime(m, top + 22, 5.4) for m in nat]
    a.slab([(x0 - 2, top + 46), (x1 + 16, top + 46), (x1 + 16, top + 54), (x0 - 2, top + 54)], Coat("#7d1c20", "#26060a", .08, .7)); a.line([(x0 - 2, top + 46), (x1 + 16, top + 46)], "#e6a0a0", .7, .5)
    for x in (x0 - 8, x1 + 22):
        a.tube([(x, top + 4), (x, bot - 8)], 5, CHRM, .7, step=40); a.ball(x, top + 2, 6.4, CHRM); a.ring(x, top + 50, 90, 7, 12, CHRM); a.ring(x, 206, 90, 7, 9, CHRM); a.tube([(x - 26, bot - 2), (x - 12, bot - 10), (x + 12, bot - 10), (x + 26, bot - 2)], 4.4, CHRM, .6, step=6)
        for s in (-1, 1): a.ell(x + 26 * s, bot + 6, 6, 6, "#0a0a0c"); a.dome(x + 26 * s, bot + 5.4, 3.4, STEEL)
    a.tube([(x0 - 8, bot - 14), (x1 + 22, bot - 14)], 3.6, CHRM, .6, step=60); a.tube([(400, bot - 14), (400, bot + 2)], 2.6, CHRM, .3, step=8); a.slab([(384, bot), (416, bot), (420, bot + 9), (380, bot + 9)], STEEL)
    a.anchor.update(chimes=[out[m] for m in sorted(out)], damper=[round((x0 + x1) / 2), top + 50], hammer=[x1 + 70, 120])


def barrel(a, x, y, rx, h, belly, foot, mat, grain, hoopw=1.06, lugs=6, head="#e8d2a6", k=.30, staves=11, bands=()):
    """One stave-built hand drum: bellied shell, rim with tuning hooks, skin head."""
    ry = rx * k; prof = smooth([(0, 1.0), (.18, (1 + belly) / 2 + .02), (.42, belly), (.74, (belly + foot) / 2 + .03), (1, foot)], 8); R = lambda t: rx * np.interp(t, [p[0] for p in prof], [p[1] for p in prof]); t = np.linspace(0, 1, 40); r = R(t)
    lo = arc(x, y + h, r[-1], 0, 180, 24, r[-1] * k); edge = [(x + r_, y + h * q) for q, r_ in zip(t, r)] + lo + [(x - r_, y + h * q) for q, r_ in zip(t[::-1], r[::-1])]; a.ell(x + 5, y + h + r[-1] * k * .7, r[-1] * 1.2, r[-1] * k * 1.1, "#000", opacity=.55, filter=a.blur(6)); d = P(edge)
    st = a.across(mat, (0, 1)); a.path(d, a.lin(x - rx * belly, y, x + rx * belly, y, st)); a.group('clip-path="%s"' % a.clip(d)); a.add('<g transform="rotate(90 %s %s)"><rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".7"/></g>' % (*map(f, (x, y + h / 2, x - h * .7, y + h / 2 - rx * 1.4, h * 1.4, rx * 2.8)), a.grain(grain)))
    for i in range(1, staves): s = -math.cos(math.pi * i / staves); ln = [(x + s * r_, y + h * q + math.sqrt(max(0, 1 - s * s)) * r_ * k) for q, r_ in zip(t, r)]; a.line(ln, "#1a0802", .9, .6); a.line([(u + .9, v) for u, v in ln], "#ffe0b0", .5, .3)
    hl = [(x - r_ * .56, y + h * q) for q, r_ in zip(t, r)]; a.line(hl, "#fff", rx * .16, .34, filter=a.blur(rx * .07)); a.line([(x + r_ * .78, y + h * q) for q, r_ in zip(t, r)], "#9db8e0", rx * .05, .4, filter=a.blur(rx * .03)); a.path(d, a.lina(0, y, 0, y + h + ry, [(0, "#000", .5), (.1, "#000", 0), (.7, "#000", 0), (1, "#000", .55)]))
    for q in bands: rb = float(R(q)); a.path(P(band(x, y + h * q, rb * 1.005, rb * k, 5)), a.lin(x - rb, y, x + rb, y, a.across(CHRM, (0, 1))))
    a.end(); rb = r[-1]; a.path(P(band(x, y + h - 4, rb * 1.02, rb * k * 1.02, 5)), a.lin(x - rb, y, x + rb, y, a.across(CHRM, (0, 1)))); w = rx * hoopw
    for i in range(lugs):  # side plates and hooks
        an = math.pi * (i + .5) / lugs; px, py = x + w * math.cos(an), y + ry * hoopw * math.sin(an); s = .5 + .5 * math.sin(an); pw = max(2, rx * .095 * s); ql = min(.42, 46 / h + .14); bx = x + (px - x) * float(R(ql)) / w * 1.02; by = py + h * ql
        a.slab([(bx - pw * 1.5, by - 6), (bx + pw * 1.5, by - 6), (bx + pw * 1.5, by + 9), (bx - pw * 1.5, by + 9)], CHRM); a.tube([(px, py - 3), (px + (bx - px) * .7, py + h * ql * .6), (bx, by + 6)], max(1.5, rx * .032), CHRM, .5, step=6); a.ring(bx, by + 9, 90, max(2, pw * .8), 6, CHRM); a.tube([(px - pw * .2, py - 6), (px, py + 2)], max(1.9, rx * .045), CHRM, step=2)
    for yy, hh in ((y - 1, 6.5),): a.path(P(band(x, yy, w, ry * hoopw, hh)), a.lin(x - w, y, x + w, y, a.across(CHRM, (0, 1)))); a.ell(x, yy, w, ry * hoopw, a.lin(x - w, y - ry, x + w, y + ry, a.across(CHRM, (0, 1))))
    a.ell(x, y - 1, w * .95, ry * hoopw * .94, "#171410"); hy = y - 2.4; a.ell(x, hy, rx * .955, ry * .95, a.rad(x - rx * .25, hy - ry * .3, rx * 1.25, [(0, hexc(mix(head, "#fff", .55))), (.45, head), (.8, hexc(mix(head, "#7a5326", .4))), (1, hexc(mix(head, "#3b2208", .75)))], tr="translate(0 %s) scale(1 %s)" % (f(hy * (1 - k)), f(k)))); a.group('clip-path="%s"' % a.clip(P(arc(x, hy, rx * .95, 0, 360, 48, ry * .95)))); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".35"/>' % (*map(f, (x - rx, hy - ry, 2 * rx, 2 * ry)), a.grain("burl"))); a.ell(x + rx * .08, hy + ry * .1, rx * .5, ry * .5, "#6b4a20", opacity=.2, filter=a.blur(5)); a.end(); a.line(arc(x, y - 1, w, 188, 300, 30, ry * hoopw), "#fff", 1.2, .9)
    return [round(v, 1) for v in (x, hy, rx * .95, ry * .95)]


def bongos(a):
    W1 = Coat("#b5652a", "#3a1505", .5, .1); a.ground(400, 286, 220, 12, .8)
    L = barrel(a, 286, 120, 76, 124, 1.0, .80, W1, "flame", lugs=5, staves=12, bands=(.72,)); R = barrel(a, 496, 112, 98, 134, 1.0, .80, W1, "flame", lugs=5, staves=14, bands=(.72,))
    a.wood("M350 178 L408 176 L408 208 L350 210Z", ("#7a421c", "#54290e", "#331705", "#160802"), (350, 176, 58, 34), "walnut", .7, 5); a.dome(364, 193, 4, CHRM); a.dome(392, 192, 4, CHRM); a.anchor.update(heads=dict(high=L, low=R), shell=[496, 210], bridge=[379, 193])


def congas(a):
    W1 = Coat("#9c2f16", "#2a0603", .6, .07); a.ground(400, 300, 250, 12, .8); out = []
    for x, y, rx, h in ((262, 70, 62, 196), (548, 64, 74, 204), (402, 78, 68, 200)):
        for s in (-1, 1): a.tube([(x + s * rx * .9, y + h * .58), (x + s * rx * 1.02, y + h * .86), (x + s * rx * 1.28, y + h + 22)], 3, CHRM, .6, step=12); a.ball(x + s * rx * 1.28, y + h + 22, 4.6, RUBR)
        out.append(barrel(a, x, y, rx, h, 1.16, .74, W1, "flame", lugs=5, staves=14, bands=())); rb = rx * 1.11; a.path(P(band(x, y + h * .60, rb, rb * .3, 6)), a.lin(x - rb, y, x + rb, y, a.across(CHRM, (0, 1)))); a.line(arc(x, y + h * .6, rb, 0, 180, 30, rb * .3), "#fff", .8, .8); a.tube([(x + 4, y + h * .6 + rb * .3 + 4), (x + 6, y + h * .86 + 8), (x + 10, y + h + 34)], 3, CHRM, .6, step=12); a.ball(x + 10, y + h + 34, 4.6, RUBR)
    a.anchor.update(heads=dict(high=out[0], mid=out[2], low=out[1]), shell=[548, 190])


ALL = dict(marimba=marimba, vibraphone=vibraphone, celesta=celesta, tubular_bells=tubular_bells, bongos=bongos, congas=congas)

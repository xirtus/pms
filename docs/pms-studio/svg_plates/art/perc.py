"""Tuned percussion and hand drums added later."""
from mallets import *
from drums import band

PADK = Coat("#b0562a", "#3a1206", .45, .1); PADK.grain, PADK.grainop = "flame", .5
COPR = Metal("#120604", "#3b150a", "#7a3216", "#b45c2c", "#da8b55", "#f0b98a", "#fde3c9", "#fff7ee", rough=.16)
BRAS = Metal("#100a03", "#2f2009", "#6b4c16", "#a5802e", "#cfae56", "#ead08c", "#fbefc8", "#fffcf0", rough=.2)
NITR = Metal("#0b0807", "#1f1713", "#3c2c22", "#5e4636", "#806150", "#a7887a", "#d7c3b8", "#f6eee9", rough=.3)
DKWD = Coat("#5a2e17", "#140603", .45, .12); DKWD.grain, DKWD.grainop = "walnut", .6
ACAC = Coat("#8a4a22", "#1e0a03", .42, .14)


def xylophone(a): bars(a, 53, 96, PADK, GOLD, 7.6, 40, 20, 2.32, (398, 128), BLACK, EBON)
def glockenspiel(a): bars(a, 67, 103, SILV, None, 9.0, 30, 15, 2.3, (398, 140), BLACK, Coat("#5a1c1c", "#1a0505", .3, .3), pitch=34)


def skinhead(a, x, y, rx, ry, col, grain=True, spot=None):
    a.ell(x, y, rx, ry, a.rad(x - rx * .25, y - ry * .3, rx * 1.25, [(0, hexc(mix(col, "#fff", .5))), (.45, col), (.82, hexc(mix(col, "#6a4520", .4))), (1, hexc(mix(col, "#2a1505", .75)))], tr="translate(0 %s) scale(1 %s)" % (f(y * (1 - ry / rx)), f(ry / rx))))
    if grain: a.group('clip-path="%s"' % a.clip(P(arc(x, y, rx, 0, 360, 48, ry)))); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".3"/>' % (*map(f, (x - rx, y - ry, 2 * rx, 2 * ry)), a.grain("burl"))); a.end()
    if spot:
        sx, sy, sr = spot; a.ell(sx, sy, sr, sr * ry / rx, a.rad(sx - sr * .3, sy - sr * .3 * ry / rx, sr * 1.3, [(0, "#4a4a50"), (.35, "#1a1a1e"), (1, "#050506")], tr="translate(0 %s) scale(1 %s)" % (f(sy * (1 - ry / rx)), f(ry / rx))))
        a.ell(sx - sr * .3, sy - sr * .35 * ry / rx, sr * .35, sr * .1, "#fff", opacity=.35, filter=a.blur(1.2))


def body(a, x, y, prof, h, mat, rx, k=.3, grain=None, op=.6):
    """A turned shell: prof is radius against height (0 top .. 1 bottom), lit as one tube."""
    t = np.linspace(0, 1, 50); r = rx * np.interp(t, [p[0] for p in prof], [p[1] for p in prof]); lo = arc(x, y + h, r[-1], 0, 180, 24, r[-1] * k)
    e = [(x + q, y + h * u) for u, q in zip(t, r)] + lo + [(x - q, y + h * u) for u, q in zip(t[::-1], r[::-1])]; d = P(e); R = max(r)
    a.ell(x + 6, y + h + r[-1] * k * .6, r[-1] * 1.35, r[-1] * k * 1.2, "#000", opacity=.6, filter=a.blur(7)); a.path(d, a.lin(x - R, y, x + R, y, a.across(mat, (0, 1))))
    if grain: a.group('clip-path="%s"' % a.clip(d)); a.add('<g transform="rotate(90 %s %s)"><rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity="%s"/></g>' % (*map(f, (x, y + h / 2, x - h * .7, y + h / 2 - R * 1.4, h * 1.4, R * 2.8)), a.grain(grain), f(op))); a.end()
    a.line([(x - q * .55, y + h * u) for u, q in zip(t, r)], "#fff", R * .12, .22, filter=a.blur(R * .06)); a.path(d, a.lina(0, y, 0, y + h + R * k, [(0, "#000", .45), (.12, "#000", 0), (.75, "#000", 0), (1, "#000", .55)]))
    return lambda u: float(np.interp(u, t, r)) / rx


def timpani(a):
    x, y, rx, k = 400, 92, 158, .3; ry = rx * k; a.ground(400, 300, 230, 12, .85)
    for s, lx in ((-1, 290), (1, 510), (0, 400)): a.tube([(x + s * 120, y + 120), (lx + s * 20, 268 if s else 282)], 4, CHRM, .5, step=10); a.ball(lx + s * 20, (272 if s else 286), 6, RUBR)
    r = body(a, x, y, [(0, 1.0), (.25, .97), (.55, .84), (.8, .6), (1, .3)], 150, COPR, rx)
    R = lambda u: rx * r(u)
    a.path(P(band(x, y - 2, rx * 1.03, ry * 1.03, 12)), a.lin(x - rx, y, x + rx, y, a.across(CHRM, (0, 1)))); a.ell(x, y - 2, rx * 1.03, ry * 1.03, a.lin(x - rx, y - ry, x + rx, y + ry, a.across(CHRM, (0, 1))))
    skinhead(a, x, y - 4, rx * .98, ry * .97, "#efe6cf", True); a.line(arc(x, y - 2, rx * 1.03, 188, 300, 30, ry * 1.03), "#fff", 1.4, .9)
    for i in range(8):
        t = math.pi * (i + .5) / 8; px, py = x + rx * 1.03 * math.cos(t), y + ry * 1.03 * math.sin(t) + 6; w = 2.4 + 2 * math.sin(t); a.tube([(px, py), (px * .97 + x * .03, py + 34)], w * .7, CHRM, .4, step=6)
        a.tube([(px - w * 2.6, py - 6), (px + w * 2.6, py - 6)], w * .7, CHRM, step=3); a.tube([(px, py - 6), (px, py + 2)], w * .8, CHRM, step=2)
    a.ring(x, y + 150, 90, 26, 10, CHRM); a.tube([(x - 40, 262), (x + 70, 268)], 5, BLACK, .4, step=8); a.slab([(x + 40, 258), (x + 104, 262), (x + 100, 276), (x + 36, 272)], RUBR)
    a.anchor.update(heads=dict(low=[x, y - 4, round(rx * .98, 1), round(ry * .97, 1)]), shell=[x, y + 90])


def dayan(a, x, y, rx, h):
    r = body(a, x, y, [(0, .92), (.35, 1.0), (.7, .97), (1, .86)], h, DKWD, rx, grain="walnut", op=.55); ry = rx * .3
    for i in range(16):  # straps over wooden blocks
        t = math.pi * (i + .5) / 16; c = math.cos(t)
        if math.sin(t) < .15: continue
        p0 = (x + rx * .95 * c, y + ry * math.sin(t)); p1 = (x + rx * r(1) * c, y + h + ry * r(1) * math.sin(t)); a.line([p0, p1], "#d7b98a", 2.4 * math.sin(t) + .6, .95); a.line([(p0[0] + .8, p0[1]), (p1[0] + .8, p1[1])], "#5a3a18", .6, .6)
    for i in range(8):
        t = math.pi * (i + .5) / 8; c = math.cos(t); bx, by = x + rx * .99 * c, y + h * .62 + ry * math.sin(t); w = 4 + 4 * math.sin(t)
        a.tube([(bx, by - 9), (bx, by + 9)], [w * .9, w, w, w * .9], DKWD, .4, step=2)
    a.ell(x, y, rx * .96, ry * .96, "#2a1a0e"); skinhead(a, x, y - 1.6, rx * .92, ry * .9, "#e9d6ae", True, (x, y - 1.6, rx * .36)); a.ell(x, y - 1.6, rx * .92, ry * .9, "none", stroke="#6a4520", stroke_width=3.4, opacity=.8)
    return [x, round(y - 1.6, 1), round(rx * .92, 1), round(ry * .9, 1)]


def tabla(a):
    a.ground(400, 290, 260, 12, .8)
    for x, rx in ((256, 104), (556, 82)): a.ell(x, 274, rx * .95, rx * .22, "#2a1c2a"); a.path(P(band(x, 268, rx * .95, rx * .22, 9)), a.lin(x - rx, 0, x + rx, 0, a.across(Coat("#6d2a4a", "#1a0610", .2, .4), (0, 1))))
    r = body(a, 256, 120, [(0, .9), (.3, 1.0), (.62, .98), (1, .62)], 150, COPR, 104); rx = 104; ry = rx * .3
    a.path(P(band(256, 118, rx * .92, ry * .92, 6)), "#3a2412")
    for i in range(14):
        t = math.pi * (i + .5) / 14
        if math.sin(t) < .1: continue
        c = math.cos(t); p0 = (256 + rx * .9 * c, 120 + ry * .9 * math.sin(t)); p1 = (256 + rx * .62 * c, 270 + ry * .62 * math.sin(t)); a.line([p0, p1], "#c9a26a", 1.6 * math.sin(t) + .5, .85)
    a.ell(256, 118, rx * .9, ry * .9, "#2a1a0e"); skinhead(a, 256, 116.5, rx * .87, ry * .85, "#e2cc9e", True, (232, 116.5, rx * .34)); a.ell(256, 116.5, rx * .87, ry * .85, "none", stroke="#6a4520", stroke_width=3.2, opacity=.8)
    R = dayan(a, 556, 104, 82, 162)
    a.anchor.update(heads=dict(low=[256, 116.5, round(rx * .87, 1), round(ry * .85, 1)], high=R), shell=[556, 200])


def djembe(a):
    x, y, rx = 400, 70, 118; a.ground(400, 302, 170, 12, .85)
    r = body(a, x, y, [(0, 1.0), (.14, .99), (.3, .86), (.44, .52), (.55, .40), (.7, .42), (.86, .56), (1, .72)], 222, ACAC, rx, grain="walnut", op=.6)
    ry = rx * .3
    for i in range(18):  # vertical rope zigzag
        t = math.pi * (i + .5) / 18
        if math.sin(t) < .12: continue
        c = math.cos(t); pts = []
        for j, u in enumerate(np.linspace(.03, .4, 9)): rr = rx * r(u) * 1.02; dt = (.5 if j % 2 else -.5) * math.pi / 18; pts.append((x + rr * math.cos(t + dt), y + 222 * u + ry * r(u) * math.sin(t + dt)))
        a.line(pts, "#efe2c2", 1.5 * math.sin(t) + .5, .9); a.line([(u + .7, v + .5) for u, v in pts], "#5a4020", .5, .5)
    yb = y + 222 * .42; rb = rx * r(.42) * 1.04; a.path(P(band(x, yb, rb, rb * .3, 5)), "#d9c9a0"); [a.line(arc(x, yb + q, rb, 0, 180, 30, rb * .3), "#7a6038", .6, .7) for q in (1.5, 3.5)]
    a.path(P(band(x, y - 2, rx * 1.03, ry * 1.03, 9)), a.lin(x - rx, y, x + rx, y, a.across(STEEL, (0, 1))))
    skinhead(a, x, y - 3, rx * .99, ry * .98, "#e6cf9e", True); a.line(arc(x, y - 3, rx, 190, 320, 30, ry), "#fff6dc", 1.4, .8)
    a.group('clip-path="%s"' % a.clip(P(arc(x, y - 3, rx * .99, 0, 360, 48, ry * .98)))); a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="#5a3a18" opacity=".12" filter="%s"/>' % (f(x - rx), f(y - ry), f(2 * rx), f(2 * ry), a.grain("burl"))); a.end()
    a.anchor.update(heads=dict(low=[x, y - 3, round(rx * .99, 1), round(ry * .98, 1)]), shell=[x, 200])


def handpan(a):
    x, y, rx, ry = 400, 150, 236, 86; a.ground(400, 262, 250, 18, .85)
    a.ell(x, y + 34, rx * .99, ry * .62, a.lin(x - rx, 0, x + rx, 0, a.across(NITR, (0, 1)))); a.path(P(band(x, y + 4, rx, ry * .98, 30)), a.lin(x - rx, 0, x + rx, 0, a.across(NITR, (0, 1))))
    a.ell(x, y, rx, ry, a.rad(x - rx * .35, y - ry * .7, rx * 1.3, [(0, "#d9b99a"), (.25, "#8a6a52"), (.6, "#4a362a"), (1, "#1a120e")], tr="translate(0 %s) scale(1 %s)" % (f(y * (1 - ry / rx)), f(ry / rx))))
    a.line(arc(x, y + 4, rx, 4, 176, 60, ry * .98), "#000", 2, .6); a.line(arc(x, y, rx, 190, 330, 50, ry), "#ffe8d0", 1.2, .7)
    def field(cx, cy, r, ry_, ang=0):
        a.ell(cx, cy, r, ry_, a.rad(cx + r * .2, cy + ry_ * .5, r * 1.3, [(0, "#2a1d16"), (.6, "#5a4232"), (.85, "#9a7a62"), (1, "#c9a88c")], tr="translate(0 %s) scale(1 %s)" % (f(cy * (1 - ry_ / r)), f(ry_ / r))), ang)
        a.ell(cx, cy, r * .52, ry_ * .52, "#3a2a20", ang, opacity=.75); a.ell(cx - r * .15, cy - ry_ * .2, r * .3, ry_ * .18, "#f6dcc4", ang, opacity=.28, filter=a.blur(1.2))
    out = {}
    for i in range(8):
        t = math.radians(200 + i * 45 * (1 if i % 2 else -1) * .5 + (i // 2) * 45); t = math.radians(180 + 360 * i / 8 + 22)
        cx, cy = x + rx * .66 * math.cos(t), y + ry * .62 * math.sin(t); s = .75 + .25 * (1 - i / 8); field(cx, cy, 34 * s, 13 * s, math.degrees(t) * 0.0)
    a.ell(x, y - 2, 46, 18, a.rad(x - 14, y - 10, 52, [(0, "#f0d8c0"), (.4, "#9a7a62"), (.8, "#4a362a"), (1, "#2a1d16")], tr="translate(0 %s) scale(1 %s)" % (f((y - 2) * (1 - 18 / 46)), f(18 / 46)))); a.ell(x - 12, y - 8, 14, 4, "#fff", opacity=.4, filter=a.blur(2))
    a.anchor.update(heads=dict(low=[x, y - 2, 46, 18]), shell=[x, y + 40])


def steelpan(a):
    x, y, rx, ry = 400, 112, 200, 66; a.ground(400, 302, 220, 12, .85)
    for s in (-1, 1): a.tube([(x + s * 120, y + 120), (x + s * 190, 296)], 3.4, CHRM, .5, step=10); a.ball(x + s * 190, 297, 5, RUBR)
    a.tube([(x, y + 110), (x, 296)], 3.4, CHRM, .5, step=10); a.ball(x, 298, 5, RUBR)
    a.path(P(band(x, y, rx, ry, 84)), a.lin(x - rx, 0, x + rx, 0, a.across(CHRM, (0, 1)))); a.ell(x, y + 84, rx, ry, "none", stroke="#000", stroke_width=2, opacity=.3)
    for q in (30, 62): a.path(P(band(x, y + q, rx * 1.004, ry, 4)), "#000", opacity=.35); a.line(arc(x, y + q + 4, rx, 0, 180, 40, ry), "#fff", .8, .6)
    a.path(P(band(x, y - 4, rx * 1.01, ry * 1.01, 8)), a.lin(x - rx, 0, x + rx, 0, a.across(CHRM, (0, 1))))
    a.ell(x, y - 4, rx, ry, a.rad(x + rx * .1, y + ry * .25, rx, [(0, "#2a2e34"), (.5, "#6b737d"), (.85, "#c2c9d1"), (1, "#eef1f4")], tr="translate(0 %s) scale(1 %s)" % (f((y - 4) * (1 - ry / rx)), f(ry / rx))))
    def note(cx, cy, r, ry_):
        a.ell(cx, cy, r, ry_, a.rad(cx - r * .2, cy - ry_ * .4, r * 1.3, [(0, "#f7f9fb"), (.35, "#aab2bb"), (.75, "#4a5058"), (1, "#22262b")], tr="translate(0 %s) scale(1 %s)" % (f(cy * (1 - ry_ / r)), f(ry_ / r)))); a.ell(cx, cy, r, ry_, "none", stroke="#15181c", stroke_width=1.1, opacity=.8)
    for ring, n, rr, sz in ((.78, 12, 1, 26), (.48, 12, 1, 17), (.18, 5, 1, 11)):
        for i in range(n): t = 2 * math.pi * (i + .25 * (ring < .5)) / n; note(x + rx * ring * math.cos(t), y - 4 + ry * ring * math.sin(t), sz, sz * ry / rx * 1.05)
    a.line(arc(x, y - 4, rx, 190, 330, 40, ry), "#fff", 1.4, .9)
    a.anchor.update(heads=dict(low=[x, y - 4, rx, ry]), shell=[x, y + 60])


def kalimba(a):
    W, D = 150, 104; c = Cam(a, -8, 52, 2.4, 400, 166, at=(W / 2, 8, D / 2), dist=700); floor(c, [(-8, -8), (W + 8, -8), (W + 8, D + 8), (-8, D + 8)], .8, 12)
    M = Coat("#a0602c", "#30140a", .42, .14); M.grain, M.grainop = "walnut", .55
    plan = rounded([(0, 0), (W, 0), (W, D), (0, D)], [10, 10, 10, 10]); c.wall(plan + [plan[0]], 0, 14, M); top = c([(x, 14, z) for x, z in plan]); a.path(P(top), "#000")
    tp, tl = c.face([(x, 14, z) for x, z in plan], M, (0, 1, 0), .3, draw=False); a.path(P(top), a.lin(*top[0], *top[len(top) // 2], a.thin(*map(np.array, zip(*tl)), 2)))
    a.group('clip-path="%s" opacity=".55"' % a.clip(P(top))); xs, ys = [p[0] for p in top], [p[1] for p in top]; a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s"/>' % (f(min(xs)), f(min(ys)), f(max(xs) - min(xs)), f(max(ys) - min(ys)), a.grain("walnut"))); a.end()
    h = c([(W / 2 + 22 * math.cos(t), 14.1, 22 + 12 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 40)]); a.path(P(h), "#0a0402"); a.path(P(h), stroke="#3a1a08", stroke_width=2)
    c.box(14, W - 14, 14, 19, 60, 64, STEEL, .4, "lft"); c.box(10, W - 10, 14, 17, 74, 78, Coat("#3a2010", "#0c0402", .3), .3, "lft")
    n = 17; out = []
    for i in range(n):
        x = 20 + (W - 40) * i / (n - 1); L = 18 + 40 * (1 - abs(i - n // 2) / (n // 2)) ** 1.1; z0 = 76
        p = c([(x - 1.9, 19.6, z0), (x + 1.9, 19.6, z0), (x + 1.9, 19.2 - L * .05, z0 - L), (x - 1.9, 19.2 - L * .05, z0 - L)]); a.path(P([(u + 2, v + 6) for u, v in p]), "#000", opacity=.4, filter=a.blur(1.6))
        a.path(P(p), a.lin(p[0][0], p[0][1], p[1][0], p[1][1], [(0, "#5a5f66"), (.35, "#f4f6f8"), (.6, "#b5bcc4"), (1, "#3d4248")])); u, v = c([(x, 19.4 - L * .05, z0 - L)])[0]; a.ell(u, v, 2.2 * c.k * .9, 1.1, "#e9edf1"); out.append([round(u, 1), round(v, 1)])
    c.box(10, W - 10, 19, 22.4, 66, 70, CHRM, .4, "lft")
    dia = [0, 2, 4, 5, 7, 9, 11]; order = sorted(range(n), key=lambda i: (abs(i - n // 2), i < n // 2)); notes = {}
    for j, i in enumerate(order): notes[i] = 60 + 12 * (j // 7) + dia[j % 7]
    a.anchor.update(zones=[[notes[i], out[i][0], round(out[i][1] - 14, 1), 4.5, 16] for i in range(n)])


ALL = dict(xylophone=xylophone, glockenspiel=glockenspiel, kalimba=kalimba)

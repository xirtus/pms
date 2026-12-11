"""Keys added later: harpsichord, clavinet, pianet, a dream electric piano."""
from keys import *
from studio import smooth

GRNP = Coat("#2f4c3c", "#0a1510", .5, .1)
CLAV = Coat("#2b2724", "#0a0908", .26, .38)
PIAN = Coat("#8a3220", "#26090a", .3, .3)
PEAR = Coat("#efe8dc", "#7d7466", .5, .12)


GILT = Metal("#120b03", "#3a2608", "#7a5518", "#b88a30", "#dcb45a", "#f0d690", "#fbf0cc", "#fffcf0", rough=.22)
LAQ = Coat("#16171a", "#030304", .7, .07)


def cabriole(a, c, x, z, top, out, mat):
    """An S-curved leg: knee out, ankle in, foot out again."""
    pts = [(x + out[0] * s, y, z + out[1] * s) for y, s in ((top, 0), (top - 8, .9), (top - 22, .5), (top - 40, -.25), (top - 56, -.15), (top - 62, .35), (2, .6))]
    a.tube(c(pts), [5.4 * c.k, 5.8 * c.k, 4.6 * c.k, 3.2 * c.k, 2.6 * c.k, 2.8 * c.k, 3.4 * c.k], mat, .4, step=2)
    u, v = c([(x + out[0] * .9, top - 8, z + out[1] * .9)])[0]; a.ell(u, v, 3.4 * c.k / 2, 2.4 * c.k / 2, "#e8c46a", opacity=.8)


def harpsichord(a):
    """French double-manual harpsichord: long narrow black case with gilt bands, lid up, cabriole legs."""
    W, L, Y0, Y1 = 92, 236, 66, 94; M = LAQ
    c = Cam(a, 56, 19, 1.42, 404, 146, at=(W * .55, 70, L * .42), dist=1100)
    bent = smooth([(W, 64), (W * .93, 104), (W * .74, 150), (W * .5, 196), (W * .3, L - 8)], 8)
    plan = [(0, 0), (W, 0)] + bent + [(W * .16, L), (0, L)]
    inner = [(min(max(x, 4), W - 4) if z < 60 else x * .95 + 2, z if z > 4 else 4) for x, z in plan]; inner = [(max(4, x - (4 if x > W * .5 else 0)), min(z, L - 5)) for x, z in plan[1:-1]]
    floor(c, [(-8, -12), (W + 12, -10), (W + 12, 80), (W * .5, 210), (W * .2, L + 12), (-8, L + 10)], .85, 10)
    for x, z, o in ((4, L - 22, (-1, 1)), (W * .45, 184, (1, 1)), (4, 30, (-1, -1))): cabriole(a, c, x, z, Y0, (o[0] * 4, o[1] * 4), M)
    ph = math.radians(52); lidpts = [p for p in plan if p[1] >= 34]; L3 = [(x * math.cos(ph), Y1 + 1 + x * math.sin(ph), z) for x, z in [(W, 34)] + lidpts[1:] ]
    L3 = [(x * math.cos(ph), Y1 + 1 + x * math.sin(ph), z) for x, z in ([(W, 34)] + [p for p in bent] + [(W * .16, L), (0, L), (0, 34)])]
    q = c(L3); a.path(P(q), a.lin(*q[0], *q[len(q) // 2], [(0, "#1d2a22"), (.5, "#0f1712"), (1, "#060a07")])); a.path(P(q), "none", stroke=hexc(GILT.shade(np.array([[0, .3, .95]]))[0]), stroke_width=2.2)
    qi = c([(x * math.cos(ph) * .96 + 2, Y1 + 1 + (x * .96 + 2) * math.sin(ph), z * .985 + 2) for x, z in ([(W, 40)] + bent + [(W * .16, L - 6), (2, L - 6), (2, 40)])]); a.path(P(qi), "none", stroke="#c9a24a", stroke_width=.9, opacity=.8)
    a.group('clip-path="%s"' % a.clip(P(q)))
    for k in range(5): u, v = c([(W * .5 * math.cos(ph), Y1 + W * .5 * math.sin(ph), 70 + 30 * k)])[0]; a.ell(u, v, 10, 5, "#c9a24a", opacity=.18, filter=a.blur(3))
    a.end()
    # inside: soundboard, rose, strings, jack rail
    sb = [(4, Y1 - 6, 30), (W - 4, Y1 - 6, 30)] + [(x - 4 if x > 8 else x, Y1 - 6, min(z, L - 6)) for x, z in bent] + [(W * .16, Y1 - 6, L - 6), (4, Y1 - 6, L - 6)]
    qs = c(sb); xs, ys = [p[0] for p in qs], [p[1] for p in qs]; a.wood(P(qs), ("#e2b36a", "#c99248", "#9a6428", "#5a3410", "#1e0c03"), (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)), "spruce", .35, 6, turn=-30)
    a.group('clip-path="%s"' % a.clip(P(qs)))
    for (fx, fz, col) in ((W * .7, 90, "#b03a3a"), (W * .5, 130, "#3a6aa0"), (W * .3, 170, "#c98a2a"), (W * .62, 112, "#4a8a4a"), (W * .2, 200, "#b03a3a")): u, v = c([(fx, Y1 - 6, fz)])[0]; [a.ell(u + 4 * math.cos(t), v + 2 * math.sin(t), 2.2, 1.4, col, opacity=.75) for t in np.linspace(0, 6.28, 6)]; a.ell(u, v, 1.4, 1, "#f0d070")
    u, v = c([(W * .52, Y1 - 6, 120)])[0]; a.ell(u, v, 9, 4.6, "#1a0a02"); a.ell(u, v, 9, 4.6, "none", stroke="#e8c46a", stroke_width=1.6); [a.line([(u - 9 * math.cos(t), v - 4.6 * math.sin(t)), (u + 9 * math.cos(t), v + 4.6 * math.sin(t))], "#c9a24a", .5, .8) for t in np.linspace(0, 3.1, 7)]
    ends_ = [(x - 6, min(z, L - 8)) for x, z in bent]; pts = np.array(ends_ + [(W * .18, L - 8)]); Lp = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    for i in range(58):
        u_ = i / 57; x = 6 + (W - 12) * (1 - u_); e = [np.interp((.04 + .94 * u_) * Lp[-1], Lp, pts[:, k_]) for k_ in (0, 1)]; a.line(c([(x, Y1 - 4.2, 38), (e[0], Y1 - 4.6, e[1])]), "#e8d6a8" if u_ > .25 else "#c8905a", .45, .85)
    a.end()
    c.box(4, W - 4, Y1 - 6, Y1 - 1, 34, 40, M, .3, "lft"); a.line(c([(4, Y1 - 1, 34), (W - 4, Y1 - 1, 34)]), "#e8c46a", 1, .8)
    # case walls with gilt bands
    c.wall(plan[1:] + [plan[0]], Y0, Y1, M)
    for yy, w in ((Y1 - 1.6, 1.6), (Y0 + 2, 1.4), (Y1 - 7, .7)): a.line(c([(x, yy, z) for x, z in [(W, 0)] + bent + [(W * .16, L)]]), hexc(GILT.shade(np.array([[0, .2, .98]]))[0]), w * c.k / 1.5, .95)
    rim = P(c([(x, Y1, z) for x, z in [(W, 30)] + bent + [(W * .16, L), (0, L), (0, 30)]])) + P(c([(x, Y1, z) for x, z in ([(W - 4, 30)] + [(x - 4, min(z, L - 4)) for x, z in bent] + [(W * .16, L - 4), (4, L - 4), (4, 30)])][::-1]))
    a.path(rim, "#1c1d21"); a.path(rim, "none", stroke="#d9b45a", stroke_width=.6, opacity=.7)
    # keyboard end: two manuals, cheeks, nameboard
    c.box(0, W, Y0, Y1 - 18, -10, 0, M, .3, "lft"); a.line(c([(0, Y0 + 2, -10), (W, Y0 + 2, -10)]), "#e8c46a", 1.2, .9)
    c.face([(5, Y1 - 3, 26), (W - 5, Y1 - 3, 26), (W - 5, Y1 + 4, 30), (5, Y1 + 4, 30)], M, (0, .3, -1), .2); a.line(c([(10, Y1 + 1, 28), (W - 10, Y1 + 1, 28)]), "#e8c46a", .9, .8)
    manual(c, 6, W - 6, 6, 26, Y1 - 8, 36, rev=True, lip=1.6); c.face([(6, Y1 - 13, 4), (W - 6, Y1 - 13, 4), (W - 6, Y1 - 9.6, 6), (6, Y1 - 9.6, 6)], M, (0, .3, -1), .2)
    manual(c, 6, W - 6, -8, 12, Y1 - 15, 36, rev=True, lip=1.6)
    for x0, x1 in ((0, 6), (W - 6, W)): c.face([(x0, Y0, -10), (x1, Y0, -10), (x1, Y1 - 12, -10), (x1, Y1, 22), (x0, Y1, 22), (x0, Y1 - 12, -10)], M, (0, .1, -1), .3); c.box(x0, x1, Y0, Y1, -10, 30, M, .3, "r" if x0 > 0 else "")
    a.line(c([(W, Y1, 22), (W, Y1 - 12, -10), (W, Y0, -10)]), "#e8c46a", 1, .8)
    cabriole(a, c, W - 4, 8, Y0, (4, -4), M); cabriole(a, c, W - 6, 96, Y0, (4, 2), M)
    tp = (W * .82 * math.cos(ph), Y1 + 1 + W * .82 * math.sin(ph), 120); a.tube(c([(W - 6, Y1 - 2, 120), tp]), 1.4 * c.k, M, .4, step=8)
    k0, k1 = c([(6, Y1 - 15, 2), (W - 6, Y1 - 15, 2)]); hm = c([(W / 2, Y1 - 2, 37)])[0]
    a.anchor.update(keys_line=[[round(v, 1) for v in k0], [round(v, 1) for v in k1]], hammer=[round(hm[0], 1), round(hm[1], 1)], strike_x=round((k0[0] + k1[0]) / 2, 1), strike_y=round((k0[1] + k1[1]) / 2, 1))


def case_keys(a, W, D, M, top, legs="chrome", cam=(-18, 25, 2.6, 396, 118), lid=0.0):
    """A portable keyboard: tolex box on four legs, keys in front, whatever top() draws behind them."""
    c = Cam(a, cam[0], cam[1], cam[2], cam[3], cam[4], at=(W / 2, 66, 20), dist=620); Y0, Y1 = 62, 74; floor(c, [(-8, -12), (W + 10, -12), (W + 14, D + 12), (-2, D + 12)], .75, 12, 24)
    for x, z in ((8, D - 5), (W - 8, D - 5), (8, 5), (W - 8, 5)):
        s = -1 if x < W / 2 else 1
        if legs == "chrome": a.tube(c([(x, Y0, z), (x + 5 * s, 24, z + (5 if z > 20 else -5))]), [1.5 * c.k, .9 * c.k], CHRM, .5, step=10); a.ball(*c([(x + 5 * s, 24, z + (5 if z > 20 else -5))])[0], 3.4, RUBR)
        else: a.tube(c([(x, Y0, z), (x, 24, z)]), [2.1 * c.k, 1.8 * c.k], BLACK, .5, step=10); a.dome(*c([(x, 24, z)])[0], 3.6, RUBR, ry=2)
    c.box(0, W, Y0, Y1, -4, D, M, .2, "lft"); top(c, Y1)
    c.box(0, W, Y0, Y1 - 9, -6, -4, M, .3, "lft"); c.face([(5, Y1 - 3.4, 11), (W - 5, Y1 - 3.4, 11), (W - 5, Y1 + .2, 13), (5, Y1 + .2, 13)], BLACK, (0, .2, -1), .2, dark=.3)
    manual(c, 6, W - 6, -4.6, 11, Y1 - 7.4, 36, first=5); a.line(c([(6, Y1 - 7, 11), (W - 6, Y1 - 7, 11)]), "#8c201c", 1.3, .9)
    for x0, x1 in ((0, 6), (W - 6, W)): c.box(x0, x1, Y0, Y1 - 1, -6, 13, M, .3, "lft")
    for x, y, z in ((0, Y0, -6), (W, Y0, -6), (0, Y1, D), (W, Y1, D)): a.dome(*c([(x, y, z)])[0], 3.6, CHRM)
    a.line(c([(0, Y0 + .6, -6), (W, Y0 + .6, -6)]), "#d5dbe2", 1.4, .7); ends(a, c, 6, W - 6, 2, Y1 - 7.4, (W / 2, Y1 + 2, 26)); return c


def clavinet(a):
    def top(c, Y1):
        W, D = 124, 44; q = c([(4, Y1 + .1, 14), (W - 4, Y1 + .1, 14), (W - 4, Y1 + .1, D - 3), (4, Y1 + .1, D - 3)]); a.path(P(q), "#0a0a0b"); a.group('clip-path="%s"' % a.clip(P(q)))
        c.face([(4, Y1 - 3, 13), (W - 4, Y1 - 3, 13), (W - 4, Y1 - 3, D), (4, Y1 - 3, D)], Coat("#3a3530", "#0e0c0a", .25), (0, 1, 0), 0)
        for k in range(60): x = 8 + (W - 16) * k / 59; a.line(c([(x, Y1 - 1.5, 15), (x, Y1 - 1.5, D - 5)]), "#d9dde2" if k > 20 else "#b88b4a", .55 if k > 20 else .8, .9)
        for z, col, w in ((D - 12, "#b51f2a", 3.4), (D - 12, "#f3e7cf", 1.0)): a.line(c([(6, Y1 - 1, z), (W - 6, Y1 - 1, z)]), col, w * c.k / 2.6, .95, stroke_dasharray="2 1.4" if col[1] == "f" else None)
        for z in (22, 30): c.box(5, W - 5, Y1 - 2.4, Y1 - .4, z, z + 3, CHRM, .3, "t")
        a.path(P(c([(4, Y1, 14), (W - 4, Y1, 14), (W - 4, Y1, 18), (4, Y1, 18)])), "#000", opacity=.7, filter=a.blur(3)); a.end(); a.path(P(q), stroke="#c9d0d8", stroke_width=1.1, opacity=.7)
        ph = math.radians(76); L = [(x, Y1 + (D - 3 - z0) * math.sin(ph) * 0 + t * math.sin(ph) * 15, D - 3 + t * math.cos(ph) * 15) for x, z0, t in ((4, 0, 0), (W - 4, 0, 0), (W - 4, 0, 1), (4, 0, 1))]; c.face(L, CLAV, (0, -math.cos(ph), math.sin(ph)), .3)
        for x in (6, 14, 22, 30): u, v = c([(x + 2, Y1 + .4, 6)])[0]; a.slab([(u - 2.6, v - 2), (u + 2.6, v - 2), (u + 2.6, v + 2.4), (u - 2.6, v + 2.4)], Coat("#d8d2c3", "#6d6557", .4))
        for x in (W - 22, W - 12): u, v = c([(x, Y1 + .4, 6)])[0]; a.slab([(u - 1.6, v - 3.4), (u + 1.6, v - 3.4), (u + 1.6, v + 3), (u - 1.6, v + 3)], BLACK)
    case_keys(a, 124, 44, CLAV, top, legs="black")


def pianet_t(a):
    def top(c, Y1):
        W, D = 112, 38; c.face([(0, Y1, 13), (W, Y1, 13), (W, Y1 + 3, 17), (0, Y1 + 3, 17)], PIAN, (0, 1, -.8), .3); c.box(0, W, Y1, Y1 + 3, 17, D, PIAN, .25, "lft")
        g = c([(W - 36, Y1 + 3.1, 21), (W - 8, Y1 + 3.1, 21), (W - 8, Y1 + 3.1, 33), (W - 36, Y1 + 3.1, 33)]); a.path(P(g), "#070707"); [a.line(c([(W - 35 + 1.1 * k, Y1 + 3.2, 21.5), (W - 35 + 1.1 * k, Y1 + 3.2, 32.5)]), "#8d959e", .8, .7, "butt") for k in range(26)]; a.path(P(g), stroke="#c9d0d8", stroke_width=1)
        for x in (12, 22): u, v = c([(x, Y1 + 3.2, 27)])[0]; a.dome(u, v, 4.6, CHRM); a.dome(u, v, 3, BLACK)
        a.line(c([(0, Y1 + 3, 17), (W, Y1 + 3, 17)]), "#ffd9c0", .8, .5)
    case_keys(a, 112, 38, BLACK, top, legs="chrome", cam=(-18, 24, 2.85, 396, 122))


def dream_ep(a):
    """A pearl stage piano with the lid off, gold tone bars glowing over the tines."""
    W, D = 132, 58; c = Cam(a, -18, 27, 2.55, 396, 112, at=(W / 2, 66, 24), dist=620); floor(c, [(-10, -14), (W + 10, -14), (W + 16, D + 14), (-4, D + 14)], .75, 12, 26); Y0, Y1 = 64, 82; T = PEAR
    for x, z, o in ((8, D - 6, 8), (W - 8, D - 6, 8), (6, 8, -8), (W - 6, 8, -8)): a.tube(c([(x, Y0, z), (x + (-6 if x < 60 else 6), 26, z + o)]), 1.5 * c.k, GOLD, .5, step=12); a.ball(*c([(x + (-6 if x < 60 else 6), 26, z + o)])[0], 4, RUBR)
    c.box(0, W, Y0, Y1, 0, D, T, .16, "lft"); q = c([(5, Y1 + .1, 20), (W - 5, Y1 + .1, 20), (W - 5, Y1 + .1, D - 4), (5, Y1 + .1, D - 4)]); a.path(P(q), "#0b0a10"); a.group('clip-path="%s"' % a.clip(P(q))); c.face([(5, Y1 - 5, 18), (W - 5, Y1 - 5, 18), (W - 5, Y1 - 5, D), (5, Y1 - 5, D)], Coat("#241d2e", "#08060c", .2), (0, 1, 0), 0)
    a.path(P(c([(8, Y1 - 1, 28), (W - 8, Y1 - 1, 28), (W - 8, Y1 - 1, 44), (8, Y1 - 1, 44)])), "#b48cff", opacity=.35, filter=a.blur(9))
    for k in range(73):
        x = 8 + (W - 16) * k / 72; L = 26 - 19 * (k / 72) ** .8; c.face([(x - .62, Y1 - 1, 24), (x + .62, Y1 - 1, 24), (x + .62, Y1 - 1, 24 + L), (x - .62, Y1 - 1, 24 + L)], GOLD, (.1, 1, -.1 + .02 * (k % 5)), 0); a.line(c([(x - .62, Y1 - 1, 24), (x - .62, Y1 - 1, 24 + L)]), "#000", .5, .6); a.line(c([(x, Y1 - 2, 24 + L), (x, Y1 - 2, 48)]), "#efe4ff", .7, .9); c.box(x - .7, x + .7, Y1 - 4, Y1 - 1.5, 48.5, 52.5, Coat("#6a4fa8", "#1e1238", .3), 0, "lft")
    a.path(P(c([(5, Y1, 20), (W - 5, Y1, 20), (W - 5, Y1, 24), (5, Y1, 24)])), "#000", opacity=.75, filter=a.blur(3)); a.end(); a.path(P(q), stroke="#e9dcb0", stroke_width=1.5, opacity=.9)
    c.face([(4, Y1 - 4, 12.5), (W - 4, Y1 - 4, 12.5), (W - 4, Y1 + .5, 19.5), (4, Y1 + .5, 19.5)], GOLD, (0, 1, -.8), .6, dark=.3)
    for x in (12, 22): u, v = c([(x, Y1 - 1.6, 16)])[0]; a.ell(u + 1, v + 2, 6, 5, "#000", opacity=.5); a.dome(u, v, 5.4, PEAR, ry=4.6)
    c.box(0, W, Y0, Y1 - 10, -3, 0, T, .2, "lft"); manual(c, 6, W - 6, -2.4, 12.6, Y1 - 8.6, 52, first=5)
    for x0, x1 in ((0, 6), (W - 6, W)): c.box(x0, x1, Y0, Y1 - 5, -3, 14, T, .22, "lft")
    for x, y, z in ((0, Y0, -3), (W, Y0, -3), (0, Y1 - 5, -3), (W, Y1 - 5, -3), (0, Y1, D), (W, Y1, D)): a.dome(*c([(x, y, z)])[0], 4.2, GOLD)
    ends(a, c, 6, W - 6, 5, Y1 - 8.6, (W / 2, Y1, 34))


ALL = dict(harpsichord=harpsichord, clavinet=clavinet, pianet_t=pianet_t, dream_ep=dream_ep)

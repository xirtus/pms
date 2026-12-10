"""Free reeds and organs: accordion, bandoneon, harmonica, pump organ, tonewheel console, pipe organ."""
from keys import *

PEARL = Coat("#a5121f", "#2c0308", .62, .07); CLOTH = Coat("#1b1b20", "#050506", .12, .5); ROSW = Coat("#3a170d", "#0c0302", .6, .08); ROSW.grain, ROSW.grainop = "walnut", .6
PALE = Coat("#b98549", "#42240f", .3, .16); PALE.grain, PALE.grainop = "walnut", .55
TIN = Metal("#0c0d0f", "#2b2e32", "#5d6267", "#94999d", "#bfc3c5", "#dfe1e1", "#f7f7f5", "#ffffff", rough=.16)


def bellows(c, x0, x1, H, D, n, arch=0, trim=GOLD, cloth=CLOTH):
    """Folds of card and cloth: each pleat has a face turned left and a face turned right."""
    a = c.a; w = (x1 - x0) / n; dp = 3.4; up = lambda x: arch * math.sin(math.pi * (x - x0) / (x1 - x0))
    for i in range(n):
        xa, xm, xb = x0 + i * w, x0 + (i + .5) * w, x0 + (i + 1) * w; ua, um, ub = up(xa), up(xm), up(xb)
        c.face([(xa, H + ua - dp, dp), (xm, H + um, 0), (xm, H + um, D), (xa, H + ua - dp, D - dp)], cloth, (-.5, .85, 0), 0); c.face([(xm, H + um, 0), (xb, H + ub - dp, dp), (xb, H + ub - dp, D - dp), (xm, H + um, D)], cloth, (.5, .85, 0), 0, dark=.4)
        c.face([(xa, ua + dp, dp), (xm, um, 0), (xm, H + um, 0), (xa, H + ua - dp, dp)], cloth, (-.75, .1, -.66), 0); c.face([(xm, um, 0), (xb, ub + dp, dp), (xb, H + ub - dp, dp), (xm, H + um, 0)], cloth, (.75, .05, -.66), 0, dark=.45)
        a.line(c([(xm, um + 1, -.1), (xm, H + um - 1, -.1)]), hexc(mix(trim.ramp(np.array([.5]))[0], "#000", .15)), 1.2, .95); a.line(c([(xm, H + um, 0), (xm, H + um, D)]), hexc(trim.ramp(np.array([.5]))[0]), 1.0, .6); a.line(c([(xb, ub + dp, dp), (xb, H + ub - dp, dp)]), "#000", 1.4, .8)
        for yy in (um, H + um): q = c([(xm - w * .36, yy + (4 if yy < 20 else -4), 1.2), (xm, yy, -.2), (xm + w * .36, yy + (4 if yy < 20 else -4), 1.2), (xm, yy + (9 if yy < 20 else -9), -.2)]); a.slab(q, trim, lip=.5)


def accordion(a):
    W, H, D = 168, 112, 44; c = Cam(a, -22, 11, 2.2, 400, 152, at=(W / 2, H / 2, D / 2), dist=760); floor(c, [(-6, -8), (W + 6, -8), (W + 12, D + 8), (6, D + 8)], .8, 9, -4)
    c.box(128, W, 0, H, 0, D, PEARL, .3, "ft"); bellows(c, 72, 128, H - 5, D - 1, 13)
    c.box(26, 72, 0, H, 0, D, PEARL, .3, "ft")
    for x in (71, 128.6): c.box(x - 1, x + 1.4, -.5, H + .5, -.7, D, CHRM, .4, "ft")
    # grille: long chrome-rimmed louvres over black felt
    g = c([(v[0], v[1], -.2) for v in rounded([(31, 8), (66, 8), (66, 88), (31, 98)], 5)]); a.path(P(g), "#08080a"); a.group('clip-path="%s"' % a.clip(P(g)))
    for k in range(13): y = 10 + 7 * k; a.tube(c([(28, y, -.3), (48, y + 4.2, -.3), (70, y, -.3)]), 2.6, CHRM, .5, step=8)
    a.end(); a.path(P(g), stroke="#fff", stroke_width=2.2, opacity=.75); a.path(P(g), stroke="#6d747c", stroke_width=.8)
    for k in range(9): x = 30 + 4.3 * k; c.box(x, x + 3.5, 101, 106, -1.8, 0, W_KEY if k % 3 else BLACK, .3, "lft"); u, v = c([(x + 1.7, 103.5, -1.9)])[0]; a.ell(u, v, 1.1, 1.1, "#c62828" if k % 3 else "#f0d9a6")
    # piano keyboard stands upright at the player's right hand
    c.box(0, 26, 1, H - 1, 5, D - 6, PEARL, .3, "lft"); n, k0 = 24, (H - 8) / 24; c.box(-1, 25, 3.4, H - 3.6, -1, 5, BLACK, 0, "lft")
    for i in range(n): y = 4 + i * k0; c.box(-2.6, 24, y + .16, y + k0 - .16, -3.4, 0, W_KEY, .12, "lft")
    for i in range(n - 1):
        if (i + 5) % 7 in (2, 6): continue
        y = 4 + (i + 1) * k0; q = c([(9, y - 1.0, -3.5), (24, y - 1.0, -3.5), (24, y + 1.5, -3.5), (9, y + 1.5, -3.5)]); a.path(P([(u + 1.5, v + 2) for u, v in q]), "#000", opacity=.4); c.box(8.4, 24, y - 1.25, y + 1.25, -5.8, -3.4, B_KEY, .25, "lft")
    a.path(P(c([(24, 3, -3.6), (26.4, 3, -3.6), (26.4, H - 3, -3.6), (24, H - 3, -3.6)])), "#000", opacity=.45, filter=a.blur(1.4)); c.box(24.6, 27, 1, H - 1, -2, 2, CHRM, .4, "lft")
    for j in range(6):  # bass buttons
        for i in range(17): u, v = c([(137 + j * 4.5, 12 + i * 5.2 + j * 1.1, -.4)])[0]; a.dome(u + .4, v, 3.1, BLACK); a.dome(u, v - .9, 2.4, IVOR)
    c.box(130.6, 134, 4, H - 4, -1.2, 0, CHRM, .4, "lft"); st = c([(W - 1, H - 12, 4), (W + 7, H - 30, 2), (W + 8, H / 2, 1), (W + 6, 28, 2), (W - 1, 12, 4)]); a.tube(smooth(st, 8), 6.2, Coat("#231a17", "#060404", .25), .5)
    hk = c([(22, 4 + k0 * 12, -4)])[0]; a.anchor.update(vkeys=[[round(v, 1) for v in c([(5, 5, -3.4)])[0]], [round(v, 1) for v in c([(5, H - 5, -3.4)])[0]]], bellows=[round(v, 1) for v in c([(100, H / 2, 0)])[0]], grille=[round(v, 1) for v in c([(49, 52, 0)])[0]], buttons=[round(v, 1) for v in c([(148, 56, 0)])[0]])


def bandoneon(a):
    W, H, D = 196, 78, 78; c = Cam(a, -34, 17, 2.0, 404, 160, at=(W / 2, H / 2, D / 2), dist=820); floor(c, [(-10, -10), (W + 8, -10), (W + 8, D + 12), (4, D + 12)], .8, 9, -3); LQ = Coat("#1d0c08", "#050202", .75, .05)
    c.box(170, W, 0, H, 0, D, LQ, .35, "ft"); bellows(c, 30, 168, H - 3, D - 1.5, 24, arch=9, trim=NICK, cloth=Coat("#24262c", "#08090b", .14, .5)); c.box(0, 28, 0, H, 0, D, LQ, .35, "lft")
    for x0, x1 in ((0, 28), (170, W)):
        for y0, y1 in ((0, 5), (H - 5, H)): c.box(x0 - .2, x1 + .2, y0, y1 + .3, -.5, 0, NICK, .5, "lft")
        for x in (x0 + 3, x1 - 3): c.box(x - 3.4, x + 3.4, 0, H, -.6, 0, NICK, .4, "f")
        m = (x0 + x1) / 2; s = [(m, H * .22), (m + 6, H * .34), (m + 2.5, H * .5), (m + 6, H * .66), (m, H * .78), (m - 6, H * .66), (m - 2.5, H * .5), (m - 6, H * .34)]; q = c([(x, y, -.7) for x, y in smooth(s + s[:1], 8)]); a.slab(q, SILV, lip=1); a.ell(*c([(m, H / 2, -.8)])[0], 3, 4, "#0a0a0c")
    # the left end carries the button board and a hand strap
    b = [(-.3, 8, 6), (-.3, 8, D - 6), (-.3, H - 8, D - 6), (-.3, H - 8, 6)]; c.face(b, PALE, (-1, .1, -.1), .3, dark=.3)
    for r in range(5):
        for k in range(8 if r < 4 else 6): y, z = 18 + r * 8.5 + .06 * (k - 3.5) ** 2, 12 + k * 7.6 + (r % 2) * 3.4; u, v = c([(-.5, y, z)])[0]; a.ell(u + 1.6, v + 2, 3.6, 4.4, "#000", opacity=.55); u2, v2 = c([(-3.4, y, z)])[0]; a.tube([(u, v), (u2, v2)], 2.9, IVOR, step=2); a.pearl(u2, v2, 3.1)
    s = c([(-.6, 10, 4), (-9, 26, 2), (-13, H / 2 + 3, 1), (-9, H - 24, 2), (-.6, H - 9, 4)]); a.tube(smooth(s, 8), 5, Coat("#3a2418", "#0c0604", .3), .5)
    a.anchor.update(bellows=[round(v, 1) for v in c([(100, H / 2 + 8, 0)])[0]], buttons=[round(v, 1) for v in c([(0, H / 2, 40)])[0]], grille=[round(v, 1) for v in c([(183, H / 2, 0)])[0]])


def harmonica(a):
    W, D = 176, 46; c = Cam(a, -16, 30, 2.55, 388, 168, at=(W / 2, 10, D / 2), dist=900); floor(c, [(-6, -14), (W + 14, -14), (W + 14, D + 6), (2, D + 6)], .85, 9, -9)
    c.box(0, W, -5, 5, 0, D, Coat("#20150f", "#060302", .5), .3, "lft"); prof = [(0, 5.2), (1.5, 9.5), (6, 13), (14, 15.2), (26, 15.6), (38, 14), (D, 11)]; fine = smooth(prof, 7)
    for (za, ya), (zb, yb) in zip(fine, fine[1:]): c.face([(3, ya, za), (W - 3, ya, za), (W - 3, yb + .05, zb + .1), (3, yb + .05, zb + .1)], CHRM, (0, zb - za, -(yb - ya)), 0)
    side = [(3, y, z) for z, y in fine] + [(3, 5, D), (3, 5, 0)]; c.face(side, CHRM, (-1, .1, -.1), .2, dark=.25); a.line(c([(3, y, z) for z, y in fine]), "#fff", 1.1, .7)
    # an engraved panel of plain scrollwork
    fr = c([(x, 15.5, z) for x, z in rounded([(34, 12), (W - 34, 12), (W - 34, 36), (34, 36)], 6)]); a.path(P(fr), stroke="#4c545d", stroke_width=1.3, opacity=.8); a.path(P([(x, y + 1) for x, y in fr]), stroke="#fff", stroke_width=.8, opacity=.75)
    for s in (-1, 1):
        for k in range(3): m = W / 2 + s * (12 + 17 * k); sp = c([(m + s * r * math.cos(t), 15.6, 24 + r * math.sin(t) * .9) for t, r in ((q / 6, 1 + q * .42) for q in range(16))]); a.line(sp, "#4c545d", 1.2, .85); a.line([(x + .5, y + .9) for x, y in sp], "#fff", .7, .7)
    # mouthpiece: a round chrome bar with twelve holes
    c.box(2, W - 2, -5, 5.4, -3, 0, CHRM, .3, "lft"); mp = [(0, 5.5), (-4.5, 5.2), (-8.4, 3), (-9.6, 0), (-8.4, -3), (-4, -5)]; mf = smooth(mp, 6)
    for (za, ya), (zb, yb) in zip(mf, mf[1:]): c.face([(5, ya, za), (W - 5, ya, za), (W - 5, yb - .05, zb), (5, yb - .05, zb)], CHRM, (0, -(zb - za), (yb - ya)), 0)
    c.face([(5, y, z) for z, y in mf], CHRM, (-1, 0, -.1), .2, dark=.3)
    for k in range(12): x = 15 + (W - 30) * k / 11; u, v = c([(x, 1.4, -9.2)])[0]; a.ell(u, v + .8, 9.4, 7.2, "#fff", opacity=.85); a.ell(u, v, 9.2, 7, "#4a515a"); a.ell(u, v + .4, 7.6, 5.6, a.rad(u, v + 3, 9, [(0, "#2a2320", 1), (.7, "#060505", 1), (1, "#000", 1)])); a.line(arc(u, v, 8.6, 200, 330, 16, 6.4), "#000", 1, .5)
    c.box(W - 2, W + 10, -1.6, 1.6, 4, 12, STEEL, .3, "ft"); p = c([(W + 8, 0, 8), (W + 17, 0, 8)]); a.tube(p, [8, 9.4, 9.4, 8], CHRM, .6, step=2); a.dome(*p[1], 9, CHRM, ry=9.6)
    for x in (8, W - 8): u, v = c([(x, 14, 30)])[0]; a.dome(u, v, 5.2, STEEL, ry=3.8); a.line([(u - 3, v - 1), (u + 3, v + 1)], "#111", 1.1, .9)
    h0, h1 = c([(15, 1.4, -9.2), (W - 15, 1.4, -9.2)]); a.anchor.update(keys_line=[[round(v, 1) for v in h0], [round(v, 1) for v in h1]], grille=[round(v, 1) for v in c([(W / 2, 15.6, 24)])[0]], bellows=[round(v, 1) for v in c([(W / 2, 1.4, -9.2)])[0]], slide=[round(v, 1) for v in p[1]])


def stops(a, c, xs, y, z, r=3.6):
    for x in xs: p = c([(x, y, z), (x, y, z - 4.6)]); a.ell(p[0][0] + 2, p[0][1] + 3.4, r * 1.6, r * 1.5, "#000", opacity=.5, filter=a.blur(1)); a.tube(p, r * .55, EBON, step=2); a.dome(p[1][0], p[1][1], r * 1.5, EBON); a.dome(p[1][0], p[1][1], r * 1.1, IVOR); a.ell(*p[1], r * .5, r * .34, "#5a4630", opacity=.5)


def reed_organ(a):
    W, D, H = 118, 50, 150; c = Cam(a, -24, 13, 1.78, 398, 158, at=(W / 2, H * .5, D * .5), dist=900); floor(c, [(-12, -30), (W + 8, -30), (W + 16, D + 8), (-2, D + 12)], .8, 9)
    M = WALN; c.box(0, W, 0, 68, 8, D, M, .2, "lft"); c.box(-3, W + 3, 0, 7, 2, D, M, .3, "lft")
    # pedals in a dark recess
    q = c([(24, 5, 7.9), (W - 24, 5, 7.9), (W - 24, 34, 7.9), (24, 34, 7.9)]); a.path(P(q), "#060403")
    for x in (30, 63): pd = [(x, 5, -8), (x + 25, 5, -8), (x + 25, 24, 9), (x, 24, 9)]; c.face(pd, Coat("#5b2420", "#1a0807", .06, .8), (0, .6, -1), .2); a.group('clip-path="%s"' % a.clip(P(c(pd)))); [a.line(c([(x, 6 + k * 1.6, -7 + k * 1.45), (x + 25, 6 + k * 1.6, -7 + k * 1.45)]), "#000", .8, .4) for k in range(12)]; a.end(); a.path(P(c(pd)), stroke="#d9b45c", stroke_width=1.6, opacity=.9)
    for x0, x1 in ((5, 21), (W - 21, W - 5)): r = c([(x0, 13, 7.8), (x1, 13, 7.8), (x1, 60, 7.8), (x0, 60, 7.8)]); a.path(P(r), "#000", opacity=.3); a.path(P(r), stroke="#e2b274", stroke_width=1, opacity=.6); s = c([((x0 + x1) / 2, 20, 7.7), (x1 - 3, 30, 7.7), ((x0 + x1) / 2, 37, 7.7), (x1 - 3, 46, 7.7), ((x0 + x1) / 2, 54, 7.7), (x0 + 3, 46, 7.7), ((x0 + x1) / 2, 37, 7.7), (x0 + 3, 30, 7.7), ((x0 + x1) / 2, 20, 7.7)]); a.line(smooth(s, 8), "#1a0a04", 3.4, .8); a.line([(u - .7, v - .9) for u, v in smooth(s, 8)], "#d89b58", 1.1, .8)
    r = c([(24, 40, 7.8), (W - 24, 40, 7.8), (W - 24, 62, 7.8), (24, 62, 7.8)]); a.path(P(r), "#000", opacity=.28); a.path(P(r), stroke="#e2b274", stroke_width=1, opacity=.6)
    for x in (3, W - 3): a.tube(c([(x, 5, -7), (x, 66, -7)]), [6, 6, 4, 6.6, 7, 6, 4.4, 4.4, 6.6, 4, 6, 6.4], M, .5, step=1.8)
    c.box(-2, W + 2, 66, 71, -12, D, M, .35, "lft"); manual(c, 5, W - 5, -9, 11, 74, 36, first=2)
    for x0, x1 in ((-2, 5), (W - 5, W + 2)): c.box(x0, x1, 71, 78, -12, 12, M, .35, "lft")
    c.box(0, W, 71, 96, 12, D, M, .25, "lft"); c.box(3, W - 3, 75, 92, 11, 12, EBON, .2, "ft"); stops(a, c, [9 + k * (W - 18) / 10 for k in range(11)], 84.5, 11)
    c.box(-3, W + 3, 96, 99, 8, D + 1, M, .4, "lft"); c.box(6, W - 6, 99, 138, 30, D, M, .25, "lft")
    r = c([(x, y, 29.8) for x, y in rounded([(36, 104), (W - 36, 104), (W - 36, 133), (36, 133)], 5)]); a.path(P(r), a.lin(*r[0], r[0][0] + 110, r[0][1] - 80, [(0, "#1a222c"), (.4, "#7f90a6"), (.52, "#dfe8f2"), (.62, "#6d7d92"), (1, "#151b24")])); a.path(P(r), stroke="#d9b45c", stroke_width=2.2)
    for x0, x1 in ((11, 31), (W - 31, W - 11)):
        g = c([(x0, 105, 29.8), (x1, 105, 29.8), (x1, 132, 29.8), (x0, 132, 29.8)]); a.path(P(g), "#2a0d0a"); a.group('clip-path="%s"' % a.clip(P(g)))
        for k in range(-4, 9): a.line(c([(x0 + k * 4, 104, 29.6), (x0 + k * 4 + 16, 133, 29.6)]), "#b77c3f", 2, .95); a.line(c([(x0 + k * 4 + 16, 104, 29.6), (x0 + k * 4, 133, 29.6)]), "#8a5528", 2, .95)
        a.end(); a.path(P(g), stroke="#e2b274", stroke_width=1.3, opacity=.8)
    c.box(0, W, 138, 142, 26, D + 1, M, .45, "lft"); cr = [(8, 142), (20, 147), (40, 148), (W / 2, 158), (W - 40, 148), (W - 20, 147), (W - 8, 142)]; c.face([(x, y, 30) for x, y in smooth(cr, 8)], M, (0, .1, -1), .4)
    for x in (4, W - 4): a.tube(c([(x, 142, 34), (x, 154, 34)]), [3.4, 5.5, 4, 2.4, 4, 2.2, .8], M, .4, step=1.2)
    ends(a, c, 5, W - 5, -4, 74, (W / 2, 84, 11)); a.anchor["bellows"] = [round(v, 1) for v in c([(W / 2, 15, 0)])[0]]


def tonewheel_organ(a):
    W, D = 132, 66; c = Cam(a, -20, 24, 2.12, 398, 128, at=(W / 2, 66, 30), dist=720); floor(c, [(-10, -22), (W + 10, -22), (W + 18, D + 12), (-2, D + 14)], .8, 10); M = WALN
    for x, z in ((6, D - 5), (W - 6, D - 5)): a.tube(c([(x, 62, z), (x, 2, z)]), [9, 9, 6, 8, 10, 9.4, 8.4, 7, 6, 8, 7], M, .4, step=1.8)
    c.box(2, W - 2, 8, 13, D - 8, D - 3, M, .2, "lft")
    # pedalboard
    c.box(14, W - 14, 1, 9, 8, 34, M, .3, "lft")
    for k in range(25):
        x = 18 + (W - 36) * k / 24; sh = k % 12 in (1, 3, 6, 8, 10); c.box(x - (1.1 if sh else 1.5), x + (1.1 if sh else 1.5), 4, 9 if sh else 7, -2 if sh else -14, 14 if sh else 10, EBON if sh else PALE, .3, "lft")
    c.box(W * .72, W * .72 + 13, 12, 15, 2, 22, STEEL, .5, "lft"); 
    for x in (6, W - 6): a.tube(c([(x, 62, 2), (x, 2, 2)]), [9, 9, 6, 8, 10, 9.4, 8.4, 7, 6, 8, 7], M, .5, step=1.8)
    c.box(0, W, 58, 74, -6, D, M, .3, "lft"); c.box(-1.5, W + 1.5, 70.5, 74, -9, D, M, .4, "lft")
    manual(c, 11, W - 7, -6, 10, 77, 36, first=2); c.box(8, W - 5, 78, 82, 10, 13, M, .2, "lft"); manual(c, 11, W - 7, 5, 21, 84, 36, first=2)
    for x0, x1 in ((0, 6), (W - 5, W)): pr = [(-7, 74), (-7, 79), (4, 81), (8, 87), (20, 89), (26, 97), (D, 97), (D, 74)]; c.face([(x0, y, z) for z, y in pr], M, (-1, 0, 0), .35); ft = [(z, y) for z, y in pr[:6]]; [c.face([(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], M, (0, zb - za, -(yb - ya)), .3) for (za, ya), (zb, yb) in zip(ft, ft[1:])]
    for y, z in ((77, -4), (84, 7)):  # preset keys in reverse colours
        for k in range(3): c.box(6.6 + k * 1.4, 7.8 + k * 1.4, y - 1, y + .4, z, z + 13, B_KEY, .4, "lft")
    c.face([(6, 85, 21.5), (W - 5, 85, 21.5), (W - 5, 94, 30), (6, 94, 30)], Coat("#2a2c31", "#0a0b0d", .4, .12), (0, 1, -1), .3)
    cols = ("#5a2a16", "#5a2a16", "#f2ead6", "#f2ead6", "#16161a", "#f2ead6", "#16161a", "#16161a", "#f2ead6"); lvl = (8, 8, 8, 6, 3, 4, 2, 1, 3)
    for g in range(2):
        for k in range(9): x = 30 + g * 38 + k * 3.4; L = lvl[k] * .95; p = c([(x, 92, 28), (x, 91.4 - L * .55, 26.4 - L * .72)]); a.tube(p, 1.5, STEEL, .5, step=3); u, v = p[1]; c.box(x - 1.35, x + 1.35, 90 - L * .55, 92 - L * .55, 24.6 - L * .72, 27.4 - L * .72, Coat(cols[k], hexc(mix(cols[k], "#000", .65)), .45, .1), .5, "lft")
    for x in (13, 19, 25, 108, 114, 120): c.box(x - 1.5, x + 1.5, 88, 92.6, 24.4, 27, Coat("#7d1c1a", "#240606", .5) if x > 100 else IVOR, .4, "lft")
    c.box(0, W, 94, 97, 28, D, M, .35, "lft"); rk = [(18, 97, 40), (W - 18, 97, 40), (W - 18, 116, 46), (18, 116, 46)]; c.face(rk, M, (0, .2, -1), .4); c.box(16, W - 16, 97, 99, 36, 41, M, .4, "ft")
    ends(a, c, 11, W - 7, 11, 84, (46, 91, 25)); a.anchor["drawbars"] = [[round(v, 1) for v in c([(30, 91, 26)])[0]], [round(v, 1) for v in c([(57.2, 91, 26)])[0]]]; a.anchor["drawbars2"] = [[round(v, 1) for v in c([(68, 91, 26)])[0]], [round(v, 1) for v in c([(95.2, 91, 26)])[0]]]


def pipe_organ(a):
    """A five-tower oak front with polished tin pipes over a three-manual console."""
    cx = 400; a.ground(cx, 306, 236, 10, .8); pipes = []
    def pipe(x, y0, y1, w, mt=TIN):
        m = y1 - w * 2.2; a.tube([(x, y0), (x, m)], w, mt, .5, step=30); a.tube([(x, m), (x, y1)], [w, w, w * .9, w * .35], mt, step=2)
        a.ell(x, y0, w * .99, w * .3, "#08090a"); a.line(arc(x, y0, w * .99, 180, 360, 14, w * .3), "#fff", .7, .7); q = [(x - w * .55, m - w * .25), (x, m - w * 1.75), (x + w * .55, m - w * .25)]; a.path(P(smooth(q, 8)), a.lina(x - w, m, x + w, m, [(0, "#fff", .75), (.5, "#9aa0a6", .7), (1, "#3a3e43", .8)])); a.path(P([(x - w * .6, m - w * .25), (x + w * .6, m - w * .25), (x + w * .6, m + w * .12), (x - w * .6, m + w * .12)]), "#060607"); a.line([(x - w * .62, m + w * .22), (x + w * .62, m + w * .22)], "#fff", .9, .8); pipes.append([round(x, 1), round(y0, 1), round(y1, 1)])
    def board(x0, y0, x1, y1, e=.5): q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; a.wood(P(q), ("#9a6231", "#6d3f1b", "#3c1f0b", "#1a0c04"), (x0, y0, x1 - x0, y1 - y0), "walnut", .75, min(9, (x1 - x0) * .3, (y1 - y0) * .3), turn=90 if y1 - y0 > x1 - x0 else 0); a.line([(x0 + .5, y0 + .6), (x1 - .5, y0 + .6)], "#ffdca6", .9, .55); a.line([(x0, y1), (x1, y1)], "#000", 1, .6)
    [a.path(P([(x0, y0), (x1, y1), (x1, 226), (x0, 226)]), "#0a0604") for x0, y0, x1, y1 in ((cx - 200, 60, cx - 102, 60), (cx - 102, 124, cx - 48, 90), (cx - 48, 28, cx + 48, 28), (cx + 48, 90, cx + 102, 124), (cx + 102, 60, cx + 200, 60))]; base = 222
    def flat(x0, x1, ys, w):
        n = len(ys); [pipe(x0 + (x1 - x0) * (i + .5) / n, y, base - 4 - 8 * abs((i + .5) / n - .5) * 2, w) for i, y in enumerate(ys)]
    for s in (-1, 1):
        lo, hi = sorted((cx + s * 48, cx + s * 100)); ys = [92, 98, 104, 110, 116, 122]; flat(lo + 4, hi - 4, ys if s > 0 else ys[::-1], 3.5)
        lo, hi = sorted((cx + s * 146, cx + s * 196)); ys = [70, 63, 58, 63, 70]; flat(lo + 4, hi - 2, ys, 4.5)
    for s in (-1, 1): flat(*sorted((cx + s * 104, cx + s * 142)), [62, 54, 62], 5.8)
    flat(cx - 44, cx + 44, [58, 42, 30, 24, 30, 42, 58], 6)
    for x0, x1, y in ((cx - 48, cx + 48, 18), (cx - 146, cx - 102, 44), (cx + 102, cx + 146, 44), (cx - 202, cx - 148, 50), (cx + 148, cx + 202, 50)):
        for x in (x0, x1): board(x - 3.4, y + 8, x + 3.4, base + 6)
        m = (x0 + x1) / 2; h = (x1 - x0) * .13; q = smooth([(x0 - 7, y + 10), (x0 + 4, y + 1), (m - (x1 - x0) * .18, y - h * .4), (m, y - h - 3), (m + (x1 - x0) * .18, y - h * .4), (x1 - 4, y + 1), (x1 + 7, y + 10)], 8); a.soft(q, 5, .5); a.wood(P(q), ("#a56a35", "#74451e", "#40220d", "#1a0c04"), (x0 - 7, y - h - 4, x1 - x0 + 14, h + 16), "walnut", .7, 5); a.line(q, "#ffe0ac", 1, .6)
        for k in range(9): x = x0 + 4 + (x1 - x0 - 8) * k / 8; a.path(P(smooth([(x - 3.4, y + 10), (x, y + 18 + 4 * (k % 2)), (x + 3.4, y + 10)], 6)), a.lin(x - 3, y, x + 3, y, [(0, "#f2d184"), (.5, "#b4822f"), (1, "#4e3210")]))
        a.tube([(m, y - h - 3), (m, y - h - 14)], [3, 4.4, 2.6, 1.2], GOLD, .4, step=1.2)
    board(cx - 208, 222, cx + 208, 234); a.path(P([(cx - 196, 234), (cx + 196, 234), (cx + 196, 302), (cx - 196, 302)]), "#140a05")
    for k in range(8): x = cx - 198 + 49.6 * k; (k in (3, 4)) or (board(x, 235, x + 48, 303), [a.path(P(r), stroke=col, stroke_width=w_, opacity=o) for r, col, w_, o in (([(x + 7, 243), (x + 41, 243), (x + 41, 295), (x + 7, 295)], "#000", 2.4, .5), ([(x + 8, 244.4), (x + 41.6, 244.4), (x + 41.6, 296), (x + 8, 296)], "#e0a762", .8, .6))])
    # console: music desk, stop jambs, three stepped manuals, pedals
    a.path(P([(cx - 52, 236), (cx + 52, 236), (cx + 52, 304), (cx - 52, 304)]), "#080504"); board(cx - 44, 238, cx + 44, 252)
    for s in (-1, 1):
        for r in range(6): [a.dome(cx + s * (48.5 + 0 * q), 242 + 6.2 * r, 2.3, IVOR) for q in (0,)]
    for j, y in enumerate((255, 262, 269.5)):
        w = 37 + 2.2 * j; a.path(P([(cx - w, y), (cx + w, y), (cx + w + 1.4, y + 5.6), (cx - w - 1.4, y + 5.6)]), a.lina(0, y, 0, y + 5.6, [(0, "#8d8574", 1), (.35, "#efe8d6", 1), (1, "#fffaf0", 1)])); n = 36
        for i in range(n + 1): x = cx - w + 2 * w * i / n; a.line([(x, y), (x, y + 5.6)], "#222", .5, .7)
        for i in range(n - 1): (i + 2) % 7 in (2, 6) or a.path(P([(cx - w + 2 * w * (i + .74) / n, y), (cx - w + 2 * w * (i + 1.26) / n, y), (cx - w + 2 * w * (i + 1.26) / n, y + 3.3), (cx - w + 2 * w * (i + .74) / n, y + 3.3)]), "#101012")
        a.path(P([(cx - w - 1.4, y + 5.6), (cx + w + 1.4, y + 5.6), (cx + w + 1.4, y + 7.2), (cx - w - 1.4, y + 7.2)]), "#3a1d0c")
    board(cx - 46, 277, cx + 46, 283)
    for k in range(27): x = cx - 36 + 72 * k / 26; sh = k % 12 in (1, 3, 6, 8, 10); a.tube([(x, 289), (x + (x - cx) * .05, 296 if sh else 303)], 1.1, EBON if sh else PALE, .3, step=20)
    board(cx - 34, 306 - 2, cx + 34, 310); board(cx - 206, 302, cx - 52, 308); board(cx + 52, 302, cx + 206, 308)
    a.path(P([(cx - 120, 30), (cx - 30, 30), (cx - 130, 220), (cx - 220, 220)]), "#fff", opacity=.05, filter=a.blur(12)); a.anchor.update(keys_line=[[cx - 41, 272], [cx + 41, 272]], hammer=[cx, 245], strike_x=cx, strike_y=272, pipes=sorted(pipes))


ALL = dict(accordion=accordion, bandoneon=bandoneon, harmonica=harmonica, reed_organ=reed_organ, tonewheel_organ=tonewheel_organ, pipe_organ=pipe_organ)

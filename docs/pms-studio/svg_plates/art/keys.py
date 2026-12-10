"""Pianos, acoustic and electric."""
from solid import *

WALN = Coat("#8a5128", "#24100a", .4, .12)
OAK = Coat("#a8713a", "#3a1e0c", .24, .2)
MAHO = Coat("#6d2a17", "#1a0604", .5, .09)
TOLX = Coat("#26272b", "#08080a", .16, .5)
CREM = Coat("#d8c9a4", "#5c5039", .3, .2)
REDP = Coat("#8d1a1c", "#2a0506", .45, .14)
for m_, k_, o_ in ((WALN, "walnut", .6), (OAK, "walnut", .75), (MAHO, "flame", .45)): m_.grain, m_.grainop = k_, o_
W_KEY, B_KEY = Coat("#f8f4e8", "#8d8674", .3, .1, .42), Coat("#26262b", "#050506", .6, .1)


def manual(c, x0, x1, z0, z1, y, n=52, rev=False, first=5, lip=2.2):
    """Keys with their own fronts, shadows and bevels; rev swaps ebony and ivory the old Viennese way."""
    a = c.a; nat, sh = (B_KEY, Coat("#efe6cf", "#8a7d60", .3)) if rev else (W_KEY, B_KEY); w = (x1 - x0) / n
    c.face([(x0, y - lip, z0), (x1, y - lip, z0), (x1, y, z0), (x0, y, z0)], nat, (0, 0, -1), 0, dark=.25); q = c.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], nat, (0, 1, 0), 0)
    for i in range(n + 1): p = c([(x0 + i * w, y - lip, z0), (x0 + i * w, y, z0), (x0 + i * w, y, z1)]); a.line(p, "#000" if not rev else "#5a5a60", .7, .62, "butt"); a.line([(u + .7, v) for u, v in p[1:]], "#fff", .4, .5 if not rev else .2, "butt")
    a.line(c([(x0, y, z0), (x1, y, z0)]), "#fff", .8, .8 if not rev else .4)
    for i in range(n - 1):
        if (i + first) % 7 in (2, 6): continue
        xc = x0 + (i + 1) * w; h = w * .29; zf = z0 + (z1 - z0) * .36; p = c([(xc - h, y, zf), (xc + h, y, zf), (xc + h * 2.6, y, z1), (xc + h * .9, y, z1)]); a.path(P(p), "#000", opacity=.34)
        c.box(xc - h, xc + h, y, y + 1.5, zf, z1, sh, .0, "rft"); a.line(c([(xc - h * .5, y + 1.5, zf + .4), (xc - h * .5, y + 1.5, z1)]), "#fff", .5, .55 if not rev else .9)
    s = c([(x0, y, z1 - 2.6), (x1, y, z1 - 2.6), (x1, y, z1), (x0, y, z1)]); a.path(P(s), "#000", opacity=.5, filter=a.blur(1.2))


def leg(c, x, z, y1, mat, w=5.5, turned=False, caster=True, w2=None):
    a = c.a; w2 = w2 or w * .62; p, q = c([(x, y1, z), (x, 5 if caster else 0, z)]); k = c.k * 1.0
    if turned: a.tube([p, q], [w * k * v for v in (1.1, 1.1, .8, 1.05, 1, .92, .84, .76, .7, .64, .58, .52, .66, .5)], mat, .4, step=1.8)
    else: c.box(x - w, x + w, y1 - 8, y1, z - w, z + w, mat); f_ = [(x - w * .8, y1 - 8, z - w * .8), (x + w * .8, y1 - 8, z - w * .8), (x + w2, 6, z - w2), (x - w2, 6, z - w2)]; r_ = [(x + w * .8, y1 - 8, z - w * .8), (x + w * .8, y1 - 8, z + w * .8), (x + w2, 6, z + w2), (x + w2, 6, z - w2)]; c.face(r_, mat, (1, -.06, 0)); c.face(f_, mat, (0, -.06, -1))
    if caster: u, v = c([(x, 3, z)])[0]; a.tube([(u, v - 5.5 * k), (u, v - 1 * k)], [3.4 * k, 2.6 * k], LACQ, step=1.4); a.dome(u, v + .4 * k, 3.4 * k, LACQ)


def floor(c, pts, op=.75, b=10, y=0): c.a.path(P(c([(x, y, z) for x, z in pts])), c.a.lina(0, 0, 0, 319, [(0, "#000", 1), (.84, "#000", 1), (1, "#000", 0)]), opacity=op, filter=c.a.blur(b))


def grand(a, mat, W=150, D=272, H=101, cam=(42, 20, 1.30, 384, 138), lid=38, iron=True, rev=False, turned=False, n=52, legs=None, deep=30):
    c = Cam(a, *cam, at=(W * .55, 96, D * .42)); S = lambda x, z: (x * W / 150, z * D / 272); plan = [S(*p) for p in bez((150, -3), (150, 30), (150, 60), (150, 84), (150, 112), (128, 118), (110, 142), (94, 164), (90, 200), (78, 232), (68, 258), (48, 272), (28, 272), (8, 272), (0, 258), (0, 236), n=9)] + [S(0, 120), S(0, -3)]
    Y0, Y1 = H - deep, H; floor(c, [S(*p) for p in ((-6, 0), (4, 262), (50, 286), (110, 190), (170, 112), (172, 6), (150, -6), (10, -8))], .8, 8)
    for x, z in (legs or ((14, 16), (46, 236), (136, 20)))[:2]: leg(c, *S(x, z), Y0, mat, turned=turned, caster=not turned)
    # lyre and pedals
    if iron:
        m = W / 2; c.box(m - 14, m + 14, Y0 - 5, Y0, 14, 24, mat); [a.tube(c([(m + s * 8, Y0 - 5, 19), (m + s * 9, 14, 19)]), 2.1 * c.k, mat, .3, step=5) for s in (-1, 1)]; c.box(m - 15, m + 15, 8, 15, 12, 24, mat); [a.tube(c([(m + 7 * s, 8.5, 13), (m + 7 * s, 6.5, 2), (m + 7 * s, 6, -3)]), [1.3 * c.k, 1.6 * c.k, 2.6 * c.k], LACQ, .4, step=1.6) for s in (-1, 0, 1)]
    # lid, seen from below, with the gold of the plate mirrored in it
    ph = math.radians(lid); top = [p for p in plan if p[1] >= 58 * D / 272]; L3 = [(x * math.cos(ph), Y1 + 1 + x * math.sin(ph), z) for x, z in ([(W, 58 * D / 272)] + top + [(0, 58 * D / 272)])]; nrm = (math.sin(ph), -math.cos(ph), 0); q = c(L3); ql = [(u - 1.4, v - 3.4) for u, v in q]; a.path(P(ql), "#000"); a.path(P(ql), a.lin(q[0][0], q[0][1], q[-1][0], q[-1][1], [(0, "#7d8590"), (.5, "#22252a"), (1, "#5a616b")] if iron else [(0, "#a06a3a"), (1, "#4a2712")]))
    c.face(L3, mat, nrm, .3); a.group('clip-path="%s"' % a.clip(P(q))); g = c([(W * .2, Y1 + W * .12, 60), (W * .7, Y1 + W * .5, 70), (W * .55, Y1 + W * .4, 180), (W * .2, Y1 + W * .15, 250)]); a.path(P(g), "#c98f3a" if iron else "#d9a45c", opacity=.30, filter=a.blur(14)); s = c([(W * .62, Y1 + W * .5, 56), (W * .74, Y1 + W * .59, 56), (W * .5, Y1 + W * .40, 200), (W * .42, Y1 + W * .34, 200)]); a.path(P(s), "#dfe8f5", opacity=.16, filter=a.blur(5)); a.end()
    # inside: far wall, soundboard, plate, strings, dampers
    ins = [(W * .5 + (x - W * .5) * .955, 12 + (z - 12) * .975) for x, z in plan if z > 20]; yb = Y1 - 11; board_ = P(c([(x, yb, z) for x, z in ins])); wall_ = [(x, z) for x, z in ins]; a.path(P(c([(x, Y1, z) for x, z in plan if z > 19 * D / 272])), "#0b0806"); rimc = Coat("#7a3a1c", "#1d0903", .3); [a.path(P(c([(xa, yb, za), (xb, yb, zb), (xb, Y1, zb), (xa, Y1, za)])), hexc(c.light(rimc, (1, 0, .2), [(xa, yb + 5, za)])[0]), stroke=hexc(c.light(rimc, (1, 0, .2), [(xa, yb + 5, za)])[0]), stroke_width=.5) for (xa, za), (xb, zb) in zip(wall_, wall_[1:]) if xb <= xa + .01]
    b = c([(x, yb, z) for x, z in ins]); xs = [p[0] for p in b]; ys = [p[1] for p in b]; a.wood(board_, ("#c98a3c", "#a3692a", "#74431a", "#3c1e0a", "#160802"), (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)), "spruce", .3, 7, turn=-32)
    a.group('clip-path="%s"' % a.clip(board_)); G = GOLD if iron else Coat("#b98a50", "#4a2c10", .3); gy = yb + 4
    def bar(p0, p1, w): d = np.subtract(p1, p0); n_ = np.array([-d[1], d[0]]) / (np.hypot(*d) + 1e-9) * w; pts = [(p0[0] + n_[0], p0[1] + n_[1]), (p1[0] + n_[0], p1[1] + n_[1]), (p1[0] - n_[0], p1[1] - n_[1]), (p0[0] - n_[0], p0[1] - n_[1])]; a.path(P([(u + 2, v + 5) for u, v in c([(x, gy, z) for x, z in pts])]), "#000", opacity=.45, filter=a.blur(1.6)); c.face([(x, gy, z) for x, z in pts], G, (-.15, 1, .1), .3, dark=.22)
    if iron: c.face([(4, gy, 26), (W - 4, gy, 26), (W - 4, gy, 52), (4, gy, 52)], GOLD, (-.1, 1, .12), .5); a.path(P(c([(x, gy + .3, z) for x, z in ((5, 50), (W - 5, 50), (W - 5, 55), (5, 55))])), "#7d1d1a")
    ends = [(x, z) for x, z in ins if z > 60][:-2]; pts = np.array(ends[::-1]); Lp = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    for i in range(70 if iron else 46):
        u = i / (69 if iron else 45); x = 8 + (W - 16) * u; t = .10 + .84 * u ** .9; e = [np.interp(t * Lp[-1], Lp, pts[:, k]) for k in (0, 1)]; p = c([(x, gy + 2.4, 40), (e[0], gy + 1.6, e[1] - 4)]); a.line(p, "#f3dfae" if u > .3 else "#c98a4a", .55 if u > .3 else .95, .72 if u > .3 else .9)
    if iron:
        for u, v in ((.10, .24), (.30, .45), (.52, .64), (.74, .82)): e = [np.interp(v * Lp[-1], Lp, pts[:, k]) for k in (0, 1)]; bar((8 + (W - 16) * u, 50), e, 3.8)
        edge_ = [(W * .5 + (x - W * .5) * .9, 12 + (z - 12) * .945) for x, z in plan if z > 60]; a.line(c([(x, gy, z) for x, z in edge_]), "#2a1a08", 12 * c.k, .6); a.line(c([(x, gy + 1, z) for x, z in edge_]), "#a87d36", 9.4 * c.k); a.line([(u - .6, v - 1.2) for u, v in c([(x, gy + 1, z) for x, z in edge_])], "#f0d596", 2.6 * c.k, .8)
        for k in range(88): x = 7 + (W - 14) * k / 87; u, v = c([(x, gy + 2, 30 + 5 * (k % 3))])[0]; a.ell(u, v, .9, .9, "#dfe4ea")
        for k in range(66): x = 7 + (W * .78) * k / 65; c.box(x - .7, x + .7, gy + 3, gy + 8, 58 + x * .1, 66 + x * .1, BLACK, 0, "rft")
    else: [c.box(x - .5, x + .5, gy + 1, gy + 5, 52, 58, WALN, 0, "rft") for x in np.linspace(8, W - 8, 50)]
    a.end()
    # prop, then the near side of the case
    tp = (W * .80 * math.cos(ph), Y1 + 1 + W * .80 * math.sin(ph), 92 * D / 272); a.tube(c([(W - 5, Y1 - 4, 96 * D / 272), tp]), 1.7 * c.k, mat if not iron else BLACK, .5, step=8)
    c.wall(plan, Y0, Y1, mat); rim_ = [(W * .5 + (x - W * .5) * .955, 12 + (z - 12) * .975) for x, z in plan]; ring = P(c([(x, Y1, z) for x, z in plan])) + P(c([(x, Y1, z) for x, z in rim_][::-1])); a.path(ring, a.lin(*c([(0, Y1, 0)])[0], *c([(W, Y1, D * .6)])[0], [(0, "#4a4f57"), (.3, "#16181b"), (.6, "#8b95a3"), (1, "#1d2024")] if iron else [(0, "#c48a52"), (.4, "#6a3a1a"), (.7, "#d8a066"), (1, "#54290f")]), fill_rule="evenodd"); a.line(c([(x, Y1, z) for x, z in plan[:-1]]), "#fff", .8, .45)
    if iron: a.line(c([(x, Y0 + 3, z) for x, z in plan[:60]]), "#fff", .6, .16)
    x, z = (legs or ((14, 16), (46, 236), (136, 20)))[2]; leg(c, *S(x, z), Y0, mat, turned=turned, caster=not turned)
    # keyboard end: fallboard, keys, cheeks, slip, desk
    fb = [(7, Y1 - 24, 17), (W - 7, Y1 - 24, 17), (W - 7, Y1 - 3, 23), (7, Y1 - 3, 23)]; c.face([(0, Y1, 20), (W, Y1, 20), (W, Y1, 34), (0, Y1, 34)], mat, (0, 1, 0)); c.face(fb, mat, (0, .28, -1), .3); a.line(c([(8, Y1 - 23.4, 17), (W - 8, Y1 - 23.4, 17)]), "#7c1c1a", 1.6, .9)
    yk = Y1 - 26; manual(c, 8, W - 8, 1.5, 17, yk, n, rev)
    for x0, x1 in ((0, 8), (W - 8, W)): c.face([(x0, Y0, -3), (x1, Y0, -3), (x1, Y1 - 16, -3), (x0, Y1 - 16, -3)], mat, (0, 0, -1), .25); c.face([(x0, Y1 - 16, -3), (x1, Y1 - 16, -3), (x1, Y1 - 12, 12), (x1, Y1, 20), (x0, Y1, 20), (x0, Y1 - 12, 12)], mat, (0, 1, -.35), .25)
    c.face([(8, Y0, -2), (W - 8, Y0, -2), (W - 8, yk - 1.6, -2), (8, yk - 1.6, -2)], mat, (0, 0, -1), .3); c.face([(8, yk - 1.6, -2), (W - 8, yk - 1.6, -2), (W - 8, yk - 1.6, 1.5), (8, yk - 1.6, 1.5)], mat, (0, 1, 0), .2)
    m = W * .46; dk = [(m - 34, Y1 + 1, 34), (m + 34, Y1 + 1, 34), (m + 36, Y1 + 14, 38), (m + 30, Y1 + 25, 41), (m, Y1 + 27, 41.6), (m - 30, Y1 + 25, 41), (m - 36, Y1 + 14, 38)]; a.path(P([(u + 4, v + 5) for u, v in c(dk)]), "#000", opacity=.5, filter=a.blur(3)); c.face(dk, mat, (0, .35, -1), .4)
    q = c([(W / 2, yk, 8)])[0]; k0, k1 = c([(8, yk, 8), (W - 8, yk, 8)]); a.anchor.update(keys_line=[[round(v, 1) for v in k0], [round(v, 1) for v in k1]], lid=[[round(v, 1) for v in c([(0, Y1, 150 * D / 272)])[0]], [round(v, 1) for v in c([(W * math.cos(ph), Y1 + W * math.sin(ph), 60 * D / 272)])[0]]], hammer=[round(v, 1) for v in c([(W * .5, gy + 4, 60)])[0]], strike_x=round(q[0], 1), strike_y=round(q[1], 1))


def concert_grand(a): grand(a, BLACK)
def fortepiano(a): grand(a, WALN, W=122, D=222, H=88, cam=(42, 20, 1.46, 388, 138), lid=40, iron=False, rev=True, turned=True, n=43, deep=20)


def upright_(a, mat, felt=False, honky=False, cam=(-26, 13, 1.98, 396, 156)):
    """The front panel is off: you look straight at hammers, strings and (in one of them) the felt rail."""
    W, D, H = 150, 56, 118; c = Cam(a, *cam, at=(W / 2, H * .52, D * .4)); floor(c, [(-14, -44), (W + 10, -44), (W + 20, D + 6), (-4, D + 14)], .8, 10); Z = 0
    c.box(0, W, 0, H, Z, D, mat, .2, "lft")
    # opening with the harp inside
    x0, x1, y0, y1 = 9, W - 9, 72, H - 7; c.face([(x0, y0, Z - .1), (x1, y0, Z - .1), (x1, y1, Z - .1), (x0, y1, Z - .1)], BLACK, (0, 0, -1), 0, dark=.7); cl = a.clip(P(c([(x0, y0, Z), (x1, y0, Z), (x1, y1, Z), (x0, y1, Z)]))); a.group('clip-path="%s"' % cl); zi = 9
    c.face([(x0 - 4, y0 - 4, zi), (x1 + 4, y0 - 4, zi), (x1 + 4, y1 + 2, zi), (x0 - 4, y1 + 2, zi)], GOLD, (.05, .3, -1), 0, dark=.45); c.face([(x0 - 4, y1 - 9, zi - 1), (x1 + 4, y1 - 9, zi - 1), (x1 + 4, y1 + 3, zi - 1), (x0 - 4, y1 + 3, zi - 1)], GOLD, (0, .55, -1), .5)
    for k in range(88): x = x0 + 2 + (x1 - x0 - 4) * k / 87; u, v = c([(x, y1 - 2.6 - 2.2 * (k % 3), zi - 2)])[0]; a.ell(u + .6, v + .8, 1.5, 1.5, "#000", opacity=.5); a.dome(u, v, 1.15, STEEL, rim=False); a.line(c([(x, y1 - 9, zi - 1), (x + (2 if k > 24 else -5), y0 - 3, zi - 1)]), "#f0d9a6" if k > 24 else "#c07a3c", .6 if k > 24 else 1.1, .8)
    s = c([(x0, y0 - 2, zi - 1), (x1, y0 - 2, zi - 1), (x1, y0 + 16, zi - 1), (x0, y0 + 16, zi - 1)]); a.path(P(s), "#000", opacity=.6, filter=a.blur(6))
    for k in range(88):
        x = x0 + 2 + (x1 - x0 - 4) * k / 87; yy = y0 + 15; a.line(c([(x, y0 - 2, zi - 5), (x, yy, zi - 5.5)]), "#caa06a", 1.2, .95); c.box(x - .52, x + .52, yy - 1.2, yy + 2.6, zi - 6.5, zi - 2.4, Coat("#efe9dc", "#8d8270", .1), 0, "lft"); p = c([(x - .5, yy + .2, zi - 2.6), (x + .5, yy + .2, zi - 2.6)]); a.line(p, "#9c2b26", 1, .9)
        if honky: u, v = c([(x, yy + .9, zi - 1.8)])[0]; a.ell(u, v, .75, .75, "#f2f4f6")
    c.face([(x0 - 4, y0 + 4, zi - 8), (x1 + 4, y0 + 4, zi - 8), (x1 + 4, y0 + 8, zi - 8), (x0 - 4, y0 + 8, zi - 8)], mat, (0, .3, -1), .3)
    if felt: fp = [(x0 - 2, y0 + 20, zi - 4), (x1 + 2, y0 + 20, zi - 4), (x1 + 2, y0 + 33, zi - 3), (x0 - 2, y0 + 33, zi - 3)]; a.path(P([(u + 1, v + 4) for u, v in c(fp)]), "#000", opacity=.5, filter=a.blur(3)); c.face(fp, Coat("#b8433a", "#4a120f", .02, .9), (0, .2, -1), 0); a.group('clip-path="%s" opacity=".5"' % a.clip(P(c(fp)))); q = c(fp); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s"/>' % (*map(f, (q[0][0], min(p[1] for p in q), q[1][0] - q[0][0], 60)), a.grain("burl"))); a.end(); [c.box(x, x + 2, y0 + 19, y0 + 35, zi - 5, zi - 2, CHRM, .2, "lft") for x in (x0 + 8, W / 2, x1 - 10)]
    a.path(P(c([(x0, y1, Z), (x1, y1, Z), (x1, y1 - 7, Z), (x0, y1 - 7, Z)])), "#000", opacity=.65, filter=a.blur(4)); a.end(); a.path(P(c([(x0, y0, Z), (x1, y0, Z), (x1, y1, Z), (x0, y1, Z)])), stroke="#000", stroke_width=1.6, opacity=.7); a.path(P([(u + .8, v + 1) for u, v in c([(x0, y0, Z), (x1, y0, Z), (x1, y1, Z), (x0, y1, Z)])]), stroke="#fff", stroke_width=.7, opacity=.25)
    c.box(-2.5, W + 2.5, H, H + 3.4, -3, D + 1, mat, .35, "lft")
    # lower panel with moulding, then the key shelf
    for m in ((10, 12, 53), (14, 16, 49)): a.path(P(c([(m[0], m[1], -.1), (W - m[0], m[1], -.1), (W - m[0], m[2], -.1), (m[0], m[2], -.1)])), stroke="#000", stroke_width=1.3, opacity=.5); a.path(P([(u + .7, v + .9) for u, v in c([(m[0], m[1], -.1), (W - m[0], m[1], -.1), (W - m[0], m[2], -.1), (m[0], m[2], -.1)])]), stroke="#fff", stroke_width=.7, opacity=.22)
    q = c([(0, 0, 0), (W, 0, 0), (W, 56, 0), (0, 56, 0)]); a.group('clip-path="%s" opacity=".5"' % a.clip(P(q))); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s"/>' % (*map(f, (q[0][0] - 4, q[3][1] - 20, q[1][0] - q[0][0] + 8, 150)), a.grain("walnut"))); a.path(P(c([(0, 58, 0), (W, 58, 0), (W, 40, 0), (0, 40, 0)])), "#000", opacity=.8, filter=a.blur(8)); a.end()
    ZK = -30; c.box(0, W, 56, 62, ZK, 0, mat, .3, "lft"); c.face([(6, 63.5, -7), (W - 6, 63.5, -7), (W - 6, 72, -1), (6, 72, -1)], mat, (0, .6, -1), .4); a.line(c([(7, 63.8, -7.4), (W - 7, 63.8, -7.4)]), "#8c201c", 1.6, .9); manual(c, 7, W - 7, ZK + 4, -7.5, 64, 52)
    for x_ in ((0, 7), (W - 7, W)): c.box(x_[0], x_[1], 60, 68, ZK, -1, mat, .3, "lft")
    for x in (3, W - 8): c.box(x, x + 5, 4, 56, ZK + 1, ZK + 7, mat, .25, "lf") if not honky else a.tube(c([(x + 2.5, 56, ZK + 4), (x + 2.5, 0, ZK + 4)]), [5.4 * c.k * v * .62 for v in (1.1, .7, 1.1, 1, .8, 1, 1.2, .9, .7, .6, 1, .8)], mat, .5, step=2)
    [a.tube(c([(W / 2 + 7 * s, 7, 0), (W / 2 + 7 * s, 5.4, -8), (W / 2 + 7 * s, 4.6, -12)]), [1.6, 2, 3.4], LACQ, .5, step=1.5) for s in (-1, 0, 1)]
    if honky:
        for x in (17, W - 17):  # candle arms
            p = c([(x, 69.5, -2)])[0]; 
        for k in range(14): pass
    k0, k1 = c([(7, 64, -18), (W - 7, 64, -18)]); hm = c([(W / 2, y0 + 16, zi - 5)])[0]; a.anchor.update(keys_line=[[round(v, 1) for v in k0], [round(v, 1) for v in k1]], hammer=[round(hm[0], 1), round(hm[1], 1)], strike_x=round((k0[0] + k1[0]) / 2, 1), strike_y=round((k0[1] + k1[1]) / 2, 1), felt=[round(v, 1) for v in c([(W / 2, y0 + 26, zi - 4)])[0]], lid=[[round(v, 1) for v in c([(0, H, 0)])[0]], [round(v, 1) for v in c([(W, H, 0)])[0]]])


def felt_upright(a): upright_(a, MAHO, felt=True)
def honky_tonk(a): upright_(a, OAK, honky=True)


def rhodes(a):
    """Stage model with the lid off: tone bars, tines and pickups in a row behind the keys."""
    W, D = 132, 58; c = Cam(a, -18, 27, 2.55, 396, 112, at=(W / 2, 66, 24), dist=620); floor(c, [(-10, -14), (W + 10, -14), (W + 16, D + 14), (-4, D + 14)], .75, 12, 26); Y0, Y1 = 64, 82
    for x, z, o in ((8, D - 6, 8), (W - 8, D - 6, 8), (6, 8, -8), (W - 6, 8, -8)): a.tube(c([(x, Y0, z), (x + (-6 if x < 60 else 6), 26, z + o)]), 1.5 * c.k, CHRM, .5, step=12); a.ball(*c([(x + (-6 if x < 60 else 6), 26, z + o)])[0], 4, RUBR)
    a.tube(c([(8, 54, D - 4), (W - 8, 38, D - 2)]), 1.0 * c.k, CHRM, .4, step=12); a.tube(c([(W - 8, 54, D - 4), (8, 38, D - 2)]), 1.0 * c.k, CHRM, .4, step=12)
    c.box(0, W, Y0, Y1, 0, D, TOLX, .16, "lft"); q = c([(5, Y1 + .1, 20), (W - 5, Y1 + .1, 20), (W - 5, Y1 + .1, D - 4), (5, Y1 + .1, D - 4)]); a.path(P(q), "#08090b"); a.group('clip-path="%s"' % a.clip(P(q))); c.face([(5, Y1 - 5, 18), (W - 5, Y1 - 5, 18), (W - 5, Y1 - 5, D), (5, Y1 - 5, D)], Coat("#3a2c1a", "#0d0905", .2), (0, 1, 0), 0)
    for k in range(73):
        x = 8 + (W - 16) * k / 72; L = 26 - 19 * (k / 72) ** .8; c.face([(x - .62, Y1 - 1, 24), (x + .62, Y1 - 1, 24), (x + .62, Y1 - 1, 24 + L), (x - .62, Y1 - 1, 24 + L)], SILV, (.1, 1, -.1 + .02 * (k % 5)), 0); a.line(c([(x - .62, Y1 - 1, 24), (x - .62, Y1 - 1, 24 + L)]), "#000", .5, .6); u, v = c([(x, Y1 - .6, 24 + L * .22)])[0]; a.dome(u, v, 1.15, STEEL, rim=False); a.line(c([(x, Y1 - 2, 24 + L), (x, Y1 - 2, 48)]), "#e8ecf0", .7, .85); c.box(x - .7, x + .7, Y1 - 4, Y1 - 1.5, 48.5, 52.5, Coat("#b0642c", "#3a1a08", .2), 0, "lft")
    a.path(P(c([(5, Y1, 20), (W - 5, Y1, 20), (W - 5, Y1, 24), (5, Y1, 24)])), "#000", opacity=.75, filter=a.blur(3)); a.end(); a.path(P(q), stroke="#c9d0d8", stroke_width=1.5, opacity=.8)
    c.face([(4, Y1 - 4, 12.5), (W - 4, Y1 - 4, 12.5), (W - 4, Y1 + .5, 19.5), (4, Y1 + .5, 19.5)], STEEL, (0, 1, -.8), .6, dark=.34)
    for x in (12, 22): u, v = c([(x, Y1 - 1.6, 16)])[0]; a.ell(u + 1, v + 2, 6, 5, "#000", opacity=.5); a.dome(u, v, 5.4, BLACK, ry=4.6); a.line([(u, v - 1), (u + 1, v - 4)], "#fff", 1, .9)
    c.box(0, W, Y0, Y1 - 10, -3, 0, TOLX, .2, "lft"); manual(c, 6, W - 6, -2.4, 12.6, Y1 - 8.6, 43, first=2)
    for x0, x1 in ((0, 6), (W - 6, W)): c.box(x0, x1, Y0, Y1 - 5, -3, 14, TOLX, .22, "lft")
    for x, y, z in ((0, Y0, -3), (W, Y0, -3), (0, Y1 - 5, -3), (W, Y1 - 5, -3), (0, Y1, D), (W, Y1, D)): a.dome(*c([(x, y, z)])[0], 4.2, CHRM)
    a.line(c([(0, Y0 + 1, -3), (W, Y0 + 1, -3)]), "#d5dbe2", 1.6, .75); 
    ends(a, c, 6, W - 6, 5, Y1 - 8.6, (W / 2, Y1, 34))


def ends(a, c, x0, x1, z, y, h): k0, k1 = c([(x0, y, z), (x1, y, z)]); hm = c([h])[0]; a.anchor.update(keys_line=[[round(v, 1) for v in k0], [round(v, 1) for v in k1]], hammer=[round(hm[0], 1), round(hm[1], 1)], strike_x=round((k0[0] + k1[0]) / 2, 1), strike_y=round((k0[1] + k1[1]) / 2, 1))


def wurlitzer(a):
    """Low console on splayed chrome legs, one-piece lid with two speaker grilles over the keys."""
    W, D = 120, 46; c = Cam(a, -18, 25, 2.7, 396, 112, at=(W / 2, 66, 20), dist=620); M = Coat("#37393f", "#0c0d10", .5, .12); floor(c, [(-8, -10), (W + 10, -10), (W + 14, D + 12), (-2, D + 12)], .75, 12, 24); Y0, Y1 = 64, 73
    for x, z in ((9, D - 6), (W - 9, D - 6), (9, 5), (W - 9, 5)): s = -1 if x < 50 else 1; a.tube(c([(x, Y0, z), (x + 8 * s, 24, z + (6 if z > 20 else -6))]), [1.5 * c.k, .8 * c.k], CHRM, .5, step=10); a.ball(*c([(x + 8 * s, 24, z + (6 if z > 20 else -6))])[0], 3.4, RUBR)
    prof = [(17.5, Y1 + 5), (18.5, Y1 + 13), (21, Y1 + 16.5), (25, Y1 + 18), (34, Y1 + 18), (D, Y1 + 13), (D, Y0)]; side = [(0, y, z) for z, y in [(-4, Y0), (-4, Y1 - 4)] + [(16, Y1 - 2)] + prof]; c.face(side, M, (-1, 0, 0), .25)
    c.face([(0, Y0, -4), (W, Y0, -4), (W, Y1 - 4, -4), (0, Y1 - 4, -4)], M, (0, 0, -1), .3); fine = smooth([(y, z) for z, y in prof[:6]], 6)
    for (ya, za), (yb, zb) in zip(fine, fine[1:]): c.face([(0, ya, za), (W, ya, za), (W, yb + .08, zb), (0, yb + .08, zb)], M, (0, zb - za, -(yb - ya)), 0)
    a.line(c([(0, y, z) for y, z in fine]), "#fff", .9, .35)
    for gx in (16, 74):  # grilles
        g = c([(gx, Y1 + 5.6, 17.6), (gx + 30, Y1 + 5.6, 17.6), (gx + 30, Y1 + 12.4, 18.3), (gx, Y1 + 12.4, 18.3)]); a.path(P(g), "#050506"); [a.line(c([(gx + .6 + 1.2 * k, Y1 + 5.9, 17.5), (gx + .6 + 1.2 * k, Y1 + 12.1, 18.2)]), "#8d959e", 1.1, .8, "butt") for k in range(25)]; a.path(P(g), stroke="#c9d0d8", stroke_width=1.3)
    for x in (54, 63): u, v = c([(x, Y1 + 9, 17.8)])[0]; a.dome(u, v, 6, CHRM); a.dome(u, v, 4, BLACK); a.line([(u, v - 1), (u + 1, v - 4)], "#fff", 1, .9)
    c.face([(5, Y1 - 3.4, 15), (W - 5, Y1 - 3.4, 15), (W - 5, Y1 + 5, 17.6), (5, Y1 + 5, 17.6)], BLACK, (0, .2, -1), .2, dark=.3); manual(c, 6, W - 6, -1.4, 15, Y1 - 2.4, 38, first=5); a.line(c([(6, Y1 - 2, 15), (W - 6, Y1 - 2, 15)]), "#8c201c", 1.4, .9)
    for x0, x1 in ((0, 6), (W - 6, W)): c.box(x0, x1, Y0, Y1 - 1.4, -4, 16, M, .3, "lft")
    a.line(c([(0, Y0 + .6, -4), (W, Y0 + .6, -4)]), "#d5dbe2", 2, .85); ends(a, c, 6, W - 6, 6, Y1 - 2.4, (W / 2, Y1 + 10, 18))


ALL = {k: globals()[k] for k in "concert_grand felt_upright honky_tonk fortepiano rhodes wurlitzer".split()}

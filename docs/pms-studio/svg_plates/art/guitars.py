"""Guitars, electric basses and harps."""
from studio import *
from bowed import outline, fhole, scroll, fiddle, DARKB

SPRU = ("#eebc72", "#d99a4c", "#b8742c", "#7c4413", "#3a1a05")
CEDR = ("#c98148", "#a85f2c", "#7f3f18", "#4a1f09", "#220a02")
ROSE_ = Coat("#4a2418", "#150705", .36, .14)
MAP2 = Coat("#e0ac64", "#7a4a1a", .42, .1)
EBO2 = Coat("#26221f", "#080706", .3, .14)


def board(a, x0, x1, w0, w1, mat, nf=20, nut=True, yc=160, dots=None, over=0, lined=True, kind=None, scale=None, right=True):
    """Fingerboard from the body end x0 to the nut x1, frets at their true spacing."""
    p = [(x0 - over, yc - w0), (x1, yc - w1), (x1, yc + w1), (x0 - over, yc + w0)]; a.path(P(p), "#000", opacity=.55, filter=a.blur(3), transform="translate(1 5)"); a.slab(p, mat)
    if kind: a.group('clip-path="%s" opacity=".4"' % a.clip(P(p))); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s"/>' % (*map(f, (x0 - over, yc - w0, x1 - x0 + over, 2 * w0)), a.grain(kind))); a.end()
    S = scale or (x1 - x0) / .62; w = lambda x: w0 + (w1 - w0) * (x - x0) / (x1 - x0); fx = [x1 - S * (1 - 2 ** (-k / 12)) for k in range(0, nf + 1)]
    for k in (3, 5, 7, 9, 12, 15, 17, 19, 21):
        if k > nf or dots is None: continue
        c = (fx[k] + fx[k - 1]) / 2
        if dots == "block": h = w(c) * .62; g = (fx[k - 1] - fx[k]) * .3; a.path(P([(c - g, yc - h), (c + g, yc - h), (c + g, yc + h), (c - g, yc + h)]), a.lin(c - g, yc - h, c + g, yc + h, [(0, "#f7f4ec"), (.4, "#cfd6d4"), (.6, "#f3eef2"), (1, "#b9bdb6")])); continue
        for dy in ((-.45, .45) if k == 12 else (0,)): a.ell(c, yc + dy * w(c), 2.3, 2.3, a.rad(c - .6, yc + dy * w(c) - .7, 3, [(0, "#ffffff"), (.6, "#d8dbdf"), (1, "#8d9098")]) if dots == "pearl" else "#15110e")
    if lined:
        for k in range(1, nf + 1):
            x = fx[k]
            if x < x0 - over: break
            q = w(x); a.line([(x + .8, yc - q), (x + .8, yc + q)], "#000", 1.5, .45, "butt"); a.line([(x, yc - q), (x, yc + q)], a.lin(0, yc - q, 0, yc + q, [(0, "#fbfcfd"), (.3, "#a8adb4"), (.6, "#e4e7ea"), (1, "#6d7177")]), 1.25, 1, "butt")
    if nut: a.slab([(x1, yc - w1 - .4), (x1 + 3.6, yc - w1 - .4), (x1 + 3.6, yc + w1 + .4), (x1, yc + w1 + .4)], BONE)
    return fx


def wires(a, pts, ws, wound, sh=5):
    for p, w in zip(pts, ws): a.line([(x + 1, y + sh) for x, y in p], "#000", w + .8, .34)
    for p, w, r in zip(pts, ws, wound):
        a.line(p, "#17181a", w + .8, .85)
        if r: a.line(p, "#a9895a" if r == 2 else "#9ea4ab", w); a.line(p, "#f3ead6" if r == 2 else "#f4f6f8", w * .9, .85, "butt", stroke_dasharray=".9 .9"); a.line([(x, y - w * .22) for x, y in p], "#fff", w * .28, .8)
        else: a.line(p, "#f4efe2" if r is None else "#d4d8dc", w, .92); a.line([(x, y - w * .2) for x, y in p], "#fff", w * .35, .9)


def rosette(a, x, y, r0, r1):
    a.ell(x, y, r1, r1, "#2a0f05"); n = 44; rm, h = (r0 + r1) / 2, (r1 - r0)
    for k in range(n):
        t = 2 * math.pi * k / n; c, s = math.cos(t), math.sin(t); q = lambda u, v: (x + (rm + v * h) * math.cos(t + u / rm), y + (rm + v * h) * math.sin(t + u / rm)); e = math.pi * rm / n
        a.path(P([q(-e * .9, 0), q(0, .27), q(e * .9, 0), q(0, -.27)]), "#c9833e" if k % 2 else "#e7c083"); a.path(P([q(-e * .4, 0), q(0, .12), q(e * .4, 0), q(0, -.12)]), "#5c1d0e" if k % 2 else "#2b4a3a")
    for rr, c, w in ((r1 - .4, "#e8cfa0", .9), (r1 - 2, "#120602", 1.1), (r1 - 3.4, "#b9652c", .8), (r0 + .4, "#e8cfa0", .9), (r0 + 2, "#120602", 1.1), (r0 + 3.4, "#b9652c", .8)): a.ell(x, y, rr, rr, "none", stroke=c, stroke_width=w)
    a.ell(x, y, r0, r0, a.lin(x, y - r0, x, y + r0, [(0, "#040201"), (.6, "#120804"), (1, "#3a2010")])); a.group('clip-path="%s"' % a.clip("M%s %sa%s %s 0 1 0 %s 0a%s %s 0 1 0 %s 0Z" % tuple(map(f, (x - r0, y, r0, r0, 2 * r0, r0, r0, -2 * r0)))))
    a.path(P([(x - r0 * .4, y + r0 * .25), (x + r0 * .7, y + r0 * .25), (x + r0 * .7, y + r0 * .8), (x - r0 * .4, y + r0 * .8)]), "#7d5b34", opacity=.42); a.ell(x, y + r0 * .1, r0 * 1.04, r0 * 1.04, "none", stroke="#000", stroke_width=r0 * .5, opacity=.75, filter=a.blur(r0 * .15)); a.end()


def acoustic(a, tone, cut=False, steel=False):
    x0, x1, yc, L = 42, 398, 160, 356; q = lambda u, v: (x0 + u * L, v * L); half = bez(q(0, 0), q(0, .19), q(.05, .385), q(.265, .385), q(.43, .385), q(.50, .272), q(.62, .270), q(.71, .268), q(.75, .298), q(.835, .298), q(.94, .298), q(1.0, .20), q(1.0, .08), q(1.0, .05), q(1, .02), q(1, 0)); top = [(x, yc - v) for x, v in half]
    if cut: lo = bez(q(0, 0), q(0, .19), q(.05, .385), q(.265, .385), q(.43, .385), q(.50, .272), q(.62, .270), q(.71, .268), q(.80, .292), q(.865, .298), q(.93, .30), q(.955, .25), q(.90, .20), q(.85, .155), q(.87, .10), q(.90, .085), q(.93, .075), q(1, .075), q(1, 0)); bot = [(x, yc + v) for x, v in lo]
    else: bot = [(x, yc + v) for x, v in half]
    o = top + bot[::-1]; d = P(o); a.ground((x0 + x1) / 2, 306, 200, 8); a.path(d, "#000", opacity=.6, filter=a.blur(9), transform="translate(6 11)"); a.path(d, "#1c0a05", transform="translate(1.4 3.6)"); a.path(d, stroke="#6b3118", stroke_width=1.3, transform="translate(1.1 2.8)")
    a.wood(d, tone, (x0, 22, L, 276), "spruce", .34, 11, 0, hot=(x0 + L * .36, 110), gloss=.7); a.path(d, stroke="#2a0f06", stroke_width=5.4); a.path(d, stroke="#f0d9a8", stroke_width=3.0, opacity=.0)
    c = a.clip(d); a.group('clip-path="%s"' % c); [a.path(d, stroke=s, stroke_width=w, opacity=op) for s, w, op in (("#e8c88e", 12.5, .9), ("#2a0f06", 10.5, 1), ("#e8c88e", 8.6, .8), ("#34140a", 7, 1))]; a.end()
    a.sheen(bez((70, 120), (92, 52), (150, 30), (200, 42), (160, 46), (112, 66), (70, 120)), d, .34, 5); a.sheen(bez((300, 76), (330, 66), (366, 74), (386, 110), (360, 88), (332, 80), (300, 76)), d, .34, 4); a.sheen(bez((60, 190), (80, 250), (130, 280), (190, 278), (130, 264), (90, 236), (60, 190)), d, .12, 6)
    sx = x0 + L * .672; rosette(a, sx, yc, 30, 45) if not steel else (rosette(a, sx, yc, 30, 41))
    if steel: a.path(P(bez((sx - 30, yc + 30), (sx - 48, yc + 52), (sx - 34, yc + 84), (sx - 4, yc + 78), (sx + 22, yc + 72), (sx + 26, yc + 54), (sx + 28, yc + 32), (sx + 10, yc + 46), (sx - 14, yc + 46), (sx - 30, yc + 30))), "#1d0d07", opacity=.82)
    bx = x0 + L * .272; a.path(P([(bx - 11, yc - 68), (bx + 11, yc - 68), (bx + 11, yc + 68), (bx - 11, yc + 68)]), "#000", opacity=.6, filter=a.blur(3), transform="translate(2 5)"); a.path(P([(bx - 11, yc - 68), (bx + 11, yc - 68), (bx + 11, yc + 68), (bx - 11, yc + 68)]), a.lin(bx - 11, 0, bx + 11, 0, [(0, "#1d0b07"), (.25, "#5a2c1b"), (.5, "#3a180e"), (.8, "#69361f"), (1, "#190805")])); a.slab([(bx - 12, yc - 31), (bx + 12, yc - 31), (bx + 12, yc + 31), (bx - 12, yc + 31)], ROSE_, 0); a.slab([(bx + 2, yc - 30), (bx + 5, yc - 30), (bx + 5, yc + 30), (bx + 2, yc + 30)], BONE, 0)
    nx = 694; n = 6; hw = 23 if steel is False else 20.5
    if cut: pass
    a.path(P([(x1 - 2, yc - hw * .92), (nx + 2, yc - hw * .82), (nx + 2, yc + hw * .82), (x1 - 2, yc + hw * .92)]), "#2c140b")
    headstock(a, nx, yc, hw * .86, steel)
    board(a, x1 - 4, nx, hw * 1.0, hw * .84, EBO2, 19, over=64 if not steel else 70, scale=(nx - bx - 3), dots=None if not steel else "pearl")
    if not steel: a.path(P(arc(sx, yc, 30.4, -40, 40, 16)), "none")
    ys = [(k / 5 - .5) for k in range(6)]; W = [1.0, 1.15, 1.35, 1.35, 1.6, 1.95] if not steel else [.8, .95, 1.2, 1.45, 1.75, 2.1]; W = W[::-1]
    wires(a, [[(bx - 7, yc + y * 47), (bx + 3.5, yc + y * 47), (nx + 2, yc + y * hw * 1.42)] for y in ys], W, [2, 2, 2, None, None, None] if not steel else [2, 2, 2, 2, False, False])
    if not steel:
        for y in ys: a.line([(bx - 10, yc + y * 47 - 1.6), (bx - 5, yc + y * 47 + 1.6)], "#efe6cf", 1.6, .9)
    else: [a.dome(bx - 6, yc + y * 47, 2.6, BONE) for y in ys]
    a.anchor.update(bridge_x=round(bx + 3.5, 1), pluck_min_x=round(bx + 16, 1), pluck_max_x=round(x1 - 40, 1), hole_x=round(sx, 1), hole_r=30, string_y=yc, nut_x=nx, strings=[[round(yc + y * 47, 1), round(yc + y * hw * 1.42, 1)] for y in ys])


def headstock(a, x, yc, w, steel):
    L = 80; hp = bez((x + 2, yc - w), (x + 8, yc - w - 2), (x + 12, yc - w * 1.22), (x + 20, yc - w * 1.24), (x + 40, yc - w * 1.28), (x + 56, yc - w * 1.34), (x + 68, yc - w * 1.36), (x + 74, yc - w * 1.0), (x + 82, yc - w * .7), (x + L, yc)); o = hp + [(p, 2 * yc - q) for p, q in hp[::-1]]; d = P(o)
    for k in range(3):
        px = x + 24 + 17 * k
        for s in (-1, 1): a.tube([(px, yc + s * w * 1.1), (px, yc + s * w * 1.72)], 1.7, LACQ if not steel else CHRM, step=3); a.dome(px, yc + s * w * 1.95, 5.6, IVOR if not steel else CHRM, ry=4.6); a.ell(px - 1.2, yc + s * w * 1.95 - 1.4, 2.2, 1, "#fff", opacity=.6)
    a.path(d, "#000", opacity=.5, filter=a.blur(3), transform="translate(2 5)"); a.wood(d, ("#8a4522", "#632a12", "#431808", "#240b03", "#100401"), (x, yc - w * 1.5, L + 4, w * 3), "walnut", .45, 5)
    if not steel:
        for s in (-1, 1):
            y = yc + s * w * .62; a.path(P(rounded([(x + 14, y), (x + 14, y - 5.2), (x + 66, y - 5.2), (x + 66, y + 5.2), (x + 14, y + 5.2), (x + 14, y)], 5)), "#0b0301"); a.line([(x + 18, y + 5.4), (x + 62, y + 5.4)], "#c78049", .8, .6)
            for k in range(3): px = x + 24 + 17 * k; a.tube([(px, y - 6), (px, y + 6)], 3.6, BONE, step=3); [a.line([(px - 3.4, y + o), (px + 3.4, y + o + .6)], "#8a7a55", .8, .9) for o in (-2, 0, 2)]
    else:
        for s in (-1, 1):
            for k in range(3): px = x + 24 + 17 * k; a.dome(px, yc + s * w * .72, 4.2, CHRM); a.dome(px, yc + s * w * .72, 2.2, CHRM)


def classical_guitar(a): acoustic(a, SPRU)
def guitar_arpeggios(a): acoustic(a, CEDR, True, True)


def knob(a, x, y, r, m=CHRM, knurl=True):
    a.ell(x + 2, y + 4, r * 1.2, r * 1.15, "#000", opacity=.55, filter=a.blur(2)); a.dome(x, y, r, m)
    if knurl: [a.line([(x + r * .84 * math.cos(t), y + r * .84 * math.sin(t)), (x + r * math.cos(t), y + r * math.sin(t))], "#000", .6, .5, "butt") for t in np.linspace(0, 2 * math.pi, 26)[:-1]]
    a.dome(x, y, r * .72, m); a.line([(x, y - r * .2), (x, y - r * .68)], "#fff" if m in (BLACK, EBON) else "#111", 1, .85)


def pickup(a, x, y, w, h, n=4, poles=2, m=BLACK, span=None, r=3, chrome=False):
    p = rounded([(x, y - h / 2), (x - w / 2, y - h / 2), (x - w / 2, y + h / 2), (x + w / 2, y + h / 2), (x + w / 2, y - h / 2), (x, y - h / 2)], r); a.path(P(p), "#000", opacity=.6, filter=a.blur(2.4), transform="translate(1.6 4)"); a.slab(p, m, 0); a.path(P(p), stroke="#fff", stroke_width=.6, opacity=.25); span = span or h * .78
    for k in range(n):
        for s in ((-1, 1) if poles == 2 else (0,)): px, py = x + s * w * .2, y + (k / (n - 1) - .5) * span; a.dome(px, py, 2.7 if poles < 3 else 2, STEEL) 


def bassbridge(a, x, yc, w, n=4, m=CHRM):
    p = [(x - 15, yc - w), (x + 17, yc - w), (x + 17, yc + w), (x - 15, yc + w)]; a.path(P(p), "#000", opacity=.6, filter=a.blur(3), transform="translate(2 5)"); a.slab(p, m, 60); a.tube([(x - 13, yc - w), (x - 13, yc + w)], 3.4, m, step=10)
    for k in range(n): y = yc + (k / (n - 1) - .5) * w * 1.62; a.wire([(x - 11, y), (x + 10, y)], 1.5, STEEL); [a.line([(x - 9 + 2.2 * i, y - 2.4), (x - 8 + 2.2 * i, y + 2.4)], "#d8dde3", .8, .8) for i in range(6)]; a.tube([(x + 10, y - w / n * .72), (x + 10, y + w / n * .72)], 4.4, m, step=3); [a.dome(x + 10, y + s * w / n * .45, 1.3, STEEL) for s in (-1, 1)]
    [a.dome(x - 8, yc + s * w * .88, 1.8, STEEL) for s in (-1, 1)]


BODY = {  # outline points around the body, neck centre at (0,0); x towards the bridge is negative
 "j": [(0, -19), (-4, -34), (12, -47), (42, -51), (58, -63), (57, -76), (42, -84), (8, -82), (-32, -70), (-70, -67), (-108, -82), (-142, -96), (-184, -100), (-226, -86), (-252, -50), (-266, 0), (-270, 42), (-264, 78), (-246, 104), (-214, 114), (-172, 106), (-138, 86), (-104, 70), (-70, 72), (-38, 84), (-8, 86), (4, 72), (-4, 60), (-26, 50), (-42, 34), (-44, 20)],
 "p": [(0, -19), (-2, -38), (14, -52), (40, -60), (50, -72), (46, -86), (30, -92), (-4, -86), (-42, -72), (-78, -68), (-116, -80), (-152, -98), (-192, -100), (-230, -84), (-254, -48), (-262, 0), (-256, 48), (-232, 86), (-194, 102), (-152, 98), (-116, 82), (-82, 70), (-50, 74), (-20, 86), (6, 88), (16, 76), (8, 62), (-16, 50), (-34, 36), (-38, 20)],
 "m": [(0, -19), (-6, -38), (6, -54), (26, -62), (36, -76), (30, -90), (10, -96), (-24, -90), (-60, -76), (-94, -70), (-130, -78), (-166, -94), (-204, -94), (-238, -76), (-256, -42), (-262, 0), (-256, 42), (-238, 76), (-204, 94), (-166, 94), (-130, 78), (-94, 70), (-62, 74), (-34, 86), (-8, 88), (2, 76), (-6, 62), (-28, 50), (-40, 36), (-42, 20)],
 "f": [(6, -18), (6, -34), (26, -46), (58, -54), (74, -66), (66, -80), (40, -84), (2, -76), (-38, -62), (-76, -58), (-112, -68), (-150, -84), (-190, -84), (-222, -66), (-240, -32), (-244, 6), (-238, 44), (-216, 76), (-180, 90), (-142, 84), (-108, 66), (-76, 58), (-46, 66), (-18, 80), (8, 80), (16, 66), (4, 52), (-18, 40), (-32, 28), (-34, 18)],
 "s": [(26, -24), (34, -44), (30, -66), (8, -88), (-28, -100), (-66, -98), (-104, -90), (-142, -90), (-182, -94), (-220, -82), (-246, -52), (-256, -8), (-252, 38), (-232, 76), (-196, 98), (-156, 96), (-120, 78), (-88, 62), (-58, 64), (-28, 78), (2, 88), (20, 78), (14, 62), (-10, 50), (-28, 38), (-32, 25)],
}


def electric(a, shape, finish, neckm=MAP2, frets=20, dots="block", n=4, px=(), guard=None, plate=None, head="inline", knobs=(), hw=CHRM, xj=322, nx=664, bw=24, w0=19, w1=14.5, lined=True, tail=None, nk=None, wound=1, burst=True):
    yc = 160; o = smooth([(xj + x, yc + y) for x, y in BODY[shape]] + [(xj + BODY[shape][0][0], yc - 19)], 7); d = P(o); xs = [p[0] for p in o]; ys = [p[1] for p in o]; box = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)); base, mid, edge, kind, gop, fl = finish
    a.ground(box[0] + box[2] / 2, 292, box[2] * .62, 9); a.path(d, "#000", opacity=.6, filter=a.blur(8), transform="translate(5 11)"); a.path(d, edge, transform="translate(1.4 3.8)")
    headb(a, nx, yc, w1, n, head, neckm, hw)
    a.wood(d, base, box, kind, gop, 0, fl, hot=(box[0] + box[2] * .42, yc - 20)); c = a.clip(d); a.group('clip-path="%s"' % c)
    if burst: a.path(d, stroke=mid, stroke_width=66, opacity=.8, filter=a.blur(13)); a.path(d, stroke=edge, stroke_width=40, opacity=1, filter=a.blur(9)); a.path(d, stroke=edge, stroke_width=14, filter=a.blur(2))
    a.path(d, stroke="#000", stroke_width=9, opacity=.5, filter=a.blur(3)); a.group('transform="translate(3.4 5)"'); a.path(d, stroke="#fff", stroke_width=3, opacity=.6, filter=a.blur(1.6)); a.end(); a.path(d, stroke="#fff", stroke_width=1.6, opacity=.22); a.end()
    x0 = box[0]; a.sheen(bez((x0 + 22, yc - 30), (x0 + 34, yc - 76), (x0 + 84, yc - 92), (x0 + 130, yc - 80), (x0 + 96, yc - 78), (x0 + 50, yc - 62), (x0 + 22, yc - 30)), d, .5, 4); a.sheen(bez((x0 + 26, yc + 60), (x0 + 50, yc + 88), (x0 + 90, yc + 90), (x0 + 120, yc + 78), (x0 + 90, yc + 82), (x0 + 54, yc + 78), (x0 + 26, yc + 60)), d, .16, 5)
    if guard:
        col, pts = guard; g = smooth([(xj + x, yc + y) for x, y in pts] + [(xj + pts[0][0], yc + pts[0][1])], 6); gd = P(g); a.path(gd, "#000", opacity=.5, filter=a.blur(2), transform="translate(1 2.6)"); a.path(gd, "#efe9da"); a.group('clip-path="%s"' % a.clip(gd))
        gx = (min(p[0] for p in g), min(p[1] for p in g), max(p[0] for p in g), max(p[1] for p in g)); a.path(gd, a.rad(gx[0] + 60, gx[1] + 50, 190, [(0, col[0]), (.6, col[1]), (1, col[2])]))
        if col[3]: a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".8"/>' % (*map(f, (gx[0], gx[1], gx[2] - gx[0], gx[3] - gx[1])), a.grain("burl")))
        a.path(gd, stroke="#efe9da", stroke_width=3.4); a.path(gd, stroke="#17120e", stroke_width=1.6, transform="translate(.8 .8)", opacity=.6); a.end(); [a.dome(*g[int(q * (len(g) - 1))], 1.6, STEEL) for q in ()]
    if plate: p = P(smooth([(xj + x, yc + y) for x, y in plate] + [(xj + plate[0][0], yc + plate[0][1])], 6)); a.path(p, "#000", opacity=.5, filter=a.blur(2), transform="translate(1 3)"); a.path(p, a.lin(xj - 230, yc + 30, xj - 150, yc + 110, [(0, "#f2f5f8"), (.25, "#8d97a2"), (.5, "#dfe4ea"), (.7, "#6b7480"), (1, "#b6bec8")]))
    for q in px: pickup(a, xj + q[0], yc + (q[4] if len(q) > 4 else 0), q[1], q[2], q[3], q[5] if len(q) > 5 else 2, span=(q[6] if len(q) > 6 else bw * 1.9))
    tx = xj + (tail or -226); bassbridge(a, tx, yc, bw + 5, n, hw)
    a.slab([(xj - 44, yc - w0 - .9), (nx, yc - w1 - .8), (nx, yc + w1 + .8), (xj - 44, yc + w0 + .9)], nk or neckm); board(a, xj - 8, nx, w0, w1, neckm, frets, dots=dots, lined=lined, scale=nx - tx - 10, over=40, kind="walnut" if neckm is not MAP2 else "flame")
    for kx, ky, kr, km in knobs: knob(a, xj + kx, yc + ky, kr, km)
    yy = [(k / (n - 1) - .5) for k in range(n)]; W = np.linspace(3.3 if n == 4 else 3.5, 1.5 if n == 4 else 1.1, n); wires(a, [[(tx - 9, yc + y * bw * 1.8), (tx + 10, yc + y * bw * 1.8), (nx + 2, yc + y * w1 * 1.62)] for y in yy], W, [wound] * n)
    [a.dome(*p, 3.2, CHRM) for p in ((min(xs) - 1, yc + 10), )]
    a.anchor.update(bridge_x=round(tx + 10, 1), pluck_min_x=round(tx + 30, 1), pluck_max_x=round(xj - 14, 1), string_y=yc, nut_x=nx, pickups=[[round(xj + q[0], 1), yc] for q in px], strings=[[round(yc + y * bw * 1.8, 1), round(yc + y * w1 * 1.62, 1)] for y in yy], knobs=[[xj + k[0], yc + k[1], k[2]] for k in knobs])


def headb(a, x, yc, w, n, kind, m, hw):
    """Headstocks of our own drawing: four in line, three and one, two and two, three a side."""
    if kind == "inline": hp = [(x - 2, yc - w), (x + 10, yc - w - 2), (x + 20, yc - w - 10), (x + 60, yc - w - 8), (x + 96, yc - w - 2), (x + 112, yc + 8), (x + 104, yc + 22), (x + 86, yc + 22), (x + 60, yc + 17), (x + 34, yc + 16), (x + 14, yc + w + 3), (x - 2, yc + w)]; tp = [(x + 26 + 21 * k, yc - 12 + 3.4 * k, -1) for k in range(4)]
    elif kind == "3+1": hp = [(x - 2, yc - w), (x + 10, yc - w - 3), (x + 22, yc - w - 10), (x + 60, yc - w - 8), (x + 84, yc - w - 2), (x + 94, yc + 4), (x + 84, yc + 20), (x + 54, yc + 22), (x + 24, yc + 24), (x + 10, yc + w + 3), (x - 2, yc + w)]; tp = [(x + 26, yc - 12, -1), (x + 47, yc - 11, -1), (x + 68, yc - 9, -1), (x + 36, yc + 11, 1)]
    else:
        k = n // 2; L = 30 + 23 * k; h = w + 12; hp = [(x - 2, yc - w), (x + 10, yc - w - 3), (x + 20, yc - h), (x + L - 14, yc - h - 2), (x + L, yc - h + 4), (x + L - 5, yc), (x + L, yc + h - 4), (x + L - 14, yc + h + 2), (x + 20, yc + h), (x + 10, yc + w + 3), (x - 2, yc + w)]; tp = [(x + 26 + 22 * i, yc - h * .56, -1) for i in range(k)] + [(x + 26 + 22 * i, yc + h * .56, 1) for i in range(k)]
    for px, py, s in tp:
        e = yc + s * (w + 22); a.tube([(px, py), (px, e)], 2, hw, step=4); a.dome(px, e + s * 6, 7.2, hw, ry=8.4); a.ell(px - 1.5, e + s * 6 - 2, 2.8, 1.8, "#fff", opacity=.5)
    o = smooth(hp + [hp[0]], 6); d = P(o); a.path(d, "#000", opacity=.5, filter=a.blur(3), transform="translate(2 5)"); t = {id(MAP2): ("#e7b771", "#cf9a52", "#a86f2f", "#6c3f13", "#2c1503")}.get(id(m), ("#54423a", "#3a2a23", "#231712", "#120a07", "#060302")); a.wood(d, t, (x - 2, yc - 50, 124, 100), "walnut" if id(m) != id(MAP2) else "spruce", .4, 5)
    a.path(d, stroke="#fff", stroke_width=.7, opacity=.25)
    for i, (px, py, s) in enumerate(tp): a.line([(x + 3, yc + (i / (len(tp) - 1) - .5) * w * 1.6 if kind in ("inline", "3+1") else yc + s * w * (.15 + .6 * (1 - (i % (n // 2)) / (n // 2)))), (px, py + (2 if s < 0 else -2))], "#c9ced4", 1.5, .9); a.dome(px, py, 5.4, hw); a.dome(px, py, 2.8, hw)


TORT = (("#7c2418", "#4d120c", "#220704", True)); BLKG = (("#4a4d56", "#26282e", "#121317", False)); WHTG = (("#f6f2e6", "#e6dfcb", "#b7ae95", False))
SUN3 = (("#f0b04a", "#df8f2e", "#b95a1b", "#7c2a0e", "#2a0802"), "#a8210d", "#0a0606", "spruce", .3, 0)


def p_bass(a): electric(a, "p", SUN3, neckm=ROSE_, dots="pearl", head="inline", px=[(-104, 24, 30, 2, -14, 1, 15), (-82, 24, 30, 2, 14, 1, 15)], guard=(TORT, [(-30, -30), (-14, -52), (6, -60), (-14, -72), (-48, -62), (-84, -54), (-120, -48), (-134, -10), (-140, 40), (-158, 74), (-146, 90), (-112, 76), (-80, 64), (-48, 66), (-18, 78), (0, 76), (-10, 60), (-30, 40)]), knobs=[(-128, 52, 8.5, CHRM), (-150, 72, 8.5, CHRM)])
def j_bass(a): electric(a, "j", (("#8fb6c4", "#6f9aab", "#4a7486", "#284a59", "#0e2029"), "#2c5566", "#12303c", "spruce", 0, 0), neckm=MAP2, dots="block", head="inline", px=[(-178, 15, 62, 4, 0, 1), (-118, 15, 62, 4, 0, 1)], guard=(WHTG, [(-36, -28), (-20, -50), (4, -58), (-20, -66), (-56, -58), (-92, -52), (-100, -20), (-104, 34), (-108, 58), (-74, 62), (-44, 72), (-16, 78), (-8, 66), (-28, 48), (-40, 34)]), plate=[(-122, 44), (-112, 56), (-136, 74), (-168, 92), (-196, 100), (-206, 92), (-196, 78), (-164, 60), (-136, 44)], knobs=[(-130, 58, 7.5, BLACK), (-152, 72, 7.5, BLACK), (-174, 84, 6, BLACK)], burst=False)
def musicman(a): electric(a, "m", (("#e8e2d2", "#d8d0bb", "#b9ae93", "#867a5f", "#2c261a"), "#b9ae93", "#6d634c", "spruce", 0, 0), neckm=MAP2, dots="dark", frets=21, head="3+1", px=[(-146, 42, 66, 4, 0, 2)], guard=(BLKG, [(-34, -28), (-22, -46), (-40, -56), (-84, -52), (-112, -40), (-120, 0), (-112, 44), (-80, 58), (-44, 58), (-28, 44), (-36, 30)]), plate=[(-128, 44), (-122, 58), (-150, 76), (-184, 88), (-200, 80), (-188, 64), (-158, 52)], knobs=[(-140, 60, 7.5, CHRM), (-160, 69, 7.5, CHRM), (-180, 77, 7.5, CHRM)], burst=False)
def fretless(a): electric(a, "f", (("#a56a3a", "#7c4622", "#532a12", "#2c1407", "#120702"), "#3a1b0a", "#160903", "walnut", .75, .12), neckm=EBO2, dots=None, frets=22, lined=False, head="2+2", px=[(-166, 24, 66, 4, 0, 3), (-92, 24, 66, 4, 0, 3)], hw=EBON, knobs=[(-112, 60, 7, EBON), (-136, 70, 7, EBON), (-160, 76, 7, EBON)], xj=318, nx=678)
def imperial6(a): electric(a, "s", (("#d7a35a", "#b97832", "#8a4a1a", "#52260b", "#1d0a02"), "#6a2c0c", "#1a0802", "burl", .9, .2), neckm=EBO2, dots="pearl", frets=24, n=6, head="3+3", px=[(-162, 30, 82, 6, 0, 3, 64), (-88, 30, 82, 6, 0, 3, 64)], hw=LACQ, knobs=[(-104, 62, 6.5, LACQ), (-126, 72, 6.5, LACQ), (-150, 80, 6.5, LACQ), (-176, 80, 6.5, LACQ)], bw=36, w0=26, w1=21, xj=316, nx=672)


def violin_bass(a):
    """Hollow body with a violin's outline, lying the other way round so the neck points right like its sisters."""
    yc, x0, x1 = 160, 62, 330; L = x1 - x0; o = [(x0 + x1 - x, y) for x, y in outline(x0, x1, yc, .262, .188, .325)]; d = P(o); h = .325 * L; nx = 664; a.ground(200, 280, 170, 9); a.path(d, "#000", opacity=.6, filter=a.blur(8), transform="translate(5 11)"); a.path(d, "#1c0803", transform="translate(1.4 4)")
    headb(a, nx, yc, 14, 4, "2+2", ROSE_, CHRM); a.wood(d, ("#f0ad45", "#d98427", "#a84a14", "#5a1a08", "#1a0502"), (x0, yc - h, L, 2 * h), "spruce", .32, 0, .1, hot=(170, 140)); a.group('clip-path="%s"' % a.clip(d)); a.path(d, stroke="#8a1f0a", stroke_width=62, opacity=.8, filter=a.blur(13)); a.path(d, stroke="#0c0404", stroke_width=34, filter=a.blur(9)); a.path(d, stroke="#efe2bd", stroke_width=8); a.path(d, stroke="#120605", stroke_width=3); a.group('transform="translate(6 8)"'); a.path(d, stroke="#fff", stroke_width=3, opacity=.4, filter=a.blur(2)); a.end(); a.end()
    a.sheen(bez((78, 130), (86, 92), (124, 76), (160, 84), (128, 88), (100, 102), (78, 130)), d, .5, 4)
    for s in (-1, 1): fhole(a, 178, yc + s * 46, 58, s)
    tx = 150; a.path(P([(74, yc - 9), (112, yc - 17), (116, yc - 10), (116, yc + 10), (112, yc + 17), (74, yc + 9)]), "#000", opacity=.5, filter=a.blur(2), transform="translate(1 4)"); a.slab([(64, yc - 7), (112, yc - 17), (116, yc - 10), (116, yc + 10), (112, yc + 17), (64, yc + 7)], CHRM, 70); [a.line([(70, yc + y * .5), (110, yc + y)], "#333a42", .8, .7) for y in (-11, -4, 4, 11)]
    for q in (214, 268): pickup(a, q, yc, 20, 58, 4, 1, CHRM, span=46)
    a.slab([(tx - 5, yc - 34), (tx + 5, yc - 34), (tx + 5, yc + 34), (tx - 5, yc + 34)], EBO2, 0); a.slab([(tx - 2, yc - 25), (tx + 2, yc - 25), (tx + 2, yc + 25), (tx - 2, yc + 25)], BONE, 0)
    a.slab([(84, 204), (150, 212), (148, 232), (84, 224)], Coat("#f4efdf", "#a89c7c", .4), 80); [knob(a, x, y, 7, BLACK) for x, y in ((97, 215), (137, 221))]; [a.slab([(107 + 8 * k, 212 + k), (112 + 8 * k, 212.6 + k), (112 + 8 * k, 222 + k), (107 + 8 * k, 221.4 + k)], BLACK) for k in range(3)]
    a.slab([(322, yc - 18), (nx, yc - 15), (nx, yc + 15), (322, yc + 18)], MAP2); board(a, 322, nx, 18, 14, ROSE_, 22, dots="pearl", scale=nx - tx, over=24); yy = [k / 3 - .5 for k in range(4)]
    wires(a, [[(112, yc + y * 24), (tx, yc + y * 40), (nx + 2, yc + y * 22)] for y in yy], (3.2, 2.6, 2.1, 1.6), [1] * 4); a.anchor.update(bridge_x=tx, pluck_min_x=tx + 16, pluck_max_x=318, string_y=yc, nut_x=nx, pickups=[[214, yc], [268, yc]], strings=[[round(yc + y * 40, 1), round(yc + y * 22, 1)] for y in yy], knobs=[[97, 215, 7], [137, 221, 7]])


def upright(a):
    """The jazz player's bass: blonder top, adjustable bridge and a magnetic pickup at the board's end."""
    fiddle(a, 300, 706, 108, up=.226, waist=.176, low=.322, tone=("#c98a48", "#9a5a24", "#64330f", "#2c1305", "#120602"), slope=1, chin=False, pin=66, gear=True, neck=.07, sw=1.7, fine=False, board=.5, flame=.1); pickup(a, a.anchor["bow_min_x"] + 14, 160, 13, 60, 4, 1, span=48); n = a.anchor; n.update(pluck_min_x=n["bridge_x"] - 12, pluck_max_x=n["body_x0"] + 20, pickups=[[n["bow_min_x"] + 14, 160]])


def harpstrings(a, n, sx, top, bot, w0, w1, lev=None):
    for i in range(n):
        u = i / (n - 1); x = sx(u); w = w0 + (w1 - w0) * u; c = ("#c3312b", "#e9675c") if i % 7 == 0 else ("#16233f", "#4a6aa8") if i % 7 == 3 else ("#d9d2bf", "#fffaf0"); 
        if w > 1.15: c = ("#a58a5a", "#f0dcae") if i % 7 not in (0, 3) else c
        p = [(x, top(u)), (x, bot(u))]; a.line([(q + 1.6, y + 1) for q, y in p], "#000", w, .4); a.line(p, c[0], w); a.line([(x - w * .2, p[0][1]), (x - w * .2, p[1][1])], c[1], w * .45, .9)


def concert_harp(a):
    g, X = GOLD, 330; a.ground(425, 306, 140, 8); sb0, sb1 = (350, 272), (506, 84); d = np.subtract(sb1, sb0) / np.hypot(*np.subtract(sb1, sb0)); n = np.array([-d[1], d[0]]); q = lambda u, v: tuple(np.array(sb0) + (np.array(sb1) - sb0) * u + n * v)
    box = [q(-.03, 1), q(1.02, 1)] + bez(q(1.02, 1), q(1.05, 10), q(1.04, 17), q(1.0, 20), q(.6, 34), q(.2, 43), q(-.02, 45)); bd = P(box); a.path(bd, "#000", opacity=.6, filter=a.blur(6), transform="translate(5 8)"); a.wood(bd, ("#b4602c", "#853813", "#521d08", "#270c03", "#100401"), (345, 70, 220, 240), "flame", .4, 10); a.sheen([q(0, 9), q(1, 6), q(1, 10), q(0, 17)], bd, .5, 2); [a.ell(*q(u, 24 - 10 * u), 11, 4.4, "#0b0402", math.degrees(math.atan2(d[1], d[0])), stroke="#d8a866", stroke_width=.7) for u in (.16, .36, .56, .76)]
    a.path(P([q(-.03, -3.4), q(1.02, -2), q(1.02, 2.4), q(-.03, 3.4)]), a.lin(*q(0, -4), *q(0, 4), [(0, "#8d6a33"), (.4, "#f0d9a4"), (.7, "#caa260"), (1, "#5a3a14")])); a.line([q(0, 0), q(1, 0)], "#3d2208", .8, .8)
    neck_ = smooth([(X + 2, 52), (352, 58), (378, 72), (408, 78), (440, 68), (468, 54), (492, 54), (510, 72), (512, 92)], 8); y_at = lambda x: float(np.interp(x, [p[0] for p in neck_], [p[1] for p in neck_]))
    a.tube(neck_, [12, 11, 10, 10, 11, 13, 15, 12], Coat("#7a3614", "#1e0903", .5, .1), .6, step=1.6); br = [(x, y_at(x) + 2.5) for x in np.linspace(344, 500, 40)]; a.tube(br, [5.6, 6, 6.6, 6.4], g, .3, step=2)
    nS = 47; sx = lambda u: 498 - 150 * u ** .93; bot = lambda u: float(np.interp(sx(u), [350, 506], [272, 84])); harpstrings(a, nS, sx, lambda u: y_at(sx(u)) - 2, bot, .5, 1.5)
    for i in range(nS): u = i / (nS - 1); x = sx(u); y = y_at(x); a.dome(x, y - 5.4 - (i % 2) * 2.2, 1.35, CHRM); a.dome(x + .4, y + 3, 1.2, g); (a.dome(x + .3, y + 7.4, 1.0, g) if i % 1 == 0 else None); a.ell(x, bot(u) - .6, .9, .9, "#1a0d04")
    # fluted column with acanthus capital and crown
    a.tube([(X, 48), (X, 276)], 10.5, g, .6, step=9); [a.path(P([(X + v * 10.5 - .5, 74), (X + v * 10.5 + .5, 74), (X + v * 10.5 + .5, 250), (X + v * 10.5 - .5, 250)]), "#2a1806", opacity=.55) for v in (-.82, -.55, -.2, .18, .52, .8)]; [a.path(P([(X + v * 10.5 + .5, 74), (X + v * 10.5 + 1.1, 74), (X + v * 10.5 + 1.1, 250), (X + v * 10.5 + .5, 250)]), "#fff1c4", opacity=.5) for v in (-.82, -.55, -.2, .18, .52)]
    for y, r, w in ((72, 12.6, 4), (66, 11.4, 3), (252, 12.6, 5), (259, 14.4, 5), (266, 16, 5)): a.ring(X, y, 90, r, w, g)
    a.tube([(X, 64), (X, 40), (X, 30)], [11, 13, 17.5, 19, 16], g, .4, step=1.6); [a.tube(smooth([(X + v * 8, 62), (X + v * 12, 50), (X + v * 18, 40), (X + v * 21, 36)]), [2.2, 3.6, 1.2], g, .3, step=1.4) for v in (-1, -.6, -.2, .2, .6, 1)]; a.tube([(X, 31), (X, 16), (X, 11)], [17, 18, 13, 5, 2], g, .3, step=1.2); a.ball(X, 10, 3.6, g)
    bp = P(bez((306, 300), (306, 288), (314, 276), (324, 270), (352, 266), (384, 268), (404, 276), (414, 284), (418, 292), (418, 300))); a.path(bp, "#000", opacity=.5, filter=a.blur(4), transform="translate(2 5)"); a.path(bp, a.lin(306, 266, 330, 304, [(0, "#f2d998"), (.3, "#c19645"), (.6, "#7a5420"), (.85, "#d0a75a"), (1, "#4a2f0e")])); [a.line(bez((316 + 14 * k, 294), (314 + 14 * k, 284), (322 + 14 * k, 280), (326 + 14 * k, 288)), "#4a2c0c", 1, .6) for k in range(6)]
    for k in range(7): x = 320 + 14 * k; a.tube(smooth([(x, 296), (x - 3, 301), (x - 8, 303)]), [2, 2.6, 3.2], LACQ, .4, step=1.4)
    for x in (312, 412): a.ball(x, 302, 5, g)
    a.anchor.update(bridge_x=425, pluck_min_x=352, pluck_max_x=496, string_y=168, harp=[[round(sx(i / 46), 1), round(y_at(sx(i / 46)), 1), round(bot(i / 46), 1)] for i in range(0, 47)], nut_x=420)


def celtic_harp(a):
    a.ground(420, 306, 130, 8); W = ("#a8562a", "#7c3414", "#4d1b08", "#260b03", "#100401"); C = Coat("#8f4420", "#260c04", .5, .1); sb0, sb1 = (344, 268), (500, 92); d = np.subtract(sb1, sb0) / np.hypot(*np.subtract(sb1, sb0)); n = np.array([-d[1], d[0]]); q = lambda u, v: tuple(np.array(sb0) + (np.array(sb1) - sb0) * u + n * v)
    box = [q(-.06, 0), q(1.06, 0), q(1.05, 22), q(-.05, 48)]; bd = P(box); a.path(bd, "#000", opacity=.6, filter=a.blur(6), transform="translate(5 8)"); a.wood(bd, W, (330, 70, 220, 240), "walnut", .5, 8, .15); a.sheen([q(0, 8), q(1, 5), q(1, 9), q(0, 16)], bd, .42, 2); ang = math.degrees(math.atan2(d[1], d[0])); [a.ell(*q(u, 27 - 11 * u), 10, 6, "#0b0402", ang, stroke="#d8a866", stroke_width=.8) for u in (.18, .42, .66, .88)]
    a.path(P([q(-.06, -4), q(1.05, -2.4), q(1.05, 2.4), q(-.06, 4)]), a.lin(*q(0, -4), *q(0, 4), [(0, "#7a5226"), (.4, "#e3c085"), (.7, "#b98b4b"), (1, "#4a2c0e")]))
    nk = smooth([(312, 44), (338, 40), (366, 50), (398, 62), (432, 58), (464, 50), (490, 60), (506, 80), (506, 100)], 8); y_at = lambda x: float(np.interp(x, [p[0] for p in nk], [p[1] for p in nk]))
    pil = smooth([(318, 48), (296, 84), (288, 136), (294, 190), (314, 240), (340, 274)], 9); a.tube(pil, [12, 11, 10.5, 11, 12.5, 14], C, .6, step=1.8)
    a.group('opacity=".5" clip-path="%s"' % a.clip(P([(x - 11, y) for x, y in pil] + [(x + 11, y) for x, y in pil[::-1]]))); a.add('<rect x="270" y="30" width="90" height="250" filter="%s"/>' % a.grain("burl")); a.end()
    for k in range(5): x, y = pil[8 + 8 * k]; a.path(P(arc(x - 1, y, 4.6, 0, 300, 14), False), stroke="#f0c98a", stroke_width=.9, opacity=.5); a.path(P(arc(x - .4, y + .8, 2.4, 60, 340, 10), False), stroke="#1a0602", stroke_width=.9, opacity=.6)
    a.tube(nk, [14, 12, 12, 13, 14, 15, 14], C, .6, step=1.8); nS = 34; sx = lambda u: 494 - 152 * u; bot = lambda u: float(np.interp(sx(u), [344, 500], [268, 92])); harpstrings(a, nS, sx, lambda u: y_at(sx(u)), bot, .7, 1.6)
    for i in range(nS): x = sx(i / (nS - 1)); y = y_at(x); a.dome(x, y - 6 - (i % 2) * 1.6, 1.8, CHRM); a.dome(x, y + 5, 1.2, LACQ); a.wire([(x - .4, y + 10), (x - 2.6, y + (6 if i % 3 else 13.4))], 1.7, SILV); a.dome(x, y + 10, 1.4, SILV); a.ell(x, bot(i / (nS - 1)), 1.1, 1.1, "#140a03")
    base = [(326, 266), (398, 272), (410, 296), (322, 296)]; a.wood(P(base), W, (320, 262, 92, 36), "walnut", .5, 6); [a.slab([(x, 294), (x + 14, 294), (x + 16, 304), (x - 2, 304)], C) for x in (326, 392)]
    a.anchor.update(bridge_x=420, pluck_min_x=346, pluck_max_x=492, string_y=160, nut_x=410, harp=[[round(sx(i / 33), 1), round(y_at(sx(i / 33)), 1), round(bot(i / 33), 1)] for i in range(34)])


ALL = {k: globals()[k] for k in "classical_guitar guitar_arpeggios concert_harp celtic_harp p_bass j_bass musicman fretless upright violin_bass imperial6".split()}

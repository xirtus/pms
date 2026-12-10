"""Saxophones, clarinets and double reeds."""
from studio import *
from brass import rim, hook


def beak(a, p, ang, L, r, reed=True, lig=LACQ):
    """Mouthpiece with ligature and reed; p is the tip."""
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang)); n = (s, -c); q = lambda u, v=0: (p[0] + u * c + v * n[0], p[1] + u * s + v * n[1])
    a.tube([q(0), q(L)], lambda t: r * (.16 + .84 * np.clip(np.asarray(t) / .5, 0, 1) ** .8), BLACK, .5, step=1.6)
    if reed: a.path(P([q(.5, -r * .18), q(L * .45, -r * .86), q(L * .82, -r * .98), q(L * .82, -r * .62), q(L * .4, -r * .5)]), "#d9bd7c"); a.line([q(L * .3, -r * .62), q(L * .8, -r * .84)], "#fff0c8", .6, .6)
    for u in (.52, .72): a.ring(*q(L * u), ang, r * 1.1, L * .1, lig); a.dome(*q(L * u, -r * 1.2), r * .2, lig)
    a.ring(*q(L * .97), ang, r * 1.04, L * .05, lig)


def engrave(a, pts, m, op=.5):
    for p in pts: a.path(P(p, False), stroke="#2a1604", stroke_width=.7, opacity=op, stroke_linecap="round"); a.path(P([(x + .5, y + .6) for x, y in p], False), stroke="#fff3cc", stroke_width=.5, opacity=op * .8, stroke_linecap="round")
def flower(x, y, s, r=0):
    o = []
    for k in range(5): t = r + k * 1.257; o.append(bez((x, y), (x + s * math.cos(t - .5), y + s * math.sin(t - .5)), (x + s * 1.2 * math.cos(t), y + s * 1.2 * math.sin(t)), (x + s * .9 * math.cos(t + .1), y + s * .9 * math.sin(t + .1)), (x + s * .7 * math.cos(t + .5), y + s * .7 * math.sin(t + .5)), (x + s * .2, y), (x, y), n=8))
    return o


def sax(a, m, top, bot, r0, r1, bell, R, neck, tip, tipang, trim=None, flat=.36, bow=None, nkeys=9, mp=34, low=False, guard=True, s=1.0, loop=None):
    """top/bot: ends of the straight body; bell: centre of the rim; neck: points from the body to the cork."""
    k = trim or m; a.ground((top[0] + bell[0]) / 2, 309, 120 + 30 * s, 7); F = a.frame(top, bot); B = (bell[0] - 6, bot[1]); bw = bow or (B[0] - bot[0]) / 2
    d = np.array([bell[0] - B[0] + 10, -(B[1] - bell[1])], float); d /= np.hypot(*d)
    run = arc(bot[0] + bw, bot[1], bw, 180, 0, 30)  # the bow
    up = bez(run[-1], (run[-1][0], run[-1][1] - 40 * s), (bell[0] - d[0] * 60 * s, bell[1] - d[1] * 60 * s), bell, n=30); full = [top, bot] + run[1:] + up[1:]; Ls = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(full), axis=0).T))]; sb = Ls[1] / Ls[-1]; su = Ls[len(run) + 1] / Ls[-1]
    def rr(t): t = np.asarray(t, float); u = np.clip((t - su) / (1 - su), 0, 1); r2 = r1 * 1.22; return np.where(t < sb, r0 + (r1 - r0) * t / sb, np.where(t < su, r1 + (r2 - r1) * (t - sb) / (su - sb + 1e-9), r2 + (R - r2) * (.40 * u ** 1.15 + .60 * u ** 4.2)))
    nk = smooth([top] + list(neck or [(top[0], top[1] - 1)]), 10)
    if neck: a.tube(nk[::-1], [r0 * .42, r0 * .62, r0 * .82], m, .5); a.tube([nk[-1], (nk[-1][0] + 12 * s * math.cos(math.radians(tipang)), nk[-1][1] + 12 * s * math.sin(math.radians(tipang)))][::-1], r0 * .44, Coat("#b98a55", "#5d3d1c", .1, .4)); ca, sa = math.cos(math.radians(tipang)), math.sin(math.radians(tipang)); tip = (nk[-1][0] - (mp * s + 5 * s) * ca, nk[-1][1] - (mp * s + 5 * s) * sa); a.tube([(nk[-1][0] - 9 * s * ca, nk[-1][1] - 9 * s * sa), nk[-1]], r0 * .44, Coat("#b98a55", "#5d3d1c", .1, .4)); beak(a, tip, tipang, mp * s, r0 * .66, True, k)
    a.tube(full, rr, m, .6)
    for u, w in ((0.012, 5), (.975, 5)): a.ring(*F(u), math.degrees(math.atan2(bot[1] - top[1], bot[0] - top[0])), (r0 if u < .5 else r1) * 1.14, w * s, k)
    a.ring(run[-1][0], run[-1][1] - 2, -90, r1 * 1.36, 5 * s, k)
    # engraving on the bell
    bx, by = up[17]; engrave(a, flower(bx - 2, by, 9 * s) + flower(bx + 4, by + 24 * s, 7 * s, .6) + [smooth([(bx - 12 * s, by + 40 * s), (bx - 4 * s, by + 30 * s), (bx + 2 * s, by + 14 * s), (bx - 4 * s, by + 2 * s)]), smooth([(bx + 12 * s, by + 38 * s), (bx + 8 * s, by + 20 * s), (bx + 12 * s, by + 2 * s)]), smooth([(bx - 12 * s, by - 14 * s), (bx, by - 22 * s), (bx + 12 * s, by - 16 * s)])], m, .34)
    rim(a, *bell, R, m, flat, tuple(d))
    # bell and low keys with their wire guards
    for u, sd, q in ((9, 1, 1.0), (19, 1, .94)):
        x, y = up[u]; rk = r1 * .78 * q; a.dome(x + 2 * s, y, rk, k); a.dome(x + 2 * s, y, rk * .6, k, hollow=True); a.dome(x + 2 * s, y, rk * .14, k)
        if guard: a.wire(arc(x + 2 * s, y, rk * 1.16, 150, 390, 18), 1.9 * s, k); a.wire([(x + 2 * s - rk * 1.1, y + 3), (x + 2 * s + rk * 1.1, y + 3)], 1.6 * s, k); a.dome(x + 2 * s - rk * 1.16, y + rk * .5, 2.2 * s, k); a.dome(x + 2 * s + rk * 1.0, y + rk * .56, 2.2 * s, k)
    # rods down both sides of the body
    L = np.hypot(bot[0] - top[0], bot[1] - top[1]); v = lambda u: r0 + (r1 - r0) * u
    a.rod(F, .10, .97, v(.5) * 1.02, k, 2.2 * s, 7); a.rod(F, .30, .99, -v(.6) * .96, k, 2.0 * s, 6); a.rod(F, .05, .50, v(.2) * 1.5, k, 1.7 * s, 4); a.rod(F, .52, .96, v(.8) * 1.32, k, 1.7 * s, 4)
    a.wire([F(.06, v(0) * 1.9), F(.52, v(.5) * 1.5)], 1.5 * s, k)
    us = np.linspace(.17, .95, nkeys)
    for i, u in enumerate(us):
        rk = v(u) * (.50 + .30 * u); off = v(u) * (-.06 if i % 2 else .1); a.cup(F, u, off, rk, k, rod=v(.5) * 1.02, pearl=False)
    for i, u in enumerate((.235, .315, .385, .62, .70, .78)): a.cup(F, u, v(u) * .38, v(u) * .36, k, rod=v(.5) * 1.0, pearl=True)
    # palm keys, side keys, little finger table
    for i in range(3): x, y = F(.09 + .06 * i, -v(0) * 1.0); a.spat([(x, y), (x + 8 * s, y + 4 * s + i), (x + 13 * s, y + 13 * s)], 3.2 * s, k)
    for i in range(3): x, y = F(.40 + .05 * i, v(.5) * 1.5); a.spat([(x, y), (x - 6 * s, y + 5 * s), (x - 7 * s, y + 16 * s)], 2.9 * s, k)
    x, y = F(.83, v(.9) * 1.5); a.slab([(x - 13 * s, y - 8 * s), (x - 1 * s, y - 9 * s), (x, y), (x - 13 * s, y + 1 * s)], k, 60); a.slab([(x - 13 * s, y + 2 * s), (x, y + 1 * s), (x, y + 8 * s), (x - 12 * s, y + 9 * s)], k, 60); a.tube([(x - 12 * s, y + 11 * s), (x, y + 11 * s)], 1.7 * s, SILV, step=3)
    x, y = run[8]; a.dome(x - 2, y - 4, r1 * .8, k); a.dome(x - 2, y - 4, r1 * .48, k, hollow=True); a.wire(arc(x - 2, y - 4, r1 * .95, 20, 250, 16), 1.7 * s, k); x, y = run[21]; a.dome(x, y - 3, r1 * .78, k); a.dome(x, y - 3, r1 * .46, k, hollow=True)
    # brace between body and bell, octave key on the neck
    x, y = F(.60, -v(.6)); bx2 = up[13][0] - r1 * 1.2; a.wire([(x, y), (bx2, y + 2)], 2.8 * s, k); a.ell((x + bx2) / 2, y + 1, 5.4 * s, 5 * s, "none", stroke=hexc(k.shade(np.array([[0, -.5, .86]]))[0]), stroke_width=2 * s)
    if neck: pts = [(x, y - r0 * .9) for x, y in nk[4:-8]]; a.wire(pts, 1.8 * s, k); a.dome(*pts[-1], 3.0 * s, k); a.dome(*pts[len(pts) // 2], 2 * s, k)
    hook(a, *F(.46, -v(.4)), .55 * s, k)
    a.anchor.update(bell_x=round(bell[0], 1), bell_y=round(bell[1], 1), bell_r=R, bell_dir=[round(float(d[0]), 3), round(float(d[1]), 3)], mouth_x=round(tip[0], 1), mouth_y=round(tip[1], 1), keys=[[round(q, 1) for q in F(u, v(u) * .38)] for u in (.235, .315, .385, .62, .70, .78)])


def alto_sax(a): sax(a, LACQ, (372, 70), (366, 250), 10, 18, (448, 128), 41, [(373, 52), (364, 36), (340, 27), (322, 24)], (282, 12), 17, flat=.38)
def tenor_sax(a): sax(a, OLDG, (362, 82), (352, 244), 11, 21, (450, 112), 48, [(363, 60), (358, 40), (336, 34), (316, 48), (296, 46), (284, 40)], (240, 20), 24, flat=.36, s=1.08, nkeys=9)


def baritone_sax(a):
    """The bari's extra loop sits above the body."""
    m = LACQ; lp = rounded([(388, 92), (388, 22), (352, 22), (352, 64), (322, 64), (322, 40)], 16); a.tube(lp[::-1], [7, 11], m, .55); a.ring(388, 58, 90, 13, 4, m); a.ring(352, 46, 90, 11, 4, m); a.tube(smooth([(322, 44), (320, 28), (306, 20), (286, 22)]), [7, 6, 5.4], m, .5)
    sax(a, m, (388, 92), (380, 236), 13, 24, (486, 96), 52, None, (238, 18), 5, flat=.34, s=1.14, nkeys=8, mp=1)
    a.tube([(276, 22), (290, 22)], 5, Coat("#b98a55", "#5d3d1c", .1, .4)); beak(a, (236, 19), 4, 42, 8.6)


def soprano_sax(a):
    m, F = LACQ, a.frame((150, 160), (700, 160)); a.ground(420, 262, 330, 9); v = lambda u: 6.2 + 12.5 * u; a.tube([F(0), F(.93)], [6.2, 18], m, .6); a.tube([F(.925), F(1.0)], lambda t: 18 + 23 * np.asarray(t) ** 2.4, m, .6, step=1); rim(a, *F(1.0), 41, m, .17); beak(a, (84, 160), 0, 58, 8.6, True, m); a.tube([(138, 160), (152, 160)], 6, Coat("#b98a55", "#5d3d1c", .1, .4)); a.ring(*F(.02), 0, 8.8, 5, m); a.ring(*F(.10), 0, 9.6, 5, m); a.ring(*F(.92), 0, 20, 4, m)
    body_keys(a, F, v, m, m, [.17, .23, .29, .35, .41, .5, .56, .62, .69, .76, .83, .89], pearls=(.26, .32, .38, .53, .59, .66), grow=.62); a.anchor.update(bell_x=700, bell_y=160, bell_r=41, bell_dir=[1, 0], mouth_x=84, mouth_y=160, keys=[[round(q, 1) for q in F(u, 0)] for u in (.26, .32, .38, .53, .59, .66)])


def body_keys(a, F, v, m, pm, cups, pearls=(), grow=.6, holes=(), up=1, side=True, rods=True):
    """Stacks of cups along a straight tube, rods above and below, levers at the joints."""
    if rods: a.rod(F, cups[0] - .02, cups[len(cups) // 2], v(.3) * 1.05 + 1.6, m, 1.9, 5); a.rod(F, cups[len(cups) // 2] + .02, cups[-1] + .02, v(.7) * 1.05 + 1.4, m, 1.9, 5); a.rod(F, cups[1], cups[-2], -(v(.5) * 1.08 + 1.4), m, 1.7, 6); a.rod(F, cups[0] + .03, cups[-3], v(.5) * 1.38 + 3.4, m, 1.4, 4)
    for i, u in enumerate(cups): a.cup(F, u, v(u) * (.08 if i % 2 else -.1), v(u) * grow, m, rod=v(u) * 1.05 + 1.5)
    for u in holes: a.ell(*F(u, 0), v(u) * .58, v(u) * .58, hexc(m.shade(np.array([[-.3, .4, .87]]))[0])); a.ell(*F(u, 0), v(u) * .42, v(u) * .42, "#050404")
    for u in pearls: a.cup(F, u, 0, v(u) * .46, m, pearl=True)
    if side:
        for k in range(3): x, y = F(cups[0] + .035 * k, v(.1) * 1.3); a.spat([(x, y), (x + 8, y - 4 - k), (x + 18, y - 5 - k)], 2.8, m)
        for k in range(3): x, y = F(cups[-2] - .05 * k, -v(.8) * 1.25); a.spat([(x, y), (x - 9, y + 5 + k * 1.4), (x - 22, y + 6 + k * 1.6)], 3.1, m)


def clar(a, x0, x1, r0, r1, R, yc=160, k=1.0, name="bb"):
    """Grenadilla clarinet: barrel, two joints with silver rings, open tone holes, spatula levers, bell."""
    a.ground(410, yc + 98, 340, 9); L = x1 - x0; F = a.frame((x0, yc), (x1, yc)); beak(a, (x0 - 4, yc), 0, L * .115, r1 * .86, True, SILV)
    u = [.112, .20, .205, .52, .525, .865, .87, 1.0]; a.tube([F(.112), F(.20)], [r1 * 1.12, r1 * 1.2, r1 * 1.12], GREN, .6, step=4); a.tube([F(.20), F(.865)], [r0, r0, r0 * 1.02, r1], GREN, .6, step=6); a.tube([F(.865), F(1)], lambda t: r1 * 1.16 + (R - r1 * 1.16) * np.asarray(t) ** 2.1, GREN, .6, step=1.6)
    gr = a.grain("walnut"); a.group('opacity=".35" clip-path="%s"' % a.clip(P([F(.112, r0), F(.87, r0), F(.87, -r0), F(.112, -r0)]))); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s"/>' % (*map(f, (x0, yc - r1 * 1.2, L, r1 * 2.4)), gr)); a.end()
    for q, rr, w in ((.114, r1 * 1.16, 5), (.199, r1 * 1.16, 5), (.207, r0 * 1.1, 4), (.515, r0 * 1.1, 4), (.526, r0 * 1.1, 5), (.858, r1 * 1.08, 5), (.869, r1 * 1.22, 5)): a.ring(*F(q), 0, rr, w * k, SILV)
    a.mouth(*F(1), (1, 0), R, .15, GREN, throat=.2); a.tube([F(.992), F(1.002)], [R * .97, R * 1.01], SILV, step=1.2); a.ell(*F(1.002), R * .155, R * 1.0, "none", stroke="#dfe4ea", stroke_width=1.4)
    v = lambda t: r0; body_keys(a, F, v, SILV, SILV, [.245, .30, .455, .49, .60, .70, .785, .82], grow=.62, holes=(.34, .375, .41, .645, .675, .745))
    a.spat([F(.36, r0 * 1.5), F(.40, r0 * 2.1), F(.45, r0 * 2.0)], 2.6, SILV); a.spat([F(.50, -r0 * 1.4), F(.54, -r0 * 2.2), F(.60, -r0 * 2.1)], 3, SILV); a.spat([F(.55, -r0 * 1.2), F(.58, -r0 * 1.8), F(.63, -r0 * 1.6)], 2.8, SILV)
    a.anchor.update(bell_x=round(x1, 1), bell_y=yc, bell_r=R, bell_dir=[1, 0], mouth_x=x0, mouth_y=yc, keys=[[round(q, 1) for q in F(u_, 0)] for u_ in (.34, .375, .41, .645, .675, .745)])


def bb_clarinet(a): clar(a, 44, 752, 14.5, 16.5, 40)
def eb_clarinet(a): clar(a, 134, 668, 12.5, 14, 33)


def bass_clarinet(a):
    m = SILV; y = 136; a.ground(420, 296, 330, 9); a.group('transform="translate(-30 0)"'); F = a.frame((196, y), (640, y)); r = 15.5
    beak(a, (70, 74), 22, 58, 11, True, m); a.tube(smooth([(120, 94), (146, 102), (158, 118), (172, 134), (198, y)]), [7.4, 9, 12], m, .6)
    a.tube([F(0), F(.47)], r, GREN, .6, step=9); a.tube([F(.47), F(1)], [r, r * 1.04], GREN, .6, step=9); [a.ring(*F(q), 0, r * 1.12, w, m) for q, w in ((.01, 8), (.462, 5), (.48, 6), (.988, 8))]
    bell = bez((640, y), (690, y), (722, 150), (722, 190), n=20); up = rounded([(640, y), (712, y), (712, 226), (760, 226), (760, 150)], 30); Ls = 1
    a.tube(rounded([(640, y), (690, y), (690, 254), (752, 254), (752, 150)], 30), lambda t: 15 + 4 * np.asarray(t) + 36 * np.clip((np.asarray(t) - .6) / .4, 0, 1) ** 2.6, m, .6); rim(a, 752, 150, 55 * .98, m, .34, (0, -1)); a.ring(690, 178, 90, 18.5, 5, m); engrave(a, flower(752, 206, 10) + flower(752, 232, 7, .5), m, .3)
    body_keys(a, F, lambda u: r, m, m, [.05, .11, .17, .24, .31, .38, .43, .53, .60, .68, .76, .84, .92], grow=.64, pearls=(.21, .275, .345, .565, .64, .72)); [a.cup(F, u, -r * 2.0, 7, m, rod=-r * 1.05) for u in (.57, .66, .75)]; a.wire([(690 + 8, 150), (726, 176)], 3, m); a.tube([(330, y + 17), (330, y + 58)], [2.4, 2.4], CHRM, .4); a.end()
    a.anchor.update(bell_x=722, bell_y=150, bell_r=54, bell_dir=[0, -1], mouth_x=40, mouth_y=74, keys=[[round(F(u, 0)[0] - 30, 1), y] for u in (.21, .275, .345, .565, .64, .72)])


def dreed(a, x, y, s=1.0, ang=0, L=34):
    c, n = math.cos(math.radians(ang)), math.sin(math.radians(ang)); q = lambda u, v=0: (x + u * s * c + v * s * n, y + u * s * n - v * s * c); a.path(P([q(0, 3.3), q(8, 3.5), q(L, 2.2), q(L, -2.2), q(8, -3.5), q(0, -3.3)]), a.lin(*q(0, 3.5), *q(0, -3.5), [(0, "#f2dfae"), (.5, "#d6b673"), (1, "#8f6a30")])); a.line([q(L * .34, 3.2), q(L * .42, 0), q(L * .34, -3.2)], "#7a5522", .5, .6); a.tube([q(L * .72), q(L * 1.02)], 2.9 * s, Coat("#8e1f24", "#33060a", .3), step=2); a.tube([q(L), q(L * 1.5)], [2.2 * s, 2.8 * s], LACQ, step=4)


def oboelike(a, x0, x1, r0, r1, yc, bell, cor=False):
    a.ground(410, yc + 96, 330, 8); F = a.frame((x0, yc), (x1, yc)); L = x1 - x0
    if cor: a.tube(smooth([(x0 - 74, yc - 30), (x0 - 48, yc - 26), (x0 - 22, yc - 10), (x0 + 4, yc)]), 3, SILV, .6); dreed(a, x0 - 122, yc - 37, 1, 8)
    else: dreed(a, x0 - 48, yc, 1.05)
    a.tube([F(0), F(.02), F(.94)], [r0 * 1.35, r0 * 1.02, r0, r0 * 1.05, r0 * 1.1, (r0 + r1) / 2, r1], GREN, .6, step=4)
    if bell == "pear": a.tube([F(.925), F(1.06)], lambda t: r1 + 17 * np.sin(np.pi * np.clip(np.asarray(t) * .86 + .02, 0, 1)) ** 1.25 - 3 * np.asarray(t), GREN, .6, step=1.6); ex = F(1.06); R = r1 + 17 * math.sin(math.pi * .88) ** 1.25 - 3
    else: a.tube([F(.93), F(1.04)], lambda t: r1 + 12 * np.asarray(t) ** 1.7, GREN, .6, step=1.6); ex = F(1.04); R = r1 + 12
    a.mouth(*ex, (1, 0), R, .17, GREN, throat=.3); a.ell(*ex, R * .17, R, "none", stroke="#d4dae1", stroke_width=1.5)
    for q, rr in ((.035, r0 * 1.12), (.475, r0 * 1.16), (.49, r0 * 1.16), (.925, r1 * 1.12)): a.ring(*F(q), 0, rr, 4.5, SILV)
    v = lambda u: r0 + (r1 - r0) * .5 * u; body_keys(a, F, v, SILV, SILV, [.08, .13, .18, .225, .27, .315, .36, .405, .445, .53, .575, .62, .665, .71, .755, .80, .845, .89], grow=.66); [a.cup(F, u, 0, v(u) * .6, SILV, hole=True) for u in (.2475, .2925, .3375, .5975, .6425, .6875)]
    a.spat([F(.40, r0 * 1.8), F(.45, r0 * 2.5), F(.50, r0 * 2.2)], 3, SILV); a.spat([F(.74, -r0 * 1.6), F(.69, -r0 * 2.5), F(.64, -r0 * 2.3)], 3, SILV); a.rod(F, .10, .44, -(r0 * 1.8), SILV, 1.4, 4)
    a.anchor.update(bell_x=round(ex[0], 1), bell_y=yc, bell_r=round(R, 1), bell_dir=[1, 0], mouth_x=x0 - (122 if cor else 48), mouth_y=yc - (37 if cor else 0), keys=[[round(q, 1) for q in F(u, 0)] for u in (.2475, .2925, .3375, .5975, .6425, .6875)])


def oboe(a): oboelike(a, 106, 716, 11, 15.5, 160, "flare")
def english_horn(a): oboelike(a, 166, 700, 12, 16, 166, "pear", True)


FLAM = ("#b4592a", "#8a3512", "#571c09", "#260a04", "#120402"); REDM = Coat("#96401c", "#2a0c04", .5, .09)


def flamed(a, p0, p1, r, m=REDM, sh=.6):
    a.tube([p0, p1], r, m, sh, step=8); q = r if np.isscalar(r) else max(r); x0, x1 = sorted((p0[0], p1[0])); y0, y1 = sorted((p0[1], p1[1])); v = abs(p1[1] - p0[1]) > abs(p1[0] - p0[0]); b = (x0 - q, y0, 2 * q, y1 - y0) if v else (x0, y0 - q, x1 - x0, 2 * q); a.group('clip-path="%s" opacity=".5"' % a.clip("M%s %sh%sv%sh%sZ" % tuple(map(f, (b[0], b[1], b[2], b[3], -b[2])))))
    a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s"/>' % (*map(f, b), a.grain("flame"))); a.end()


def bassoon(a):
    """Laid on its side: bell joint and long joint above, wing joint below, folded in the boot at the left."""
    a.ground(410, 274, 350, 9); yl, yw = 132, 172; xb, xe = 66, 262
    a.tube(smooth([(660, yw), (690, yw - 4), (712, yw + 14), (716, yw + 44), (700, yw + 58)]), [4.4, 3.2, 2.2], SILV, .6); dreed(a, 664, yw + 78, 1.1, -28, 30)
    flamed(a, (xe, yl), (640, yl), [15.5, 14.5]); flamed(a, (640, yl), (738, yl), [15, 13, 12.5]); a.tube([(734, yl), (756, yl)], [13.5, 15, 15.5, 15], IVOR, .5, step=1.6); a.mouth(756, yl, (1, 0), 15, .18, IVOR, throat=.5)
    flamed(a, (xe, yw), (664, yw), [15, 13, 10.5]); o = [(xb + 12, yl - 19), (xe + 4, yl - 18), (xe + 4, yw + 18), (xb + 12, yw + 19)]; boot = P(bez((xb + 14, yl - 19), (xb, yl - 18), (xb, yl), (xb, (yl + yw) / 2), (xb, yw), (xb, yw + 18), (xb + 14, yw + 19)) + [(xe + 4, yw + 18), (xe + 4, yl - 18)])
    a.path(boot, "#000", opacity=.6, filter=a.blur(5), transform="translate(3 7)"); a.wood(boot, FLAM, (xb, yl - 19, xe - xb + 4, yw - yl + 38), "spruce", .25, 13, .6); a.sheen([(xb + 12, yl - 11), (xe, yl - 11), (xe, yl - 5), (xb + 12, yl - 4)], boot, .5, 2); a.sheen([(xb + 12, yw - 8), (xe, yw - 8), (xe, yw - 3), (xb + 12, yw - 2)], boot, .28, 2)
    a.tube([(xb - 3, (yl + yw) / 2 - 24), (xb - 3, (yl + yw) / 2 + 24)], [9, 10, 9], SILV, .4, step=4)
    for x, y, r in ((xe, yl, 18), (xe, yw, 17.5), (640, yl, 17.5), (734, yl, 15.5), (658, yw, 12.5)): a.ring(x, y, 0, r, 7, SILV)
    F1, F2 = a.frame((xe, yl), (640, yl)), a.frame((xe, yw), (658, yw)); FB = a.frame((xb, (yl + yw) / 2), (xe, (yl + yw) / 2)); v = lambda u: 15
    a.rod(F1, .05, .98, 17.5, SILV, 2.1, 8); a.rod(F1, .10, .90, -14, SILV, 1.8, 7); a.rod(F2, .05, .9, -15.5, SILV, 2, 7); a.rod(FB, .1, .95, 41, SILV, 2, 4); a.rod(FB, .12, .95, -42, SILV, 2, 4)
    for u, r in ((.12, 8.5), (.27, 8.5), (.45, 9), (.66, 9.5), (.88, 9.5)): a.cup(F1, u, 2, r, SILV, rod=17.5)
    for u in (.14, .30, .46): a.ell(*F2(u, 1), 4.4, 4.4, "#c9ced4"); a.ell(*F2(u, 1), 3.2, 3.2, "#080303")
    for u, r in ((.62, 5), (.76, 4.6), (.88, 4.2)): a.cup(F2, u, 0, r, SILV, rod=-13)
    for u, o_, r in ((.2, 16, 10), (.46, 18, 9.5), (.72, 16, 9), (.3, -20, 9), (.6, -20, 8.6)): a.cup(FB, u, o_, r, SILV, rod=41 if o_ > 0 else -42)
    for k in range(4): x = 330 + 17 * k; a.spat([(x, yl + 18), (x + 6, yl + 25), (x + 18, yl + 24)], 3, SILV)
    for k in range(3): x = 150 + 22 * k; a.spat([(x, yw + 17), (x + 7, yw + 27), (x + 20, yw + 27)], 3.2, SILV)
    a.anchor.update(bell_x=756, bell_y=yl, bell_r=15, bell_dir=[1, 0], mouth_x=664, mouth_y=yw + 78, keys=[[round(q, 1) for q in F2(u, 1)] for u in (.14, .30, .46, .62, .76, .88)])


def contrabassoon(a):
    """Four parallel tubes folded twice, with a metal bell turned down."""
    a.ground(410, 300, 350, 9); ys = (84, 124, 164, 204); x0, x1 = 92, 654
    a.tube(smooth([(x1, 204), (694, 206), (716, 220), (722, 244), (706, 258)]), [5, 3.6, 2.5], SILV, .6); dreed(a, 666, 278, 1.2, -28, 32)
    a.tube(rounded([(x0 + 4, ys[0]), (x0 - 24, ys[0]), (x0 - 24, ys[1]), (x0 + 4, ys[1])], 20), 15, SILV, .5); a.tube(rounded([(x0 + 4, ys[2]), (x0 - 24, ys[2]), (x0 - 24, ys[3]), (x0 + 4, ys[3])], 20), 13, SILV, .5); a.tube(rounded([(x1 - 24, ys[1]), (x1 + 10, ys[1]), (x1 + 10, ys[2]), (x1 - 24, ys[2])], 20), 14, SILV, .5)
    for y, r, e in zip(ys, (17, 16, 14.5, 12.5), (x1 + 6, x1 - 30, x1 - 30, x1 - 2)): flamed(a, (x0, y), (e, y), r); [a.ring(x, y, 0, r * 1.1, 8, SILV) for x in (x0 + 4, 300, 480, e - 4)]
    a.tube(rounded([(x1 + 2, ys[0]), (716, ys[0]), (716, 150)], 32), lambda t: 17 + 2 * np.asarray(t) + 21 * np.clip((np.asarray(t) - .5) / .5, 0, 1) ** 2, SILV, .6); rim(a, 716, 150, 40, SILV, .24, (0, 1))
    for i, y in enumerate(ys[1:]): F = a.frame((x0, y), (x1 - 30, y)); r = 15 - i; a.rod(F, .06, .95, r + 3.4, SILV, 2, 8); [a.cup(F, u, 0, q, SILV, rod=r + 3.4) for u, q in (((.14, 10), (.3, 10), (.52, 9.6), (.7, 9.6), (.88, 9)) if i < 2 else ((.1, 7), (.2, 7), (.42, 7), (.52, 7), (.62, 7), (.8, 6.6)))]
    for k in range(5): x = 330 + 18 * k; a.spat([(x, 216), (x + 6, 226), (x + 19, 226)], 3.2, SILV)
    a.tube([(380, 218), (380, 296)], 2.6, CHRM, .4); a.anchor.update(bell_x=716, bell_y=150, bell_r=40, bell_dir=[0, 1], mouth_x=666, mouth_y=278, keys=[[round(x0 + (x1 - 30 - x0) * u, 1), 204] for u in (.1, .2, .42, .52, .62, .8)])


ALL = {k: globals()[k] for k in "bb_clarinet eb_clarinet bass_clarinet soprano_sax alto_sax tenor_sax baritone_sax oboe english_horn bassoon contrabassoon".split()}

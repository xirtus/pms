"""World and folk plucked strings."""
from guitars import *
from perc import COPR, BRAS
from keys import Cam, floor

SUNB = ("#f4c879", "#dc9636", "#9e4e17", "#3a1406", "#120401")
NATR = ("#f1c983", "#dca35a", "#b97a34", "#6a3a12", "#2a1204")
DARKT = ("#c27a3a", "#954f1c", "#5f2a0c", "#281004", "#0e0401")
PAUL = Coat("#d6a46a", "#5a3414", .38, .14); PAUL.grain, PAUL.grainop = "walnut", .55
REDL = Coat("#8e1c18", "#250404", .6, .08)


def strings_(a, x0, x1, ys0, ys1, w, col="#e9edf1", op=.92, sh=4):
    for (y0, y1), ww in zip(zip(ys0, ys1), w): a.line([(x0 + 1, y0 + sh), (x1 + 1, y1 + sh)], "#000", ww + .6, .3)
    for (y0, y1), ww in zip(zip(ys0, ys1), w): a.line([(x0, y0), (x1, y1)], "#17181a", ww + .7, .8); a.line([(x0, y0), (x1, y1)], col, ww, op); a.line([(x0, y0 - ww * .25), (x1, y1 - ww * .25)], "#fff", ww * .3, .8)


def flattop(a, tone, twelve=False):
    """Dreadnought: square shoulders, wide waist, tortoise guard, belly bridge with pins."""
    x0, yc, L = 40, 160, 362; q = lambda u, v: (x0 + u * L, v * L); x1 = x0 + L
    half = bez(q(0, 0), q(0, .2), q(.03, .4), q(.24, .4), q(.42, .4), q(.47, .32), q(.58, .318), q(.69, .315), q(.70, .35), q(.83, .352), q(.96, .352), q(1.0, .24), q(1.0, .1), q(1, .05), q(1, .02), q(1, 0))
    o = [(x, yc - v) for x, v in half] + [(x, yc + v) for x, v in half][::-1]; d = P(o); a.ground((x0 + x1) / 2, 306, 210, 8)
    a.path(d, "#000", opacity=.6, filter=a.blur(9), transform="translate(6 11)"); a.path(d, "#1c0a05", transform="translate(1.4 3.6)")
    a.wood(d, tone, (x0, 18, L, 284), "spruce", .32, 16, 0, hot=(x0 + L * .4, 120), gloss=.8)
    a.group('clip-path="%s"' % a.clip(d)); [a.path(d, stroke=s, stroke_width=w, opacity=op) for s, w, op in (("#f3efe4", 8, .95), ("#1a0b05", 6, 1), ("#f3efe4", 4.4, .9), ("#2a0f06", 3, 1))]; a.end()
    a.sheen(bez((70, 110), (92, 46), (150, 26), (210, 36), (160, 42), (112, 62), (70, 110)), d, .3, 5); a.sheen(bez((300, 70), (330, 56), (370, 64), (392, 104), (364, 82), (334, 74), (300, 70)), d, .3, 4)
    sx = x0 + L * .70; g = bez((sx - 28, yc + 31), (sx - 52, yc + 60), (sx - 40, yc + 104), (sx - 2, yc + 98), (sx + 28, yc + 92), (sx + 32, yc + 60), (sx + 30, yc + 33), (sx + 8, yc + 48), (sx - 14, yc + 48), (sx - 28, yc + 31))
    a.path(P(g), a.rad(sx - 20, yc + 60, 70, [(0, "#8a2a14"), (.5, "#4a1206"), (1, "#1a0502")])); a.group('clip-path="%s" opacity=".7"' % a.clip(P(g))); a.add('<rect x="%s" y="%s" width="90" height="80" filter="%s"/>' % (f(sx - 52), f(yc + 28), a.grain("burl"))); a.end()
    rosette(a, sx, yc, 29, 39)
    bx = x0 + L * .27; bp = bez((bx - 13, yc - 70), (bx - 18, yc - 30), (bx - 18, yc + 30), (bx - 13, yc + 70), (bx + 13, yc + 70), (bx + 13, yc - 70), (bx - 13, yc - 70)); a.path(P(bp), "#000", opacity=.6, filter=a.blur(3), transform="translate(2 5)"); a.path(P(bp), a.lin(bx - 16, 0, bx + 13, 0, [(0, "#1d0b07"), (.3, "#4a2214"), (.6, "#2a110a"), (1, "#14060300")]))
    a.slab([(bx + 4, yc - 36), (bx + 7, yc - 36), (bx + 7, yc + 36), (bx + 4, yc + 36)], BONE, 0)
    nx = 694; hw = 22.5 if twelve else 20.5; a.path(P([(x1 - 2, yc - hw * .94), (nx + 2, yc - hw * .82), (nx + 2, yc + hw * .82), (x1 - 2, yc + hw * .94)]), "#2c140b")
    L2 = 84; hp = bez((nx + 2, yc - hw), (nx + 10, yc - hw * 1.2), (nx + 30, yc - hw * 1.28), (nx + 60, yc - hw * 1.4), (nx + 76, yc - hw * 1.45), (nx + L2, yc - hw * 1.2), (nx + L2, yc)); ho = hp + [(p, 2 * yc - q_) for p, q_ in hp[::-1]]
    npeg = 6 if twelve else 3
    for k in range(npeg):
        px = nx + 16 + (60 / max(1, npeg - 1)) * k
        for s in (-1, 1): a.tube([(px, yc + s * hw * 1.2), (px, yc + s * hw * 1.62)], 1.6, CHRM, step=3); a.dome(px, yc + s * hw * 1.9, 4.6 if twelve else 5.6, CHRM, ry=3.8 if twelve else 4.6)
    a.path(P(ho), "#000", opacity=.5, filter=a.blur(3), transform="translate(2 5)"); a.wood(P(ho), ("#3a2014", "#24120a", "#150a05", "#0a0402", "#050201"), (nx, yc - hw * 1.6, L2 + 4, hw * 3.2), "walnut", .35, 5)
    for k in range(npeg):
        px = nx + 16 + (60 / max(1, npeg - 1)) * k
        for s in (-1, 1): a.dome(px, yc + s * hw * .74, 2.9 if twelve else 3.8, CHRM)
    board(a, x1 - 4, nx, hw * 1.02, hw * .84, EBO2, 20, over=70, scale=(nx - bx - 6), dots="pearl")
    ys = [(k / 5 - .5) for k in range(6)]; W = [2.0, 1.7, 1.45, 1.2, .95, .8]
    if twelve:
        for i, y in enumerate(ys):
            for o, wmul in ((-2.6, .55 if i < 4 else 1), (2.6, 1)): wires(a, [[(bx + 5, yc + y * 52 + o), (nx + 2, yc + y * hw * 1.45 + o * .55)]], [W[i] * wmul], [2 if (i < 4 and wmul == 1) else False])
    else: wires(a, [[(bx + 5, yc + y * 48), (nx + 2, yc + y * hw * 1.42)] for y in ys], W, [2, 2, 2, 2, False, False])
    for y in ys: [a.dome(bx - 6, yc + y * (52 if twelve else 48) + o, 2.4, BONE) for o in ((-2.6, 2.6) if twelve else (0,))]
    a.anchor.update(bridge_x=round(bx + 5, 1), pluck_min_x=round(bx + 18, 1), pluck_max_x=round(x1 - 44, 1), hole_x=round(sx, 1), hole_r=29, string_y=yc, nut_x=nx, strings=[[round(yc + y * (52 if twelve else 48), 1), round(yc + y * hw * 1.42, 1)] for y in ys])


def steel_guitar(a): flattop(a, SUNB)
def twelve_string_guitar(a): flattop(a, NATR, True)


def chrome_ring(a, x, y, r, w, mat=CHRM):
    st = a.across(mat, (1, 0)); a.ell(x, y, r, r, "none", stroke=a.lin(x - r, y - r, x + r, y + r, st), stroke_width=w); a.ell(x, y, r - w / 2, r - w / 2, "none", stroke="#000", stroke_width=.8, opacity=.5); a.ell(x, y, r + w / 2, r + w / 2, "none", stroke="#000", stroke_width=.8, opacity=.6)


def banjo(a):
    x, y, R = 214, 160, 128; a.ground(400, 306, 300, 8)
    a.ell(x + 6, y + 12, R + 14, R + 14, "#000", opacity=.6, filter=a.blur(9)); a.ell(x, y, R + 8, R + 8, a.rad(x - 30, y - 40, R + 30, [(0, "#a35a24"), (.7, "#5a2a0c"), (1, "#1e0a02")]))
    chrome_ring(a, x, y, R + 2, 9)
    for i in range(24):
        t = 2 * math.pi * i / 24; c, s = math.cos(t), math.sin(t); a.tube([(x + (R - 2) * c, y + (R - 2) * s), (x + (R + 6) * c, y + (R + 6) * s)], 2.2, CHRM, step=2); a.dome(x + (R + 6) * c, y + (R + 6) * s, 3.4, CHRM)
    a.ell(x, y, R - 6, R - 6, a.rad(x - 30, y - 40, R * 1.2, [(0, "#fbf8f0"), (.6, "#ece6d6"), (.9, "#c9c0aa"), (1, "#8d8570")])); a.group('clip-path="%s" opacity=".25"' % a.clip(P(arc(x, y, R - 6, 0, 360, 60)))); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s"/>' % (f(x - R), f(y - R), f(2 * R), f(2 * R), a.grain("burl"))); a.end()
    chrome_ring(a, x, y, R - 4, 7)
    a.path(P(bez((x + R - 60, y - 14), (x - 40, y - 8), (x - R + 10, y - 6), (x - R - 6, y), (x - R + 10, y + 6), (x - 40, y + 8), (x + R - 60, y + 14))), "#000", opacity=.5, filter=a.blur(3), transform="translate(2 4)")
    a.path(P([(x - R + 2, y - 10), (x - R - 14, y - 6), (x - R - 14, y + 6), (x - R + 2, y + 10), (x - R + 56, y + 13), (x - R + 56, y - 13)]), a.lin(0, y - 13, 0, y + 13, a.across(CHRM, (1, 0))))
    bx = x - 52; a.slab([(bx - 3, y - 18), (bx + 3, y - 18), (bx + 3, y + 18), (bx - 3, y + 18)], MAPL, 0)
    nx = 690; hw = 15; a.path(P([(x + R - 4, y - hw * 1.05), (nx, y - hw * .86), (nx, y + hw * .86), (x + R - 4, y + hw * 1.05)]), "#3a1a0a")
    board(a, x + R - 8, nx, hw * 1.05, hw * .86, EBO2, 22, over=88, scale=(nx - bx), dots="pearl")
    L2 = 82; hp = bez((nx + 2, y - hw), (nx + 20, y - hw * 1.6), (nx + 40, y - hw * 2.2), (nx + 60, y - hw * 1.9), (nx + L2, y - hw * 1.4), (nx + L2 + 6, y - hw * .4), (nx + L2, y)); ho = hp + [(p, 2 * y - q_) for p, q_ in hp[::-1]]
    a.path(P(ho), "#000", opacity=.5, filter=a.blur(3), transform="translate(2 5)"); a.wood(P(ho), ("#4a2410", "#2e150a", "#1a0a04", "#0a0402", "#050201"), (nx, y - hw * 2.4, L2 + 8, hw * 4.8), "walnut", .4, 5)
    a.path(P(arc(nx + 44, y, 16, 0, 360, 30, 10)), "#f3efe6", opacity=.85)
    for i, (px, s) in enumerate(((nx + 22, -1), (nx + 54, -1), (nx + 22, 1), (nx + 54, 1))): a.tube([(px, y + s * hw * 1.4), (px, y + s * hw * 2.1)], 1.6, CHRM, step=3); a.dome(px, y + s * hw * 2.4, 5, BONE, ry=4)
    fx = nx - (nx - bx) * (1 - 2 ** (-5 / 12)); a.tube([(fx, y + hw * .95), (fx, y + hw * 1.7)], 1.6, CHRM, step=3); a.dome(fx, y + hw * 2.0, 4.6, BONE, ry=3.8)
    ys = [-.42, -.21, 0, .21, .42]; strings_(a, bx - 50, nx, [y + v * 30 for v in ys], [y + v * hw * 1.6 for v in ys], [1.3, 1.1, .9, .8, .7])
    a.line([(fx, y + .42 * 30 * (1 - (fx - bx + 50) / (nx - bx + 50)) + .42 * hw * 1.6 * (fx - bx + 50) / (nx - bx + 50)), (fx, y + hw * .9)], "#e9edf1", .6, .9)
    a.anchor.update(bridge_x=bx, pluck_min_x=bx + 12, pluck_max_x=x + R - 20, string_y=y, nut_x=nx, strings=[[round(y + v * 30, 1), round(y + v * hw * 1.6, 1)] for v in ys])


def mandolin(a):
    x, y = 210, 160; a.ground(330, 300, 230, 8)
    o = smooth([(x - 150, y), (x - 138, y - 66), (x - 90, y - 104), (x - 20, y - 112), (x + 50, y - 96), (x + 110, y - 58), (x + 150, y - 22), (x + 166, y), (x + 150, y + 22), (x + 110, y + 58), (x + 50, y + 96), (x - 20, y + 112), (x - 90, y + 104), (x - 138, y + 66), (x - 150, y)], 6); d = P(o)
    a.path(d, "#000", opacity=.6, filter=a.blur(9), transform="translate(6 10)"); a.path(d, "#1c0a05", transform="translate(1.4 3.6)"); a.wood(d, SUNB, (x - 152, y - 114, 320, 228), "spruce", .3, 16, 0, hot=(x - 40, y - 40), gloss=.9)
    a.group('clip-path="%s"' % a.clip(d)); [a.path(d, stroke=s, stroke_width=w, opacity=op) for s, w, op in (("#f3efe4", 6, .95), ("#1a0b05", 4.4, 1), ("#f3efe4", 3, .9))]; a.end()
    hx = x + 52; a.ell(hx, y, 34, 24, "#0a0402"); a.ell(hx, y, 34, 24, "none", stroke="#f0e4c8", stroke_width=2.4); a.ell(hx, y, 38, 28, "none", stroke="#2a1006", stroke_width=2)
    a.ell(hx + 4, y + 6, 30, 18, "#3a2412", opacity=.5)
    bx = x - 50; a.slab([(bx - 5, y - 28), (bx + 5, y - 28), (bx + 5, y + 28), (bx - 5, y + 28)], EBO2, 0); a.slab([(bx + 1, y - 26), (bx + 3, y - 26), (bx + 3, y + 26), (bx + 1, y + 26)], BONE, 0)
    tp = [(x - 152, y - 16), (x - 112, y - 22), (x - 112, y + 22), (x - 152, y + 16)]; a.path(P(tp), a.lin(0, y - 22, 0, y + 22, a.across(NICK, (1, 0)))); [a.line([(x - 148, y + v), (x - 116, y + v * 1.3)], "#4a4a4a", .5, .6) for v in (-8, 0, 8)]
    nx = 640; hw = 15; a.path(P([(x + 160, y - hw * 1.05), (nx, y - hw * .9), (nx, y + hw * .9), (x + 160, y + hw * 1.05)]), "#2c140b")
    board(a, x + 96, nx, hw * 1.08, hw * .9, EBO2, 20, over=0, scale=(nx - bx), dots="pearl")
    L2 = 96; hp = bez((nx + 2, y - hw), (nx + 20, y - hw * 1.6), (nx + 50, y - hw * 2.1), (nx + 80, y - hw * 2.0), (nx + L2, y - hw * 1.7), (nx + L2 + 8, y - hw * .6), (nx + L2 + 6, y)); ho = hp + [(p, 2 * y - q_) for p, q_ in hp[::-1]]
    a.path(P(ho), "#000", opacity=.5, filter=a.blur(3), transform="translate(2 5)"); a.wood(P(ho), ("#4a2410", "#2e150a", "#1a0a04", "#0a0402", "#050201"), (nx, y - hw * 2.4, L2 + 10, hw * 4.8), "walnut", .4, 5)
    for k in range(4):
        px = nx + 18 + 20 * k
        for s in (-1, 1): a.tube([(px, y + s * hw * 1.5), (px, y + s * hw * 2.2)], 1.6, NICK, step=3); a.dome(px, y + s * hw * 2.5, 4.4, BONE, ry=3.6); a.dome(px, y + s * hw * .8, 2.6, NICK)
    ys = [-.39, -.13, .13, .39]
    for i, v in enumerate(ys):
        for o in (-2.2, 2.2): strings_(a, x - 140, nx, [y + v * 46 + o], [y + v * hw * 1.7 + o * .5], [1.1 - .15 * i])
    a.anchor.update(bridge_x=bx, pluck_min_x=bx + 12, pluck_max_x=x + 70, hole_x=hx, hole_r=24, string_y=y, nut_x=nx, strings=[[round(y + v * 46, 1), round(y + v * hw * 1.7, 1)] for v in ys])


def gourd(a, x, y, r, tone):
    d = P(arc(x, y, r, 0, 360, 80, r * .96)); a.path(d, "#000", opacity=.6, filter=a.blur(9), transform="translate(6 10)"); a.wood(d, tone, (x - r, y - r, 2 * r, 2 * r), "walnut", .5, 18, 0, hot=(x - r * .35, y - r * .45), gloss=1.0)
    a.ell(x - r * .38, y - r * .44, r * .32, r * .14, "#fff", -30, opacity=.22, filter=a.blur(5))


def sitar(a):
    yc = 160; a.ground(420, 308, 330, 9); gourd(a, 150, yc + 8, 118, DARKT)
    top = smooth([(60, yc), (90, yc - 64), (170, yc - 80), (250, yc - 46), (268, yc), (250, yc + 46), (170, yc + 80), (90, yc + 64), (60, yc)], 6); a.wood(P(top), ("#c9884a", "#a0642c", "#6d3c15", "#3a1a05", "#150802"), (60, yc - 82, 212, 164), "walnut", .5, 8, 0, gloss=.8)
    a.path(P(top), stroke="#f3ead6", stroke_width=2.2, opacity=.9); a.path(P([(u * .86 + 165 * .14, v * .86 + yc * .14) for u, v in top]), stroke="#f3ead6", stroke_width=1, opacity=.6, stroke_dasharray="3 3")
    gourd(a, 668, yc + 58, 44, DARKT)
    nx0, nx1, hw = 250, 760, 22; nk = [(nx0, yc - hw), (nx1, yc - hw * .92), (nx1, yc + hw * .92), (nx0, yc + hw)]; a.path(P(nk), "#000", opacity=.55, filter=a.blur(4), transform="translate(2 6)"); a.wood(P(nk), ("#9a5a28", "#7a421a", "#55290c", "#2a1204", "#120601"), (nx0, yc - hw, nx1 - nx0, 2 * hw), "walnut", .5, 6)
    for yy in (yc - hw + 1.5, yc + hw - 1.5): a.line([(nx0, yy), (nx1, yy * .99 + yc * .01)], "#f3ead6", 1.6, .9)
    for k in range(19):
        x = nx0 + 30 + (nx1 - nx0 - 120) * (1 - 2 ** (-k / 9)) / (1 - 2 ** (-18 / 9)); a.path(P(bez((x - 2, yc - hw - 3), (x + 4, yc - 6), (x + 4, yc + 6), (x - 2, yc + hw + 3))), "none", stroke="#000", stroke_width=3, opacity=.5); a.line(bez((x - 3, yc - hw - 3), (x + 3, yc - 6), (x + 3, yc + 6), (x - 3, yc + hw + 3)), "#e4e8ec", 1.8, 1)
    for k in range(7): px = nx1 - 140 + 22 * k; a.tube([(px, yc - hw), (px - 4, yc - hw - 32)], [3.2, 2.4], DKWD_, .4, step=3); a.dome(px - 4, yc - hw - 34, 5, BONE)
    for k in range(4): px = nx1 - 120 + 26 * k; a.tube([(px, yc + hw), (px - 4, yc + hw + 30)], [3.2, 2.4], DKWD_, .4, step=3); a.dome(px - 4, yc + hw + 32, 5, BONE)
    for k in range(9): px = nx0 + 60 + 40 * k; a.dome(px, yc + hw - 4, 2.2, BONE)
    a.slab([(150, yc - 30), (160, yc - 30), (160, yc + 30), (150, yc + 30)], BONE, 0)
    ys = [-.6, -.4, -.2, 0, .2, .4, .6]; strings_(a, 80, nx1 - 6, [yc + v * 44 for v in ys], [yc + v * hw * 1.4 for v in ys], [1.2, 1.0, .9, .8, .7, .7, .6], "#d9c08a")
    for k in range(11): v = -.5 + k / 10; a.line([(120, yc + v * 54), (nx0 + 70 + 30 * k, yc + hw - 4)], "#c9ced4", .45, .6)
    a.anchor.update(bridge_x=155, pluck_min_x=170, pluck_max_x=245, string_y=yc, nut_x=nx1 - 6, strings=[[round(yc + v * 44, 1), round(yc + v * hw * 1.4, 1)] for v in ys])


DKWD_ = Coat("#4a2412", "#120502", .5, .1)


def oud(a):
    yc = 160; x = 220; a.ground(380, 306, 290, 9)
    o = smooth([(x - 170, yc), (x - 156, yc - 92), (x - 80, yc - 128), (x + 20, yc - 120), (x + 110, yc - 80), (x + 175, yc - 36), (x + 200, yc), (x + 175, yc + 36), (x + 110, yc + 80), (x + 20, yc + 120), (x - 80, yc + 128), (x - 156, yc + 92), (x - 170, yc)], 6); d = P(o)
    a.path(d, "#000", opacity=.6, filter=a.blur(9), transform="translate(6 10)"); a.path(d, "#2a0f05", transform="translate(2 5)"); [a.path(d, stroke="#c08a4a" if k % 2 else "#3a1a0a", stroke_width=10 - k * 2, transform="translate(%s %s)" % (1 + k * .3, 2 + k)) for k in range(3)]
    a.wood(d, ("#e9c58c", "#cf9e5c", "#a8723a", "#5c3410", "#1e0c03"), (x - 172, yc - 130, 374, 260), "spruce", .3, 14, 0, hot=(x - 40, yc - 50), gloss=.7)
    a.group('clip-path="%s"' % a.clip(d)); [a.path(d, stroke=s, stroke_width=w, opacity=op) for s, w, op in (("#2a0f06", 6, 1), ("#f3e4c4", 2.4, .9))]; a.end()
    for cx, cy, r in ((x + 70, yc, 34), (x + 20, yc - 66, 14), (x + 20, yc + 66, 14)):
        a.ell(cx, cy, r, r, "#140803"); a.group('clip-path="%s"' % a.clip(P(arc(cx, cy, r, 0, 360, 40))))
        for k in range(10): t = math.pi * k / 10; a.line([(cx - r * math.cos(t), cy - r * math.sin(t)), (cx + r * math.cos(t), cy + r * math.sin(t))], "#c9a06a", 1.1, .9); a.line([(cx - r * math.cos(t + .3), cy - r * math.sin(t + .3)), (cx + r * math.cos(t - .5), cy + r * math.sin(t - .5))], "#a07840", .7, .7)
        a.end(); a.ell(cx, cy, r + 2, r + 2, "none", stroke="#3a1a08", stroke_width=3)
    bx = x - 110; a.slab([(bx - 6, yc - 44), (bx + 6, yc - 44), (bx + 6, yc + 44), (bx - 6, yc + 44)], DKWD_, 0)
    nx = 590; hw = 22; a.path(P([(x + 176, yc - hw * 1.2), (nx, yc - hw * .9), (nx, yc + hw * .9), (x + 176, yc + hw * 1.2)]), "#2c140b")
    p = [(x + 120, yc - hw * 1.3), (nx, yc - hw * .9), (nx, yc + hw * .9), (x + 120, yc + hw * 1.3)]; a.path(P(p), "#000", opacity=.55, filter=a.blur(3), transform="translate(1 5)"); a.slab(p, EBO2)
    a.slab([(nx, yc - hw * .95), (nx + 4, yc - hw * .95), (nx + 4, yc + hw * .95), (nx, yc + hw * .95)], BONE, 0)
    pb = [(nx + 4, yc - hw * .9), (nx + 150, yc + 40 - hw * .6), (nx + 152, yc + 40 + hw * .6), (nx + 4, yc + hw * .9)]; a.path(P(pb), "#000", opacity=.5, filter=a.blur(4), transform="translate(2 6)"); a.wood(P(pb), ("#5a2e14", "#3a1a0a", "#24100a", "#100602", "#060201"), (nx, yc - hw, 160, 80), "walnut", .45, 5)
    for k in range(6):
        u = .12 + .14 * k; px, py = nx + 4 + 146 * u, yc + 40 * u
        for s in (-1, 1): a.tube([(px, py + s * hw * .7), (px - 2, py + s * (hw * .7 + 22))], [3.4, 2.6, 3.8], DKWD_, .4, step=3)
    ys = [-.55, -.35, -.15, .05, .25, .45]
    for i, v in enumerate(ys):
        for o in ((-1.8, 1.8) if i < 5 else (0,)): strings_(a, bx, nx + 2, [yc + v * 76 + o], [yc + v * hw * 1.6 + o * .6], [1.0 - .1 * i], "#efe2c4")
    a.anchor.update(bridge_x=bx, pluck_min_x=bx + 14, pluck_max_x=x + 40, hole_x=x + 70, hole_r=34, string_y=yc, nut_x=nx, strings=[[round(yc + v * 76, 1), round(yc + v * hw * 1.6, 1)] for v in ys])


def zither(a, n, wide, end_col, bridges, L=200, cam=(-16, 30, 3.5, 400, 160)):
    """Koto and guzheng: a long arched box seen from the player's side, a bridge under every string."""
    c = Cam(a, cam[0], cam[1], cam[2], cam[3], cam[4], at=(L / 2, 6, wide[0] / 2), dist=900); W = lambda x: wide[0] + (wide[1] - wide[0]) * x / L; Y = 8
    floor(c, [(-6, -4), (L + 6, -4), (L + 6, W(L) + 4), (-6, W(0) + 4)], .8, 9)
    for x in (12, L - 12): c.box(x - 4, x + 4, 0, 3, 2, W(x) - 2, BLACK, .3, "lft")
    arch = lambda x, t: Y + 3.2 * math.sin(math.pi * t)
    c.face([(0, 3, 0), (L, 3, 0), (L, Y, 0), (0, Y, 0)], PAUL, (0, 0, -1), .3)
    for k in range(10):
        t0, t1 = k / 10, (k + 1) / 10; n_ = (0, 1, -math.cos(math.pi * (t0 + t1) / 2) * .9)
        c.face([(0, arch(0, t0), W(0) * t0), (L, arch(L, t0), W(L) * t0), (L, arch(L, t1), W(L) * t1), (0, arch(0, t1), W(0) * t1)], PAUL, n_, 0)
    for x0, x1 in ((0, 12), (L - 14, L)):
        for k in range(10): t0, t1 = k / 10, (k + 1) / 10; c.face([(x0, arch(0, t0) + .1, W(x0) * t0), (x1, arch(0, t0) + .1, W(x1) * t0), (x1, arch(0, t1) + .1, W(x1) * t1), (x0, arch(0, t1) + .1, W(x0) * t1)], end_col, (0, 1, -math.cos(math.pi * (t0 + t1) / 2) * .9), 0)
    out = []
    for i in range(n):
        t = (i + .5) / n; s0 = c([(16, arch(16, t) + 1.4, W(16) * t)])[0]; s1 = c([(L - 16, arch(L - 16, t) + 1.4, W(L - 16) * t)])[0]; bx = bridges(i, n) * L
        z = W(bx) * t; b = c([(bx, arch(bx, t), z), (bx, arch(bx, t) + 3.4, z)]); a.line([(b[0][0] + 2, b[0][1] + 1), (b[1][0] + 2, b[1][1] + 1)], "#000", 4, .3, filter=a.blur(1))
        tri = c([(bx - 3, arch(bx, t), z), (bx - 1.2, arch(bx, t), z), (bx, arch(bx, t) + 4, z), (bx + 1.2, arch(bx, t), z), (bx + 3, arch(bx, t), z), (bx + .5, arch(bx, t) + 5.6, z), (bx - .5, arch(bx, t) + 5.6, z)]); a.path(P(tri), a.lin(tri[0][0], 0, tri[1][0], 0, [(0, "#bfb59c"), (.5, "#fbf7ec"), (1, "#a39a82")]))
        bt = c([(bx, arch(bx, t) + 5.6, z)])[0]; a.line([s0, bt, s1], "#000", 1, .3, filter=a.blur(.8)); a.line([s0, bt], "#f4ead2", 1.05, .95); a.line([bt, s1], "#f4ead2", 1.05, .95); out.append([round(s1[1], 1), round(s0[1], 1)])
    for x in (16, L - 16): c.box(x - 1, x + 1, Y, Y + 3.4, 1, W(x) - 1, Coat("#efe8d6", "#7c745e", .3), .3, "lft")
    k0, k1 = c([(16, Y + 2, W(16) / 2), (L - 16, Y + 2, W(L - 16) / 2)]); a.anchor.update(bridge_x=round(k1[0], 1), nut_x=round(k0[0], 1), string_y=round((k0[1] + k1[1]) / 2, 1), pluck_min_x=round(k1[0] - 80, 1), pluck_max_x=round(k1[0] - 10, 1))


def koto(a): zither(a, 13, (30, 30), Coat("#2a1208", "#080302", .55, .1), lambda i, n: .74 - .36 * (i / (n - 1)), cam=(-12, 46, 3.7, 400, 150))
def guzheng(a): zither(a, 21, (28, 38), REDL, lambda i, n: .70 - .42 * (i / (n - 1)) + .07 * math.sin(math.pi * i / (n - 1)), L=190, cam=(-12, 46, 3.8, 400, 150))


ALL = dict(steel_guitar=steel_guitar, twelve_string_guitar=twelve_string_guitar, banjo=banjo, mandolin=mandolin, sitar=sitar, oud=oud, koto=koto, guzheng=guzheng)

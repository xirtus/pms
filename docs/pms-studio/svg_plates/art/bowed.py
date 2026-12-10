"""Violin family, and everything else with f-holes."""
from studio import *

HONEY = ("#d98a3a", "#b3591c", "#7c3110", "#3c1406", "#1c0702")
AMBER = ("#cf7429", "#a04412", "#6a240b", "#310f05", "#180602")
CHEST = ("#c4601f", "#93380f", "#5c1d09", "#290b04", "#140502")
RED = ("#cf4a1e", "#9a240c", "#5f1106", "#2b0603", "#140201")
WALNUT = ("#96643a", "#663d1c", "#3d230f", "#1c0e06", "#0c0502")
BLOND = ("#efbb6c", "#d2903e", "#9b5c1f", "#522a0a", "#261104")
NOIR = ("#57443c", "#332624", "#1c1515", "#0b0808", "#030202")
DARKB = ("#a6562a", "#743218", "#451a0c", "#1f0a05", "#0e0402")


def outline(x0, x1, yc, up, waist, low, slope=0.0, corner=1.0):
    """Both sides of a fiddle body. Half widths are fractions of the body length."""
    L = x1 - x0; q = lambda u, v: (x0 + u * L, v * L)
    if slope: top = bez(q(0, .058), q(.02, .085), q(.07, .11), q(.12, .165 * up / .236), q(.15, up * .9), q(.2, up), q(.262, up), q(.31, up), q(.335, up * .965), q(.36, up * .95))
    else: top = bez(q(0, 0), q(0, .03), q(.004, .075), q(.018, .105), q(.045, up * .78), q(.11, up), q(.197, up), q(.262, up), q(.315, up * .93), q(.344, up * .872), q(.352, up * .862), q(.36, up * .9), q(.372, up * .905))
    e = (.36, up * .95) if slope else (.372, up * .905); lc = low * .872
    mid = bez(q(*e), q(e[0] + .012, up * .8), q(.40, waist), q(.475, waist), q(.545, waist), q(.583, waist * 1.14), q(.602, lc * .99), q(.607, lc * 1.035), q(.619, lc * 1.05), q(.627, lc * 1.0))
    bot = bez(q(.627, lc), q(.645, low * .885), q(.70, low), q(.80, low), q(.92, low), q(.985, low * .62), q(1, low * .2), q(1.002, low * .1), q(1.002, 0.02), q(1.002, 0))
    h = top + mid[1:] + bot[1:]; return [(x, yc - v) for x, v in h] + [(x, yc + v) for x, v in h[::-1]]


def fhole(a, cx, cy, L, side, lean=.11):
    """One f, its stem swelling in the middle, with the light catching the far wall of the cut."""
    T = lambda u, v: (cx + u * L, cy + side * (v * L + u * L * lean)); st = lambda w: [T(*p) for p in bez((-.40, -.085), (-.5, .03), (-.36, .10), (-.2, .045), (-.06, 0), (.06, 0), (.2, -.045), (.36, -.10), (.5, -.03), (.40, .085))]; c = st(0); n = len(c); o = []
    for k, s in ((1, 1), (-1, -1)):
        r = range(n) if k > 0 else range(n - 1, -1, -1)
        for i in r:
            t = i / (n - 1); w = L * (.016 + .036 * math.sin(math.pi * t) ** .8); dx, dy = np.subtract(c[min(i + 1, n - 1)], c[max(i - 1, 0)]); m = math.hypot(dx, dy) + 1e-9; o.append((c[i][0] - dy / m * w * s, c[i][1] + dx / m * w * s))
    d = P(o); eyes = [(T(-.39, -.045), .050), (T(.39, .045), .062)]
    s_ = "".join("M%s %sa%s %s 0 1 0 %s 0a%s %s 0 1 0 %s 0" % tuple(map(f, (x - r * L, y, r * L, r * L, 2 * r * L, r * L, r * L, -2 * r * L))) for (x, y), r in eyes)
    m = T(0, 0); w = L * .062; a.path(d + s_, "#ffcf8f", opacity=.3, transform="translate(.7 1)"); a.path(d + s_, "#0a0201"); a.line([T(-.035, -.055), T(-.035, .055)], "#0a0201", L * .02); a.line([T(.035, -.055), T(.035, .055)], "#0a0201", L * .02)


def scroll(a, x, yc, w, tone, gear=False):
    """Pegbox and scroll from the front: cheeks, dark slot, the spool with its two ears."""
    L = w * 4.6; cheek = bez((x, yc - w * .52), (x - L * .2, yc - w * .62), (x - L * .5, yc - w * .62), (x - L * .72, yc - w * .42), (x - L * .78, yc - w * .36), (x - L * .84, yc - w * .34), (x - L * .86, yc)); sh = cheek + [(px, 2 * yc - py) for px, py in cheek[::-1]]; d = P(sh)
    pegs = []
    for i, (u, s) in enumerate(((.2, 1), (.32, -1), (.46, 1), (.6, -1))):
        px = x - L * u
        if gear:
            a.wire([(px, yc), (px, yc + s * w * 1.45)], w * .16, OLDG); a.dome(px, yc + s * w * .98, w * .34, OLDG); a.tube([(px, yc + s * w * 1.35), (px, yc + s * w * 2.15)], [w * .12, w * .34, w * .4, w * .3], OLDG, step=1)
        else:
            a.tube([(px, yc + s * w * .3), (px, yc + s * w * 1.2)], [w * .16, w * .22], EBON, step=3); a.tube([(px - .2, yc + s * w * 1.12), (px, yc + s * w * 1.34)], [w * .26, w * .22], EBON, step=1.5); a.dome(px, yc + s * w * 1.72, w * .56, EBON, ry=w * .44); a.ell(px - w * .12, yc + s * w * 1.72 - w * .12, w * .22, w * .1, "#fff", -20, opacity=.28)
    a.wood(d, tone, (x - L, yc - w, L, 2 * w), "flame", .5, w * .28)
    a.path(P(bez((x - 1, yc - w * .24), (x - L * .3, yc - w * .3), (x - L * .55, yc - w * .28), (x - L * .66, yc - w * .12), (x - L * .68, yc), (x - L * .68, yc), (x - L * .66, yc + w * .12), (x - L * .55, yc + w * .28), (x - L * .3, yc + w * .3), (x - 1, yc + w * .24))), "#0c0402"); a.path(P([(x - 1, yc + w * .26), (x - L * .6, yc + w * .24)], False), stroke="#ffd49a", stroke_width=.6, opacity=.35)
    for px, s in ((x - L * .2, 1), (x - L * .32, -1), (x - L * .46, 1), (x - L * .6, -1)): a.tube([(px, yc - w * .3), (px, yc + w * .3)], w * .13, OLDG if gear else EBON, step=4)
    sx = x - L * .95
    for s in (1, -1):  # ears
        a.ell(sx, yc + s * w * .64, w * .62, w * .34, a.rad(sx - w * .2, yc + s * w * .6 - w * .2, w * .9, [(0, tone[0]), (.5, tone[1]), (1, tone[3])])); a.ell(sx, yc + s * w * .78, w * .3, w * .16, tone[4]); a.ell(sx - .3, yc + s * w * .80 - .4, w * .18, w * .09, tone[1])
    b = P(bez((sx + w * .75, yc - w * .4), (sx + w * .3, yc - w * .66), (sx - w * .62, yc - w * .62), (sx - w * .78, yc), (sx - w * .62, yc + w * .62), (sx + w * .3, yc + w * .66), (sx + w * .75, yc + w * .4))); a.wood(b, tone, (sx - w, yc - w, 2 * w, 2 * w), "flame", .4, w * .22)
    for v in (-.2, .2): a.path(P(bez((sx + w * .7, yc + v * w * .8), (sx, yc + v * w), (sx - w * .4, yc + v * w), (sx - w * .74, yc + v * w * .5)), False), stroke="#1a0602", stroke_width=w * .07, opacity=.6)
    return x - L * .95


def fiddle(a, x0, x1, xs, yc=160, up=.236, waist=.157, low=.292, tone=HONEY, slope=0, chin=True, pin=0, gear=False, board=.52, neck=None, strings=4, sw=1.0, fine=True, flame=.12, bridge=.545, tail=True, shadow=True):
    """x0..x1 body, xs where the pegbox begins."""
    L = x1 - x0; o = outline(x0, x1, yc, up, waist, low, slope); d = P(o); h = low * L; bx = x0 + bridge * L; nw = (neck or .062) * L / 2; fb = x0 + board * L * .62; w = nw * .78
    if shadow: a.ground((x0 + x1) / 2 + 8, yc + h + 6, L * .62, 10); a.path(d, "#000", opacity=.55, filter=a.blur(9), transform="translate(6 12)")
    if pin: a.tube([(x1 - 2, yc), (x1 + pin * .18, yc)], [nw * .5, nw * .42], EBON); a.tube([(x1 + pin * .16, yc), (x1 + pin * .24, yc)], nw * .34, CHRM); a.tube([(x1 + pin * .22, yc), (x1 + pin * .93, yc)], nw * .15, CHRM); a.tube([(x1 + pin * .9, yc), (x1 + pin, yc)], [nw * .2, nw * .12], RUBR)
    a.path(d, tone[4], transform="translate(1.6 3.4)"); a.path(d, stroke=tone[2], stroke_width=1.4, transform="translate(1.2 2.6)", opacity=.8)
    a.tube([(xs - 4, yc), (x0 + 6, yc)], [nw * .86, nw * .95, nw * 1.02, nw * 1.35], Coat(tone[1], tone[3], .42), step=5)
    end = scroll(a, xs, yc, w * 1.2, tone, gear)
    a.wood(d, tone, (x0, yc - h, L, 2 * h), "spruce", .40, L * .05, flame, hot=(x0 + L * .48, yc - h * .25))
    c = a.clip(d); a.group('clip-path="%s"' % c)  # edge, purfling, varnish reflections
    a.path(d, stroke=tone[0], stroke_width=3.2, opacity=.6); a.path(d, stroke=tone[3], stroke_width=L * .0345, opacity=0)
    for rr, col, op in ((.034, "#170501", .85), (.026, tone[0], .55), (.0215, "#170501", .85)): pass
    a.end()
    ins = outline(x0 + L * .0115, x1 - L * .0115, yc, up * .972, waist * .95, low * .976, slope); a.path(P(ins), stroke="#140401", stroke_width=max(1.5, L * .0062), opacity=.85); a.path(P(ins), stroke="#e9b877", stroke_width=max(.45, L * .0018), opacity=.7)
    a.sheen(bez((x0 + L * .05, yc - h * .52), (x0 + L * .14, yc - h * .86), (x0 + L * .27, yc - h * .74), (x0 + L * .36, yc - h * .62), (x0 + L * .27, yc - h * .58), (x0 + L * .15, yc - h * .56), (x0 + L * .05, yc - h * .52)), d, .34, L * .012)
    a.sheen(bez((x0 + L * .66, yc - h * .72), (x0 + L * .74, yc - h * .95), (x0 + L * .88, yc - h * .86), (x0 + L * .95, yc - h * .42), (x0 + L * .87, yc - h * .6), (x0 + L * .77, yc - h * .72), (x0 + L * .66, yc - h * .72)), d, .42, L * .013)
    a.sheen(bez((x0 + L * .62, yc + h * .55), (x0 + L * .74, yc + h * .8), (x0 + L * .86, yc + h * .74), (x0 + L * .94, yc + h * .38), (x0 + L * .88, yc + h * .66), (x0 + L * .74, yc + h * .7), (x0 + L * .62, yc + h * .55)), d, .13, L * .016)
    for s in (-1, 1): fhole(a, bx + L * .01, yc + s * (waist * L * .62), L * .232, s)
    # fingerboard
    fw = nw * 1.36; a.path(P([(x0 - 4, yc - nw), (fb, yc - fw), (fb, yc + fw), (x0 - 4, yc + nw)]), "#000", opacity=.6, filter=a.blur(3.4), transform="translate(3 6)")
    a.slab([(xs - 1, yc - nw * .82), (fb, yc - fw), (fb + 1.6, yc - fw * .5), (fb + 2, yc), (fb + 1.6, yc + fw * .5), (fb, yc + fw), (xs - 1, yc + nw * .82)], EBON); a.path(P([(xs, yc - nw * .5), (fb, yc - fw * .62), (fb, yc - fw * .34), (xs, yc - nw * .26)]), "#cfe0ff", opacity=.13); a.line([(fb, yc - fw), (fb + 2, yc), (fb, yc + fw)], "#55545c", 1.1, .8)
    a.slab([(xs - 3.4, yc - nw * .84), (xs, yc - nw * .84), (xs, yc + nw * .84), (xs - 3.4, yc + nw * .84)], EBON)
    # tailpiece
    tx, te = x0 + L * .70, x1 - L * .035; tw, tn = nw * 1.12, nw * .62; ty = P(bez((tx, yc - tw * .9), (tx + 5, yc - tw * 1.1), (tx + L * .04, yc - tw * 1.05), (tx + L * .07, yc - tw * .92), (tx + L * .14, yc - tw * .7), (te - 14, yc - tn), (te, yc - tn * .8)) + bez((te, yc + tn * .8), (te - 14, yc + tn), (tx + L * .14, yc + tw * .7), (tx + L * .07, yc + tw * .92), (tx + L * .04, yc + tw * 1.05), (tx + 5, yc + tw * 1.1), (tx, yc + tw * .9)))
    if tail:
        a.path(ty, "#000", opacity=.6, filter=a.blur(3), transform="translate(3 6)"); a.line([(te - 3, yc - tn * .5), (x1 - 1, yc - 1.4)], "#17171a", 1.5); a.line([(te - 3, yc + tn * .5), (x1 - 1, yc + 1.4)], "#17171a", 1.5)
        a.path(ty, a.lin(0, yc - tw, 0, yc + tw, EB())); a.path(P(bez((tx + 4, yc - tw * .62), (tx + L * .08, yc - tw * .6), (tx + L * .16, yc - tn * .6), (te - 4, yc - tn * .34), (tx + L * .16, yc - tn * .2), (tx + L * .08, yc - tw * .3), (tx + 4, yc - tw * .36))), "#dfe9ff", opacity=.2)
        a.slab([(x1 - L * .022, yc - nw * .8), (x1 + .8, yc - nw * .7), (x1 + .8, yc + nw * .7), (x1 - L * .022, yc + nw * .8)], EBON)
    if chin:
        cx, cy = x0 + L * .885, yc + h * .56; cp = P(bez((cx - L * .13, cy + h * .06), (cx - L * .12, cy - h * .28), (cx + L * .02, cy - h * .34), (cx + L * .085, cy - h * .3), (cx + L * .12, cy - h * .26), (cx + L * .1, cy + h * .16), (cx + L * .02, cy + h * .3), (cx - L * .05, cy + h * .4), (cx - L * .135, cy + h * .3), (cx - L * .13, cy + h * .06))); a.path(cp, "#000", opacity=.6, filter=a.blur(4), transform="translate(3 6)"); a.path(cp, a.rad(cx - L * .02, cy - h * .1, L * .15, [(0, "#0b0b0d"), (.5, "#17161a"), (.8, "#37363d"), (.92, "#1c1b1f"), (1, "#0a0a0b")])); a.path(cp, stroke="#8f95a6", stroke_width=.8, opacity=.5)
        a.sheen(bez((cx - L * .09, cy - h * .06), (cx - L * .06, cy - h * .22), (cx + L * .03, cy - h * .25), (cx + L * .07, cy - h * .2), (cx + L * .02, cy - h * .18), (cx - L * .05, cy - h * .12), (cx - L * .09, cy - h * .06)), cp, .55, 2)
    ends = [(yc + (k / (strings - 1) - .5) * nw * 1.12, yc + (k / (strings - 1) - .5) * nw * 2.5, yc + (k / (strings - 1) - .5) * tw * 1.5) for k in range(strings)]
    # bridge: feet, arched top edge, and its shadow on the belly
    bh = nw * 1.72; a.path(P([(bx, yc - bh), (bx + 10, yc - bh * .8), (bx + 12, yc + bh), (bx, yc + bh)]), "#000", opacity=.6, filter=a.blur(3.2), transform="translate(1 5)")
    for k, (y0, yb, y1) in enumerate(ends): a.line([(xs - 2, y0 + 3), (bx, yb + 5), (tx + 5, y1 + 4)], "#000", 1.3 * sw, .35)
    M = Coat("#e3bd84", "#6e4418", .3); g = a.across(M, (0, 1)); a.path(P(bez((bx - 3.2, yc - bh), (bx - 4.4, yc - bh * .5), (bx - 4.4, yc + bh * .5), (bx - 3.2, yc + bh)) + [(bx + 3.4, yc + bh), (bx + 2.8, yc + bh * .62), (bx + 3.6, yc + bh * .3), (bx + 3.6, yc - bh * .3), (bx + 2.8, yc - bh * .62), (bx + 3.4, yc - bh)]), a.lin(bx - 4.4, 0, bx + 3.6, 0, [(0, "#7d4f20"), (.3, "#d8ac6d"), (.5, "#f6dcab"), (.7, "#c48f4c"), (1, "#5e3812")])); a.line([(bx - .6, yc - bh * .96), (bx - 1.2, yc), (bx - .6, yc + bh * .96)], "#fff3d6", .9, .75)
    for k, (y0, yb, y1) in enumerate(ends):
        t = sw * (.95 + .62 * (1 - k / (strings - 1)) if slope == 0 or True else 1)
        for q, w_, o_ in (("#2b2d31", t + .7, .9), ("#b9bec6" if k < strings - 1 else "#e6e0cf", t, 1), ("#ffffff", t * .34, .85)): a.line([(end + w * 1.6 + k * w * .5, yc + (k - 1.5) * w * .12), (xs - 2, y0), (bx, yb), (tx + 6, y1)], q, w_, o_)
        if fine: a.wire([(tx + 4, y1), (tx + 13, y1)], 2.1 * sw, CHRM); a.dome(tx + 15, y1, 2.6 * sw, CHRM)
        else: a.dome(tx + 6, y1, 1.6 * sw, EBON)
    a.anchor.update(bridge_x=round(bx, 1), bridge_y=yc, bridge_h=round(bh, 1), bow_min_x=round(fb + 8, 1), bow_max_x=round(bx - 9, 1), string_y=yc, body_x0=round(x0, 1), body_x1=round(x1, 1), nut_x=round(xs, 1), strings=[[round(y0, 1), round(yb, 1)] for y0, yb, _ in ends])


def EB(): return [(0, "#2e2d33"), (.16, "#5d5f6a"), (.3, "#26252a"), (.6, "#101012"), (.86, "#1d1c20"), (1, "#060607")]


def solo_violin(a): fiddle(a, 326, 762, 122, tone=HONEY)
def solo_viola(a): fiddle(a, 318, 768, 118, up=.232, waist=.160, low=.288, tone=RED, neck=.060)
def solo_cello(a): fiddle(a, 296, 700, 110, up=.232, waist=.158, low=.294, tone=CHEST, chin=False, pin=78, neck=.064, sw=1.25, flame=.2)
def solo_bass(a): fiddle(a, 306, 706, 112, up=.222, waist=.172, low=.318, tone=WALNUT, slope=1, chin=False, pin=66, gear=True, neck=.07, sw=1.6, fine=False, board=.50)
ALL = dict(solo_violin=solo_violin, solo_viola=solo_viola, solo_cello=solo_cello, solo_bass=solo_bass)

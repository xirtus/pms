"""Orchestral desks: one carefully drawn instrument, seated many times, the back rows falling into shadow."""
from studio import *
import bowed


def desk(a, solo, seats, lead):
    b = Art(); solo(b); b.out = [x for x in b.out if "fill=\"url(" not in x or 'ellipse cx="%s"' % "" not in x]; a.defs += ['<g id="one">' + "".join(b.out) + "</g>"] + b.defs
    [a.defs.append('<filter id="dim%d" x="0" y="0" width="100%%" height="100%%" color-interpolation-filters="sRGB"><feColorMatrix values="%s 0 0 0 0  0 %s 0 0 .004  0 0 %s 0 .012  0 0 0 1 0"/></filter>' % (k, v, v, v)) for k, v in enumerate((".38", ".58", ".8"))]
    for row, x, y, s, r in seats: a.add('<use href="#one" transform="translate(%s %s) rotate(%s) scale(%s) translate(-400 -160)"%s/>' % (x, y, r, s, ' filter="url(#dim%d)"' % row if row < 3 else ""))
    _, x, y, s, r = seats[lead]; c, n = math.cos(math.radians(r)), math.sin(math.radians(r)); q = lambda u, v: [round(x + s * ((u - 400) * c - (v - 160) * n), 1), round(y + s * ((u - 400) * n + (v - 160) * c), 1)]; k = b.anchor
    a.anchor.update(tilt=r, scale=s, bridge=q(k["bridge_x"], 160), bow_min=q(k["bow_min_x"], 160), bow_max=q(k["bow_max_x"], 160), seats=[[round(t[1], 1), round(t[2], 1)] for t in seats], bridge_x=q(k["bridge_x"], 160)[0], bridge_y=q(k["bridge_x"], 160)[1], bridge_h=round(k["bridge_h"] * s, 1), bow_min_x=q(k["bow_min_x"], 160)[0], bow_max_x=q(k["bow_max_x"], 160)[0], string_y=q(k["bridge_x"], 160)[1])


def rows(n0, n1, n2, s0, s1, s2, r, y=(62, 124, 214), w=(560, 560, 330)):
    o = []
    for k, (n, s, yy, ww) in enumerate(zip((n0, n1, n2), (s0, s1, s2), y, w)): o += [((0, 1, 3)[k], round(400 - ww / 2 + ww * i / max(1, n - 1), 1) if n > 1 else 400, yy, s, r) for i in range(n)]
    return o


def sec_violin(a): desk(a, bowed.solo_violin, rows(4, 3, 2, .29, .37, .55, -14, (72, 134, 216), (500, 430, 330)), 8)
def sec_viola(a): desk(a, bowed.solo_viola, rows(3, 3, 2, .32, .40, .58, -14, (74, 136, 214), (440, 440, 320)), 7)
def sec_cello(a): desk(a, bowed.solo_cello, rows(3, 3, 2, .34, .42, .60, -12, (74, 134, 212), (430, 430, 310)), 7)
def sec_bass(a): desk(a, bowed.solo_bass, rows(2, 2, 2, .38, .48, .64, -12, (78, 136, 210), (300, 360, 280)), 5)
ALL = dict(sec_violin=sec_violin, sec_viola=sec_viola, sec_cello=sec_cello, sec_bass=sec_bass)

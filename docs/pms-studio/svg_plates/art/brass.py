"""Trumpets, flugelhorns, trombones, horns and tubas, built from the same bent pipes a maker would use."""
from studio import *


def flare(r0, R, k=2.6, n=40):
    """Bell profile: almost straight, then opening fast at the rim."""
    t = np.linspace(0, 1, n); return list(r0 + (R - r0) * (.16 * t ** 1.2 + .84 * t ** (k * 2.2)))


def rim(a, x, y, R, m, flat=.16, d=(1, 0)):
    a.mouth(x, y, d, R, flat, m, throat=.12); ang = math.degrees(math.atan2(d[1], d[0])); hi, lo = (hexc(m.shade(np.array([v], float))[0]) for v in ([-.4, .62, .66], [0, -.5, .8])); a.ell(x, y, R * flat + .6, R + .6, "none", ang, stroke=lo, stroke_width=2.2); a.ell(x - .3, y - .4, R * flat + .6, R + .6, "none", ang, stroke=hi, stroke_width=1, opacity=.95)


def mouthpiece(a, x, y, s=1.0, m=SILV, ang=0):
    """Cup at x, shank running along ang."""
    c, n = math.cos(math.radians(ang)), math.sin(math.radians(ang)); q = lambda u: (x + u * s * c, y + u * s * n)
    a.tube([q(0), q(3.4)], [8.4 * s, 9.4 * s, 9.2 * s], m, step=.9); a.tube([q(3), q(20)], lambda t: s * (8.6 * (1 - t) ** .55 + 2.9), m, step=1.2); a.tube([q(19), q(46)], [3.0 * s, 3.4 * s, 3.9 * s], m); a.ring(*q(22), ang, 3.9 * s, 2.4 * s, m)


def piston(a, x, top, bot, r, m, cap=SILV, pearl=True, press=0, stem=17):
    """One valve: casing, balusters, caps, stem and finger button."""
    a.soft([(x, top + 4), (x, bot)], 2 * r, .55, 3, 3, 3)
    a.tube([(x, top - stem), (x, top)], r * .22, CHRM); a.tube([(x, top - stem - 3.4), (x, top - stem)], [r * .74, r * .84, r * .5], cap, step=.9); a.ell(x, top - stem - 3.6, r * .72, r * .2, IVORP(a, x, top - stem - 3.6, r) if pearl else "#c9ced6"); a.ell(x, top - stem - 3.6, r * .72, r * .2, "none", stroke="#6a5526", stroke_width=.6)
    a.tube([(x, top), (x, bot)], r, m, step=8)
    for y0, y1, k in ((top - 4, top + 4.5, 1.16), (bot - 5, bot + 3, 1.16)):
        a.tube([(x, y0), (x, y1)], [r * k * .9, r * k, r * k, r * k * .95], cap if cap is not SILV else m, step=1.4)
        for v in np.linspace(-.9, .9, 13): a.line([(x + v * r * k, y0 + 1.6), (x + v * r * k, y1 - 1.4)], "#000", .4, .28, "butt")
    a.tube([(x, bot + 3), (x, bot + 5.5)], [r * .9, r * .5], m, step=1); a.ring(x, (top * .72 + bot * .28), 90, r * 1.05, 1.6, m)


def IVORP(a, x, y, r): return a.rad(x - r * .2, y, r, [(0, "#ffffff"), (.5, "#e9edf2"), (.8, "#c7c2d0"), (1, "#8f8f9c")])


def hook(a, x, y, s, m, flip=1): a.wire(smooth([(x, y), (x + 5 * s, y - 1 * flip), (x + 10 * s, y - 7 * flip), (x + 7 * s, y - 15 * flip), (x + 1 * s, y - 17 * flip), (x - 1 * s, y - 14 * flip)]), 2.2, m)
def brace(a, x, y0, y1, m, w=2.6): a.wire([(x, y0), (x, y1)], w, m); a.dome(x, (y0 + y1) / 2, w * .95, m); [a.ell(x, y, w * 1.5, w * .6, hexc(m.shade(np.array([[0, .3, .95]]))[0])) for y in (y0, y1)]


def waterkey(a, x, y, m, s=1): a.wire([(x - 9 * s, y - 2), (x + 8 * s, y + 3)], 1.9, m); a.dome(x + 9 * s, y + 2, 3.1, m); a.dome(x - 2 * s, y, 1.8, m)


def trumpet(a, m, x0=66, xb=742, yt=116, drop=92, R=56, r=7.6, vx=(330, 362, 394), bend=34, nv=3, slide=250, big=1.0, wide=0, trim=SILV, vr=12.6, lead=None, pearl=True, tune=None, bell0=None, top=-34, depth=64, tri=False):
    """Bell branch on top, lead pipe below it, tuning slide at the far end, valves between."""
    yb = yt + drop; yl = yt + drop * .46; xl = slide; lead = lead or 5.4; xb0 = bell0 or 430; a.ground(405, 290, 340, 10)
    tune = tune or 640
    # far side: lead pipe into the tuning slide and back to the third valve
    a.tube(rounded([(x0 + 46, yl), (tune, yl), (tune, yb), (vx[-1] + 8, yb)], drop * .27), [lead * .92, lead, lead * 1.08, lead * 1.1], m, .55)
    for x in (tune - 92, tune - 84): a.ring(x, yl, 0, lead * 1.34, 3.4, trim); a.ring(x, yb, 0, lead * 1.34, 3.4, trim)
    for y in (yl, yb): a.tube([(tune - 82, y), (tune - 46, y)], lead * 1.22, trim, step=9)
    brace(a, tune - 30, yl + lead, yb - lead, trim); waterkey(a, tune - 8, yb + lead + 2.5, trim)
    # first and second slides
    a.tube(rounded([(vx[0] - 4, yt + drop * .60), (vx[0] - 44, yt + drop * .60), (vx[0] - 44, yt + drop * .93), (vx[0] - 4, yt + drop * .93)], 11), lead * .98, m, .5); a.ring(vx[0] - 22, yt + drop * .60, 0, lead * 1.3, 3, trim); a.ring(vx[0] - 22, yt + drop * .93, 0, lead * 1.3, 3, trim); hook(a, vx[0] - 36, yt + drop * .6 - lead, .8, trim)
    # bell branch: from first valve back round the bow, over the top and out
    br = [(vx[0], yb), (xl, yb), (xl, yt), (xb, yt)]; cl = rounded(br, min(bend, drop * .499)); Ls = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(cl), axis=0).T))]; s0 = 1 - (xb - xb0) / Ls[-1]
    def rad_(t): t = np.asarray(t, float); u = np.clip((t - s0) / (1 - s0), 0, 1); base = r * (.80 + (.22 + wide * .55) * np.clip(t / s0, 0, 1)); end = r * (1.02 + wide * .55); return np.where(t < s0, base, end + (R - end) * (.20 * u ** 1.3 + (.10 + wide * .20) * u ** 2.5 + (.70 - wide * .20) * u ** (9 - wide * 3)))
    brace(a, xl + 78, yt + r, yl - lead, trim); brace(a, min(xb0 + 70, tune - 60), yt + r * 1.3, yl - lead, trim)
    a.tube(cl, rad_, m, .5)
    for x in (xl + 46,): a.ring(x, yb, 0, r * 1.12, 4, trim)
    # valves
    for i, x in enumerate(vx): piston(a, x, yt + top + 8, yt + drop + depth * .36 - (6 if i != 1 else -4), vr, m, trim, pearl)
    for i in range(len(vx) - 1): a.tube([(vx[i] + vr * .7, yt + drop * .33), (vx[i + 1] - vr * .7, yt + drop * .33)], lead, m, step=4); a.tube([(vx[i] + vr * .7, yt + drop * .72), (vx[i + 1] - vr * .7, yt + drop * .72)], lead, m, step=4)
    a.tube(rounded([(vx[1], yt + drop * .5), (vx[1] + 4, yt + drop * .5), (vx[1] + 4, yt + drop * .72), (vx[1] - 4, yt + drop * .72)], 7), lead * 1.05, m, .5); a.dome(vx[1] + 3, yt + drop * .6, lead * 1.7, m)
    # third slide in front, with its finger ring
    z = vx[-1]; a.tube(rounded([(z, yt + drop * .50), (z + 92, yt + drop * .50 + 3), (z + 92, yt + drop * .82), (z, yt + drop * .82)], 12), lead * 1.02, m, .55)
    for y in (yt + drop * .5 + 1, yt + drop * .82): a.ring(z + 44, y, 0, lead * 1.34, 3.2, trim); a.tube([(z + 46, y), (z + 70, y)], lead * 1.16, trim, step=8)
    a.ell(z + 60, yt + drop * .82 + lead + 8, 8.6, 8, "none", stroke="#000", stroke_width=4, opacity=.5); a.wire(arc(z + 60, yt + drop * .82 + lead + 8, 8.4, -200, 160), 2.4, trim); waterkey(a, z + 92, yt + drop * .82 + lead + 1, trim, .7)
    hook(a, z + 34, yt - r * 1.05, 1.0, trim, 1)
    mouthpiece(a, x0, yl, 1.0 * big, trim); a.tube([(x0 + 42, yl), (x0 + 60, yl)], [lead * 1.15, lead * 1.3], trim); a.ring(x0 + 60, yl, 0, lead * 1.5, 4, trim)
    rim(a, xb, yt, R, m, .17); a.anchor.update(bell_x=xb, bell_y=yt, bell_r=R, bell_dir=[1, 0], mouth_x=x0, mouth_y=yl, valves=[[x, round(yt + top - 12, 1), vr] for x in vx])


def bb_trumpet(a): trumpet(a, LACQ)
def c_trumpet(a): trumpet(a, SILV, x0=86, xb=730, trim=SILV, drop=88, slide=262, tune=622, R=55)
def piccolo_trumpet(a): trumpet(a, SILV, x0=170, xb=640, yt=122, drop=82, R=45, r=6.6, vx=(330, 357, 384, 411), vr=11, slide=292, tune=560, bell0=440, bend=30, trim=LACQ, lead=4.8)
def bb_flugelhorn(a): trumpet(a, LACQ, x0=62, xb=738, yt=118, drop=96, R=76, r=10.5, wide=1.0, bell0=372, slide=214, bend=48, tune=640, trim=SILV, big=1.08)
def eb_flugelhorn(a): trumpet(a, ROSE, x0=118, xb=694, yt=120, drop=86, R=66, r=9.4, wide=1.0, bell0=372, slide=242, bend=43, tune=600, trim=SILV)


def brace2(a, x, y0, y1, m, w=3.2): a.tube([(x, y0), (x, y1)], [w * .8, w * .55, w * .5, w * .55, w * .8], m, step=2); [a.ell(x, y, w * 1.6, w * .7, hexc(m.shade(np.array([[0, .34, .94]]))[0])) for y in (y0, y1)]


def trombone(a, m, R=62, bx=512, end=752, rotors=0, r=8.2, trim=SILV, yt=104, gap=62, big=1.0, dbl=False):
    """Bell section behind, hand slide in front: the way it looks lying on a stand."""
    yb = yt + 2 * gap; lft = 70; ys = yt + gap + 22; sl = 5.6 * big; ye = yb; a.ground(405, 292, 350, 10)
    rec = 262; a.tube(rounded([(rec, yb), (lft, yb), (lft, yt), (bx, yt)], gap), lambda t: np.where(np.asarray(t) < .62, r * (.86 + .42 * np.asarray(t)), 0) + np.where(np.asarray(t) >= .62, r * 1.12 + (R - r * 1.12) * (.17 * np.clip((np.asarray(t) - .62) / .38, 0, 1) ** 1.3 + .83 * np.clip((np.asarray(t) - .62) / .38, 0, 1) ** 6.5), 0), m, .55)
    for y in (yt, yb): a.ring(lft + gap + 10, y, 0, r * 1.22, 4, trim); a.tube([(lft + gap + 12, y), (lft + gap + 40, y)], r * 1.1, trim, step=8); a.ring(lft + gap + 42, y, 0, r * 1.22, 4, trim)
    brace2(a, lft + gap + 60, yt + r, yb - r, trim); brace2(a, lft + 26, yt + gap * .36, yb - gap * .36, trim, 2.6)
    if rotors:
        for k in range(rotors):
            x = 168 + 58 * k; y0, y1 = yt + 24 + 12 * k, yb - 26; w = (66 if not dbl else 84) + 8 * k
            a.tube(rounded([(x - 8, yb - 4), (x - 8, y1 + 8), (x - w, y1 - 2), (x - w, y0 + 6), (x + w * .62, y0), (x + w * .62, y1 - 6), (x + 8, y1 - 2), (x + 8, yb - 4)], 14), r * (.74 if not dbl else .9), m, .55)
            a.ring(x - w * .1, y0 + 3, 2, r, 3.4, trim)
        for k in range(rotors):
            x = 168 + 58 * k; a.tube([(x, yb - 15), (x, yb + 15)], 17, trim, .5, step=6); a.dome(x, yb, 16.5, trim); a.dome(x, yb, 10.5, m); a.dome(x, yb, 3, trim); a.wire([(x + 3, yb + 4), (x + 26, yb + 14), (x + 30 - 60 * k, yb + 26)], 2.6, trim); a.dome(x + 30 - 60 * k, yb + 26, 4.6, trim)
    # hand slide: the inner tubes stay with the bell section, the outer slide is one piece that can be drawn apart
    a.tube([(rec - 8, ye), (end - 60, ye)], sl * .82, trim, .6, step=14); a.tube([(214, ys), (end - 60, ys)], sl * .82, trim, .5, step=14)
    for y in (ys, ye): a.ring(rec + 8, y, 0, sl * 1.45, 10, trim)
    brace2(a, rec + 14, ys, ye, trim, 3.6); a.dome(rec, ye, r * 1.5, trim); a.tube([(rec - 14, ye), (rec + 4, ye)], [r * 1.1, r * 1.35, r * 1.35], trim, step=3)
    i0 = len(a.out); bow = rounded([(rec + 70, ys), (end, ys), (end, ye), (rec + 70, ye)], (ye - ys) / 2 * .98); a.tube(bow, sl, m, .55)
    for y in (ys, ye): a.ring(rec + 72, y, 0, sl * 1.5, 7, trim); a.ring(end - 70, y, 0, sl * 1.3, 4, trim)
    brace2(a, rec + 92, ys, ye, trim, 3.6); waterkey(a, end - 12, ye + sl + 2, trim); a.ball(end + (ye - ys) * .02 + sl, (ys + ye) / 2, 3.6, RUBR)
    if dbl: a.tube(rounded([(rec + 100, ys - 15), (end - 70, ys - 15), (end - 70, ys - 2)], 7), sl * .7, m, .4)
    a.slide_chunk = (i0, len(a.out)); a.anchor.update(slide_ext=round(.62 * (end - 60 - rec - 70), 1), slide_y0=round(ys - sl * 1.6, 1), slide_y1=round(ye + sl * 2.4, 1))
    mouthpiece(a, 172, ys, 1.15 * big, trim); rim(a, bx, yt, R, m, .17); a.anchor.update(bell_x=bx, bell_y=yt, bell_r=R, bell_dir=[1, 0], mouth_x=172, mouth_y=round(ys, 1), slide_x0=rec + 72, slide_x1=end, slide_y=round((ys + ye) / 2, 1), valves=[[168 + 58 * k, yb, 17] for k in range(rotors)])


def alto_trombone(a): trombone(a, LACQ, R=53, bx=470, end=664, r=7.2, gap=56, yt=112)
def tenor_trombone(a): trombone(a, LACQ)
def tenor_bass_trombone(a): trombone(a, LACQ, R=66, rotors=1, r=8.6, bx=524)
def bass_trombone(a): trombone(a, ROSE, R=74, rotors=2, r=9.4, bx=530, yt=100, gap=64, big=1.1)
def double_bass_trombone(a): trombone(a, OLDG, R=84, rotors=2, r=11, bx=540, end=766, yt=102, gap=66, big=1.25, dbl=True)


def rotor(a, x, y, r, m, trim, ang=0):
    a.ell(x + 2, y + 5, r * 1.15, r * 1.1, "#000", opacity=.55, filter=a.blur(2.5)); a.dome(x, y, r, trim); a.dome(x, y, r * .74, m, hollow=True); a.dome(x, y, r * .3, trim)
    for k in range(3): t = math.radians(ang + 120 * k); a.dome(x + r * .86 * math.cos(t), y + r * .86 * math.sin(t), r * .1, trim)


def horn(a, m, dbl):
    cx, cy, rr, trim = 352, 158, 100, SILV if m is not SILV else LACQ; a.ground(420, 298, 300, 9)
    # lead pipe sweeps in from the mouthpiece over the top of the corpus
    lead = bez((132, 74), (200, 78), (262, 60), (330, 62), (404, 64), (446, 96), (446, 150), (446, 205), (404, 240), (352, 240), n=40)
    body = 0  # runs round the corpus and leaves along the bottom towards the bell
    a.tube(arc(cx, cy, rr - 17, -60, 210, 60), [6.2, 6.6, 7], m, .5)
    if dbl: a.tube(arc(cx, cy, rr - 33, -20, 250, 60), 5.6, m, .5); a.tube(arc(cx - 4, cy + 2, rr - 47, 30, 300, 50), 5.2, trim, .5)
    a.tube(lead, lambda t: 3.3 + 2.5 * np.asarray(t), m, .55)
    # tuning slides
    S = [((300, 92), (300, 132), 11), ((352, 82), (352, 128), 11), ((404, 92), (404, 132), 11)] + ([((288, 222), (288, 186), 10), ((334, 236), (334, 190), 10), ((382, 232), (382, 188), 10)] if dbl else [((322, 230), (322, 186), 11), ((378, 230), (378, 188), 11)])
    for (x0, y0), (x1, y1), w in S:
        u = rounded([(x1 - w, y1 + (6 if y1 > y0 else -6)), (x0 - w, y0), (x0 + w, y0), (x1 + w, y1 + (6 if y1 > y0 else -6))], w * .98); a.tube(u, 4.6, m, .5); ym = y0 + (y1 - y0) * .55; [a.ring(x0 + q * w, ym, 90, 6, 3, trim) for q in (-1, 1)]
    flare_ = [(cx, cy + rr)]; path = arc(cx, cy, rr, -190, -270 - 0, 24); big = arc(cx, cy, rr, 58, -270, 100)
    run = big + [(x, cy + rr + dy) for x, dy in ((372, -.5), (420, -3), (470, -8), (520, -15), (560, -21.5), (596, -28))]
    a.tube(smooth(run[::3] + [run[-1]], 5), lambda t: np.where(np.asarray(t) < .7, 6.4 + 8.6 * np.asarray(t), 12.4 + 76 * (.26 * np.clip((np.asarray(t) - .7) / .3, 0, 1) ** 1.5 + .74 * np.clip((np.asarray(t) - .7) / .3, 0, 1) ** 4.2)), m, .6)
    a.ring(446, cy + rr - 5.5, -5, 25, 4.5, trim)
    n = 4 if dbl else 3; xs = [306, 338, 370, 402] if dbl else [316, 352, 388]; a.tube([(xs[0], 160), (xs[-1], 160)], 7, trim, .4)
    for k, x in enumerate(xs): rotor(a, x, 160, 17 if dbl else 18.5, m, trim, 20 * k)
    for k in range(3):
        x = 226 + 15 * k; a.wire(smooth([(xs[k] - 6, 172), (xs[k] - 34, 196 + 5 * k), (x + 20, 186 + 12 * k), (x, 168 + 14 * k)]), 2.2, trim); a.tube(smooth([(x - 24, 150 + 13 * k), (x - 10, 157 + 13 * k), (x + 6, 170 + 13 * k)]), [3.6, 5.4, 3], trim, .5, step=1.5)
    a.wire(smooth([(268, 216), (250, 226), (246, 240), (258, 246)]), 3.4, trim); mouthpiece(a, 92, 71, 1.0, trim, 3); a.ring(138, 74, 4, 5.2, 4, trim)
    d = np.array([1, -.18]); d /= np.hypot(*d); rim(a, 598, cy + rr - 28.4, 88, m, .34, tuple(d)); a.anchor.update(bell_x=598, bell_y=round(cy + rr - 28.4, 1), bell_r=88, bell_dir=[.98, -.18], mouth_x=92, mouth_y=71, valves=[[x, 160, 18] for x in xs[:3]])


def french_horn_f(a): horn(a, LACQ, False)
def french_horn_bb(a): horn(a, SILV, True)


def lowbrass(a, m, s=1.0, R=70, nv=4, trim=SILV, fat=1.0, front=True, x=400, rot=False):
    """Upright tuba shape: bell stack on the right, bows top and bottom, valves across the middle."""
    a.ground(x, 306, 150 * s + 20, 8); bx = x + 50 * s; yb = 300; yt = 26 + R * .12; w = 30 * fat * s; r0 = [w * .42, w * .55, w * .72, w * .95]
    # inner branch, then the big outer one ending in the bell
    L3 = x - 118 * s; top = 88 - 12 * (s - 1) * 4
    a.tube(rounded([(x + 8 * s, 204), (x + 8 * s, 92 * .9 + 10), (x - 62 * s, 92 * .9 + 10), (x - 62 * s, 262), (x - 14 * s, 262), (x - 14 * s, 190)], 24 * s), [w * .24, w * .42], m, .6)
    run = rounded([(x - 22 * s, 214), (x - 22 * s, top), (L3, top), (L3, yb - w * 1.05), (bx, yb - w * 1.05), (bx, yt)], [34 * s, 34 * s, 60 * s, 62 * s]); Ls = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(run), axis=0).T))]; s0 = 1 - (yb - w * 1.05 - 62 * s - yt) / Ls[-1]
    def rr(t): t = np.asarray(t, float); u = np.clip((t - s0) / (1 - s0), 0, 1); return np.where(t < s0, w * (.40 + .56 * (t / s0) ** 1.1), w * .96 + (R - w * .96) * (.22 * u ** 1.2 + .78 * u ** 5.6))
    a.tube(run, rr, m, .6); ti = np.array(run); 
    for px, py, an, k in ((L3, 150, 90, .56), (L3, 222, 90, .68), (bx, yb - w - 64 * s, 90, .99)): a.ring(px, py, an, w * k * 1.16, 5, trim)
    a.tube(arc((L3 + bx) / 2, yb - w * 1.05 - 60 * s, (bx - L3) / 2 + w * .6, 60, 120, 14, ry=60 * s + w * .78), 2.6, trim)  # guard
    vr = 12.5 * s ** .6; gap = 29 * s ** .5; vx = [x - 62 * s + gap * k - (nv - 4) * 8 for k in range(nv)]; vy0, vy1 = 128, 218
    for k in range(nv): a.tube(rounded([(vx[k] - 8, 206), (vx[k] - 8, 238 + 9 * (k % 2) + 5 * k), (vx[k] + 12, 238 + 9 * (k % 2) + 5 * k), (vx[k] + 12, 206)], 9.5), 5 * s ** .5, m, .55); a.ring(vx[k] - 8, 226, 90, 6.6, 3, trim); a.ring(vx[k] + 12, 226, 90, 6.6, 3, trim)
    a.tube(smooth([(x - 205 * s ** .3, 96), (x - 178 * s, 99), (x - 150 * s, 108), (x - 118 * s, 122), (x - 88 * s, 150), (vx[0] - 6, 166)]), [3.6, 5.4, 6.4], m, .6); mouthpiece(a, x - 205 * s ** .3 - 40, 93, 1.25, trim, 4)
    if rot:
        a.tube([(vx[0], 172), (vx[-1], 172)], 9, trim, .5)
        for k, px in enumerate(vx): rotor(a, px, 172, 16.5, m, trim, 15 * k); a.wire([(px, 172), (px - 10, 142 - 2 * k), (px - 14, 120)], 2.2, trim); a.tube([(px - 22, 116), (px - 6, 118)], [3, 5.4, 3], trim, .5, step=1.5)
    else:
        for k in range(nv - 1): a.tube([(vx[k] + vr * .6, 158), (vx[k + 1] - vr * .6, 158)], 6, m, step=3); a.tube([(vx[k] + vr * .6, 192), (vx[k + 1] - vr * .6, 192)], 6, m, step=3)
        for k, px in enumerate(vx): piston(a, px, vy0, vy1 - 2 * k, vr, m, trim, stem=15)
    rim(a, bx, yt, R, m, .2, (0, -1)); a.anchor.update(bell_x=round(bx, 1), bell_y=round(yt, 1), bell_r=R, bell_dir=[0, -1], mouth_x=round(x - 205 * s ** .3 - 40, 1), mouth_y=93, valves=[[round(v, 1), 172 if rot else vy0 - 18, round(vr, 1)] for v in vx[:3]])


def euphonium(a): lowbrass(a, SILV, .86, 62, 4, LACQ, .86)
def bass_tuba(a): lowbrass(a, LACQ, 1.04, 82, 4, SILV, 1.08)
def contrabass_tuba(a): lowbrass(a, GOLD, 1.18, 100, 5, SILV, 1.28, rot=True)
ALL = dict(bb_trumpet=bb_trumpet, c_trumpet=c_trumpet, piccolo_trumpet=piccolo_trumpet, bb_flugelhorn=bb_flugelhorn, eb_flugelhorn=eb_flugelhorn, alto_trombone=alto_trombone, tenor_trombone=tenor_trombone, tenor_bass_trombone=tenor_bass_trombone, bass_trombone=bass_trombone, double_bass_trombone=double_bass_trombone, french_horn_f=french_horn_f, french_horn_bb=french_horn_bb, euphonium=euphonium, bass_tuba=bass_tuba, contrabass_tuba=contrabass_tuba)

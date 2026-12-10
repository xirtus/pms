"""A small photo studio that writes SVG.

Every surface is lit by the same modelled room: a big softbox up and to the left, a strip light on the right,
a warm floor and a dark backdrop. For each piece of tube the surface normals across it are known, the room is
looked up in the direction they reflect, and the result becomes the stops of one gradient. Curved tubes are cut
into short pieces, each with its own gradient, so reflections bend with the metal as they do in a photograph.
"""
import math
import numpy as np

# ---------------------------------------------------------------- the room


def _sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def room(r):
    """Light arriving from direction r (x right, y up, z towards the camera)."""
    x, y, z = r[..., 0], r[..., 1], r[..., 2]
    L = .07 + .09 * _sm(-.4, 1, y)
    box = _sm(.30, .46, y) * (1 - _sm(.90, .99, y)) * _sm(-1.0, -.82, x) * (1 - _sm(.34, .62, x)) * _sm(-.55, -.2, z); L = L + 1.12 * box
    strip = _sm(.62, .74, x) * (1 - _sm(.93, .99, x)) * _sm(-.45, -.1, y) * (1 - _sm(.55, .75, y)); L = L + .62 * strip
    left = _sm(-.93, -.8, x) * (0 + (x < 0)) * (1 - _sm(-.42, -.24, x)) * (1 - _sm(.36, .6, np.abs(y + .02))) * _sm(-.35, 0, z); L = L + .95 * left
    floor = _sm(.22, .75, -y) * (1 - .55 * _sm(.8, 1, -y)); L = L + .34 * floor
    wall = np.exp(-((y - .02) / .16) ** 2) * _sm(.2, .9, z); L = L * (1 - .62 * wall)
    back = _sm(.55, .98, -z) * (.22 + .5 * _sm(.0, .6, y)); return L + .45 * back


def hexc(c): return "#%02x%02x%02x" % tuple(int(np.clip(round(v), 0, 255)) for v in c)
def rgb(h): h = h.lstrip("#"); h = "".join(c * 2 for c in h) if len(h) == 3 else h; return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)
def mix(a, b, t): a, b = (rgb(v) if isinstance(v, str) else np.asarray(v, float) for v in (a, b)); return a + (b - a) * t


class Metal:
    def __init__(s, *ramp, rough=.12, gain=1.0):
        s.r = np.array([rgb(c) for c in ramp]); s.x = np.linspace(0, 1, len(ramp)); s.rough, s.gain = rough, gain
    def ramp(s, L): L = np.clip(L * s.gain, 0, 1) ** .62; return np.stack([np.interp(L, s.x, s.r[:, k]) for k in range(3)], -1)
    def shade(s, n):
        R = 0
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            m = n + s.rough * np.array([dx, dy, 0.]); m = m / np.linalg.norm(m, axis=-1, keepdims=True); r = 2 * m[..., 2:3] * m - np.array([0, 0, 1.]); R = R + room(r)
        return s.ramp(R / 5)


class Coat:
    """Colour under a clear gloss: varnish, ebony, plastic, painted wood."""
    def __init__(s, base, dark=None, gloss=.55, rough=.16, amb=.34): s.b = rgb(base); s.d = rgb(dark) if dark else s.b * .16; s.g, s.rough, s.amb = gloss, rough, amb
    def shade(s, n):
        l = np.array([-.42, .72, .55]); l = l / np.linalg.norm(l); d = np.clip((n * l).sum(-1), 0, 1) * .85 + s.amb; R = 0
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            m = n + s.rough * np.array([dx, dy, 0.]); m = m / np.linalg.norm(m, axis=-1, keepdims=True); R = R + room(2 * m[..., 2:3] * m - np.array([0, 0, 1.]))
        F = .25 + .75 * (1 - np.clip(n[..., 2], 0, 1)) ** 3; return s.d + (s.b - s.d) * np.clip(d, 0, 1.15)[..., None] + (255 * s.g * F * np.clip(R / 5 - .12, 0, 1))[..., None]


GOLD = Metal("#0d0803", "#2e1c08", "#6b4516", "#a87a2e", "#d3a850", "#efd48a", "#fdf3cf", "#fffef6")
LACQ = Metal("#0e0803", "#30200c", "#6f4d1c", "#a87d31", "#d1a753", "#ecd08a", "#fcf0c8", "#fffdf4")
ROSE = Metal("#120705", "#3a1a10", "#7d4227", "#b56f46", "#d99a6c", "#f0c6a0", "#fdebd8", "#fffaf4")
OLDG = Metal("#0b0703", "#261706", "#553812", "#866226", "#b08c48", "#d3b87c", "#f0e2b8", "#fdf9ea", rough=.2)
SILV = Metal("#07090c", "#1f242b", "#4b535d", "#838c97", "#b3bac3", "#d9dde2", "#f4f6f8", "#ffffff")
NICK = Metal("#0a0b0c", "#25282b", "#53585d", "#8a9095", "#b5b9bc", "#d8dadb", "#f2f2f0", "#ffffff", rough=.2)
CHRM = Metal("#030405", "#14181d", "#3b434d", "#79838f", "#b4bcc6", "#e0e5ea", "#fbfcfd", "#ffffff", rough=.06, gain=1.1)
STEEL = Metal("#08090a", "#1c1f22", "#3d4247", "#666c72", "#8f959b", "#b8bdc2", "#dfe2e5", "#f7f8f9", rough=.26)
EBON = Coat("#1b1a1c", "#040405", .34, .14)
BLACK = Coat("#121317", "#020203", .62, .07)
GREN = Coat("#33261f", "#080504", .62, .1)
MAPL = Coat("#c98a44", "#3a1c08", .34)
REDW = Coat("#8e3d18", "#220803", .46, .1)
IVOR = Coat("#efe6d0", "#6f634c", .25)
BONE = Coat("#f4eedd", "#857a62", .2)
RUBR = Coat("#1a1b1e", "#060607", .12, .4)


def f(v):
    s = "%.2f" % v; return s.rstrip("0").rstrip(".") if "." in s else s
def P(pts, close=True): return "M" + "L".join(f(x) + " " + f(y) for x, y in pts) + ("Z" if close else "")


def P1(pts): return "M" + "L".join("%g %g" % (round(x, 1), round(y, 1)) for x, y in pts) + "Z"


def arc(cx, cy, r, a0, a1, n=None, ry=None):
    n = n or max(4, int(abs(a1 - a0) / 4)); t = np.radians(np.linspace(a0, a1, n + 1)); return [(cx + r * math.cos(a), cy + (ry or r) * math.sin(a)) for a in t]


def bez(*p, n=24):
    """Points on a chain of cubic curves: p0, c1, c2, p1, c1, c2, p2 ..."""
    out = [p[0]]; t = np.linspace(0, 1, n + 1)[1:]
    for i in range(0, len(p) - 1, 3):
        a, b, c, d = (np.array(q, float) for q in p[i:i + 4]); out += [tuple((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * c + u ** 3 * d) for u in t]
    return out


def smooth(p, n=10):
    """Catmull-Rom through the points."""
    p = [np.array(q, float) for q in p]; q = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; out = [tuple(p[0])]
    for i in range(1, len(q) - 2):
        for u in np.linspace(0, 1, n + 1)[1:]: a, b, c, d = q[i - 1:i + 3]; out.append(tuple(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)))
    return out


def rounded(pts, rad):
    """A bent pipe's centre line: straight runs joined by true arcs of the given radius."""
    pts = [np.array(p, float) for p in pts]; out = [tuple(pts[0])]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1:i + 2]; u, v = a - b, c - b; lu, lv = np.linalg.norm(u), np.linalg.norm(v); u, v = u / lu, v / lv; ang = math.acos(np.clip(u @ v, -1, 1)); r = rad[i - 1] if isinstance(rad, (list, tuple)) else rad; t = min(r / math.tan(ang / 2), lu * .499, lv * .499); r = t * math.tan(ang / 2); m = (u + v); m = m / np.linalg.norm(m); cen = b + m * r / math.sin(ang / 2); s, e = b + u * t - cen, b + v * t - cen; a0 = math.atan2(s[1], s[0]); d = (math.atan2(e[1], e[0]) - a0 + math.pi) % (2 * math.pi) - math.pi; n = max(5, int(abs(d) / .06)); out += [tuple(cen + r * np.array([math.cos(a0 + d * k / n), math.sin(a0 + d * k / n)])) for k in range(n + 1)]
    return out + [tuple(pts[-1])]


class Art:
    W, H = 800, 320

    def __init__(s): s.defs, s.out, s.n, s.memo, s.anchor = [], [], 0, {}, {}
    def id(s, p="a"): s.n += 1; return p + np.base_repr(s.n, 36).lower()
    def add(s, x): s.out.append(x)
    def define(s, fmt, key=None):
        k = key or fmt
        if k in s.memo: return s.memo[k]
        i = s.id(); s.memo[k] = i; s.defs.append(fmt.replace("@", i)); return i

    # ---- gradients
    @staticmethod
    def thin(t, c, tol=3.2):
        """Keep only the stops a straight blend would miss."""
        keep = [0, len(t) - 1]
        while True:
            keep.sort(); e = max(((np.abs(c[j] - (c[a] + (c[b] - c[a]) * (t[j] - t[a]) / (t[b] - t[a]))).max(), j) for a, b in zip(keep, keep[1:]) for j in range(a + 1, b)), default=(0, 0))
            if e[0] < tol: return [(t[j], c[j]) for j in keep]
            keep.append(e[1])
    def stops(s, st): return s.define('<linearGradient id="@">' + "".join('<stop offset="%s" stop-color="%s"/>' % (f(o), hexc(c)) for o, c in st) + "</linearGradient>")
    def lin(s, x1, y1, x2, y2, st):
        i = s.stops([(o, rgb(c) if isinstance(c, str) else c) for o, c in st]); return "url(#%s)" % s.define('<linearGradient id="@" href="#%s" gradientUnits="userSpaceOnUse" x1="%s" y1="%s" x2="%s" y2="%s"/>' % (i, f(x1), f(y1), f(x2), f(y2)))
    def lina(s, x1, y1, x2, y2, st): return "url(#%s)" % s.define('<linearGradient id="@" gradientUnits="userSpaceOnUse" x1="%s" y1="%s" x2="%s" y2="%s">' % tuple(map(f, (x1, y1, x2, y2))) + "".join('<stop offset="%s" stop-color="%s" stop-opacity="%s"/>' % (f(o), c, f(a)) for o, c, a in st) + "</linearGradient>")
    def rad(s, cx, cy, r, st, fx=None, fy=None, tr=""): return "url(#%s)" % s.define('<radialGradient id="@" gradientUnits="userSpaceOnUse" cx="%s" cy="%s" r="%s" fx="%s" fy="%s"%s>' % (f(cx), f(cy), f(r), f(cx if fx is None else fx), f(cy if fy is None else fy), ' gradientTransform="%s"' % tr if tr else "") + "".join('<stop offset="%s" stop-color="%s"%s/>' % (f(q[0]), q[1], ' stop-opacity="%s"' % f(q[2]) if len(q) > 2 else "") for q in st) + "</radialGradient>")
    def blur(s, d): return "url(#%s)" % s.define('<filter id="@" x="-30%%" y="-30%%" width="160%%" height="160%%"><feGaussianBlur stdDeviation="%s"/></filter>' % f(d))
    def clip(s, d): return "url(#%s)" % s.define('<clipPath id="@"><path d="%s"/></clipPath>' % d)

    # ---- marks
    def path(s, d, fill="none", **k):
        d = d if isinstance(d, str) else P(d); s.add('<path d="%s" fill="%s"%s/>' % (d, fill, "".join(' %s="%s"' % (a.replace("_", "-"), f(v) if isinstance(v, (int, float)) else v) for a, v in k.items())))
    def line(s, p, col, w, op=1, cap="round", **k): s.path(P(p, False), stroke=col, stroke_width=w, stroke_linecap=cap, stroke_linejoin="round", **({"opacity": op} if op != 1 else {}), **k)
    def ell(s, x, y, rx, ry, fill, rot=0, **k): s.add('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s"%s%s/>' % (f(x), f(y), f(rx), f(ry), fill, ' transform="rotate(%s %s %s)"' % (f(rot), f(x), f(y)) if rot else "", "".join(' %s="%s"' % (a.replace("_", "-"), f(v) if isinstance(v, (int, float)) else v) for a, v in k.items())))
    def group(s, attr=""): s.add("<g %s>" % attr)
    def end(s): s.add("</g>")
    def ground(s, cx, y, rx, ry=9, op=.75): s.ell(cx, y, rx, ry, s.rad(cx, y, rx, [(0, "#000", op), (.55, "#000", op * .55), (1, "#000", 0)], tr="translate(0 %s) scale(1 %s)" % (f(y * (1 - ry / rx)), f(ry / rx))))
    def soft(s, p, w, op=.5, b=3, dx=2, dy=4): s.path(P([(x + dx, y + dy) for x, y in p], False), stroke="#000", stroke_width=w, stroke_linecap="round", stroke_linejoin="round", opacity=op, filter=s.blur(b))

    # ---- tubes
    def across(s, mat, d, slope=0.0, m=27, inside=False):
        """Colours across a tube running in direction d (svg axes); slope is how fast it widens."""
        k = (round(math.degrees(math.atan2(d[1], d[0])) / 3) * 3, round(slope * 25) / 25, id(mat), inside)
        if k in s.memo: return s.memo[k]
        a = math.radians(k[0]); d3 = np.array([math.cos(a), -math.sin(a), 0]); p = np.array([math.sin(a), math.cos(a), 0]); ph = np.radians(np.linspace(-88, 88, m)); n = np.sin(ph)[:, None] * p + np.cos(ph)[:, None] * np.array([0, 0, 1.]) - k[1] * d3; n = n / np.linalg.norm(n, axis=1, keepdims=True)
        if inside: n = n * np.array([-1, -1, 1])
        r = s.thin((np.sin(ph) + 1) / 2, mat.shade(n)); s.memo[k] = r; return r

    def tube(s, pts, rad, mat, shadow=0, cap=None, step=2.2):
        p = np.array(pts, float); L = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; keep = np.r_[True, np.diff(L) > 1e-6]; p, L = p[keep], L[keep]; R = (lambda t: np.interp(t, np.linspace(0, 1, len(rad)), rad)) if isinstance(rad, (list, tuple, np.ndarray)) else rad if callable(rad) else (lambda t: np.full_like(np.asarray(t, float), rad))
        n = max(2, int(L[-1] / step)); t = np.linspace(0, L[-1], n + 1); q = np.stack([np.interp(t, L, p[:, k]) for k in (0, 1)], 1); r = np.asarray(R(t / L[-1]), float); D = np.gradient(q, axis=0); D /= np.hypot(*D.T)[:, None] + 1e-12; N = np.stack([D[:, 1], -D[:, 0]], 1)  # left of travel, svg axes
        if shadow: s.soft(pts, 2 * float(np.mean(r)), shadow)
        a = np.degrees(np.unwrap(np.arctan2(D[:, 1], D[:, 0]))); i = 0
        while i < n:
            j = i + 1
            while j < n and abs(a[j + 1 if j + 1 <= n else j] - a[i]) < 4.2 and abs(r[min(j + 1, n)] - r[i]) < max(.028 * r[i], .12): j += 1
            g0, g1 = max(i, 0), min(j, n); m = (i + j) // 2; am = math.radians((a[i] + a[j]) / 2); d = (math.cos(am), math.sin(am)); sl = (r[g1] - r[g0]) / max(t[g1] - t[g0], 1e-6); rr = max(r[i], r[j], .01); c = (q[i] + q[j]) / 2; nn = np.array([d[1], -d[0]])
            idx = range(i, j + 1); up = [q[k] + N[k] * r[k] for k in idx]; dn = [q[k] - N[k] * r[k] for k in idx]; ex = np.array(d) * .9; up[-1] = up[-1] + ex * (j < n); dn[-1] = dn[-1] + ex * (j < n)
            if j - i > 2 and abs(a[j] - a[i]) < .01 and abs(r[j] - r[i]) < .02: up, dn = [up[0], up[-1]], [dn[0], dn[-1]]
            s.path(P1(up + dn[::-1]), s.lin(*(c - nn * rr), *(c + nn * rr), s.across(mat, d, float(np.clip(sl, -1.6, 1.6))))); i = j
        return s

    def ring(s, x, y, ang, r, w, mat, bulge=1.0):
        """A ferrule: short fat tube across a pipe."""
        a = math.radians(ang); d = np.array([math.cos(a), math.sin(a)]); c = np.array([x, y]); s.tube([c - d * w / 2, c + d * w / 2], [r * (1 - .06 * bulge), r, r, r * (1 - .06 * bulge)], mat, step=max(.8, w / 5)); nn = np.array([d[1], -d[0]]); [s.line([c + d * e + nn * r, c + d * e - nn * r], "#000", .5, .45, "butt") for e in (-w / 2, w / 2)]

    def wire(s, pts, w, mat=SILV, op=1):
        """Rods, levers and springs: too thin for gradients, three strokes do it."""
        c = mat.shade(np.array([[0, -.2, .98], [-.2, .42, .88], [0, -.75, .66]])); d = P(pts, False); s.path(d, stroke="#000", stroke_width=w + 1.1, stroke_linecap="round", stroke_linejoin="round", opacity=.55 * op); s.path(d, stroke=hexc(mix(c[2], c[0], .5)), stroke_width=w, stroke_linecap="round", stroke_linejoin="round"); s.path(P([(x - .1 * w, y - .16 * w) for x, y in pts], False), stroke=hexc(c[1] * .5 + mix(c[1], c[0], .5) * .5), stroke_width=w * .46, stroke_linecap="round", stroke_linejoin="round")

    def dome(s, x, y, r, mat, hollow=False, rim=True, ry=None, rot=0):
        """Key cups, screws, knobs: a bevelled edge and a curved face."""
        ry = ry or r; sh = lambda v: mat.shade(np.array([v], float))[0]; e = r * .707; s.ell(x + r * .08, y + r * .16, r * 1.12, ry * 1.12, "#000", rot, opacity=.45)
        hi, lo, mid = sh([-.45, .6, .66]), sh([.3, -.75, .6]), sh([0, .12, .99]); hi2 = sh([-.2, .38, .9])
        if rim: s.ell(x, y, r, ry, s.lin(x - e, y - e, x + e, y + e, [(0, hi), (.35, mix(hi, mid, .6)), (.62, lo), (1, mix(lo, hi, .35))]), rot)
        k = .8 if rim else 1; a, b = ((lo, hi2) if hollow else (hi2, lo)); s.ell(x, y, r * k, ry * k, s.rad(x, y, r * 1.1, [(0, hexc(mix(a, mid, .25))), (.5, hexc(mix(a, mid, .7))), (.85, hexc(mix(b, mid, .4))), (1, hexc(b))], x - r * .35 * (-1 if hollow else 1), y - r * .42 * (-1 if hollow else 1)), rot)

    def ball(s, x, y, r, mat): s.dome(x, y, r, mat, rim=False); s.ell(x - r * .33, y - r * .42, r * .26, r * .16, "#fff", -35, opacity=.75)

    def mouth(s, x, y, d, R, flat, mat, throat=.2, depth=1.0):
        """Looking into a bell that opens along d (unit vector); flat is the ellipse's short/long ratio."""
        ang = math.degrees(math.atan2(d[1], d[0])); k = 22
        s.ell(x, y, R * flat + .9, R + .9, s.lin(x - d[1] * R, y + d[0] * R, x + d[1] * R, y - d[0] * R, s.across(mat, d, -1.2)), ang)
        for i in range(k):
            u = i / (k - 1); rr = R * (throat + (1 - throat) * (1 - u) ** 2.2) * .985; z = -R * .55 * depth * (u ** .8) * (1 - flat) * flat * 2.2; c = (x + d[0] * z, y + d[1] * z); sl = 1.5 * (1 - u) ** 1.2 + .05; st = [(o, mix(c_, "#050302", min(.9, .12 + .95 * u ** 1.25))) for o, c_ in s.across(mat, d, -sl, inside=True)]
            s.ell(*c, rr * flat, rr, s.lin(c[0] - d[1] * rr, c[1] + d[0] * rr, c[0] + d[1] * rr, c[1] - d[0] * rr, st), ang)
        s.ell(x, y, R * flat, R, "none", ang, stroke=hexc(mat.shade(np.array([[-.5, .55, .66]]))[0]), stroke_width=1.1, opacity=.9)

    def frame(s, p0, p1):
        p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; L = np.hypot(*d); d = d / L; n = np.array([d[1], -d[0]]); return lambda u, v=0: tuple(p0 + d * u * L + n * v)
    def rod(s, F, u0, u1, v, m, w=1.9, posts=3, pm=None):
        s.wire([F(u0, v), F(u1, v)], w, m)
        for u in np.linspace(u0, u1, posts): s.wire([F(u, v * .55), F(u, v)], w * .9, pm or m); s.dome(*F(u, v), w * .95, pm or m)
    def cup(s, F, u, v, r, m, rod=None, hole=False, pearl=False, arm=None):
        """A padded key with its arm reaching back to the rod."""
        x, y = F(u, v)
        if rod is not None: s.wire([F(u, rod), F(u, v)], max(1.5, r * .26), m); s.dome(*F(u, rod), max(1.5, r * .24), m)
        s.ell(x + r * .12, y + r * .24, r * 1.16, r * 1.12, "#000", opacity=.55, filter=s.blur(r * .16)); s.dome(x, y, r, m); s.dome(x, y, r * .62, m, hollow=True)
        if hole: s.ell(x, y, r * .5, r * .5, "#050505"); s.ell(x, y, r * .52, r * .52, "none", stroke=hexc(m.shade(np.array([[-.4, .5, .77]]))[0]), stroke_width=r * .12)
        if pearl: s.pearl(x, y, r * .56)
        else: s.dome(x, y, r * .16, m) if not hole else None
    def pearl(s, x, y, r): s.ell(x, y, r * 1.14, r * 1.14, "#3b3020"); s.ell(x, y, r, r, s.rad(x, y, r, [(0, "#ffffff"), (.45, "#eef2f5"), (.75, "#d6cfdf"), (1, "#8d93a3")], x - r * .3, y - r * .35)); s.ell(x - r * .3, y - r * .38, r * .34, r * .2, "#fff", -30, opacity=.9)
    def spat(s, pts, w, m):
        """A finger lever: a flattened, tapering touch piece."""
        p = smooth(pts, 8); s.tube(p, lambda t: w * (.34 + .66 * np.sin(np.pi * np.clip(np.asarray(t) * .9 + .1, 0, 1)) ** .7), m, .45, step=1.6)

    # ---- wood and plates
    def grain(s, kind="spruce", ang=0):
        if kind == "spruce": fr, m, sc = ".003 .55", "0 0 0 0 .22  0 0 0 0 .09  0 0 0 0 .02  2.6 0 0 0 -1.05", 3
        elif kind == "flame": fr, m, sc = ".085 .006", "0 0 0 0 .13  0 0 0 0 .04  0 0 0 0 .01  2.4 0 0 0 -.95", 2
        elif kind == "burl": fr, m, sc = ".03 .035", "0 0 0 0 .16  0 0 0 0 .05  0 0 0 0 .01  3.4 0 0 0 -1.45", 4
        elif kind == "walnut": fr, m, sc = ".006 .13", "0 0 0 0 .07  0 0 0 0 .025  0 0 0 0 .01  3.0 0 0 0 -1.15", 4
        else: fr, m, sc = ".004 .22", "0 0 0 0 .16  0 0 0 0 .06  0 0 0 0 .01  2.4 0 0 0 -.95", 3
        return "url(#%s)" % s.define('<filter id="@" x="0" y="0" width="100%%" height="100%%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency="%s" numOctaves="%d" seed="%d"/><feColorMatrix values="%s"/></filter>' % (fr, sc, 3 + len(kind), m))

    def wood(s, d, tone, box, kind="spruce", op=.55, edge=22, flame=0, turn=0, hot=None, gloss=1.0):
        """A carved or flat plate of wood with varnish: colour, grain, arching towards the edge, softbox."""
        x, y, w, h = box; c = s.clip(d); cx, cy = hot or (x + w * .42, y + h * .36); s.group('clip-path="%s"' % c)
        s.add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>' % (*map(f, (x - 2, y - 2, w + 4, h + 4)), s.rad(cx, cy, max(w, h) * .72, [(0, tone[0]), (.42, tone[1]), (.8, tone[2]), (1, tone[3])])))
        big = max(w, h) * 1.5; bx = '<rect x="%s" y="%s" width="%s" height="%s" filter="%%s" opacity="%%s"/>' % tuple(map(f, (x + w / 2 - big / 2, y + h / 2 - big / 2, big, big))) if turn else '<rect x="%s" y="%s" width="%s" height="%s" filter="%%s" opacity="%%s"/>' % tuple(map(f, (x, y, w, h)))
        if turn: s.group('transform="rotate(%s %s %s)"' % (f(turn), f(x + w / 2), f(y + h / 2)))
        s.add(bx % (s.grain(kind), f(op)))
        if flame: s.add(bx % (s.grain("flame"), f(flame)))
        if turn: s.end()
        if edge:
            s.path(d, stroke=tone[4] if len(tone) > 4 else "#120400", stroke_width=edge * 1.5, opacity=.55, filter=s.blur(edge * .42)); s.path(d, stroke="#080200", stroke_width=edge * .42, opacity=.6, filter=s.blur(edge * .14))
            s.group('transform="translate(%s %s)"' % (f(edge * .34), f(edge * .42))); s.path(d, stroke="#ffe2b0", stroke_width=edge * .2, opacity=.34 * gloss, filter=s.blur(edge * .13)); s.end()
        s.end()

    def sheen(s, d, clip, op=.3, b=5): s.group('clip-path="%s"' % s.clip(clip)); s.path(d if isinstance(d, str) else P(d), "#fff6e0", opacity=op, filter=s.blur(b)); s.end()

    def slab(s, pts, mat, ang=90, lip=1.0):
        """A flat or gently crowned piece: fingerboards, bridges, cases."""
        p = np.array(pts, float); a = math.radians(ang); d = np.array([math.cos(a), math.sin(a)]); u = p @ d; c = p.mean(0); lo, hi = u.min() - c @ d, u.max() - c @ d; t = np.linspace(0, 1, 15); th = np.radians(-42 + 84 * t); n = np.stack([-np.sin(-th) * d[0] * 1, np.sin(-th) * d[1], np.cos(th)], 1); n = n / np.linalg.norm(n, axis=1, keepdims=True); s.path(P(pts), s.lin(*(c + d * lo), *(c + d * hi), s.thin(t, mat.shade(n))))
        if lip: s.path(P(pts), stroke="#fff", stroke_width=.6, opacity=.16 * lip)

    def save(s, fn, box="0 0 800 320"):
        t = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + box + '"><defs>' + "".join(s.defs) + "</defs>" + "".join(s.out) + "</svg>"; open(fn, "w").write(t); return len(t)

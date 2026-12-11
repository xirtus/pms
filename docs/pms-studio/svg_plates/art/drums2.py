"""Second pass at the hand drums and tuned metals, after the reference sheet: hammered copper, real lacing, 3D domes."""
from perc import *
from solid import Cam

VELV = Coat("#3a3a40", "#0c0c0e", .08, .5)
BLKS = Coat("#1e1f22", "#050506", .55, .1)


def hammered(a, d, box, op=.55, freq=".075", seed=4):
    """Hammer dents: turbulence lit as a bump map, light on one side of every dent and shadow on the other."""
    hi = a.define('<filter id="@" x="0" y="0" width="100%%" height="100%%" color-interpolation-filters="sRGB"><feTurbulence type="turbulence" baseFrequency="%s" numOctaves="2" seed="%d" result="n"/><feSpecularLighting in="n" surfaceScale="4" specularConstant="1.1" specularExponent="16" lighting-color="#fff4e6" result="s"><feDistantLight azimuth="235" elevation="34"/></feSpecularLighting><feComposite in="s" in2="SourceAlpha" operator="in"/></filter>' % (freq, seed))
    lo = a.define('<filter id="@" x="0" y="0" width="100%%" height="100%%" color-interpolation-filters="sRGB"><feTurbulence type="turbulence" baseFrequency="%s" numOctaves="2" seed="%d" result="n"/><feDiffuseLighting in="n" surfaceScale="3" diffuseConstant="1" lighting-color="#fff" result="s"><feDistantLight azimuth="235" elevation="40"/></feDiffuseLighting><feColorMatrix in="s" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  -1.4 0 0 0 1.15" result="m"/><feComposite in="m" in2="SourceAlpha" operator="in"/></filter>' % (freq, seed))
    x, y, w, h = box; a.group('clip-path="%s"' % a.clip(d)); r = '<rect x="%s" y="%s" width="%s" height="%s" fill="#000" filter="url(#%%s)" opacity="%%s"/>' % tuple(map(f, box))
    a.add(r % (lo, f(op))); a.add(r % (hi, f(op * .7))); a.end()


def hull(pts):
    p = sorted(set((round(x, 2), round(y, 2)) for x, y in pts)); cr = lambda o, a_, b: (a_[0] - o[0]) * (b[1] - o[1]) - (a_[1] - o[1]) * (b[0] - o[0]); lo, up = [], []
    for q in p:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(up) >= 2 and cr(up[-2], up[-1], q) <= 0: up.pop()
        up.append(q)
    return lo[:-1] + up[:-1]


def shellpath(a, x, y, prof, h, rx, k=.3):
    prof = smooth(prof, 8); t = np.linspace(0, 1, 60); r = rx * np.interp(t, [p[0] for p in prof], [p[1] for p in prof]); lo = arc(x, y + h, r[-1], 0, 180, 30, r[-1] * k)
    e = [(x + q, y + h * u) for u, q in zip(t, r)] + lo + [(x - q, y + h * u) for u, q in zip(t[::-1], r[::-1])]; return P(e), (lambda u: float(np.interp(u, t, r)) / rx)


def fill_shell(a, d, x, y, h, R, mat, k=.3):
    a.path(d, a.lin(x - R, y, x + R, y, a.across(mat, (0, 1)))); a.path(d, a.lina(0, y, 0, y + h + R * k, [(0, "#000", .5), (.1, "#000", 0), (.72, "#000", 0), (1, "#000", .6)]))


def cushion(a, x, y, rx, ry, th=16):
    a.ell(x + 6, y + th + 4, rx * 1.15, ry * 1.2, "#000", opacity=.6, filter=a.blur(8))
    a.path(P(band(x, y, rx, ry, th)), a.lin(x - rx, 0, x + rx, 0, a.across(VELV, (0, 1)))); a.ell(x, y, rx, ry, a.rad(x - rx * .2, y - ry * .4, rx, [(0, "#6a6a72"), (.6, "#3a3a40"), (1, "#18181b")], tr="translate(0 %s) scale(1 %s)" % (f(y * (1 - ry / rx)), f(ry / rx))))
    a.ell(x, y + 1, rx * .62, ry * .55, "#0b0b0d"); a.add('<rect x="%s" y="%s" width="%s" height="%s" opacity=".18" filter="%s" clip-path="%s"/>' % (*map(f, (x - rx, y - ry, 2 * rx, 2 * ry + th)), a.grain("burl"), a.clip(P(arc(x, y, rx, 0, 360, 40, ry)))))


def braid(a, x, y, rx, ry, w, col="#d8c08a", dark="#5a4020", n=90, top=True):
    a.path(P(band(x, y - w / 2, rx, ry, w)), col)
    if top: a.ell(x, y - w / 2, rx, ry, col)
    for i in range(n):
        t = math.pi * i / (n - 1); px, py = x + rx * math.cos(t), y + ry * math.sin(t); s = .4 + .6 * math.sin(t); a.line([(px - 1.6 * s, py - w / 2), (px + 1.6 * s, py + w / 2)], dark, .9 * s + .3, .8)
    a.line(arc(x, y - w / 2, rx, 0, 180, 40, ry), "#fff4d6", .7, .7)


def head(a, x, y, rx, ry, rim="#efe6d0", field="#d9c39a", spot=None, spot_r=0, kinar=.1):
    a.ell(x, y, rx, ry, a.rad(x - rx * .3, y - ry * .5, rx * 1.2, [(0, "#fffaf0"), (.6, rim), (1, hexc(mix(rim, "#5a4020", .5)))], tr="translate(0 %s) scale(1 %s)" % (f(y * (1 - ry / rx)), f(ry / rx))))
    r2, q2 = rx * (1 - kinar), ry * (1 - kinar); a.ell(x, y + ry * kinar * .2, r2, q2, a.rad(x - r2 * .3, y - q2 * .4, r2 * 1.25, [(0, hexc(mix(field, "#fff", .5))), (.55, field), (1, hexc(mix(field, "#3a2208", .55)))], tr="translate(0 %s) scale(1 %s)" % (f(y * (1 - q2 / r2)), f(q2 / r2))))
    a.group('clip-path="%s"' % a.clip(P(arc(x, y, r2, 0, 360, 48, q2)))); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".28"/>' % (*map(f, (x - rx, y - ry, 2 * rx, 2 * ry)), a.grain("burl"))); a.end()
    a.ell(x, y, rx, ry, "none", stroke="#3a2410", stroke_width=1.2, opacity=.6)
    if spot:
        sx, sy = spot; sq = spot_r * ry / rx; a.ell(sx, sy, spot_r * 1.08, sq * 1.08, "#6a5030", opacity=.5)
        a.ell(sx, sy, spot_r, sq, a.rad(sx - spot_r * .35, sy - sq * .5, spot_r * 1.3, [(0, "#6b6b74"), (.3, "#2a2a30"), (.75, "#0e0e11"), (1, "#050506")], tr="translate(0 %s) scale(1 %s)" % (f(sy * (1 - sq / spot_r)), f(sq / spot_r))))
        a.ell(sx - spot_r * .3, sy - sq * .45, spot_r * .42, sq * .22, "#fff", opacity=.35, filter=a.blur(1.4))


def laced(a, x, y, h, rr, rx, k, n, col, gatta=None, top=.0):
    """Straps from the braid at the top to the ring at the bottom, the visible half only, wooden blocks wedged in."""
    for i in range(n):
        t = math.pi * (i + .5) / n; s = math.sin(t)
        if s < .08: continue
        tb = t + (.06 if i % 2 else -.06); p0 = (x + rx * rr(top) * math.cos(t), y + h * top + rx * k * rr(top) * math.sin(t)); p1 = (x + rx * rr(1) * math.cos(tb), y + h + rx * k * rr(1) * math.sin(tb))
        mid = [(p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u) for u in np.linspace(0, 1, 6)]
        a.line([(u + .8, v + .4) for u, v in mid], "#000", 2.6 * s + .8, .45); a.line(mid, col, 2.2 * s + .5, .95); a.line([(u - .5 * s, v) for u, v in mid], "#fff8e6", .6 * s + .2, .6)
    if gatta:
        u0, L = gatta
        for i in range(8):
            t = math.pi * (i + .5) / 8; s = math.sin(t); bx = x + rx * rr(u0) * 1.02 * math.cos(t); by = y + h * u0 + rx * k * rr(u0) * math.sin(t); w = 3.8 + 4.2 * s
            a.tube([(bx, by - L / 2), (bx, by + L / 2)], [w * .92, w, w, w * .92], DKWD, .5, step=2); a.ell(bx, by - L / 2, w * .92, w * .3, "#c98a50")


def timpani(a):
    x, y, rx, h, k = 400, 86, 150, 168, .3; ry = rx * k; a.ground(400, 304, 220, 12, .9)
    for s in (-1, 1): a.tube([(x + s * 30, y + h + 10), (x + s * 120, 288)], 4, BLKS, .4, step=10); a.dome(x + s * 120, 292, 7, RUBR, ry=5); a.ring(x + s * 120, 284, 90, 5, 8, CHRM)
    a.tube([(x, y + h + 10), (x - 8, 296)], 4, BLKS, .4, step=10); a.dome(x - 8, 298, 7, RUBR, ry=5)
    a.ell(x, y + h + 12, 44, 12, a.lin(x - 44, 0, x + 44, 0, a.across(BLKS, (0, 1)))); a.slab([(x + 54, y + h + 26), (x + 112, y + h + 34), (x + 108, y + h + 50), (x + 50, y + h + 42)], BLKS); [a.line([(x + 60 + 8 * q, y + h + 30 + q), (x + 56 + 8 * q, y + h + 44 + q)], "#555", .8, .7) for q in range(6)]
    prof = [(0, 1.0), (.2, .985), (.48, .9), (.74, .7), (.92, .42), (1, .24)]; d, rr = shellpath(a, x, y, prof, h, rx); a.ell(x + 8, y + h + 6, rx * .5, rx * .12, "#000", opacity=.6, filter=a.blur(8)); fill_shell(a, d, x, y, h, rx, COPR)
    hammered(a, d, (x - rx, y, 2 * rx, h + 20), .28, ".1")
    a.line([(x - rr(u) * rx * .5, y + h * u) for u in np.linspace(0, 1, 30)], "#fff3e0", rx * .1, .25, filter=a.blur(rx * .05))
    for i in range(6):
        t = math.pi * (i + .5) / 6; s = math.sin(t); c = math.cos(t)
        pts = [(x + (rr(u) * rx + 9) * c, y + h * u + (rr(u) * rx + 9) * k * s) for u in np.linspace(.02, .92, 20)] + [(x + 40 * c, y + h + 10)]; a.tube(pts, 2.4 + 1.8 * s, BLKS, .5, step=4)
        tx, ty = x + rx * 1.06 * c, y + ry * 1.06 * s + 8; a.tube([(tx, ty - 14), (tx, ty + 10)], 3 + 2 * s, CHRM, step=2); a.tube([(tx - 7 - 3 * s, ty - 14), (tx + 7 + 3 * s, ty - 14)], 1.6 + s, CHRM, step=2)
    a.path(P(band(x, y - 4, rx * 1.03, ry * 1.03, 12)), a.lin(x - rx, y, x + rx, y, a.across(CHRM, (0, 1)))); a.ell(x, y - 4, rx * 1.03, ry * 1.03, a.lin(x - rx, y - ry, x + rx, y + ry, a.across(CHRM, (0, 1))))
    head(a, x, y - 6, rx * .985, ry * .975, "#efe2c4", "#e2cfa6", kinar=.04); a.line(arc(x, y - 4, rx * 1.03, 190, 300, 30, ry * 1.03), "#fff", 1.4, .9)
    a.anchor.update(keys_line=[[round(x - rx * .72, 1), round(y - 6, 1)], [round(x + rx * .72, 1), round(y - 6, 1)]], kw=round(ry * 1.5, 1), hitzones=[[46, x, round(y - 6, 1), round(rx * .985, 1), round(ry * .975, 1)]])


def tabla(a):
    a.ground(400, 300, 300, 12, .9); k = .32
    # bayan: hammered copper bowl on its cushion
    x, y, rx, h = 278, 116, 112, 140; cushion(a, x, y + h - 6, rx * .82, rx * .82 * k, 18)
    d, rr = shellpath(a, x, y, [(0, .78), (.18, .96), (.42, 1.0), (.72, .92), (1, .62)], h, rx, k); fill_shell(a, d, x, y, h, rx, COPR, k); hammered(a, d, (x - rx, y, 2 * rx, h + 30), .3, ".11", 6)
    a.line([(x - rr(u) * rx * .55, y + h * u) for u in np.linspace(0, 1, 30)], "#fff3e0", rx * .1, .25, filter=a.blur(rx * .05))
    laced(a, x, y, h * .98, rr, rx, k, 16, "#cdb184"); braid(a, x, y + h * .98, rx * rr(1) * 1.03, rx * rr(1) * k * 1.03, 6, "#3a2a1a", "#0a0603", top=False)
    braid(a, x, y + 2, rx * .8, rx * .8 * k, 7); head(a, x, y - 3, rx * .76, rx * .76 * k, spot=(x - 14, y - 2), spot_r=rx * .3, kinar=.08)
    hb = [x, round(y - 3, 1), round(rx * .76, 1), round(rx * .76 * k, 1)]; zs = [[43, hb[0], hb[1], hb[2], hb[3]], [41, hb[0] - 6, hb[1], round(hb[2] * .64, 1), round(hb[3] * .64, 1)], [38, hb[0] - 14, hb[1], round(hb[2] * .36, 1), round(hb[3] * .36, 1)]]
    # dayan: tall wooden drum with blocks
    x, y, rx, h = 552, 92, 82, 168; cushion(a, x, y + h - 6, rx * .9, rx * .9 * k, 18)
    d, rr = shellpath(a, x, y, [(0, .9), (.3, 1.0), (.65, .99), (1, .84)], h, rx, k); fill_shell(a, d, x, y, h, rx, DKWD, k)
    a.group('clip-path="%s"' % a.clip(d)); a.add('<g transform="rotate(90 %s %s)"><rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".6"/></g>' % (*map(f, (x, y + h / 2, x - h * .7, y + h / 2 - rx * 1.4, h * 1.4, rx * 2.8)), a.grain("walnut"))); a.end()
    a.line([(x - rr(u) * rx * .55, y + h * u) for u in np.linspace(0, 1, 30)], "#ffe8c8", rx * .1, .2, filter=a.blur(rx * .05))
    laced(a, x, y, h * .98, rr, rx, k, 32, "#e2cc9e", gatta=(.66, 30)); braid(a, x, y + h * .98, rx * rr(1) * 1.03, rx * rr(1) * k * 1.03, 6, "#3a2a1a", "#0a0603", top=False)
    braid(a, x, y + 2, rx * .9, rx * .9 * k, 7); head(a, x, y - 3, rx * .87, rx * .87 * k, spot=(x, y - 3), spot_r=rx * .36, kinar=.1)
    r2, q2 = round(rx * .87, 1), round(rx * .87 * k, 1); zs += [[67, x, round(y - 3, 1), r2, q2], [64, x, round(y - 3, 1), round(r2 * .7, 1), round(q2 * .7, 1)], [62, x, round(y - 3, 1), round(r2 * .4, 1), round(q2 * .4, 1)]]; a.anchor.update(zones=zs)


def djembe(a):
    x, y, rx, H = 400, 66, 122, 226; k = .3; a.ground(400, 304, 170, 12, .9)
    prof = [(0, 1.0), (.12, .99), (.28, .88), (.42, .56), (.5, .42), (.6, .40), (.74, .44), (.88, .55), (1, .7)]; d, rr = shellpath(a, x, y, prof, H, rx, k)
    a.ell(x + 8, y + H + 8, rx * .9, rx * .2, "#000", opacity=.65, filter=a.blur(9)); fill_shell(a, d, x, y, H, rx, ACAC, k)
    a.group('clip-path="%s"' % a.clip(d)); a.add('<g transform="rotate(90 %s %s)"><rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".55"/></g>' % (*map(f, (x, y + H / 2, x - H * .7, y + H / 2 - rx * 1.4, H * 1.4, rx * 2.8)), a.grain("walnut")))
    # carved foot: rows of chevrons and diamonds cut into the wood
    for row, (u0, u1) in enumerate(((.52, .62), (.64, .76), (.78, .92))):
        n = 9; yy0, yy1 = y + H * u0, y + H * u1
        for i in range(n):
            t0, t1 = math.pi * i / n, math.pi * (i + 1) / n; tm = (t0 + t1) / 2; s = math.sin(tm)
            P0 = lambda t, u: (x + rx * rr(u) * math.cos(t), y + H * u + rx * k * rr(u) * math.sin(t))
            if row == 1: tri = [P0(t0, (u0 + u1) / 2), P0(tm, u0), P0(t1, (u0 + u1) / 2), P0(tm, u1)]
            else: tri = [P0(t0, u1 if row == 0 else u0), P0(tm, u0 if row == 0 else u1), P0(t1, u1 if row == 0 else u0)]
            a.path(P(tri), "#1a0802", opacity=.55 * s); a.path(P([(u + 1, v + 1) for u, v in tri]), "none", stroke="#f0b880", stroke_width=.7, opacity=.5 * s)
        for u in (u0 - .01, u1 + .01): a.line([(x + rx * rr(u) * math.cos(t), y + H * u + rx * k * rr(u) * math.sin(t)) for t in np.linspace(0, math.pi, 40)], "#1a0802", 1.6, .6)
    a.end()
    # rope net: verticals twisted into diamonds, rings at top and waist
    n = 22
    for i in range(n):
        t = math.pi * (i + .5) / n; s = math.sin(t)
        if s < .1: continue
        pts = []
        for j, u in enumerate(np.linspace(.04, .4, 11)): dt = (.5 if (j + i) % 2 else -.5) * math.pi / n; tt = t + dt; pts.append((x + rx * rr(u) * 1.02 * math.cos(tt), y + H * u + rx * k * rr(u) * 1.02 * math.sin(tt)))
        a.line([(u + .8, v + .8) for u, v in pts], "#000", 2.4 * s + .7, .45); a.line(pts, "#e8dcbc", 1.8 * s + .5, .95); a.line([(u - .4, v - .3) for u, v in pts], "#fffaf0", .5 * s + .2, .6)
    braid(a, x, y + H * .42, rx * rr(.42) * 1.06, rx * rr(.42) * k * 1.06, 8, "#e2d2a8", "#6a5030", top=False)
    braid(a, x, y + 10, rx * 1.035, rx * k * 1.035, 9, "#e2d2a8", "#6a5030"); a.path(P(band(x, y - 2, rx * 1.02, rx * k * 1.02, 6)), "#c9b48a")
    for i in range(70):
        t = math.pi * i / 69; px, py = x + rx * 1.02 * math.cos(t), y + rx * k * 1.02 * math.sin(t) + 4; a.line([(px, py), (px + 1.2 * math.cos(t), py + 3)], "#8a6a40", .7, .6)
    head(a, x, y - 3, rx * .99, rx * k * .98, "#f2e2c0", "#e2c99a", kinar=.03)
    r2, q2 = round(rx * .99, 1), round(rx * k * .98, 1); a.anchor.update(zones=[[60, x, y - 3, r2, q2], [53, x, y - 3, round(r2 * .66, 1), round(q2 * .66, 1)], [41, x, y - 3, round(r2 * .34, 1), round(q2 * .34, 1)]])


def surface_circle(c, cen, nrm, r1, r2, n=40, up=(0, 1, 0)):
    nrm = np.array(nrm, float); nrm /= np.linalg.norm(nrm); u = np.cross(nrm, up); u = u / np.linalg.norm(u) if np.linalg.norm(u) > 1e-6 else np.array([1., 0, 0]); v = np.cross(nrm, u)
    return c([tuple(np.array(cen) + r1 * math.cos(t) * u + r2 * math.sin(t) * v) for t in np.linspace(0, 2 * math.pi, n)])


def handpan(a):
    R, Ht, Hb = 104, 44, 30; c = Cam(a, 0, 24, 1.95, 400, 196, at=(0, 0, 0), dist=900); a.ground(400, 286, 240, 16, .9)
    dome = lambda r, H: H * max(0., 1 - (r / R) ** 2) ** .8
    bot = [(r * math.cos(t), -dome(r, Hb), r * math.sin(t)) for r in np.linspace(0, R, 8) for t in np.linspace(0, 2 * math.pi, 48)]; hb = hull(c(bot))
    a.path(P(hb), a.lin(0, 150, 0, 270, [(0, "#3a2c22"), (.5, "#1e1611"), (1, "#060403")])); a.path(P(hb), a.rad(330, 230, 160, [(0, "#d9b89a", .25), (.5, "#000", 0), (1, "#000", .3)]))
    top = [(r * math.cos(t), dome(r, Ht), r * math.sin(t)) for r in np.linspace(0, R, 10) for t in np.linspace(0, 2 * math.pi, 64)]; ht = hull(c(top)); d = P(ht)
    a.path(d, a.rad(330, 110, 300, [(0, "#e9cdb0"), (.18, "#a3805f"), (.45, "#5c4434"), (.75, "#2e211a"), (1, "#120c09")])); hammered(a, d, (150, 40, 500, 220), .14, ".16", 9)
    a.path(d, a.lina(0, 60, 0, 230, [(0, "#000", 0), (.6, "#000", 0), (1, "#000", .45)]))
    rim = c([(R * math.cos(t), 0, R * math.sin(t)) for t in np.linspace(0, math.pi, 60)]); a.line(rim, "#000", 3, .7); a.line([(u, v - 1.4) for u, v in rim], "#f6dcc4", 1.2, .75)
    zs = []
    def field(r0, th, a1, a2, convex=False, nn=0):
        p = (r0 * math.cos(th), dome(r0, Ht), r0 * math.sin(th)); e = 1e-3; dr = (dome(r0 + e, Ht) - dome(r0, Ht)) / e; n = (-dr * math.cos(th), 1, -dr * math.sin(th))
        rad_dir = (math.cos(th), 0, math.sin(th)); outer = surface_circle(c, p, n, a1, a2, 44, up=(0, 1, 0) if abs(math.sin(th)) < .99 else (1, 0, 0))
        q = c([p])[0]; xs, ys = [u for u, v in outer], [v for u, v in outer]; w, hh = max(xs) - min(xs), max(ys) - min(ys)
        st = [(0, "#120c09"), (.35, "#3a2a20"), (.75, "#9a7a5e"), (1, "#e6c8aa")] if not convex else [(0, "#f2dcc4"), (.4, "#a3805f"), (1, "#2a1d16")]
        a.path(P(outer), a.lin(q[0], q[1] - hh / 2, q[0], q[1] + hh / 2, st)); a.path(P(outer), "none", stroke="#0e0907", stroke_width=1.2, opacity=.7)
        inner = [(q[0] + (u - q[0]) * .42, q[1] + (v - q[1]) * .42 - hh * .04) for u, v in outer]; a.path(P(inner), a.lin(q[0], q[1] - hh * .25, q[0], q[1] + hh * .25, [(0, "#d9b89a"), (.6, "#5a4232"), (1, "#20160f")]))
        a.ell(q[0] - w * .06, q[1] - hh * .14, w * .1, hh * .06, "#fff", opacity=.35, filter=a.blur(1)); zs.append([nn, round(q[0], 1), round(q[1], 1), round(w / 2, 1), round(hh / 2, 1)])
    order = sorted(range(9), key=lambda i: math.sin(math.radians(90 + 40 * i)))
    for i in order:
        th = math.radians(90 + 40 * i + 20); s = 1 - .06 * i; field(R * .66, th, 19 * s, 13 * s, nn=[57, 58, 60, 62, 64, 65, 67, 69, 70][i])
    field(0, 0, 26, 26, convex=True, nn=50)
    a.anchor.update(zones=zs)


def steelpan(a):
    R, D, S = 100, 13, 34; c = Cam(a, 0, 34, 1.62, 400, 140, at=(0, -S / 2, 0), dist=900); a.ground(400, 300, 230, 12, .9)
    for t in (-150, -30, 90):
        tt = math.radians(t); p0 = c([(R * .92 * math.cos(tt), -S + 4, R * .92 * math.sin(tt))])[0]; p1 = c([(R * 1.25 * math.cos(tt), -S - 58, R * 1.25 * math.sin(tt))])[0]; a.tube([p0, p1], 3.2, CHRM, .5, step=10); a.ball(*p1, 5, RUBR)
    plan = [(R * math.cos(t), R * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 90)]; c.wall(plan, -S, 0, CHRM)
    for yy in (-S * .35, -S * .7): a.line(c([(R * 1.002 * math.cos(t), yy, R * 1.002 * math.sin(t)) for t in np.linspace(0, math.pi, 60)]), "#000", 1.4, .35)
    a.line(c([(R * math.cos(t), -S, R * math.sin(t)) for t in np.linspace(0, math.pi, 60)]), "#000", 2, .5)
    rim = c([(R * math.cos(t), 0, R * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 90)]); a.path(P(rim), "none", stroke=a.lin(min(u for u, v in rim), 0, max(u for u, v in rim), 0, a.across(CHRM, (0, 1))), stroke_width=4)
    bowl = lambda r: -D * (1 - (r / R) ** 2)
    a.path(P(rim), a.rad(400, 140, 220, [(0, "#2a2e34"), (.45, "#59616b"), (.8, "#a9b1ba"), (1, "#e6eaee")])); a.group('clip-path="%s"' % a.clip(P(rim)))
    a.path(P(c([(R * .55 * math.cos(t), bowl(R * .55), R * .55 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 60)])), "#fff", opacity=.08, filter=a.blur(8))
    zs = []
    def note(r0, th, a1, a2, nn=60):
        e = 1e-3; dr = (bowl(r0 + e) - bowl(r0)) / e; n = (-dr * math.cos(th), 1, -dr * math.sin(th)); p = (r0 * math.cos(th), bowl(r0) + .4, r0 * math.sin(th))
        ax_r = np.array([math.cos(th), 0, math.sin(th)]); ax_t = np.array([-math.sin(th), 0, math.cos(th)]); pts = c([tuple(np.array(p) + a1 * math.cos(t) * ax_r + a2 * math.sin(t) * ax_t) for t in np.linspace(0, 2 * math.pi, 40)])
        q = c([p])[0]; ys = [v for u, v in pts]; hh = max(ys) - min(ys)
        a.path(P([(u, v + 1.2) for u, v in pts]), "#0c0e11", opacity=.8); a.path(P(pts), a.lin(q[0], q[1] - hh / 2, q[0], q[1] + hh / 2, [(0, "#e4e8ec"), (.35, "#a9b1ba"), (.75, "#5d656f"), (1, "#3a4047")]))
        ww = max(u for u, v in pts) - min(u for u, v in pts); a.ell(q[0] - ww * .1, q[1] - hh * .2, max(1.2, hh * .5), max(.6, hh * .14), "#fff", opacity=.3, filter=a.blur(.8)); zs.append([nn, round(q[0], 1), round(q[1], 1), round(ww / 2, 1), round(hh / 2, 1)])
    for i in range(12): note(R * .8, -math.pi / 2 + 2 * math.pi * i / 12, R * .15, R * .12, 60 + (7 * i) % 12)
    for i in range(8): note(R * .5, -math.pi / 2 + 2 * math.pi * (i + .5) / 8, R * .13, R * .09, 72 + i)
    for i in range(5): note(R * .2, -math.pi / 2 + 2 * math.pi * i / 5 + .3, R * .075, R * .06, 80 + i)
    a.end(); a.line(c([(R * math.cos(t), .3, R * math.sin(t)) for t in np.linspace(math.pi * 1.05, math.pi * 1.7, 40)]), "#fff", 1.4, .9)
    for t in (-150, -30, 90): tt = math.radians(t); u, v = c([(R * 1.01 * math.cos(tt), -4, R * 1.01 * math.sin(tt))])[0]; a.dome(u, v, 3.2, CHRM)
    a.anchor.update(zones=zs)


ALL = dict(timpani=timpani, tabla=tabla, djembe=djembe, handpan=handpan, steelpan=steelpan)

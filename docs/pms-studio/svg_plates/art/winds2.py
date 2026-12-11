"""World winds and bowed added later: bagpipes, shakuhachi, pan flute, erhu."""
from studio import *

BAMB = Coat("#d8b56c", "#5a4416", .42, .14); BAMB.grain, BAMB.grainop = "walnut", .3
DBAM = Coat("#b38a45", "#3e2a0c", .4, .14)
BLKW = Coat("#1d1a18", "#050404", .62, .08)
IVRY = Coat("#f1e9d4", "#7d725a", .45, .1)
LACR = Coat("#8a1c14", "#220503", .62, .07)


def tartan(a, d, box):
    x, y, w, h = box; a.group('clip-path="%s"' % a.clip(d)); a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="#9e1a1c"/>' % tuple(map(f, box)))
    for k in range(-2, 12):
        for col, off, ww, op in (("#0f3d2a", 0, 18, .8), ("#10204a", 26, 10, .75), ("#f3d04a", 38, 1.6, .9), ("#0b0b0b", 44, 3, .6)):
            p = x + k * 56 + off; a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" opacity="%s"/>' % (f(p), f(y), f(ww), f(h), col, op * .55))
            q = y + k * 56 + off; a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" opacity="%s"/>' % (f(x), f(q), f(w), f(ww), col, op * .55))
    a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".25"/>' % (*map(f, box), a.grain("burl")))
    a.end()


def drone(a, p0, p1, r, m=BLKW, mount=IVRY, bell=True):
    d = np.subtract(p1, p0); L = np.hypot(*d); u = d / L; F = lambda t: tuple(np.add(p0, u * L * t)); ang = math.degrees(math.atan2(u[1], u[0]))
    a.tube([F(0), F(.47)], [r * 1.3, r * 1.2, r * 1.05, r], m, .55, step=3); a.tube([F(.46), F(.9)], [r * .82, r * .78], m, .4, step=3)
    for t, rr, w in ((0, 1.5, 10), (.12, 1.32, 6), (.46, 1.32, 8), (.55, 1.05, 4)): a.ring(*F(t), ang, r * rr, w, mount)
    for t in np.linspace(.15, .42, 7): a.ring(*F(t), ang, r * 1.12, 2, m)
    if bell: a.tube([F(.88), F(.97), F(1)], [r * 1.0, r * 1.6, r * 1.9], m, .4, step=2); a.ring(*F(.9), ang, r * 1.2, 4, mount); a.mouth(*F(1), u, r * 1.9, .3, m, .25)


def tartan2(a, d, box, ang=-14):
    """A dark government sett: green and navy blocks, black guards, thin red and yellow overstripes."""
    x, y, w, h = box; cx, cy = x + w / 2, y + h / 2; a.group('clip-path="%s"' % a.clip(d)); a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="#1c3a2a"/>' % tuple(map(f, box)))
    a.group('transform="rotate(%s %s %s)"' % (f(ang), f(cx), f(cy))); S = 46
    for k in range(-6, 14):
        for col, off, ww, op in (("#12204a", 0, 16, .75), ("#050607", 20, 6, .6), ("#050607", 30, 3, .5), ("#b8222a", 38, 1.4, .9), ("#e8c94a", 42, 1, .8)):
            p = x - w * .3 + k * S + off; a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" opacity="%s"/>' % (f(p), f(y - h), f(ww), f(h * 3), col, op * .6))
            q = y - h * .3 + k * S + off; a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" opacity="%s"/>' % (f(x - w * .3), f(q), f(w * 1.6), f(ww), col, op * .6))
    a.end(); a.add('<rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity=".3"/>' % (*map(f, box), a.grain("burl"))); a.end()


def bagpipes(a):
    """Highland pipes leaning to the right: pillow bag under the arm, three drones rising, chanter down to the left."""
    a.ground(360, 304, 300, 10, .9)
    bag = smooth([(140, 222), (166, 176), (232, 150), (316, 140), (404, 146), (468, 172), (492, 214), (470, 256), (398, 276), (300, 282), (206, 274), (152, 252), (140, 222)], 10); d = P(bag)
    # blowpipe goes in behind the bag
    a.tube([(226, 168), (196, 98), (176, 44)], [7.2, 6.4, 5.2], BLKW, .5, step=3); a.ring(226, 168, -112, 10.5, 12, IVRY); a.ring(204, 116, -112, 7.6, 6, IVRY); a.tube([(176, 44), (170, 26)], [4.6, 3], IVRY, step=2)
    a.path(d, "#000", opacity=.65, filter=a.blur(12), transform="translate(8 14)"); tartan2(a, d, (130, 130, 370, 160))
    a.path(d, a.rad(240, 150, 340, [(0, "#fff", .38), (.22, "#fff", .1), (.55, "#000", .25), (1, "#000", .85)]))
    for fold in (((190, 200), (250, 214), (320, 210)), ((300, 250), (370, 236), (440, 240)), ((360, 170), (410, 186), (450, 206))):
        p = smooth(fold, 8); a.line(p, "#000", 7, .35, filter=a.blur(3)); a.line([(u - 2, v - 4) for u, v in p], "#fff", 3, .12, filter=a.blur(2))
    seam = smooth([(146, 236), (220, 266), (320, 276), (420, 266), (482, 232)], 10); a.line(seam, "#0a0a0a", 4, .8); a.line(seam, "#c9a85a", 1.6, .9, stroke_dasharray="2 2")
    a.path(d, "none", stroke="#050505", stroke_width=2.4, opacity=.7)
    # drones: bass at the back, then the two tenors
    for (x0, y0), (x1, y1), r in (((300, 150), (500, 28), 10.5), ((350, 148), (494, 64), 8.6), ((402, 156), (548, 84), 8.6)):
        a.ring(x0, y0 + 4, math.degrees(math.atan2(y1 - y0, x1 - x0)), r * 1.7, 14, IVRY); drone(a, (x0, y0), (x1, y1), r)
    cord = smooth([(396, 80), (440, 92), (480, 108), (512, 104)], 8); a.line(cord, "#000", 5, .35, filter=a.blur(1.5)); a.line(cord, "#1c4a2a", 3.4); a.line(cord, "#c9a24a", 1.1, .9, stroke_dasharray="2.5 2")
    for x, y, L in ((396, 80, 70), (512, 104, 58)):
        a.line([(x, y), (x + 3, y + L)], "#1c4a2a", 2.6); a.path(P([(x - 6, y + L), (x + 10, y + L), (x + 12, y + L + 26), (x - 8, y + L + 26)]), a.lin(x - 8, 0, x + 12, 0, [(0, "#0c2414"), (.5, "#3a7a4a"), (1, "#0c2414")])); a.ell(x + 2, y + L, 6, 3, "#c9a24a")
    # chanter down to the left
    a.ring(196, 236, 158, 13, 16, IVRY); a.tube([(190, 238), (64, 292)], [9.6, 9.8, 11.4], BLKW, .55, step=3); a.tube([(64, 292), (46, 300)], [12, 14.5], IVRY, step=2)
    holes = []
    for k in range(7): t = .22 + .1 * k; x, y = 190 - 126 * t, 238 + 54 * t; a.ell(x - 2, y - 7, 2.9, 2.6, "#050302"); holes.append([round(x - 2, 1), round(y - 7, 1)])
    dr = []
    for (x0, y0), (x1, y1), r in (((300, 150), (500, 28), 10.5), ((350, 148), (494, 64), 8.6), ((402, 156), (548, 84), 8.6)): L = math.hypot(x1 - x0, y1 - y0); dr.append([x1, y1, round((x1 - x0) / L, 3), round((y1 - y0) / L, 3), round(r * 1.9, 1)])
    a.anchor.update(mouth_x=170, mouth_y=24, bell_x=500, bell_y=28, bell_r=22, bell_dir=[.8, -.6], keys=holes, bag=[[round(u, 1), round(v, 1)] for u, v in bag[::4]], bag_c=[316, 212], drones=dr, chanter=[[52, 296], [186, 238]])


def bamboo(a, p0, p1, r0, r1, m, nodes, root=False):
    d = np.subtract(p1, p0); L = np.hypot(*d); u = d / L; F = lambda t: tuple(np.add(p0, u * L * t)); ang = math.degrees(math.atan2(u[1], u[0]))
    prof = [r0 + (r1 - r0) * t ** 2 for t in np.linspace(0, 1, 12)]; a.tube([F(0), F(1)], prof, m, .55, step=4)
    for t in nodes: rr = r0 + (r1 - r0) * t ** 2; a.ring(*F(t), ang, rr * 1.06, 4.5, m); a.line([F(t - .004), F(t - .004)], "#3a2a10", 1, .5)
    if root:
        for k in range(26): t = .9 + .1 * (k % 5) / 5; s = 1 if k % 2 else -1; rr = r0 + (r1 - r0) * t ** 2; c = F(t); n = (-u[1], u[0]); a.ell(c[0] + n[0] * rr * s * (.3 + .6 * (k % 3) / 2), c[1] + n[1] * rr * s * (.3 + .6 * (k % 3) / 2), 1.8, 1.1, "#6a4a1c", opacity=.55)
    return F


def shakuhachi(a):
    y = 164; a.ground(410, 300, 340, 9); F = bamboo(a, (70, y), (742, y + 6), 15, 25, BAMB, (.18, .33, .47, .6, .73, .86), root=True)
    a.ell(*F(0), 6, 13, a.lin(64, y - 13, 76, y + 13, [(0, "#3a2a10"), (.5, "#8a6a30"), (1, "#2a1a08")])); a.ell(F(0)[0] + 1, F(0)[1], 4, 9.5, "#120a03"); a.path(P([(66, y - 13), (74, y - 12.5), (73, y - 7), (67, y - 8)]), "#f3eadb")
    a.ring(*F(.5), 0.5, 21, 24, LACR); a.ring(*F(.5) , 0.5, 21.4, 2, GOLD)
    holes = (.40, .46, .53, .60)
    for t in holes: x, yy = F(t); a.ell(x, yy, 4.2, 5.6, "#140b03"); a.ell(x + .6, yy + 1.2, 3.2, 4, "#000"); a.line(arc(x, yy, 4.6, 200, 340, 10, 6), "#fff4d6", .8, .6)
    a.anchor.update(mouth_x=round(F(0)[0], 1), mouth_y=round(F(0)[1], 1), bell_x=round(F(1)[0], 1), bell_y=round(F(1)[1], 1), bell_r=26, bell_dir=[1, 0], keys=[[round(v, 1) for v in F(t)] for t in holes])


def pan_flute(a):
    a.ground(400, 304, 240, 10); top = 36; out = []
    rows = [(6, 268, 532, 13, DBAM, .78), (7, 245, 555, 15, BAMB, 1.0)]
    for n, x0, x1, r, m, sh in rows:
        for i in range(n):
            x = x0 + (x1 - x0) * i / (n - 1); L = 250 * (1 - .5 * i / (n - 1)) * (1 if n == 7 else .93); yy = top + (0 if n == 7 else -6)
            a.tube([(x, yy), (x, yy + L)], [r, r, r * .98], m, .5 if n == 7 else .2, step=30); a.ell(x, yy + L, r, r * .28, a.lin(x - r, 0, x + r, 0, a.across(m, (1, 0)))); a.ring(x, yy + L - 4, 90, r * 1.04, 5, m)
            a.ell(x, yy, r, r * .3, a.lin(x - r, 0, x + r, 0, [(0, "#5a4416"), (.5, "#e9d39a"), (1, "#5a4416")])); a.ell(x, yy + .6, r * .8, r * .22, "#0e0803")
            if n == 7: out.append([round(x, 1), yy])
    for y0, h in ((86, 26), (200, 10)):
        p = [(228, y0), (572, y0), (572, y0 + h), (228, y0 + h)]; a.path(P([(u + 3, v + 5) for u, v in p]), "#000", opacity=.45, filter=a.blur(3)); a.path(P(p), "#a01820")
        if h > 12:
            for k, col in enumerate(("#f3c650", "#1c6a3a", "#f3c650", "#2a3a9a")): a.path(P([(228, y0 + 3 + 5 * k), (572, y0 + 3 + 5 * k), (572, y0 + 5 + 5 * k), (228, y0 + 5 + 5 * k)]), col, opacity=.9)
            for k in range(44): x = 232 + 7.8 * k; a.line([(x, y0), (x + 4, y0 + h)], "#000", .7, .25)
        a.path(P(p), a.lina(0, y0, 0, y0 + h, [(0, "#fff", .3), (.4, "#fff", 0), (1, "#000", .4)]))
    a.anchor.update(mouth_x=400, mouth_y=top, bell_x=555, bell_y=top + 125, bell_r=16, bell_dir=[0, 1], keys=out)


def python_skin(a, d, box):
    x, y, w, h = box; pid = a.define('<pattern id="@" width="9" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(28)"><rect width="9" height="7" fill="#c9b48a"/><path d="M0 3.5L4.5 0L9 3.5L4.5 7Z" fill="#e6d7b2" stroke="#6b5a3a" stroke-width=".7"/></pattern>')
    a.group('clip-path="%s"' % a.clip(d)); a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="url(#%s)"/>' % (*map(f, box), pid))
    for cx, cy, r in ((x + w * .3, y + h * .35, w * .22), (x + w * .72, y + h * .62, w * .26), (x + w * .45, y + h * .85, w * .16)): a.ell(cx, cy, r, r * .7, "#3a2a14", opacity=.55, filter=a.blur(r * .25)); a.ell(cx, cy, r * .55, r * .38, "#c9b48a", opacity=.35, filter=a.blur(r * .15))
    a.add('<rect x="%s" y="%s" width="%s" height="%s" fill="url(#%s)" opacity=".35"/>' % (*map(f, box), pid)); a.end()


def erhu(a):
    cx, cy, R = 156, 186, 66; a.ground(420, 300, 330, 9)
    hexa = lambda x, y, r: [(x + r * math.cos(math.radians(60 * k + 30)), y + r * .98 * math.sin(math.radians(60 * k + 30))) for k in range(6)]
    back = hexa(cx + 20, cy - 8, R * .98); front = hexa(cx, cy, R); a.path(P(back), "#000", opacity=.6, filter=a.blur(9), transform="translate(6 12)")
    for i in range(6):
        q = [front[i], front[(i + 1) % 6], back[(i + 1) % 6], back[i]]; n = np.array([math.cos(math.radians(60 * i + 60)), math.sin(math.radians(60 * i + 60)), .3]); col = LACR.shade(n[None, :] / np.linalg.norm(n))[0]; a.path(P(q), hexc(col)); a.path(P(q), stroke="#000", stroke_width=.8, opacity=.4)
    a.path(P(front), a.lin(cx - R, cy - R, cx + R, cy + R, [(0, "#5a1a10"), (.5, "#2a0804"), (1, "#120302")])); sk = hexa(cx, cy, R * .9); python_skin(a, P(sk), (cx - R, cy - R, 2 * R, 2 * R))
    a.path(P(sk), a.rad(cx - 20, cy - 26, R * 1.3, [(0, "#fff", .25), (.5, "#fff", 0), (1, "#000", .45)])); a.path(P(front), stroke="#f0c36a", stroke_width=1.2, opacity=.6)
    y0 = cy - 4; xn = 744; a.tube([(cx - 8, y0 + 12), (cx + 40, y0 + 2), (xn - 30, y0 - 22)], [5.2, 5.6, 4.6], Coat("#3a120a", "#0c0302", .6, .08), .55, step=5)
    a.tube([(xn - 30, y0 - 22), (xn - 6, y0 - 30), (xn + 4, y0 - 44)], [4.6, 4.2, 3.4], Coat("#3a120a", "#0c0302", .6, .08), .4, step=2); a.dome(xn + 4, y0 - 46, 5, IVRY)
    sy = lambda x: y0 + (x - (cx + 40)) * (-24 / (xn - 30 - cx - 40))
    for px in (xn - 96, xn - 62): yy = sy(px); a.tube([(px, yy - 4), (px - 3, yy - 46)], [3.6, 3.0, 4.4], Coat("#3a120a", "#0c0302", .6, .08), .4, step=3); a.ell(px - 3, yy - 50, 5, 7, a.lin(px - 8, 0, px + 2, 0, a.across(Coat("#3a120a", "#0c0302", .6, .08), (0, 1))))
    br = (cx + 12, cy - 2); a.slab([(br[0] - 7, br[1] - 4), (br[0] + 7, br[1] - 4), (br[0] + 7, br[1] + 4), (br[0] - 7, br[1] + 4)], DBAM, 0)
    for o, w in ((-2.6, 1.1), (2.6, .8)):
        p = [(cx - 50, cy + 10 + o * .5), (br[0], br[1] - 3 + o), (xn - 90, sy(xn - 90) + o * .6), (xn - 62 if o > 0 else xn - 96, sy(xn - 62 if o > 0 else xn - 96) + o * .3)]; a.line([(u + 1, v + 4) for u, v in p], "#000", w + .6, .3, filter=a.blur(1)); a.line(p, "#e4e8ec", w, .95)
    qx = 520; a.line([(qx, sy(qx) - 8), (qx, sy(qx) + 8)], "#d9c9a0", 3, .95); a.line([(qx + 2, sy(qx) - 8), (qx + 2, sy(qx) + 8)], "#7a6038", 1, .8)
    bow0, bow1 = (90, cy + 64), (650, cy + 34); bb = smooth([bow0, ((bow0[0] + bow1[0]) / 2, cy + 58), bow1], 10); a.tube(bb, [3.2, 2.6, 2.2], BAMB, .5, step=6)
    a.line([(110, cy + 52), (br[0] + 30, cy - 4), (630, cy + 26)], "#efe8d6", 3.2, .85); a.line([(110, cy + 51), (br[0] + 30, cy - 5), (630, cy + 25)], "#fff", 1, .6)
    a.slab([(96, cy + 48), (122, cy + 46), (124, cy + 64), (98, cy + 66)], BLKW)
    a.anchor.update(bridge_x=br[0], bridge_y=br[1], bridge_h=8, bow_min_x=br[0] + 16, bow_max_x=br[0] + 70, string_y=br[1], body_x0=cx - R, body_x1=cx + R, nut_x=qx, bow_strings=[[round(br[1] - 3 + o, 1), round(sy(qx) + o * .6, 1)] for o in (-2.6, 2.6)])


ALL = dict(bagpipes=bagpipes, shakuhachi=shakuhachi, pan_flute=pan_flute, erhu=erhu)

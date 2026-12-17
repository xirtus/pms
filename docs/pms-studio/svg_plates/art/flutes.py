"""Flutes, from the piccolo to the folded bass, and the shape-shifting Borealis Flute."""
from studio import *


def lip(a, F, u, r, m, s=1.0):
    """Embouchure plate with its chimney hole."""
    x, y = F(u, 0); d = bez((x - 34 * s, y), (x - 34 * s, y - r * 1.16), (x - 22 * s, y - r * 1.34), (x, y - r * 1.34), (x + 22 * s, y - r * 1.34), (x + 34 * s, y - r * 1.16), (x + 34 * s, y), (x + 34 * s, y + r * 1.1), (x + 22 * s, y + r * 1.3), (x, y + r * 1.3), (x - 22 * s, y + r * 1.3), (x - 34 * s, y + r * 1.1), (x - 34 * s, y)); a.path(P(d), "#000", opacity=.55, filter=a.blur(2.5), transform="translate(1 3)"); a.path(P(d), a.lin(x, y - r * 1.35, x, y + r * 1.3, [(1 - o, c) for o, c in a.across(m, (1, 0))][::-1])); a.path(P(d), stroke="#fff", stroke_width=.7, opacity=.4)
    hx, hy = x, y - r * .28; w, h = 8.4 * s, r * .56; H = P(bez((hx - w, hy), (hx - w, hy - h * .8), (hx - w * .7, hy - h), (hx, hy - h), (hx + w * .7, hy - h), (hx + w, hy - h * .8), (hx + w, hy), (hx + w, hy + h * .8), (hx + w * .7, hy + h), (hx, hy + h), (hx - w * .7, hy + h), (hx - w, hy + h * .8), (hx - w, hy))); a.path(H, "#fff", opacity=.55, transform="translate(.6 1.1)"); a.path(H, a.lin(hx, hy - h, hx, hy + h, [(0, "#030304"), (.6, "#17181b"), (1, "#4c5057")]))


def keys(a, F, r, m, open_=True, foot=True, g=1.0):
    v = r * 1.12; a.rod(F, .425, .80, -v - 1.8, m, 2.0, 9); a.rod(F, .80, .985, v + 1.6, m, 1.9, 5); a.rod(F, .39, .62, -v - 5.4, m, 1.6, 4); a.rod(F, .50, .77, v + .6, m, 1.4, 5)
    for i, u in enumerate((.43, .467, .502, .537, .572, .607, .642, .68, .718, .756)): big = i in (0,); a.cup(F, u, 1.0, r * (.74 if big else .9) * g, m, rod=-v - 1.8, hole=open_ and i in (3, 5, 7, 8, 9) or False)
    for u in (.822, .868, .914): a.cup(F, u, -1.5, r * .95 * g, m, rod=v + 1.6)
    x, y = F(.573, r); a.spat([(x, y + 1), (x - 2, y - r * .9), (x + 5, y - r * 1.2), (x + 11, y - r * .9)], r * .34, m); x, y = F(.79, r * .4); a.spat([(x - 4, y + 2), (x + 4, y - 4), (x + 16, y - 3)], 3.4, m); a.spat([(x - 4, y + 9), (x + 4, y + 11), (x + 14, y + 8)], 3.0, m)


def straight(a, x0, x1, r, m, yc=160, km=None, lipm=None, g=1.0, open_=True, head=.29, joints=(.27, .80), crown=True):
    km = km or m; a.ground((x0 + x1) / 2, yc + 78, (x1 - x0) * .48, 8); F = a.frame((x0, yc), (x1, yc)); a.tube([F(0), F(1)], [r * .97, r, r, r], m, .6, step=14)
    if crown: a.tube([F(-.012), F(.004)], [r * .7, r * 1.02, r * 1.04], km, step=1.5); a.ring(*F(.012), 0, r * 1.06, 3, km)
    for j in joints: a.ring(*F(j), 0, r * 1.12, 3, km); a.tube([F(j + .006), F(j + .05)], r * 1.05, km if m is not GREN else m, step=9); a.ring(*F(j + .053), 0, r * 1.12, 3, km)
    a.ring(*F(.992), 0, r * 1.1, 5, km); a.mouth(*F(1.0), (1, 0), r * .98, .2, m, throat=.8); lip(a, F, .105, r, lipm or m, g); keys(a, F, r, km, open_, g=g * .98); anchors(a, F, r); return F


def anchors(a, F, r): a.anchor.update(mouth_x=round(F(.105)[0], 1), mouth_y=round(F(.105)[1], 1), bell_x=round(F(1)[0], 1), bell_y=round(F(1)[1], 1), bell_r=round(r * 1.3, 1), bell_dir=[1, 0], keys=[[round(q, 1) for q in F(u, 0)] for u in (.467, .502, .537, .642, .68, .718)])


def flute(a): straight(a, 30, 770, 14, SILV, g=1.1)


def piccolo(a):
    F = straight(a, 150, 650, 13, GREN, km=SILV, open_=False, joints=(.31,), g=.92); gr = a.grain("walnut")


def alto_flute(a): straight(a, 20, 780, 16.5, NICK, km=SILV, lipm=LACQ, open_=False, g=1.14, yc=158)


def bass_flute(a):
    """The head joint folds back over the body, so the player can reach the keys."""
    m = LACQ; a.ground(410, 268, 350, 9); y0, y1 = 112, 178; x0 = 74; a.tube([(x0, y1), (770, y1)], 15, m, .6, step=14); a.tube(rounded([(x0 + 12, y1), (x0 - 24, y1), (x0 - 24, y0), (x0 + 30, y0)], 33), 15, m, .6); a.tube([(x0 + 24, y0), (372, y0)], [15, 14], m, .6, step=14)
    for x, y in ((x0 + 10, y1), (x0 + 22, y0), (210, y1), (250, y1), (640, y1)): a.ring(x, y, 0, 16.8, 4, m)
    a.tube([(368, y0), (379, y0)], [14.4, 14, 9], m, step=1.5); G = a.frame((74, y0), (376, y0)); lip(a, G, .62, 14, m, 1.15); F = a.frame((60, y1), (770, y1)); keys(a, F, 14.6, m, False, g=1.0); a.wire([(230, y0 + 15), (230, y1 - 15)], 3, m); a.ring(764, y1, 0, 16.5, 5, m); a.mouth(770, y1, (1, 0), 14.8, .2, m, throat=.8); anchors(a, F, 15); a.anchor.update(mouth_x=round(G(.62)[0], 1), mouth_y=y0)


def variflute(a):
    """Three bores in one: a wooden traverso, a silver Boehm tube and a fan of panpipes, caught mid-change."""
    m = SILV; a.ground(410, 282, 350, 9); B = Coat("#c08a4a", "#3d1f0a", .36)
    for i in range(9):  # panpipes fan out on the right
        x = 560 + 22 * i; L = 178 - 13.5 * i; a.tube([(x, 66), (x, 66 + L)], 9.6, B, .5, step=12); a.ell(x, 66, 9.4, 3.2, "#e6bd83"); a.ell(x, 66.4, 7, 2.2, "#1a0a03"); [a.line([(x - 9, 66 + L * q), (x, 68 + L * q), (x + 9, 66 + L * q)], "#5a3212", .9, .6) for q in (.45, .98)]
    for y in (104, 128): a.tube([(544, y), (748, y)], 4, m, .5, step=12)
    F = a.frame((32, 150), (548, 150)); a.tube([F(0), F(.42)], [13.5, 15.5, 14, 13.2], Coat("#7a4a22", "#2a1206", .4), .6, step=4); a.tube([F(.42), F(1)], 12.6, m, .6, step=12); [a.tube([F(u), F(u + .028)], [15, 17.4, 15], IVOR, .4, step=1.5) for u in (-.01, .20, .40)]; [a.ring(*F(u), 0, 14, 4, m) for u in (.44, .985)]
    x, y = F(.1, 3); a.ell(x, y, 7.4, 5.4, "#080302"); a.ell(x, y + 1.2, 7.4, 5.4, "none", stroke="#d7a769", stroke_width=.8, opacity=.7); [(a.ell(*F(u, 3), 3.9, 3.7, "#080302"), a.ell(F(u, 3)[0], F(u, 3)[1] + .8, 3.9, 3.7, "none", stroke="#d7a769", stroke_width=.7, opacity=.7)) for u in (.25, .30, .35)]
    v = 14; a.rod(F, .47, .97, -v - 1.6, m, 2, 8); [a.cup(F, u, 0, 10.4, m, rod=-v - 1.6, hole=i % 2 == 1) for i, u in enumerate((.49, .56, .63, .70, .77, .84, .91))]; anchors(a, F, 12); a.anchor.update(mouth_x=round(F(.1)[0], 1), keys=[[round(q, 1) for q in F(u, 0)] for u in (.25, .30, .35, .56, .70, .84)])


ALL = dict(flute=flute, piccolo=piccolo, alto_flute=alto_flute, bass_flute=bass_flute, variflute=variflute)

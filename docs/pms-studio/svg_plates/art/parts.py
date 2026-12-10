"""Loose parts the player handles: bow, mutes, plectrum, beaters. Drawn to be moved by the interface."""
from studio import *
PERN = Coat("#7a3316", "#200804", .5, .08)


def bow(a):  # 40 x 300, stick on the left, hair on the right
    st = smooth([(15, 8), (12.4, 60), (11.4, 130), (12, 200), (13.6, 262)]); hair = [(20.2, 12), (25.4, 12), (26.6, 262), (19.4, 262)]; a.path(P([(u + 3, v + 5) for u, v in hair]), "#000", opacity=.4, filter=a.blur(2)); a.path(P(hair), a.lin(19, 0, 27, 0, [(0, "#cfc8b4"), (.3, "#fffdf4"), (.6, "#ebe4d0"), (1, "#a8a089")])); [a.line([(19.8 + i * .9, 13), (19.4 + i * 1.02, 261)], "#8d8468", .25, .5) for i in range(7)]
    a.tube(st, [1.7, 2.0, 2.3, 2.5, 2.7], PERN, .6, step=3); a.path(P(bez((12.8, 10), (13, 3), (20, 1), (26.5, 6), (27, 10), (26.6, 14), (24, 15), (20, 15), (17.4, 17), (16, 24), (14.6, 24), (13, 18), (12.8, 10))), a.lin(12, 2, 28, 18, [(0, "#b9603a"), (.4, "#7a3316"), (1, "#2a0c05")])); a.path(P([(19.6, 10.4), (26.8, 10.4), (26.6, 13.6), (19.6, 13.6)]), "#f4efe2")
    a.tube([(12.9, 214), (13.4, 240)], 3.1, SILV, step=4); [a.line([(10.1, 214 + i * 1.3), (16.3, 214.4 + i * 1.3)], "#333a42", .35, .7) for i in range(20)]; a.tube([(13.4, 240), (13.6, 252)], 3.5, Coat("#2c1a14", "#0a0504", .1, .4), step=4)
    fr = P(bez((15.4, 250), (17, 246), (24, 247), (27.6, 249), (28.6, 256), (28.4, 270), (28, 281), (22, 282), (18, 282), (15.6, 282), (15.8, 270), (15.4, 260), (15.4, 250))); a.path(fr, a.lin(15, 250, 29, 280, [(0, "#3c3b42"), (.4, "#17161a"), (1, "#060607")])); a.path(fr, stroke="#fff", stroke_width=.5, opacity=.3); a.ell(21.6, 265, 3.5, 3.5, "#c9ced4"); a.pearl(21.6, 265, 2.4); a.path(P([(19, 247), (27.6, 247.5), (27.8, 252), (19, 251.5)]), a.lin(0, 247, 0, 252, [(0, "#fff"), (.5, "#9aa2ab"), (1, "#eef1f4")])); a.tube([(13.7, 283), (13.8, 295)], [3.4, 3.6, 3.4, 2.6], SILV, step=2); a.tube([(13.7, 287), (13.8, 290)], 3.3, EBON, step=2)


def mute_(a, pts, rad, m, base=None):  # 140 x 120, opening into the bell towards the left
    a.tube(pts, rad, m, .5, step=1.6)


def straight(a): M = Metal("#101214", "#34383d", "#6d737a", "#a3a9af", "#cdd2d6", "#eceef0", "#ffffff", "#ffffff", rough=.3, gain=.6); a.tube([(16, 60), (104, 60)], lambda t: 12 + 26 * np.asarray(t) ** 1.1, M, .5, step=1.6); [a.tube([(30 , 60 + s * 13), (56, 60 + s * 20)], 2.6, Coat("#b98a55", "#5d3d1c", .1, .4), step=3) for s in (-1, 1)]; a.mouth(104, 60, (1, 0), 38.4, .22, Coat("#b3261e", "#3c0805", .4), throat=.7)
def cup(a): M = Metal("#101214", "#34383d", "#6d737a", "#a3a9af", "#cdd2d6", "#eceef0", "#ffffff", "#ffffff", rough=.3, gain=.6); a.tube([(10, 60), (70, 60)], [11, 22], M, .5, step=1.6); a.tube([(66, 60), (98, 60)], lambda t: 22 + 27 * np.sin(np.asarray(t) * 1.45), M, .5, step=1.2); a.mouth(98, 60, (1, 0), 48.6, .2, LACQ, throat=.35)
def harmon(a): M = SILV; a.tube([(12, 60), (40, 60)], [12, 15], M, .5); a.tube([(28, 60), (40, 60)], 15.6, Coat("#b98a55", "#5d3d1c", .1, .4), step=3); a.tube([(40, 60), (92, 60)], lambda t: 15 + 21 * np.sin(np.pi * (.06 + .74 * np.asarray(t))) ** .8, M, .5, step=1.2); a.tube([(90, 60), (122, 60)], [4.5, 4.5, 5, 8, 13], M, .5, step=1); a.mouth(122, 60, (1, 0), 13, .24, M, throat=.3)
def plectrum(a): d = P(bez((30, 6), (44, 4), (56, 12), (56, 22), (56, 34), (40, 60), (30, 66), (20, 60), (4, 34), (4, 22), (4, 12), (16, 4), (30, 6))); a.path(d, "#000", opacity=.5, filter=a.blur(3), transform="translate(3 5)"); a.path(d, a.rad(22, 18, 54, [(0, "#d9662c"), (.5, "#8a2610"), (1, "#2c0804")])); a.group('clip-path="%s"' % a.clip(d)); a.add('<rect width="60" height="70" filter="%s" opacity=".8"/>' % a.grain("burl")); a.end(); a.path(d, stroke="#ffd9a8", stroke_width=1.1, opacity=.55); a.path(P(bez((10, 20), (14, 10), (30, 9), (44, 12), (34, 14), (18, 16), (10, 20))), "#fff", opacity=.5, filter=a.blur(1.2))
def sordino(a): d = P(rounded([(20, 8), (8, 8), (8, 112), (32, 112), (32, 8), (20, 8)], 7)); a.path(d, "#000", opacity=.6, filter=a.blur(3), transform="translate(2 5)"); a.path(d, a.lin(8, 0, 32, 0, [(0, "#4a4950"), (.25, "#232227"), (.6, "#0d0d0f"), (1, "#2e2d33")])); a.path(d, stroke="#fff", stroke_width=.8, opacity=.3); [a.path(P([(12, y), (28, y), (28, y + 5), (12, y + 5)]), "#000", opacity=.7) for y in (30, 58, 86)]
def beater(a): a.tube([(14, 150), (14, 34)], 2.4, Coat("#d9a860", "#6a4218", .3), .5, step=8); a.ell(14, 22, 11, 15, a.rad(10, 16, 18, [(0, "#fff8ec"), (.6, "#e4d8c0"), (1, "#8b7d62")]))
BOX = dict(bow="0 0 40 300", straight="0 0 150 120", cup="0 0 150 120", harmon="0 0 150 120", plectrum="0 0 64 74", sordino="0 0 40 120", beater="0 0 28 156")
def build(out):
    for k, b in BOX.items(): a = Art(); globals()[k](a); a.save(f"{out}/{k}.svg", b)

"""A perspective camera for boxes and curved cases: pianos need real geometry."""
from studio import *


class Cam:
    def __init__(s, a, yaw, pitch, scale, cx, cy, at, dist=900):
        y, p = math.radians(yaw), math.radians(pitch); s.a, s.k, s.cx, s.cy, s.at, s.D = a, scale, cx, cy, np.array(at, float), dist
        r = np.array([math.cos(y), 0, math.sin(y)]); back = np.array([math.sin(y), 0, -math.cos(y)]); s.M = np.array([r, np.array([0, math.cos(p), 0]) - back * math.sin(p), np.array([0, math.sin(p), 0]) + back * math.cos(p)])
    def cam(s, P3): return (np.atleast_2d(np.array(P3, float)) - s.at) @ s.M.T
    def __call__(s, P3): c = s.cam(P3); w = s.D / (s.D - c[:, 2]); return [(s.cx + s.k * u * q, s.cy - s.k * v * q) for (u, v, _), q in zip(c, w)]
    def light(s, mat, n, P3):
        """Colour of a point with world normal n: the room seen in the mirror of the surface."""
        c = s.cam(P3); v = c - np.array([0, 0, s.D]); v = v / np.linalg.norm(v, axis=1, keepdims=True); m = s.M @ np.array(n, float); m = m / np.linalg.norm(m); m = m if (v @ m).mean() < 0 else -m; r = v - 2 * (v @ m)[:, None] * m; R = room(r)
        if isinstance(mat, Metal): return mat.ramp(R * .9 + .04)
        l = np.array([-.42, .72, .55]); l = l / np.linalg.norm(l); d = max(m @ l, 0) * .85 + mat.amb; F = .22 + .78 * (1 + (v @ m)) ** 4; return mat.d + (mat.b - mat.d) * min(d, 1.1) + (255 * mat.g * F * np.clip(R - .08, 0, 1))[:, None]
    def face(s, P3, mat, n=None, edge=.18, draw=True, dark=0.0):
        p = np.array(P3, float); q = s(p)
        if n is None: n = np.cross(p[1] - p[0], p[2] - p[0])
        i = max(range(len(q)), key=lambda k: math.hypot(*np.subtract(q[k], q[0]))); j = max(range(len(q)), key=lambda k: math.hypot(*np.subtract(q[k], q[i]))); t = np.linspace(0, 1, 9); c = s.light(mat, n, p[i] + (p[j] - p[i]) * t[:, None]); c = [mix(v, "#000000", dark) for v in c]
        if not draw: return q, list(zip(t, c))
        s.a.path(P(q), s.a.lin(*q[i], *q[j], s.a.thin(t, np.array(c), 2)))
        s.finish(q, mat, n, edge); return q
    def finish(s, q, mat, n, edge):
        """What turns a shaded polygon into a surface: grain, a reflected window, light on the bevels."""
        a, X, Y = s.a, [p[0] for p in q], [p[1] for p in q]; w, h = max(X) - min(X), max(Y) - min(Y)
        if isinstance(mat, Coat) and w * h > 500 and min(w, h) > 7:
            a.group('clip-path="%s"' % a.clip(P(q)))
            if getattr(mat, "grain", None):
                e = max(((np.subtract(q[(i + 1) % len(q)], q[i])) for i in range(len(q))), key=lambda v: np.hypot(*v)); t = math.degrees(math.atan2(e[1], e[0])); t = (t + 90) % 180 - 90; m = math.hypot(w, h) + 6; cx, cy = (min(X) + max(X)) / 2, (min(Y) + max(Y)) / 2
                a.add('<g transform="rotate(%s %s %s)"><rect x="%s" y="%s" width="%s" height="%s" filter="%s" opacity="%s"/></g>' % (*map(f, (t, cx, cy, cx - m / 2, cy - m / 2, m, m)), a.grain(mat.grain), f(getattr(mat, "grainop", .5))))
            g = mat.g; up = n is not None and n[1] > .6
            if g > .12:
                x0, y0 = min(X), min(Y); bd = [(x0 + w * .08, y0 - 4), (x0 + w * .30, y0 - 4), (x0 + w * .30 - h * .5, y0 + h + 4), (x0 + w * .08 - h * .5, y0 + h + 4)]; bd2 = [(x0 + w * .36, y0 - 4), (x0 + w * .41, y0 - 4), (x0 + w * .41 - h * .5, y0 + h + 4), (x0 + w * .36 - h * .5, y0 + h + 4)]; o = min(.26, .34 * g) * (1.25 if up else 1)
                a.path(P(bd) + P(bd2), a.lina(0, y0, 0, y0 + h, [(0, "#eaf2ff", o), (.55, "#eaf2ff", o * .45), (1, "#eaf2ff", o * .05)]), filter=a.blur(1.6))
                a.path(P(q), a.lina(x0, y0, x0 + w * .3, y0 + h, [(0, "#fff", .09), (.5, "#000", 0), (1, "#000", .30)]))
            a.end()
        if edge:
            a.path(P(q), stroke="#000", stroke_width=.8, opacity=.35); k = len(q); cy = sum(Y) / k
            for i in range(k):
                p0, p1 = q[i], q[(i + 1) % k]
                if (p0[1] + p1[1]) / 2 <= cy and abs(p0[0] - p1[0]) > 1.4 * abs(p0[1] - p1[1]): a.line([(p0[0], p0[1] + .5), (p1[0], p1[1] + .5)], "#fff", .8, min(.42, edge * 1.3))
    def box(s, x0, x1, y0, y1, z0, z1, mat, edge=.18, sides="fr t", dark=0):
        if "l" in sides: s.face([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], mat, (-1, 0, 0), edge, dark=dark)
        if "r" in sides: s.face([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], mat, (1, 0, 0), edge, dark=dark)
        if "f" in sides: s.face([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], mat, (0, 0, -1), edge, dark=dark)
        if "t" in sides: s.face([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], mat, (0, 1, 0), edge, dark=dark)
    def wall(s, plan, y0, y1, mat, closed=False):
        """A vertical skin along a plan curve (x, z), lit strip by strip."""
        for (xa, za), (xb, zb) in zip(plan, plan[1:]):
            n = np.array([zb - za, 0, -(xb - xa)], float); c = s.cam([((xa + xb) / 2, (y0 + y1) / 2, (za + zb) / 2)])[0]; v = c - np.array([0, 0, s.D])
            if (s.M @ n) @ v > 0: continue
            ex = .004; p = [(xa, y0, za), (xb + (xb - xa) * ex, y0, zb + (zb - za) * ex), (xb, y1, zb), (xa, y1, za)]; q = s(p); t = np.linspace(0, 1, 7); m = [( (xa + xb) / 2, y0 + (y1 - y0) * u, (za + zb) / 2) for u in t]; s.a.path(P(q), s.a.lin(*s([m[0]])[0], *s([m[-1]])[0], s.a.thin(t, s.light(mat, n, m), 2)), stroke=hexc(s.light(mat, n, [m[3]])[0]), stroke_width=.5)

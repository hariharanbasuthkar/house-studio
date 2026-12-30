"""Shared plan geometry. Plain Python, used by both make.py and Blender. Units are metres; x is right and y is up on the drawing."""
import json, math, os

SLAB = .25


def load(project):
    with open(os.path.join(project, 'house.json'), encoding='utf-8') as f:
        h = json.load(f)
    z = 0
    for l in h['levels']:
        l.setdefault('height', 2.9)
        l.setdefault('slab', SLAB)
        l['z'] = round(z, 4)
        z += l['height'] + l['slab']
        for k in ('rooms', 'walls', 'openings', 'items', 'guards'):
            l.setdefault(k, [])
        for i, w in enumerate(l['walls']):
            w.setdefault('id', f'w{i + 1}')
            w.setdefault('t', .2)
    h.setdefault('stairs', [])
    for s in h['stairs']:
        s.setdefault('width', 1.0)
    return h


def dist(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def area(p):
    return abs(sum(p[i][0] * p[i - 1][1] - p[i - 1][0] * p[i][1] for i in range(len(p)))) / 2


def centroid(p):
    s = sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))
    f = [(p[i - 1], p[i], p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1]) for i in range(len(p))]
    return [sum((a[k] + b[k]) * c for a, b, c in f) / (3 * s) for k in (0, 1)]


def inside(p, poly):
    x, y = p[:2]
    r = False
    for i in range(len(poly)):
        (a, b), (c, d) = poly[i - 1], poly[i]
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            r = not r
    return r


def near(p, a, b):
    """distance along a-b and distance away from it"""
    n = dist(a, b) or 1e-9
    t = ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / n
    c = max(0, min(n, t))
    q = (a[0] + (b[0] - a[0]) * c / n, a[1] + (b[1] - a[1]) * c / n)
    return t, dist(p, q)


def corridor(pts, w):
    """box round a run of right-angled centre-line points; it is not lengthened past the first and last point"""
    X, Y = [], []
    n = len(pts)
    for i, p in enumerate(pts):
        d = [(pts[j + 1][0] - pts[j][0], pts[j + 1][1] - pts[j][1]) for j in (i - 1, i) if 0 <= j < n - 1]
        ex = w / 2 if any(abs(a) < abs(b) for a, b in d) else 0
        ey = w / 2 if any(abs(a) >= abs(b) for a, b in d) else 0
        X += [p[0] - ex, p[0] + ex]
        Y += [p[1] - ey, p[1] + ey]
    return [min(X), min(Y), max(X), max(Y)]


def void(h, s):
    """hole a staircase needs in the floor above: wherever head height would drop below 2.1 m"""
    if s.get('void'):
        return s['void']
    up = next(l for l in h['levels'] if l['id'] == s['to'])
    low = next((l for l in h['levels'] if l['id'] == s['from']))
    lim = up['z'] - low['slab'] - 2.1
    L = s['line']
    out = []
    for i, p in enumerate(L):
        if i:
            q = L[i - 1]
            if q[2] < lim < p[2]:
                t = (lim - q[2]) / (p[2] - q[2])
                out.append([q[0] + (p[0] - q[0]) * t, q[1] + (p[1] - q[1]) * t])
        if p[2] >= lim:
            out.append(p[:2])
    return corridor(out, s['width'])


def cut(polys, box):
    """polygons minus an upright rectangle"""
    x0, y0, x1, y1 = box

    def half(p, k, v, keep_low):
        out = []
        ok = (lambda q: q[k] <= v + 1e-9) if keep_low else (lambda q: q[k] >= v - 1e-9)
        for i in range(len(p)):
            a, b = p[i - 1], p[i]
            if ok(a) != ok(b):
                t = (v - a[k]) / (b[k] - a[k])
                out.append([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t])
            if ok(b):
                out.append(list(b))
        return out
    R = []
    for p in polys:
        mid = half(half(p, 0, x0, False), 0, x1, True)
        for q in (half(p, 0, x0, True), half(p, 0, x1, False),
                  half(mid, 1, y0, True) if mid else [], half(mid, 1, y1, False) if mid else []):
            c = []
            for v in q:
                if not c or dist(v, c[-1]) > 1e-6:
                    c.append(v)
            if len(c) > 1 and dist(c[0], c[-1]) < 1e-6:
                c.pop()
            if len(c) > 2 and area(c) > 1e-4:
                R.append(c)
    return R


def opening(l, o):
    """fill in an opening's defaults and return it with its wall"""
    w = next(w for w in l['walls'] if w['id'] == o['wall'])
    t = o.setdefault('type', 'door')
    o.setdefault('width', {'door': .9, 'opening': 1.2, 'window': 1.5, 'slider': 2.4}[t])
    o.setdefault('sill', .9 if t == 'window' else 0)
    o.setdefault('head', 2.1)  # one line for the tops of doors and glass
    return w


# usual footprint of each piece: width, depth, height
SIZES = dict(sofa=(2.2, .92, .8), armchair=(.85, .85, .78), coffee_table=(1.1, .6, .36), side_table=(.45, .45, .5), rug=(2.6, 1.8, .012),
             tv_unit=(1.9, .4, .45), dining_table=(1.8, .9, .75), round_table=(1.2, 1.2, .75), chair=(.48, .52, .82), stool=(.4, .4, .68), bench=(1.3, .4, .45),
             bed=(1.7, 2.1, 1.05), bedside=(.5, .42, .5), wardrobe=(1.8, .6, 2.3), desk=(1.4, .65, .75), bookshelf=(1.0, .32, 2.0), console=(1.2, .35, .8),
             kitchen=(3.0, .62, 2.3), island=(2.0, .9, .9), fridge=(.75, .7, 1.85), vanity=(.9, .48, .85), wc=(.38, .66, .8), shower=(.9, .9, 2.1), bath=(1.7, .75, .56),
             plant=(.6, .6, 1.4), pendant=(.45, .45, .3), floor_lamp=(.4, .4, 1.55), picture=(.9, .04, .65), mirror=(.7, .04, 1.0), curtain=(1.8, .12, 2.5),
             block=(1, 1, 1), office_chair=(.62, .62, 1.0), planter=(1.0, .3, .9),
             cloud_pendant=(1.0, 1.0, .7), linear_pendant=(1.5, .05, .06), tube_pendant=(.05, .05, .6), ceiling_light=(.5, .5, .09))
HUNG = {'cloud_pendant', 'linear_pendant', 'tube_pendant', 'ceiling_light', 'pendant', 'picture', 'mirror', 'curtain', 'rug'}  # never in the way


def footprint(i):
    w, d = (i.get('size') or SIZES[i['type']])[:2]
    a = math.radians(i.get('rot', 0))
    return [[i['at'][0] + x * math.cos(a) - y * math.sin(a), i['at'][1] + x * math.sin(a) + y * math.cos(a)]
            for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]

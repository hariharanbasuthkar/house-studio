"""Detailed upholstery, office chairs, lights, everyday things and scanned plants. Runs inside house.py, so it uses its helpers"""
from mathutils import noise as NZ
VEG = []


def ring(u, v, hx, hy, R):
    """a point on a square, moved to a rectangle with round corners; every inner ring keeps the same shape"""
    rho = max(abs(u), abs(v), 1e-6)
    x, y, r = u * hx, v * hy, R * rho
    cx, cy = max(-(hx * rho - r), min(hx * rho - r, x)), max(-(hy * rho - r), min(hy * rho - r, y))
    dx, dy = x - cx, y - cy
    m, n = max(abs(dx), abs(dy)), math.hypot(dx, dy)
    return (cx + dx / n * m, cy + dy / n * m) if n > 1e-9 else (x, y)


def pad(k, size, M, mat, R=.06, n=8, e=.4, crown=.01, wr=.003, bend=None, pipe=.0035, cuts=20, seed=0, under=1.0):
    """a stitched cushion: two panels meeting at a seam, with soft wrinkles. The piping is part of the panels, so it takes their light"""
    w, d, t = size
    hx, hy = w / 2, d / 2
    fine_ = cuts >= 18

    def steps(h):  # points along one side: a few on the straight, then evenly round the corner, then the seam
        flat, c = max(0, h - R) / h, 5 if fine_ else 3
        q = [flat * i / (4 if fine_ else 2) for i in range(1, 5 if fine_ else 3)] if flat > .02 else []
        q += [flat + (1 - flat) * math.tan(math.pi / 4 * i / c) for i in range(1, c)] + [1 - (1 - flat) * .11, 1 - (1 - flat) * .03]
        q = [(v, 0) for v in q] + ([(.9994, 1), (.9996, 2), (.9998, 3), (1, 4)] if pipe else [(1, 0)])
        return [(-v, e) for v, e in q[::-1]] + [(0, 0)] + q
    U_, V_ = steps(hx), steps(hy)
    N, N2 = len(U_) - 1, len(V_) - 1
    bend = bend or (lambda q: q)

    def at(i, j, s):
        (u, a_), (v, b_) = U_[i], V_[j]
        rank, rho = max(a_, b_), max(abs(u), abs(v))
        if rank:
            o = pipe * (0, -.35, .5, 1.15, 1.35)[rank]
            x, y = ring(u / rho, v / rho, hx + o, hy + o, R + o)
            z = pipe * (0, 1.25, 1.2, .7, 0)[rank]
        else:
            x, y = ring(u, v, hx, hy, R)
            z = t / 2 * max(0, 1 - rho ** n) ** e + crown * (1 - u * u) * (1 - v * v)
            a = math.atan2(y, x)
            big = NZ.noise(Vector((x * 5 + seed * 3.1, y * 5 - seed, s * 4)))
            thin = NZ.noise(Vector((math.cos(a) * 9 + seed, math.sin(a) * 9, rho * 1.5 + s * 5)))
            z += wr * (big * (1 - rho ** 6) + 1.3 * thin * rho ** 3 * (1 - rho ** 10))
        return Vector((x, y, s * z * (1 if s > 0 else under)))
    P_ = {s: [[at(i, j, s) for i in range(N + 1)] for j in range(N2 + 1)] for s in (1, -1)}
    h_, w_, fx, fy = N2 // 2, N // 2, [0], [0]  # lay each panel out flat at its true size, sides included
    for i in range(N):
        fx.append(fx[-1] + (P_[1][h_][i + 1] - P_[1][h_][i]).length)
    for j in range(N2):
        fy.append(fy[-1] + (P_[1][j + 1][w_] - P_[1][j][w_]).length)
    bm = bmesh.new()
    top = [[bm.verts.new(M @ bend(P_[1][j][i])) for i in range(N + 1)] for j in range(N2 + 1)]
    bot = [[top[j][i] if i in (0, N) or j in (0, N2) else bm.verts.new(M @ bend(P_[-1][j][i])) for i in range(N + 1)] for j in range(N2 + 1)]
    uv, own = bm.loops.layers.uv.new('puv'), bm.faces.layers.int.new('own')
    for j in range(N2):
        for i in range(N):
            for g_, c, off in ((top, ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)), 0), (bot, ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)), fx[-1] + 1)):
                q = bm.faces.new([g_[a][b] for a, b in c])
                q[own] = 1
                for l, (a, b) in zip(q.loops, c):
                    l[uv].uv = (off + (fx[b] if not off else fx[-1] - fx[b]), fy[a])
    put(bm, mat, k.g, k.M, True)


def tube(k, pts, r, mat, loop=False, n=10):
    """a bent bar through the points; r may be one radius or one for each point"""
    pts = [Vector(p) for p in pts]
    m = len(pts)
    rr = r if isinstance(r, (list, tuple)) else [r] * m
    bm, rings, up = bmesh.new(), [], Vector((.13, .21, .97))
    for i, p in enumerate(pts):
        d = (pts[(i + 1) % m] - pts[i - 1]) if loop else pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]
        d.normalize()
        a = d.cross(up)
        a = a.normalized() if a.length > .05 else d.cross(Vector((1, 0, 0))).normalized()
        up = a.cross(d)
        rings.append([bm.verts.new(p + (a * math.cos(6.28319 * j / n) + up * math.sin(6.28319 * j / n)) * rr[i]) for j in range(n)])
    for i in range(m if loop else m - 1):
        A_, B_ = rings[i], rings[(i + 1) % m]
        for j in range(n):
            bm.faces.new((A_[j], A_[(j + 1) % n], B_[(j + 1) % n], B_[j]))
    if not loop:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    put(bm, mat, k.g, k.M, True)


def curve(P_, k=6):
    P_ = [Vector(p) for p in P_]
    out = []
    for i in range(len(P_) - 1):
        a, b, c, d = P_[max(0, i - 1)], P_[i], P_[i + 1], P_[min(len(P_) - 1, i + 2)]
        out += [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for t in (j / k for j in range(k))]
    return out + [P_[-1]]


T_, R_X = Matrix.Translation, lambda a: Matrix.Rotation(math.radians(a), 4, 'X')


def fine_chair(i, k, F):
    s = COUNT % 17
    for j in range(5):  # five-star base with twin wheels
        q = j * 1.25664 + .3
        c, z = Vector((math.cos(q), math.sin(q), 0)), Vector((-math.sin(q), math.cos(q), 0))
        tube(k, curve([c * .03 + Vector((0, 0, .105)), c * .14 + Vector((0, 0, .094)), c * .285 + Vector((0, 0, .068))], 4), [.021, .02, .019, .018, .017, .016, .015, .014, .013], 'metal', n=8)
        p = c * .285
        k.rod(p + Vector((0, 0, .045)), p + Vector((0, 0, .075)), .009, 'black', n=8)
        for e in (-1, 1):
            k.rod(p + z * e * .006 + Vector((0, 0, .028)), p + z * e * .023 + Vector((0, 0, .028)), .028, 'black', .026, 14)
    k.rod((0, 0, .075), (0, 0, .125), .034, 'metal', .03, 16)
    k.rod((0, 0, .12), (0, 0, .29), .026, 'black', n=16)
    k.rod((0, 0, .28), (0, 0, .4), .014, 'metal', n=12)
    k.box((-.09, -.12, .385), (.09, .13, .42), 'black', .01)
    k.rod((.08, -.02, .4), (.25, -.03, .395), .005, 'black', n=6)
    fall = lambda q: Vector((q.x, q.y, q.z - max(0, -.1 - q.y) ** 2 * 1.5 + abs(q.x) ** 3 * .5))
    pad(k, (.5, .49, .03), T_((0, -.015, .428)), 'black', .1, 6, .5, 0, 0, fall, 0, 14)
    pad(k, (.5, .49, .075), T_((0, -.015, .466)), F, .09, 7, .42, .014, .004, fall, .004, 18, s)
    lum = lambda q: Vector((q.x, q.y, q.z + 1.0 * q.x * q.x - .55 * (q.y + .06) ** 2))
    B_ = T_((0, .245, .79)) @ R_X(82)
    pad(k, (.455, .45, .022), B_ @ T_((0, 0, -.03)), 'black', .075, 6, .5, 0, 0, lum, 0, 16)
    pad(k, (.45, .445, .05), B_, F, .07, 7, .42, .008, .004, lum, .0032, 18, s + 5)
    tube(k, curve([(0, .1, .402), (0, .22, .41), (0, .295, .5), (0, .298, .66), (0, .29, .78)], 5), .015, 'metal', n=10)
    if i.get('arms', True):
        for x in (-1, 1):
            tube(k, curve([(x * .13, .03, .412), (x * .25, .03, .415), (x * .292, .03, .47), (x * .295, .02, .645)], 5), .011, 'metal', n=10)
            pad(k, (.075, .26, .028), T_((x * .295, -.01, .662)), 'black', .035, 5, .5, 0, 0, None, 0, 12)


def fine_sofa(i, k, w, d, h, F, single):
    X, Y, s = w / 2, d / 2, COUNT % 13
    n = 1 if single else max(2, round((w - .3) / .75))
    a = .15
    k.box((-X + .05, -Y + .05, .1), (X - .05, Y - .05, .16), 'darkwood', .004)
    for x in (-1, 1):
        for y in (-1, 1):
            k.rod((x * (X - .1), y * (Y - .1), 0), (x * (X - .1), y * (Y - .1), .11), .014, 'darkwood', .02, 14)
        pad(k, (.46, d - .01, a), T_((x * (X - a / 2), 0, .37)) @ Matrix.Rotation(math.radians(90 * x), 4, 'Y'), F, .07, 9, .36, .006, .006, None, .0045, 18, s + x)
    pad(k, (w - 2 * a + .03, d - .06, .15), T_((0, -.01, .215)), F, .04, 14, .34, .002, .004, None, .0045, 18, s + 2)
    pad(k, (w - 2 * a + .02, h - .16, .15), T_((0, Y - .09, .16 + (h - .16) / 2)) @ R_X(86), F, .06, 10, .36, .004, .005, None, .0045, 18, s + 3)
    c = (w - 2 * a) / n
    for j in range(n):
        x = -X + a + (j + .5) * c
        pad(k, (c - .008, d - .19, .17), T_((x, -.085, .37)), F, .055, 9, .36, .024, .007, None, .0045, 22, s + 7 + j)
        pad(k, (c - .03, .4, .15), T_((x, Y - .235, .625)) @ R_X(76), F, .07, 5, .42, .025, .01, None, .0045, 20, s + 20 + j)
    if not single:
        pad(k, (.44, .44, .13), T_((-X + a + .23, Y - .4, .645)) @ R_X(66) @ Matrix.Rotation(.12, 4, 'Z'), 'accent', .03, 2.4, .62, .018, .008, None, .003, 20, s + 40)


def scan(name, parts, M, tone=1):
    """a scanned plant: it keeps its own photographs, and the page gets the light on it separately"""
    f = os.path.join(LIB, 'plant.blend')
    for p in parts:
        o = bpy.data.objects.get('src_' + p)
        if not o:
            with bpy.data.libraries.load(f) as (a, b):
                b.objects = [p]
            o = b.objects[0]
            o.name = 'src_' + p
            o.data.transform(o.matrix_basis)  # not linked yet, so its world matrix is still empty
        q = bpy.data.objects.new('veg', o.data if DO != 'bake' or tone == 0 else o.data.copy())
        q.matrix_world = M
        q['g'], q['src'] = 'veg', p
        S.collection.objects.link(q)
        if tone:
            VEG.append(q)


def fine_plant(i, k, X, h):
    pz = .34
    k.turn([(X * .34, 0), (X * .40, .02), (X * .5, pz - .02), (X * .5, pz), (X * .46, pz), (X * .45, pz - .12)], 'pot', n=48)
    k.turn([(.01, pz - .05), (X * .46, pz - .055), (X * .46, pz - .06)], 'soil', n=24)
    big = h > 1.7
    who, c, t = ('d', (4.06, .09), 1.89) if big else ('c', (2.06, .1), 1.14)
    z = (h - pz) / t
    M = k.M @ T_((0, 0, pz - .06)) @ Matrix.Rotation(i['at'][0] * 7, 4, 'Z') @ Matrix.Scale(min(z, 1.05), 4) @ T_((-c[0], -c[1], 0))
    scan('pachira_aquatica_01', [f'pachira_aquatica_01_leaves_{who}', f'pachira_aquatica_01_bark_{who}'], M)


def fine_planter(i, k, X, Y, h, W):
    k.box((-X, -Y, 0), (X, Y, h * .6), W, .008)
    k.box((-X + .02, -Y + .02, h * .6 - .004), (X - .02, Y - .02, h * .6 + .004), 'soil', 0)
    n = max(2, round(2 * X / .27))
    for j in range(n):
        q = i['at'][1] * 3 + j * 2.4
        M = k.M @ T_((-X + 2 * X * (j + .5) / n, (j % 2 - .5) * .05, h * .6 - .1)) @ Matrix.Rotation(q, 4, 'Z') @ Matrix.Scale(.72 + .1 * math.sin(q * 5), 4) @ T_((-.05, .08, 0))
        scan('pachira_aquatica_01', ['pachira_aquatica_01_leaves_b', 'pachira_aquatica_01_bark_b'], M)


# ---------------------------------------------------------------- lights, close up
def lathe(k, prof, mat, at=(0, 0, 0), n=40, loop=False):
    """a turned shape with open ends, or a closed ring when loop is set"""
    bm = bmesh.new()
    R_ = [[bm.verts.new((at[0] + r * math.cos(6.2831853 * j / n), at[1] + r * math.sin(6.2831853 * j / n), at[2] + z)) for j in range(n)] for r, z in prof]
    for i in range(len(R_) if loop else len(R_) - 1):
        a, b = R_[i], R_[(i + 1) % len(R_)]
        for j in range(n):
            bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return put(bm, mat, k.g, k.M, True)


def pebble(k, M, a, b, t, seed, rim='brass', band=None):
    """one paper shade of the cloud: two shallow domes on an uneven oval, a thin metal rim, sometimes a metal band across"""
    n, rows = 72, 13
    out = lambda q: 1 + .045 * math.cos(2 * q + seed) + .03 * math.cos(3 * q + seed * 2.3)
    rr = [math.sin(math.pi / 2 * i / rows) for i in range(1, rows + 1)]

    def pt(r, q, s, up=0):
        c = max(0, 1 - r ** 2.3) ** .52
        crease = .0022 * NZ.noise(Vector((r * math.cos(q) * 6 + seed, r * math.sin(q) * 6, s * 3))) * (1 - r ** 8)  # paper is never quite flat
        o = out(q)
        return Vector((a * o * r * math.cos(q), b * o * r * math.sin(q), s * (t * c * (1.1 if s > 0 else .9) + crease + up)))
    bm = bmesh.new()
    uv, own = bm.loops.layers.uv.new('puv'), bm.faces.layers.int.new('own')
    W2 = Kit(k.M @ M, k.g)
    edge = [bm.verts.new(pt(1, 6.2831853 * j / n, 1)) for j in range(n)]
    for s in (1, -1):
        arc, d = [0], 0
        for i, r in enumerate(rr):
            d += (pt(r, 0, s) - pt(rr[i - 1] if i else 0, 0, s)).length
            arc.append(d)
        rings = [[bm.verts.new(pt(r, 6.2831853 * j / n, s)) for j in range(n)] for r in rr[:-1]] + [edge]
        mid = bm.verts.new(pt(0, 0, s))
        where = lambda i, j: (3 * (s < 0) + s * arc[i + 1] * math.cos(6.2831853 * j / n), arc[i + 1] * b / a * math.sin(6.2831853 * j / n))
        for j in range(n):
            e = (j + 1) % n
            for vs, ps in [((mid, rings[0][j], rings[0][e]), ((3 * (s < 0), 0), where(0, j), where(0, e)))] + [((rings[i][j], rings[i + 1][j], rings[i + 1][e], rings[i][e]), (where(i, j), where(i + 1, j), where(i + 1, e), where(i, e))) for i in range(rows - 1)]:
                f = bm.faces.new(vs if s > 0 else vs[::-1])
                f[own] = 1
                for l, p in zip(f.loops, ps if s > 0 else ps[::-1]):
                    l[uv].uv = p
    put(bm, 'paper', W2.g, W2.M, True)
    tube(W2, [pt(1.004, 6.2831853 * j / n, 1) for j in range(n)], .0042, rim, True, 8)
    for j in range(8):  # fine wire ribs under the paper
        q = 6.2831853 * (j + .5) / 8
        for s in (1, -1):
            tube(W2, [pt(r, q, s, .0002) for r in [i / 14 for i in range(1, 15)]], .0011, 'paperrib', n=5)
    if band is not None:  # a flat metal strap over the shade
        for s in (1, -1):
            bm = bmesh.new()
            L_ = []
            for i in range(25):
                y = -1 + 2 * i / 24
                r, q = math.hypot(band * math.sqrt(max(0, 1 - y * y * .999)), y), math.atan2(y, band * math.sqrt(max(0, 1 - y * y * .999)))
                L_.append([bm.verts.new(pt(min(1, r), q, s, .0035) + Vector((e * .017, 0, 0))) for e in (-1, 1)])
            for x_, y_ in zip(L_, L_[1:]):
                bm.faces.new((x_[0], x_[1], y_[1], y_[0]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            put(bm, rim, W2.g, W2.M, True)
    return W2, pt


def canopy(k, x, y, top, r=.05, h=.022, mat='metal'):
    lathe(k, [(.004, -h), (r * .72, -h), (r * .93, -h * .8), (r, -h * .5), (r, 0)], mat, (x, y, top))
    lathe(k, [(.0025, -h - .016), (.006, -h - .014), (.0075, -h)], 'steel', (x, y, top), 16)


def grip(k, x, y, z):
    """cable gripper: a small turned nut with a collar"""
    lathe(k, [(.0018, .03), (.0042, .028), (.0048, .018), (.0075, .016), (.0075, .004), (.0095, .003), (.0095, 0)], 'steel', (x, y, z), 18)


def cloud(k, x, y, z, top, f=.9):
    """a chandelier of six paper shades leaning over each other"""
    P_ = [((0, .12, .23), .43, .40, .165, 0, 0, 1.1, None), ((-.31, .02, .07), .50, .42, .125, 0, -5, 2.4, None), ((.38, .08, .11), .50, .41, .135, 4, -11, 3.7, None),
          ((.10, -.17, -.02), .57, .37, .105, -3, 12, 5.2, -.42), ((-.23, -.05, -.17), .37, .33, .085, 3, -11, .4, None), ((.02, .02, -.27), .33, .31, .115, 0, 2, 4.1, None)]
    for (a, b, c), ra, rb, t, tx, ty, seed, band in P_:
        M = Matrix.Translation((x + a * f, y + b * f, z + c * f)) @ Matrix.Rotation(math.radians(tx), 4, 'X') @ Matrix.Rotation(math.radians(ty), 4, 'Y')
        s, pt = pebble(k, M, ra * f, rb * f, t * f, seed, 'bronze', band)
        for q in (.5, 2.6, 4.7) if ra > .45 else (1.6,):  # each shade hangs on its own steel cables
            p = M @ pt(.62, q, 1)
            if p.z > z - .1:
                k.rod(p, (p.x, p.y, top), .0011, 'steel', n=6)
                grip(k, p.x, p.y, p.z - .002)
                lathe(k, [(.002, -.012), (.007, -.01), (.0085, 0)], 'steel', (p.x, p.y, top), 14)
    tube(k, curve([(x, y + .1 * f, z + .4 * f), (x + .004, y + .1 * f, (z + .4 * f + top) / 2), (x, y + .1 * f, top - .02)], 6), .0032, 'black', n=8)
    canopy(k, x, y + .1 * f, top, .085, .03, 'bronze')
    lamp(Vector((x, y, z - .56)), 30, .3)
    lamp(Vector((x, y + .1, top - .13)), 5, .1)


def bar(k, a, b, z, top):
    """linear pendant: rounded aluminium body, recessed opal lens, end caps, cable grips, ceiling plates and a power flex"""
    a, b = Vector((*a, z)), Vector((*b, z))
    L_ = (b - a).length
    q = Kit(k.M @ Matrix.Translation(a) @ Matrix.Rotation(math.atan2(b.y - a.y, b.x - a.x), 4, 'Z'), k.g)
    w, h, r = .024, .058, .006
    P_ = [(-w, 0), (-w, h - r)] + [(-w + r - r * math.cos(t), h - r + r * math.sin(t)) for t in (.4, .8, 1.2, 1.57)] + [(w - r + r * math.cos(t), h - r + r * math.sin(t)) for t in (1.57, 1.2, .8, .4)] + [(w, h - r), (w, 0), (w - .003, 0), (w - .003, .009), (-w + .003, .009), (-w + .003, 0)]
    bm = bmesh.new()
    E_ = [[bm.verts.new((x, p, c)) for p, c in P_] for x in (.004, L_ - .004)]
    for i in range(len(P_)):
        j = (i + 1) % len(P_)
        bm.faces.new((E_[0][i], E_[1][i], E_[1][j], E_[0][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    put(bm, 'black', q.g, q.M)
    bm = bmesh.new()  # the lens bulges very slightly
    C = [[bm.verts.new((x, -.0205 + .041 * i / 6, .0085 - .0055 * math.sin(math.pi * i / 6))) for i in range(7)] for x in (.006, L_ - .006)]
    for i in range(6):
        bm.faces.new((C[0][i], C[0][i + 1], C[1][i + 1], C[1][i]))
    put(bm, 'lamp', q.g, q.M, True)
    for x, s in ((0, 1), (L_, -1)):
        q.box((min(x, x + s * .005), -w - .0012, -.0012), (max(x, x + s * .005), w + .0012, h + .0012), 'black', .0012)
        for c in (.02, h - .014):
            q.rod((x, 0, c), (x - s * .0014, 0, c), .0028, 'steel', n=10)
    for f in (.07, .93):
        grip(q, L_ * f, 0, h)
        q.rod((L_ * f, 0, h + .02), (L_ * f, 0, top - z - .02), .0009, 'steel', n=6)
        canopy(q, L_ * f, 0, top - z, .024, .02, 'black')
    x = L_ * .07
    tube(q, curve([(x + .07, 0, h), (x + .068, .002, h + .05), (x + .03, .004, h + .16), (x + .006, .003, h + .3), (x + .004, .002, top - z - .02)], 6), .0026, 'black', n=8)


def disc(k, x, y, r, top):
    """surface light: thin body, stepped trim, slightly domed opal"""
    lathe(k, [(r * .93, -.085), (r * .985, -.088), (r, -.083), (r, -.03), (r * .985, -.022), (r * .95, -.02), (r * .95, 0)], 'black', (x, y, top), 72)
    lathe(k, [(r * .925, -.080), (r * .93, -.0865), (r * .945, -.0865)], 'bronze', (x, y, top), 72)
    lathe(k, [(max(.002, r * .925 * i / 10), -.080 - .010 * (1 - (i / 10) ** 2)) for i in range(11)], 'lamp', (x, y, top), 72)


def spot(k):
    """recessed spot seen from below: slim trim, dark baffle rings, lens"""
    lathe(k, [(.034, -.0015), (.037, -.0055), (.050, -.0062), (.0555, -.004), (.057, 0)], 'white', n=36)
    lathe(k, [(.027, -.0012), (.030, -.0026), (.0315, -.0012), (.0342, -.0022)], 'metal', n=36)
    lathe(k, [(.001, -.0036), (.014, -.0033), (.027, -.0012)], 'lamp', n=28)


def drop(k, x, y, z, top):
    """slim tube light: opal tube, turned collars, flex, ceiling plate"""
    lathe(k, [(.002, -.004), (.013, -.002), (.019, .006), (.02, .02), (.02, .42)], 'lamp', (x, y, z), 32)
    lathe(k, [(.0205, .405), (.0232, .407), (.0232, .418), (.0215, .42), (.0215, .424), (.0236, .426), (.0236, .585), (.021, .605), (.008, .615), (.006, .635), (.003, .64)], 'bronze', (x, y, z), 32)
    k.rod((x, y, z + .635), (x, y, top - .02), .0024, 'black', n=8)
    canopy(k, x, y, top, .045, .02, 'bronze')


def fine_lamp(k, X, h):
    lathe(k, [(.002, 0), (.145, 0), (.15, .004), (.15, .014), (.145, .019), (.03, .022), (.018, .028), (.0115, .045), (.0105, .06)], 'metal', n=56)
    k.rod((0, 0, .05), (0, 0, h - .2), .0095, 'metal', n=20)
    for z in (.62, h - .36):
        lathe(k, [(.0096, -.012), (.0125, -.009), (.0125, .009), (.0096, .012)], 'bronze', (0, 0, z), 20)
    a, b, z0, z1 = X * .95, X * .7, h - .3, h
    lathe(k, [(a, z0), (b, z1), (b - .0025, z1), (a - .0025, z0)], 'shade', n=64, loop=True)
    for r, z in ((a, z0 + .004), (b, z1 - .004)):  # stitched hems
        lathe(k, [(r + .0012, -.006), (r + .0022, 0), (r + .0012, .006), (r - .004, .006), (r - .004, -.006)], 'paperrib', (0, 0, z), 64, True)
    for j in range(3):  # the ring that carries the shade
        q = j * 2.0944
        k.rod((0, 0, h - .05), (math.cos(q) * (b + .008), math.sin(q) * (b + .008), h - .05), .0018, 'metal', n=6)
    lathe(k, [(.014, -.2), (.017, -.19), (.017, -.14), (.012, -.13)], 'metal', (0, 0, h), 20)
    lathe(k, [(.011, -.135), (.014, -.125), (.03, -.09), (.031, -.075), (.02, -.052), (.003, -.045)], 'lamp', (0, 0, h), 24)
    k.rod((.04, 0, h - .2), (.04, 0, h - .43), .0009, 'steel', n=5)
    lathe(k, [(.001, -.014), (.005, -.01), (.005, 0), (.001, .006)], 'bronze', (.04, 0, h - .435), 12)
    tube(k, curve([(0, .14, .008), (.03, .24, .004), (-.02, .33, .004), (0, .42, .004)], 6), .0032, 'black', n=8)
    lamp(k.M @ Vector((0, 0, h - .09)), 16, .03)


def wires(k, Y, h):
    """power and picture cables: a loop behind the screen, through a desk grommet, down to a floor box"""
    s = math.sin(COUNT * 1.7) * .03
    for x, r, e in ((.05, .0034, 0), (-.045, .0027, 1)):
        k.box((x - .014, Y - .176, h + .175 + e * .02), (x + .014, Y - .150, h + .19 + e * .02), 'black', .002)
        tube(k, curve([(x, Y - .163, h + .176 + e * .02), (x + .004, Y - .152, h + .11), (x + .02 - e * .01, Y - .112, h + .02), (x + .05 + e * .03, Y - .085 + s * .3, h + r + .001),
                       (.135 + e * .008, Y - .068, h + r + .003), (.15 + e * .006, Y - .06, h - .02), (.15 + e * .012, Y - .058, h - .12), (.12 + s - e * .03, Y - .05, h * .55),
                       (.13 + s * .5 + e * .02, Y - .055, .16), (.15 + e * .012, Y - .06, .02)], 5), r, 'black', n=8)
    lathe(k, [(.022, .0005), (.024, .003), (.033, .003), (.035, .0004)], 'black', (.15, Y - .06, h), 28)
    lathe(k, [(.001, .0008), (.022, .0008)], 'soil', (.15, Y - .06, h), 28)
    k.box((.09, Y - .1, .0), (.21, Y - .02, .008), 'steel', .002)
    k.box((.13, Y - .075, .006), (.175, Y - .045, .022), 'black', .004)
    for z in (.30, .5):  # cable ties
        lathe(k, [(.009, -.003), (.011, 0), (.009, .003)], 'black', (.123 + s * .8, Y - .053, z), 10)


# ---------------------------------------------------------------- things people leave behind
def quads(k, cubes, mat):
    """many small boxes as one piece"""
    bm = bmesh.new()
    for lo, hi in cubes:
        for v in bmesh.ops.create_cube(bm, size=1)['verts']:
            v.co = [lo[i] + (v.co[i] + .5) * (hi[i] - lo[i]) for i in range(3)]
    put(bm, mat, k.g, k.M)


def turned(k, x, y, z, a):
    return Kit(k.M @ T_((x, y, z)) @ Matrix.Rotation(a, 4, 'Z'), k.g)


def mug(k, x, y, z, a, mat):
    q = turned(k, x, y, z, a)
    lathe(q, [(.002, .003), (.027, .003), (.030, 0), (.033, .003), (.039, .02), (.0405, .05), (.0405, .088), (.0395, .0905), (.0378, .088), (.0375, .03), (.03, .012), (.002, .011)], mat, n=36)
    lathe(q, [(.001, .071), (.0377, .071)], 'coffee', n=30)
    tube(q, curve([(.038, 0, .076), (.058, 0, .078), (.068, 0, .058), (.062, 0, .034), (.0385, 0, .022)], 5), .0045, mat, n=8)


def book(k, x, y, z, a, w, d, t, mat):
    q = turned(k, x, y, z, a)
    q.box((-w / 2, -d / 2, 0), (w / 2, d / 2, .0025), mat, .0008)
    q.box((-w / 2, -d / 2, t - .0025), (w / 2, d / 2, t), mat, .0008)
    q.box((-w / 2, -d / 2, .001), (-w / 2 + .003, d / 2, t - .001), mat, .0008)
    q.box((-w / 2 + .003, -d / 2 + .004, .0025), (w / 2 - .004, d / 2 - .004, t - .0025), 'pages', 0)


def papers(k, x, y, z, a, r, n=4):
    for j in range(n):
        q = turned(k, x + r.uniform(-.008, .008), y + r.uniform(-.008, .008), z + j * .0016, a + r.uniform(-.09, .09))
        q.box((-.105, -.1485, 0), (.105, .1485, .0012), 'sheet', 0)
    quads(q, [((-.08, .115, .0012), (.01, .124, .0016))] + [((-.08, .095 - i * .017, .0012), (-.08 + r.uniform(.1, .16), .0985 - i * .017, .0016)) for i in range(12)], 'ink')


def pen(k, x, y, z, a, mat='black'):
    q = turned(k, x, y, z, a)
    q.rod((0, 0, .0045), (.115, 0, .0045), .0042, mat, n=10)
    q.rod((.115, 0, .0045), (.132, 0, .0045), .0042, 'steel', .001, 10)
    q.rod((.01, 0, .0088), (.045, 0, .0088), .0011, 'steel', n=6)


def keyboard(k, x, y, z, a):
    q = turned(k, x, y, z, a)
    q.box((-.215, -.062, .002), (.215, .062, .013), 'black', .004)
    K_ = []
    for r_ in range(5):
        n = 15 if r_ else 5
        L_ = [(-.207 + .0277 * i, .0245) for i in range(15)] if r_ else [(-.207, .034), (-.17, .034), (-.133, .19), (.06, .034), (.1, .105)]
        for x_, w_ in L_:
            K_.append(((x_, -.054 + r_ * .0222, .013), (x_ + w_, -.054 + r_ * .0222 + .0192, .0172)))
    quads(q, K_, 'keys')


def mouse(k, x, y, z, a):
    q = turned(k, x, y, z, a)
    pad(q, (.06, .106, .036), T_((0, 0, .012)), 'black', .028, 3.2, .5, .004, 0, None, 0, 12, 0, .3)
    q.rod((-.003, .03, .031), (.003, .03, .031), .006, 'keys', n=12)


def coat(k):
    """a jacket left over the back of a chair"""
    line = curve([(.168, .84), (.176, .94), (.196, 1.03), (.255, 1.082), (.322, 1.062), (.358, .97), (.372, .82), (.380, .65), (.384, .5)], 6)
    path = [(p.x, p.y) for p in [Vector((a, b, 0)) for a, b in [(q[0], q[1]) for q in line]]]
    n, m = 44, len(path)

    def at(i, j, off):
        u, v = 2 * i / n - 1, j / (m - 1)
        y, z = path[j]
        back = max(0, (v - .5) / .5)
        x = u * (.215 + .045 * back)
        f = back ** 1.2 * .016 + max(0, .35 - v) * .02
        y += f * math.sin(u * 13 + 1.2 + back * 1.4) + .010 * back * NZ.noise(Vector((u * 5, v * 6, 2))) - .35 * x * x + off * (1 if v > .42 else -1)
        z += -.16 * abs(x) ** 1.6 - (.02 * math.sin(u * 5 + 1) + .025 * abs(u)) * (back > .97) + off * max(0, 1 - abs(v - .42) * 6)
        return Vector((x, y, z))
    bm = bmesh.new()
    A_, B_ = [[[bm.verts.new(at(i, j, o)) for i in range(n + 1)] for j in range(m)] for o in (.010, .002)]
    for g_, s in ((A_, 1), (B_, -1)):
        for j in range(m - 1):
            for i in range(n):
                q = (g_[j][i], g_[j][i + 1], g_[j + 1][i + 1], g_[j + 1][i])
                bm.faces.new(q[::s])
    edge = [(j, 0) for j in range(m)] + [(m - 1, i) for i in range(1, n + 1)] + [(j, n) for j in range(m - 2, -1, -1)] + [(0, i) for i in range(n - 1, 0, -1)]
    for (a, b), (c, d) in zip(edge, edge[1:] + edge[:1]):
        bm.faces.new((A_[a][b], A_[c][d], B_[c][d], B_[a][b]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    put(bm, 'coat', k.g, k.M, True)
    for s in (-1, 1):
        P_ = curve([(s * .2, .305, 1.02), (s * .245, .345, .96), (s * .265, .362, .82), (s * .252, .378, .67), (s * .26, .382, .54)], 6)
        tube(k, P_, [.038 + .013 * math.sin(3.1 * i / len(P_)) + .0016 * math.sin(i * 1.1 + s) for i in range(len(P_))], 'coat', n=16)
        lathe(Kit(k.M @ T_(P_[-1]), k.g), [(.038, -.006), (.043, 0), (.044, .03), (.041, .034)], 'coat', n=20)
    tube(k, curve([(-.09, .262, 1.078), (-.06, .325, 1.092), (0, .345, 1.094), (.06, .325, 1.092), (.09, .262, 1.078)], 6), .013, 'coat', n=10)


def lived(i, k, w, d, h):
    """a few everyday things on a table; every one is a little different"""
    t, r = i['type'], np.random.default_rng(int(abs(i['at'][0] * 91 + i['at'][1] * 37)))
    X, Y = w / 2, d / 2
    cup = lambda: ['white', 'pot', 'mugdark'][r.integers(3)]
    if t == 'desk':
        sit = min(.17, d * .26)
        keyboard(k, r.uniform(-.04, .02), -Y + sit, h, r.uniform(-.04, .04))
        mouse(k, .30, -Y + sit + r.uniform(-.02, .02), h, r.uniform(-.2, .2))
        s = -1 if r.random() < .6 else 1
        if r.random() < .75:
            mug(k, s * min(.46, X - .12), Y - .27 + r.uniform(-.04, .03), h, r.uniform(0, 6), cup())
        if r.random() < .7:
            papers(k, -s * min(.47, X - .15), -Y + .24 + r.uniform(-.02, .03), h, r.uniform(-.25, .25), r, int(r.integers(2, 6)))
        else:
            book(k, -s * min(.46, X - .15), -Y + .22, h, r.uniform(-.2, .2), .148, .21, .012, ['accent2', 'mugdark', 'rustcover'][r.integers(3)])
            pen(k, -s * min(.46, X - .15) - .05, -Y + .24, h + .012, r.uniform(.3, .9))
        if w > 1.7 or r.random() < .25:
            z = h
            for j, m_ in enumerate(('mugdark', 'rustcover', 'pages2')):
                t_ = (.028, .022, .017)[j]
                book(k, X - .2, Y - .2, z, r.uniform(-.12, .12), .17, .24, t_, m_)
                z += t_
    elif t == 'dining_table':
        long_x = w > d
        for f, s in ((-.34, 1), (-.02, -1), (.3, 1), (.33, -1)):
            x, y = (f * w, s * (Y - .24)) if long_x else (s * (X - .24), f * d)
            a = (0 if s < 0 else math.pi) if long_x else (-1.571 * s)
            if r.random() < .5:
                papers(k, x, y, h, a + r.uniform(-.15, .15), r, 3)
            else:
                book(k, x, y, h, a + r.uniform(-.15, .15), .148, .21, .012, 'mugdark')
            pen(k, x + .02, y + .02, h + .012, a + .8)
        mug(k, *((-.2 * w, Y - .2) if long_x else (X - .2, -.2 * d)), h, 1, 'white')
        mug(k, *((.18 * w, -Y + .2) if long_x else (-X + .2, .18 * d)), h, 4, 'white')
    elif t == 'round_table':
        book(k, -.12, .08, h, .5, .21, .28, .012, 'pages2')
        book(k, -.115, .085, h + .012, .28, .2, .27, .010, 'rustcover')
        mug(k, .22, -.12, h, 2, 'mugdark')
        mug(k, -.2, -.26, h, 5, 'white')
    elif t == 'console' and w > .8:
        z = h
        for t_, m_ in ((.03, 'mugdark'), (.024, 'pages2'), (.02, 'accent2')):
            book(k, -X + .26, .0, z, r.uniform(-.1, .1), .24, .18, t_, m_)
            z += t_


def fine(i, k, w, d, h):
    t, F = i['type'], i.get('material', 'fabric')
    if t == 'office_chair':
        fine_chair(i, k, F)
        if i.get('coat'):
            coat(k)
    elif t in ('sofa', 'armchair'):
        fine_sofa(i, k, w, d, h, F, t == 'armchair')
    elif t == 'plant':
        fine_plant(i, k, w / 2, h)
    elif t == 'planter':
        fine_planter(i, k, w / 2, d / 2, h, i.get('material', 'wood'))
    elif t == 'floor_lamp':
        fine_lamp(k, w / 2, h)
    elif t in ('cloud_pendant', 'linear_pendant', 'tube_pendant', 'ceiling_light'):  # made level with the drawing, then turned and moved into place
        a, top = math.radians(i.get('rot', 0)), k.M.translation.z + i['_top']
        x, y, z = (*i['at'], k.M.translation.z + i.get('z', {'cloud_pendant': 2.1, 'linear_pendant': 1.75, 'tube_pendant': 1.7}.get(t, 0)))
        q = Kit(Matrix(), k.g)
        if t == 'cloud_pendant':
            cloud(q, x, y, z + .3, top, w * .9)
        elif t == 'tube_pendant':
            drop(q, x, y, z, top)
            lamp(Vector((x, y + .1, z + .1)), 4)
        elif t == 'ceiling_light':
            disc(q, x, y, w / 2, top)
            lamp(Vector((x, y, top - .16)), 22, w / 2)
        else:
            c, s = math.cos(a) * w / 2, math.sin(a) * w / 2
            bar(q, (x - c, y - s), (x + c, y + s), z, top)
            n = max(1, round(w / 1.3))
            for j in range(n):
                f = 2 * (j + .5) / n - 1
                lamp(Vector((x + c * f, y + s * f, z - .04)), 12, .1)
    else:
        global DENSE
        DENSE = 1  # small things get finer light pictures
        if t == 'desk':
            wires(k, d / 2, h)
        if i.get('lived', STYLE.get('lived', True)):
            lived(i, k, w, d, h)
        DENSE = 0
        return False
    return True


def hedge(r):
    for n, near, far, lo, hi, z in ((230, 17, 21, 2.0, 2.9, -.95), (260, 27, 33, 3.0, 4.2, -1.4)):  # low and sunk, so leaves reach the grass and hide the horizon
        for j in range(n):
            a, q = 6.28319 * (j + r.uniform(-.3, .3)) / n, r.uniform(near, far)
            M = T_((math.cos(a) * q, math.sin(a) * q, z)) @ Matrix.Rotation(r.uniform(0, 6.28), 4, 'Z') @ Matrix.Scale(r.uniform(lo, hi), 4) @ T_((-2.06, -.1, 0))
            scan('pachira_aquatica_01', ['pachira_aquatica_01_leaves_c'], M, 0)


def lawn():
    r = np.random.default_rng(21)
    tufts = []
    for v_ in range(4):  # real blades of grass: four one-metre patches, laid out again and again
        bm = bmesh.new()
        for x, y, q, h_, ln in zip(r.uniform(-.6, .6, 1500), r.uniform(-.6, .6, 1500), r.uniform(0, 6.28, 1500), r.uniform(.035, .10, 1500), r.uniform(.2, .9, 1500)):
            c, s_ = math.cos(q), math.sin(q)
            pts = [(x + s_ * wd + c * ln * h_ * t * t, y - c * wd + s_ * ln * h_ * t * t, h_ * t * (1 - .25 * ln * t)) for t, wd in ((0, -.0028), (0, .0028), (.55, .0022), (.55, -.0022), (1, 0))]
            V_ = [bm.verts.new(p) for p in pts]
            bm.faces.new(V_[:4])
            bm.faces.new((V_[3], V_[2], V_[4]))
        o = put(bm, 'blade' if v_ else 'blade2', 'sky', None)
        tufts.append(o.data)
        bpy.data.objects.remove(o)
    for x in range(-27, 28):
        for y in range(-27, 28):
            if 2 < math.hypot(x, y) < 27:
                o = bpy.data.objects.new('grass', tufts[int(r.integers(4))])
                o.matrix_world = T_((x + r.uniform(-.2, .2), y + r.uniform(-.2, .2), -.05)) @ Matrix.Rotation(r.uniform(0, 6.28), 4, 'Z') @ Matrix.Scale(r.uniform(.9, 1.35), 4)
                S.collection.objects.link(o)
    for j in range(170):  # low plants near the windows, in loose groups
        a, q = 6.28319 * (int(j / 5) * .191 + r.uniform(0, .035)), r.uniform(7.5, 15)
        M = T_((math.cos(a) * q, math.sin(a) * q, -.12)) @ Matrix.Rotation(r.uniform(0, 6.28), 4, 'Z') @ Matrix.Scale(r.uniform(2.2, 4.6), 4) @ T_((-.05, .08, 0))
        scan('pachira_aquatica_01', ['pachira_aquatica_01_leaves_b', 'pachira_aquatica_01_bark_b'], M, 0)


def garden():
    """trees and shrubs all round, so the windows look out on something real"""
    if STYLE.get('ground', 'garden') == 'garden':
        lawn()
    r = np.random.default_rng(8)
    hedge(r)
    for n, near, far, lo, hi, who, c in ((150, 11, 17, 1.3, 2.2, 'c', (2.06, .1)), (190, 17, 45, 3.2, 5.2, 'd', (4.06, .09)), (60, 13, 30, 2.6, 4.2, 'c', (2.06, .1))):
        for j in range(n):
            a, q = 6.28319 * (j + r.uniform(-.4, .4)) / n, r.uniform(near, far)
            M = T_((math.cos(a) * q, math.sin(a) * q, -.1)) @ Matrix.Rotation(r.uniform(0, 6.28), 4, 'Z') @ Matrix.Scale(r.uniform(lo, hi), 4) @ T_((-c[0], -c[1], 0))
            scan('pachira_aquatica_01', [f'pachira_aquatica_01_leaves_{who}', f'pachira_aquatica_01_bark_{who}'], M, 0)


def veg_light(ev):
    """light on every leaf, measured at its points, plus its own photograph"""
    S.render.bake.target = 'VERTEX_COLORS'
    S.cycles.samples = 48
    out, blob = [], b''
    for o in VEG:
        me = o.data
        c = me.color_attributes.new('Light', 'FLOAT_COLOR', 'POINT')
        me.color_attributes.active_color = c
        select([o])
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'})
        N = len(me.vertices)
        L = np.empty(N * 4, dtype=np.float32)
        me.color_attributes['Light'].data.foreach_get('color', L)
        L = L.reshape(-1, 4)[:, :3]
        E = np.empty(len(me.edges) * 2, dtype=np.int32)
        me.edges.foreach_get('vertices', E)
        E = E.reshape(-1, 2)
        for _ in range(2):  # calm the noise with the neighbours
            A_, n = L.copy(), np.ones((N, 1), np.float32)
            np.add.at(A_, E[:, 0], L[E[:, 1]]); np.add.at(A_, E[:, 1], L[E[:, 0]])
            np.add.at(n, E[:, 0], 1); np.add.at(n, E[:, 1], 1)
            L = A_ / n
        leaf = 'leaves' in o['src']
        mean = np.array((.052, .085, .022) if leaf else (.13, .1, .065), dtype=np.float32)
        side = math.ceil(math.sqrt(N))
        px = np.ones((side * side, 4), np.float32)
        px[:N, :3] = L * mean * (1.35 if leaf else 1)
        a, b = os.path.join(TMP, 'veg.exr'), os.path.join(TMP, 'veg.png')
        im = bpy.data.images.new('v', side, side, float_buffer=True, alpha=False)
        im.pixels.foreach_set(px.ravel()); im.filepath_raw, im.file_format = a, 'OPEN_EXR'; im.save(); bpy.data.images.remove(im)
        develop(a, b, side, side, ev, clean=False)
        im = bpy.data.images.load(b); im.colorspace_settings.name = 'Non-Color'
        px = np.empty(side * side * 4, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
        col = (px.reshape(-1, 4)[:N, :3] * 255 + .5).astype(np.uint8)
        me.calc_loop_triangles()
        T3 = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('loops', T3)
        V = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', V)
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
        key, idx = np.unique(np.column_stack([V, np.round(uv * 8192).astype(np.int32)]), axis=0, return_inverse=True)
        co = np.empty(N * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        R3 = np.array(o.matrix_world); co = co @ R3[:3, :3].T + R3[:3, 3]
        co = np.column_stack([co[:, 0], co[:, 2], -co[:, 1]])
        n = len(key)
        rgba = np.full((n, 4), 255, np.uint8); rgba[:, :3] = col[key[:, 0]]
        out.append(dict(at=len(blob), n=n, i=len(T3), tex='leaves' if leaf else 'bark'))
        blob += co[key[:, 0]].astype('<f4').tobytes() + (key[:, 1:] / 8192).astype('<f4').tobytes() + rgba.tobytes() + idx.ravel()[T3].astype('<u4').tobytes()
    open(os.path.join(WORK, f'veg-{HOUR}.bin'), 'wb').write(blob)
    json.dump(out, open(os.path.join(WORK, f'veg-{HOUR}.json'), 'w'))
    S.render.bake.target = 'IMAGE_TEXTURES'
    say(f'{len(out)} plants lit, {len(blob) // 1000} KB')

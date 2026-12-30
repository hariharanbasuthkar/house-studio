"""Runs inside Blender (make.py starts it). Builds the house from house.json, then previews it or bakes its light into pictures."""
import glob, hashlib, json, math, os, shutil, sys, tempfile, time
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from bpy_extras.mesh_utils import mesh_linked_uv_islands
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan as P
A = sys.argv[sys.argv.index('--') + 1:]
PROJ, DO = A[0], A[1]
WORK, OUT = os.path.join(PROJ, 'work'), os.path.join(PROJ, 'out')
for d in (WORK, OUT):
    os.makedirs(d, exist_ok=True)
TMP = tempfile.mkdtemp(prefix='hs')  # Blender cannot write very long Windows paths, so it writes here first


def keep(src, dst):
    dst = os.path.abspath(dst)
    shutil.move(src, '\\\\?\\' + dst if os.name == 'nt' else dst)


say = lambda *a: print('>>', *a, flush=True)
H = P.load(PROJ)
HOUR = A[2] if len(A) > 2 else 'gold'
bpy.ops.wm.read_homefile(use_empty=True)
S = bpy.context.scene
STYLE = H.get('style', {})

# ---------------------------------------------------------------- materials
LOOK = {  # name: kind, colour, second colour, roughness, pattern size in metres
    'floor': ('tile', '#cfc6b8', '#a89f92', .35, .8), 'wall': ('plaster', '#ebe5da', None, .85, 1), 'outside': ('plaster', '#e4dccd', None, .9, 1),
    'ceiling': ('paint', '#f1eee8', None, .9, 1), 'wood': ('wood', '#9c7858', '#7f5f43', .5, 1), 'darkwood': ('wood', '#4b2f1d', '#2c1a10', .45, 1),
    'stone': ('marble', '#e9e4da', '#a98f6d', .2, 1.2), 'fabric': ('fabric', '#e9e2d5', None, .95, 1), 'accent': ('fabric', '#4c5f45', None, .95, 1),
    'rug': ('fabric', '#d8cdbb', None, 1, 1), 'metal': ('metal', '#1c1b1a', None, .4, 1), 'brass': ('metal', '#b48a4a', None, .3, 1), 'white': ('paint', '#f4f2ee', None, .25, 1),
    'stair': ('wood', '#5a3a24', '#3b2415', .45, 1), 'blade': ('paint', '#4a6128', None, .7, 1), 'blade2': ('paint', '#6a7434', None, .7, 1), 'coffee': ('paint', '#2a150b', None, .15, 1), 'pages': ('paint', '#e8dfcc', None, .9, 1), 'pages2': ('paint', '#d9d2c4', None, .6, 1), 'sheet': ('paint', '#f3f1ec', None, .8, 1), 'ink': ('paint', '#77736e', None, .9, 1), 'keys': ('paint', '#2b2b2d', None, .6, 1), 'mugdark': ('paint', '#34413f', None, .35, 1), 'accent2': ('paint', '#75805b', None, .6, 1), 'rustcover': ('paint', '#a9552a', None, .6, 1), 'coat': ('fabric', '#3f474d', None, .95, 1), 'bronze': ('metal', '#6b4c30', None, .32, 1), 'paper': ('paper', '#ffdcae', None, .9, 1), 'shade': ('paper', '#ffd9a8', None, .9, 1), 'paperrib': ('paint', '#c9a878', None, .8, 1), 'soil': ('plaster', '#2a2019', None, .9, .3), 'leaf': ('paint', '#3c5a2c', None, .6, 1), 'pot': ('plaster', '#c98f6b', None, .8, 1), 'black': ('paint', '#0c0c0d', None, .3, 1),
    'garden': ('ground', '#75824f', '#5d6b3d', 1, 1), 'paving': ('tile', '#c9bda9', '#a3988a', .7, .6), 'steel': ('metal', '#a9aba8', None, .35, 1), 'mirror': ('mirror', '#e4e8e8', None, .02, 1), 'lamp': ('glow', '#ffd9a6', None, 1, 1), 'art': ('art', '#d9c7ad', '#b4552d', .8, 1)}
MATS = {}


def rgb(h):
    c = [int(h.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c]


def mat(name):
    if name in MATS:
        return MATS[name]
    kind, c1, c2, rough, size = LOOK.get(name, LOOK['white'])
    if name.startswith('#'):
        kind, c1 = 'paint', name
    u = STYLE.get('materials', {}).get(name, {})
    u = {'color': u} if isinstance(u, str) else u
    kind, c1, rough, size = u.get('kind', kind), u.get('color', c1), u.get('rough', rough), u.get('scale', size)
    c2 = u.get('color2', c2 if 'color' not in u else None)
    a = rgb(c1)
    b = rgb(c2) if c2 else [v * .72 for v in a]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    B = N['Principled BSDF']
    B.inputs['Base Color'].default_value = (*a, 1)
    B.inputs['Roughness'].default_value = rough
    new = N.new
    # every piece remembers its own shape and a random number, so grain follows the piece and no two boards match
    co, rn, sh = new('ShaderNodeAttribute'), new('ShaderNodeAttribute'), new('ShaderNodeVectorMath')
    co.attribute_name, rn.attribute_name, sh.operation = 'oc', 'rnd', 'MULTIPLY_ADD'
    off = new('ShaderNodeCombineXYZ')
    for k in range(3):
        L.new(rn.outputs['Fac'], off.inputs[k])
    L.new(off.outputs[0], sh.inputs[0])
    sh.inputs[1].default_value = (0, 0, 0) if kind in ('tile', 'planks', 'herringbone', 'plaster', 'ground', 'image') else (17, 31, 23)
    src = co.outputs['Vector']
    if kind == 'wood' and u.get('book'):  # book-matched: the two halves of a panel mirror each other
        s1, s2, ab = new('ShaderNodeSeparateXYZ'), new('ShaderNodeCombineXYZ'), new('ShaderNodeMath')
        ab.operation = 'ABSOLUTE'
        L.new(src, s1.inputs[0])
        L.new(s1.outputs[1], ab.inputs[0])
        for k, o_ in enumerate((s1.outputs[0], ab.outputs[0], s1.outputs[2])):
            L.new(o_, s2.inputs[k])
        src = s2.outputs[0]
    L.new(src, sh.inputs[2])
    P0 = sh.outputs[0]

    def calc(op, x, y=0.0, z=0.0):
        n = new('ShaderNodeMath')
        n.operation = op
        for j, v in enumerate((x, y, z)):
            if isinstance(v, (int, float)):
                n.inputs[j].default_value = v
            else:
                L.new(v, n.inputs[j])
        return n.outputs[0]

    def noise(scale, stretch=(1, 1, 1), detail=5, warp=0):
        mp, n = new('ShaderNodeMapping'), new('ShaderNodeTexNoise')
        mp.inputs['Scale'].default_value = stretch
        L.new(P0, mp.inputs[0])
        L.new(mp.outputs[0], n.inputs['Vector'])
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Distortion'].default_value = scale, detail, warp
        return n.outputs[0]

    def ramp(f, lo, hi, x=a, y=b):
        r = new('ShaderNodeValToRGB')
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = lo, hi
        r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*x, 1), (*y, 1)
        L.new(f, r.inputs[0])
        return r.outputs[0]

    def bump(f, k, d=.002):
        if DO == 'bake':  # finer than the baked pictures can hold, so it would only leave dimples
            return
        q = new('ShaderNodeBump')
        q.inputs['Strength'].default_value, q.inputs['Distance'].default_value = k, d
        L.new(f, q.inputs['Height'])
        L.new(q.outputs[0], B.inputs['Normal'])
    base = B.inputs['Base Color']
    if kind == 'image':  # one picture filling one piece
        i = new('ShaderNodeTexImage')
        i.image = bpy.data.images.load(os.path.join(PROJ, u['texture']))
        i.extension = 'EXTEND'
        L.new(P0, i.inputs[0])
        L.new(i.outputs[0], base)
    elif u.get('texture'):  # a supplier's picture: scale is how many metres one picture covers
        i, mp = new('ShaderNodeTexImage'), new('ShaderNodeMapping')
        i.image = bpy.data.images.load(os.path.join(PROJ, u['texture']))
        i.projection = 'BOX'
        i.projection_blend = .1
        mp.inputs['Scale'].default_value = (1 / size,) * 3
        L.new(P0, mp.inputs[0])
        L.new(mp.outputs[0], i.inputs[0])
        L.new(i.outputs[0], base)
    elif kind == 'wood':
        # flat-sawn figure: long pointed arches where the saw cut through the rings, over fine streaks
        ring = calc('MULTIPLY_ADD', calc('SINE', calc('MULTIPLY', noise(.9 / size, (.3, 2.6, 2.6), 2, .25), 44)), .5, .5)
        fig = u.get('figure', .3)
        g = calc('ADD', calc('MULTIPLY', ring, fig), calc('MULTIPLY', noise(3.2 / size, (.7, 11, 11), 8, .4), 1 - fig))
        L.new(ramp(g, .28, .72, a, [p + (q - p) * .22 for p, q in zip(a, b)]), base)  # the page adds the real grain
        bump(g, .15)
    elif kind == 'plaster':
        g = noise(1.6 / size, detail=8)
        L.new(ramp(g, .3, .75, a, [v * .88 for v in a]), base)
        bump(noise(40), .12, .001)
    elif kind == 'marble':
        L.new(ramp(noise(1.3 / size, detail=9, warp=2.4), .5, .74), base)
    elif kind == 'travertine':  # level bands with darker veins and small pits
        x = new('ShaderNodeMix')
        x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
        x.inputs[0].default_value = 1
        L.new(ramp(noise(.9 / size, (.55, .55, 6), 9, .9), .3, .74), x.inputs[6])
        L.new(ramp(noise(7 / size, (.6, .6, 5), 5, .4), .27, .36, [.78, .73, .67], [1, 1, 1]), x.inputs[7])
        L.new(x.outputs[2], base)
    elif kind == 'fabric':
        fine = DO != 'bake'
        g = noise(260 if fine else 5, detail=2)
        L.new(ramp(g, .2, .9, [v * (.85 if fine else .95) for v in a], [min(1, v * (1.08 if fine else 1.03)) for v in a]), base)
        bump(g, .35)
        B.inputs['Sheen Weight'].default_value = .2
    elif kind == 'tile':
        q = new('ShaderNodeTexBrick')
        q.offset, q.squash = 0, 1
        for k, v in (('Scale', 1), ('Mortar Size', .0025), ('Mortar Smooth', .1), ('Brick Width', size), ('Row Height', size), ('Bias', 0)):
            q.inputs[k].default_value = v
        q.inputs['Color1'].default_value, q.inputs['Color2'].default_value, q.inputs['Mortar'].default_value = (*a, 1), (*[v * .95 for v in a], 1), (*b, 1)
        L.new(P0, q.inputs['Vector'])
        x = new('ShaderNodeMix')
        x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
        x.inputs[0].default_value = .5
        L.new(q.outputs[0], x.inputs[6])
        L.new(ramp(noise(2.2), .3, .8, [1, 1, 1], [.8, .8, .8]), x.inputs[7])
        L.new(x.outputs[2], base)
    elif kind == 'planks':  # boards about 16 cm wide; turn is the direction they run, 0 across the drawing and 90 up it
        tn, q = new('ShaderNodeMapping'), new('ShaderNodeTexBrick')
        tn.inputs['Rotation'].default_value = (0, 0, -math.radians(u.get('turn', 0)))
        L.new(P0, tn.inputs[0])
        q.offset, q.offset_frequency, q.squash = .37, 2, 1
        for k, v in (('Scale', 1), ('Mortar Size', .0012 if DO != 'bake' else .003), ('Mortar Smooth', .2), ('Brick Width', 1.7 * size), ('Row Height', .16 * size), ('Bias', 0)):
            q.inputs[k].default_value = v
        q.inputs['Color1'].default_value, q.inputs['Color2'].default_value, q.inputs['Mortar'].default_value = (*a, 1), (*b, 1), (*[v * .5 for v in b], 1)
        L.new(tn.outputs[0], q.inputs['Vector'])
        P0 = tn.outputs[0]
        x = new('ShaderNodeMix')
        x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
        x.inputs[0].default_value = .8
        L.new(q.outputs[0], x.inputs[6])
        g = noise(4, (1, 14, 1), 7, .4)
        L.new(ramp(g, .3, .75, [1, 1, 1], [.95, .94, .93]), x.inputs[7])
        L.new(x.outputs[2], base)
        bump(g, .08)
    elif kind == 'herringbone':  # oak blocks 10 x 50 cm at 45 degrees; the page draws the fine grain and joints with the same sums
        tn, xy = new('ShaderNodeMapping'), new('ShaderNodeSeparateXYZ')
        tn.inputs['Rotation'].default_value = (0, 0, math.radians(45))
        tn.inputs['Scale'].default_value = (10, 10, 10)
        L.new(P0, tn.inputs[0])
        L.new(tn.outputs[0], xy.inputs[0])
        X_, Y_ = xy.outputs[0], xy.outputs[1]
        i, j = calc('FLOOR', X_), calc('FLOOR', Y_)
        d = calc('FLOORED_MODULO', calc('SUBTRACT', i, j), 10)
        up = calc('GREATER_THAN', d, 4.5)  # 1 where the block runs along the second direction
        flat = calc('SUBTRACT', 1, up)
        x0, y0 = calc('SUBTRACT', i, d), calc('SUBTRACT', j, calc('SUBTRACT', 9, d))
        pick = lambda p, q: calc('ADD', calc('MULTIPLY', p, flat), calc('MULTIPLY', q, up))
        ident, wn, gv, gn = new('ShaderNodeCombineXYZ'), new('ShaderNodeTexWhiteNoise'), new('ShaderNodeCombineXYZ'), new('ShaderNodeTexNoise')
        for k, v in enumerate((pick(x0, i), pick(j, y0), up)):
            L.new(v, ident.inputs[k])
        L.new(ident.outputs[0], wn.inputs['Vector'])
        for k, v in enumerate((calc('MULTIPLY', pick(X_, Y_), .12), calc('MULTIPLY', pick(Y_, X_), 1.6), calc('MULTIPLY', wn.outputs[0], 90))):
            L.new(v, gv.inputs[k])
        L.new(gv.outputs[0], gn.inputs['Vector'])
        gn.inputs['Scale'].default_value, gn.inputs['Detail'].default_value = 1.6, 6
        L.new(ramp(calc('ADD', calc('MULTIPLY', wn.outputs[0], .62), calc('MULTIPLY', gn.outputs[0], .5)), .1, 1), base)
    elif kind == 'ground':
        L.new(ramp(noise(3, detail=10), .3, .7), base)
        gn_, mx_ = noise(55, detail=6), new('ShaderNodeMixRGB')  # blades and thin spots
        mx_.blend_type, mx_.inputs[0].default_value = 'MULTIPLY', .8
        L.new(base.links[0].from_socket, mx_.inputs[1])
        L.new(ramp(gn_, .25, .75, (.16, .17, .13), (.62, .62, .5)), mx_.inputs[2])
        L.new(mx_.outputs[0], base)
    elif kind in ('metal', 'mirror') and DO in ('preview', 'photo'):
        B.inputs['Metallic'].default_value = 1
    elif kind == 'paper':  # light coming through paper or linen: fibres, soft patches, faint folds
        B.inputs['Base Color'].default_value = (a[0] * .28, a[1] * .28, a[2] * .28, 1)  # thin paper lets most light through, so nearby lamps do not bleach it
        at_, xyz = new('ShaderNodeAttribute'), new('ShaderNodeSeparateXYZ')
        at_.attribute_name = 'oc'
        L.new(at_.outputs['Vector'], xyz.inputs[0])
        parts_ = []
        for sc, dt, amp in ((5, 3, .34), (38, 8, .20), (160, 4, .10)):
            n_ = new('ShaderNodeTexNoise')
            n_.inputs['Scale'].default_value, n_.inputs['Detail'].default_value = sc, dt
            L.new(at_.outputs['Vector'], n_.inputs['Vector'])
            parts_.append((n_, amp))
        up_ = new('ShaderNodeMapRange')
        L.new(xyz.outputs[2], up_.inputs[0])
        for j_, v_ in enumerate(u.get('span', (-.1, .15)) + (1.12, .66)):
            up_.inputs[j_ + 1].default_value = v_
        tot = up_.outputs[0]
        for n_, amp in parts_:
            m1, m2 = new('ShaderNodeMath'), new('ShaderNodeMath')
            m1.operation, m2.operation = 'SUBTRACT', 'MULTIPLY_ADD'
            L.new(n_.outputs[0], m1.inputs[0])
            m1.inputs[1].default_value = .5
            L.new(m1.outputs[0], m2.inputs[0])
            m2.inputs[1].default_value = amp * 2
            L.new(tot, m2.inputs[2])
            tot = m2.outputs[0]
        sm = new('ShaderNodeMath')
        sm.operation = 'MULTIPLY'
        L.new(tot, sm.inputs[0])
        sm.inputs[1].default_value = u.get('power', .3) * {'day': .8, 'gold': 1, 'eve': .8}[HOUR]
        B.inputs['Emission Color'].default_value = (*a, 1)
        L.new(sm.outputs[0], B.inputs['Emission Strength'])
    elif kind == 'glow':
        B.inputs['Emission Color'].default_value = (*a, 1)
        B.inputs['Emission Strength'].default_value = {'day': 2, 'gold': 5, 'eve': 6}[HOUR]
    elif kind == 'art':
        q = new('ShaderNodeTexVoronoi')
        q.inputs['Scale'].default_value = 3.2
        L.new(P0, q.inputs['Vector'])
        L.new(ramp(q.outputs[0], .25, .3), base)
    m['book'], m['up'], m['turn'] = bool(u.get('book')), u.get('grain') == 'up', u.get('turn', 0)
    if kind not in ('image', 'glow', 'paper', 'ground', 'metal', 'mirror'):
        wear(m, kind, base)
    m['kind'] = kind
    m['rough'] = rough
    MATS[name] = m
    return m


def wear(m, kind, base):
    """nothing real is one even colour: faint blotches, small differences between pieces, scuffs near the floor"""
    N, L = m.node_tree.nodes, m.node_tree.links
    pos = N.new('ShaderNodeNewGeometry')
    xyz, up = N.new('ShaderNodeSeparateXYZ'), N.new('ShaderNodeSeparateXYZ')
    L.new(pos.outputs['Position'], xyz.inputs[0])
    L.new(pos.outputs['Normal'], up.inputs[0])

    def math_(op, a, b=0.0, c=None):
        n = N.new('ShaderNodeMath')
        n.operation = op
        for j, v in enumerate((a, b) if c is None else (a, b, c)):
            if isinstance(v, (int, float)):
                n.inputs[j].default_value = v
            else:
                L.new(v, n.inputs[j])
        return n.outputs[0]

    def rng(f, a, b, c, d):
        n = N.new('ShaderNodeMapRange')
        L.new(f, n.inputs[0])
        for j, v in enumerate((a, b, c, d)):
            n.inputs[j + 1].default_value = v
        return n.outputs[0]

    def spots(scale, detail):
        n = N.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, detail
        L.new(pos.outputs['Position'], n.inputs['Vector'])
        return n.outputs[0]
    f = rng(spots(.9, 6), .35, .68, .93, 1.02)
    if kind in ('wood', 'fabric') and not m.get('book'):
        r = N.new('ShaderNodeAttribute')
        r.attribute_name = 'rnd'
        f = math_('MULTIPLY', f, rng(r.outputs['Fac'], 0, 1, .94, 1.05))
    if kind in ('plaster', 'paint', 'wood'):
        flat = math_('SUBTRACT', 1, math_('ABSOLUTE', up.outputs[2]))
        for l in H['levels']:
            low = rng(math_('ABSOLUTE', math_('SUBTRACT', xyz.outputs[2], l['z'] + .02)), 0, .28, 1, 0)
            f = math_('SUBTRACT', f, math_('MULTIPLY', math_('MULTIPLY', low, flat), rng(spots(7, 5), .48, .72, 0, .16)))
    q = N.new('ShaderNodeVectorMath')
    q.operation = 'SCALE'
    if base.is_linked:
        L.new(base.links[0].from_socket, q.inputs[0])
    else:
        q.inputs[0].default_value = base.default_value[:3]
    L.new(f, q.inputs['Scale'])
    L.new(q.outputs[0], base)


# ---------------------------------------------------------------- building blocks
COUNT = 0


DENSE = 0
LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'lib')  # skies and plants that come with the skill


def put(bm, material, group, M=None, smooth=False):
    """turn a piece into an object; material is a name, or a function(face) that gives a name"""
    global COUNT
    COUNT += 1
    me = bpy.data.meshes.new('m')
    if callable(material):
        names = []
        for f in bm.faces:
            n = material(f)
            if n not in names:
                names.append(n)
            f.material_index = names.index(n)
    else:
        names = [material]
    bm.to_mesh(me)
    bm.free()
    for n in names:
        me.materials.append(mat(n))
    c = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('co', c)
    v = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', v)
    c = c.reshape(-1, 3)
    q = c[v]
    way = None  # which way the grain runs, for the page's fine grain
    if MATS[names[0]].get('kind') == 'wood':
        # grain runs along the longest side; faces that would show end grain get it turned along the face
        o = np.argsort(-(c.max(0) - c.min(0)))
        if MATS[names[0]].get('up'):  # wall panels: always upright
            o = np.array([2] + [k for k in o if k != 2])
        n = np.empty(len(me.polygons) * 3, dtype=np.float32)
        me.polygons.foreach_get('normal', n)
        t = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get('loop_total', t)
        end = np.repeat(np.abs(n.reshape(-1, 3)[:, o[0]]) > .7, t)
        q = q[:, o] - np.array([0, (c.max(0) + c.min(0))[o[1]] / 2, 0], dtype=np.float32)
        R = (M.to_3x3() if M else Matrix.Identity(3))
        way = np.where(end, *[max(range(3), key=lambda k: abs((R @ Vector([float(k_ == a) for k_ in range(3)]))[k])) for a in (o[1], o[0])])
        q[end] = q[end][:, (1, 0, 2)]
    elif MATS[names[0]].get('kind') == 'image':
        q = (q - c.min(0)) / np.maximum(c.max(0) - c.min(0), 1e-6)
        q = q[:, (0, 2, 1)]
    if way is None:
        t = [MATS[x] for x in names if MATS[x].get('kind') == 'planks']
        way = np.full(len(v), 1 if t and round(t[0]['turn'] / 90) % 2 else 0)
    me.attributes.new('gr', 'FLOAT', 'CORNER').data.foreach_set('value', (1.6 + .4 * way).astype(np.float32))
    me.attributes.new('oc', 'FLOAT_VECTOR', 'CORNER').data.foreach_set('vector', q.ravel())
    me.attributes.new('rnd', 'FLOAT', 'POINT').data.foreach_set('value', np.full(len(me.vertices), COUNT * .618034 % 1, dtype=np.float32))
    if DENSE:
        me.attributes.new('dense', 'INT', 'FACE').data.foreach_set('value', np.ones(len(me.polygons), np.int32))
    if M:
        me.transform(M)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new('p', me)
    o['g'] = group
    S.collection.objects.link(o)
    return o


class Kit:
    """draws in a piece's own space: x across, y from front (-) to back (+), z up from the floor"""

    def __init__(s, M, group):
        s.M, s.g = M, group

    def box(s, lo, hi, m, bev=.004, seg=2):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts:
            v.co = [lo[k] + (v.co[k] + .5) * (hi[k] - lo[k]) for k in range(3)]
        bev = min(min(bev * 1.6, bev + .004), min(hi[k] - lo[k] for k in range(3)) * .45)
        if bev > .0005:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=seg, affect='EDGES', profile=.5)
        return put(bm, m, s.g, s.M)

    def soft(s, lo, hi, m, r=.06, crown=.02, cuts=9):
        """a cushion: rounded edges and a slightly full top"""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=2)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
        h = [(hi[k] - lo[k]) / 2 for k in range(3)]
        c = [(hi[k] + lo[k]) / 2 for k in range(3)]
        r = min(r, min(h) * .95)
        for v in bm.verts:
            u = [math.sin(q * math.pi / 2) for q in v.co]
            q = Vector([u[k] * h[k] for k in range(3)])
            i = Vector([max(-h[k] + r, min(h[k] - r, q[k])) for k in range(3)])
            d = q - i
            q = i + d.normalized() * r if d.length > 1e-6 else q
            if u[2] > 0:
                q.z += crown * (1 - u[0] ** 4) * (1 - u[1] ** 4)
            v.co = q + Vector(c)
        return put(bm, m, s.g, s.M, True)

    def rod(s, a, b, r, m, r2=None, n=20):
        a, b = Vector(a), Vector(b)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=(b - a).length)
        bm.transform(Matrix.Translation((a + b) / 2) @ (b - a).to_track_quat('Z', 'Y').to_matrix().to_4x4())
        return put(bm, m, s.g, s.M)

    def turn(s, prof, m, at=(0, 0, 0), n=36):
        """a turned shape from (radius, height) points"""
        bm = bmesh.new()
        R = [[bm.verts.new((at[0] + r * math.cos(6.2831853 * k / n), at[1] + r * math.sin(6.2831853 * k / n), at[2] + z)) for k in range(n)] for r, z in prof]
        for i in range(len(R) - 1):
            for k in range(n):
                bm.faces.new((R[i][k], R[i][(k + 1) % n], R[i + 1][(k + 1) % n], R[i + 1][k]))
        for ring, up in ((R[0], 0), (R[-1], 1)):
            bm.faces.new(ring if up else ring[::-1])
        return put(bm, m, s.g, s.M, True)

    def legs(s, w, d, h, m, r=.018, inset=.06):
        for x in (-1, 1):
            for y in (-1, 1):
                s.rod((x * (w / 2 - inset), y * (d / 2 - inset), 0), (x * (w / 2 - inset), y * (d / 2 - inset), h), r, m)


LAMPS = []


def lamp(p, power, size=.12, kind='POINT'):
    LAMPS.append((p, power, size, kind))


def piece(i, k, high):
    """the furniture library. i is the entry in house.json, k draws, high is the ceiling height"""
    t = i['type']
    w, d, h = (list(i.get('size') or []) + list(P.SIZES[t]))[:3] if len(i.get('size') or []) != 2 else [*i['size'], P.SIZES[t][2]]
    m = lambda default, key='material': i.get(key, default)
    X, Y = w / 2, d / 2
    F, W, T = m('fabric'), m('wood'), m('stone', 'top')
    i['_top'] = high
    if fine(i, k, w, d, h):
        return
    if t in ('sofa', 'armchair'):
        n = 1 if t == 'armchair' else max(2, round((w - .3) / .75))
        a, s = .16, (w - .32) / n
        k.box((-X + .04, -Y + .04, .06), (X - .04, Y - .04, .2), F, .02)
        for x in (-1, 1):
            k.soft((min(x * X, x * (X - a)), -Y, .1), (max(x * X, x * (X - a)), Y, .58), F)
        k.soft((-X + a, Y - .2, .12), (X - a, Y, h), F)
        for j in range(n):
            x = -X + a + j * s
            k.soft((x + .004, -Y, .2), (x + s - .004, Y - .18, .44), F, .06, .03)
            k.soft((x + .015, Y - .36, .42), (x + s - .015, Y - .17, h + .04), F, .08, .02)
        for x in (-1, 1):
            for y in (-1, 1):
                k.rod((x * (X - .1), y * (Y - .1), 0), (x * (X - .1), y * (Y - .1), .08), .02, 'metal')
        if t == 'sofa':
            k.soft((-X + a + .05, Y - .5, .46), (-X + a + .47, Y - .34, .84), 'accent', .07, .01)
    elif t in ('coffee_table', 'side_table'):
        if i.get('round') or t == 'side_table':
            k.turn([(X, h - .035), (X, h)], T)
            k.turn([(X * .55, 0), (X * .55, .02), (.03, .035), (.03, h - .035)], 'metal')
        else:
            k.box((-X, -Y, h - .04), (X, Y, h), T, .008)
            k.box((-X + .12, -Y + .1, 0), (X - .12, Y - .1, h - .04), W, .01)
    elif t == 'rug':
        k.box((-X, -Y, 0), (X, Y, .012), m('rug'), .004)
    elif t == 'tv_unit':
        k.box((-X, -Y, .12), (X, Y, h), W, .006)
        k.box((-X + .1, -Y + .05, 0), (X - .1, Y - .03, .12), 'black', 0)
        n = max(2, round(w / .6))
        for j in range(n):
            k.box((-X + j * w / n + .004, -Y - .016, .13), (-X + (j + 1) * w / n - .004, -Y, h - .012), W, .003)
        if i.get('tv', True):
            v = min(1.45, w * .75)
            k.box((-v / 2, Y - .06, h + .25), (v / 2, Y - .02, h + .25 + v * .57), 'black', .006)
    elif t in ('dining_table', 'round_table', 'desk'):
        if t == 'round_table':
            k.turn([(X - .01, h - .035), (X, h - .02), (X, h)], T)
            k.turn([(X * .5, 0), (X * .5, .025), (.06, .06), (.055, h - .035)], W)
        else:
            k.box((-X, -Y, h - .035), (X, Y, h), W, .008)
            for x in (-1, 1):
                k.box((x * (X - .12) - .03, -Y + .08, 0), (x * (X - .12) + .03, Y - .08, h - .035), W, .006)
            if t == 'desk':
                k.box((X - .55, -Y + .06, h - .19), (X - .16, Y - .06, h - .04), W, .004)
                k.box((-.31, Y - .2, h + .1), (.31, Y - .175, h + .46), 'black', .004)
                k.box((-.1, Y - .26, h), (.1, Y - .12, h + .012), 'metal', .003)
                k.rod((0, Y - .17, h), (0, Y - .17, h + .15), .014, 'metal')
    elif t == 'chair':
        k.legs(w, d, .44, W, .015, .05)
        k.soft((-X, -Y, .42), (X, Y - .02, .5), F, .035, .01, 6)
        for x in (-1, 1):
            k.rod((x * (X - .05), Y - .05, .44), (x * (X - .06), Y - .022, h - .1), .015, W)
        k.soft((-X + .01, Y - .05, .58), (X - .01, Y + .01, h), F, .028, 0, 6)
    elif t == 'stool':
        k.legs(w, d, h - .06, 'metal', .012, .05)
        k.soft((-X, -Y, h - .08), (X, Y, h), F, .035, .01, 6)
    elif t == 'bench':
        k.soft((-X, -Y, h - .12), (X, Y, h), F, .04, .01)
        k.legs(w, d, h - .1, W, .02)
    elif t == 'bed':
        k.box((-X - .03, -Y, .08), (X + .03, Y - .06, .28), W, .015)
        k.soft((-X, -Y + .02, .26), (X, Y - .1, .5), 'white', .06, .01)
        k.soft((-X - .02, -Y, .3), (X + .02, Y - .75, .56), F, .05, .02, 14)
        k.box((-X - .05, Y - .08, 0), (X + .05, Y, h), m('accent', 'head'), .025, 3)
        k.soft((-X - .025, -Y - .01, .34), (X + .025, -Y + .55, .59), 'accent', .05, .01, 12)
        for x in ((0,) if w < 1.3 else (-1, 1)):
            c, a = x * w * .25, min(.36, w * .23)
            k.soft((c - a, Y - .55, .49), (c + a, Y - .14, .66), 'white', .08, .05)
    elif t in ('bedside', 'console'):
        k.box((-X, -Y, .12), (X, Y, h), W, .006)
        k.box((-X + .008, -Y - .014, h / 2 + .06), (X - .008, -Y, h - .02), W, .003)
        k.legs(w, d, .12, 'metal', .01, .04)
        if t == 'bedside':
            k.turn([(.06, h), (.06, h + .015), (.012, h + .025), (.012, h + .2)], 'brass')
            k.turn([(.1, h + .18), (.075, h + .36)], 'lamp')
            lamp(k.M @ Vector((0, 0, h + .28)), 6)
        else:
            k.turn([(.05, h), (.1, h + .1), (.09, h + .2), (.035, h + .3), (.045, h + .33)], 'pot')
    elif t == 'wardrobe':
        k.box((-X, -Y + .02, 0), (X, Y, h), W, .004)
        n = max(2, round(w / .5))
        for j in range(n):
            a = -X + j * w / n
            k.box((a + .003, -Y, .06), (a + w / n - .003, -Y + .02, h - .01), W, .003)
            e = a + (w / n - .04 if j % 2 == 0 else .04)
            k.box((e - .006, -Y - .025, .95), (e + .006, -Y, 1.25), 'metal', .003)
    elif t == 'bookshelf':
        for x in (-X, X - .025):
            k.box((x, -Y, 0), (x + .025, Y, h), W, .003)
        n = max(3, round(h / .36))
        k.box((-X, Y - .012, 0), (X, Y, h), W, 0)
        rng = np.random.default_rng(int(abs(i['at'][0] * 91 + i['at'][1] * 37)))
        for j in range(n + 1):
            z = j * (h - .025) / n
            k.box((-X + .025, -Y, z), (X - .025, Y - .012, z + .025), W, .002)
            x = -X + .05
            while j < n and x < X - .3 * rng.random() - .08:
                a, b = rng.uniform(.02, .045), rng.uniform(.18, .27)
                k.box((x, -Y + .05, z + .026), (x + a, Y - .05, z + b), ['white', 'accent', 'pot', 'darkwood', 'rug'][rng.integers(5)], .002)
                x += a + .002
    elif t == 'vanity' and i.get('floating'):  # a counter off the wall with a block basin, taps on the wall and light below
        z = h - .12
        for lo, hi in ((h - .34, h - .205), (h - .2, h - .02)):
            k.box((-X, -Y, lo), (X, Y, hi), W, .002)
        k.box((-X, -Y + .01, h - .21), (X, Y, h - .19), 'black', 0)
        k.box((-X, -Y, h - .02), (X, Y, h), W, .002)
        k.box((-X + .02, Y - .06, h - .355), (X - .02, Y - .03, h - .34), 'lamp', 0)
        lamp(k.M @ Vector((0, 0, h - .42)), 7, X)
        a, f, g_, u, v = .29, -Y - .05, Y - .06, h - .3, h + .16
        for lo, hi in (((-a, f, u), (a, g_, h + .012)), ((-a, f, h), (a, f + .03, v)), ((-a, g_ - .03, h), (a, g_, v)), ((-a, f + .03, h), (-a + .03, g_ - .03, v)), ((a - .03, f + .03, h), (a, g_ - .03, v))):
            k.box(lo, hi, T, 0)
        k.rod((0, (f + g_) / 2, h + .012), (0, (f + g_) / 2, h + .017), .022, 'black')
        k.rod((-.05, Y, v + .13), (-.05, Y - .19, v + .13), .011, 'black')
        for x in (-.05, .06):
            k.rod((x, Y, v + .13), (x, Y - .012, v + .13), .032, 'black')
        k.rod((.06, Y, v + .13), (.06, Y - .05, v + .13), .018, 'black')
    elif t in ('kitchen', 'vanity', 'island'):
        z = .9 if t != 'vanity' else h
        k.box((-X, -Y + .02, .1), (X, Y, z - .03), W, .003)
        k.box((-X + .02, -Y + .08, 0), (X - .02, Y - .02, .1), 'black', 0)
        k.box((-X - .01, -Y - .015, z - .03), (X + .01, Y, z), T, .004)
        n = max(1 if t == 'vanity' else 2, round(w / .6))
        for j in range(n):
            a, b = -X + j * w / n + .003, -X + (j + 1) * w / n - .003
            k.box((a, -Y, .11), (b, -Y + .02, z - .04), W, .003)
            k.box((a + .1, -Y - .02, z - .1), (b - .1, -Y, z - .085), 'metal', .003)
        if t == 'kitchen':
            k.box((-X, Y - .012, z), (X, Y, 1.45), T, 0)
            if i.get('wall_units', True) and h > 1.8:
                for j in range(n):
                    a, b = -X + j * w / n + .003, -X + (j + 1) * w / n - .003
                    k.box((a, Y - .34, 1.45), (b, Y, h), W, .004)
                k.box((-X + .03, Y - .3, 1.436), (X - .03, Y - .28, 1.45), 'lamp', 0)
                lamp(k.M @ Vector((0, Y - .25, 1.4)), 8, .3)
            k.box((X * .4 - .29, -Y + .07, z), (X * .4 + .29, Y - .09, z + .008), 'black', .003)
        if t in ('kitchen', 'vanity'):
            c = -X * .45 if t == 'kitchen' else 0
            a = .26 if t == 'kitchen' else min(.24, X - .08)
            k.box((c - a, -Y + .08, z), (c + a, Y - .12, z + (.004 if t == 'kitchen' else .1)), 'metal' if t == 'kitchen' else 'white', .02 if t == 'vanity' else 0, 3)
            k.rod((c, Y - .07, z), (c, Y - .07, z + .28), .012, 'brass')
            k.rod((c, Y - .07, z + .28), (c, Y - .22, z + .26), .01, 'brass')
    elif t == 'fridge':
        k.box((-X, -Y + .03, .03), (X, Y, h), m('steel'), .008)
        for a, b in ((.05, h * .36), (h * .365, h - .01)):
            k.box((-X, -Y, a), (X, -Y + .03, b), m('steel'), .008)
    elif t == 'wc':
        hung, back = i.get('wall_hung'), Y if i.get('wall_hung') else Y - .16

        def oval(rings, mm):  # square at the wall, round at the front; rings are (height, half width, front)
            bm, R = bmesh.new(), []
            for z, a, f in rings:
                c = back - (back - f) * .42
                R.append([bm.verts.new((x, y, z)) for x, y in [(a, back)] + [(a * math.cos(q), c - (c - f) * math.sin(q)) for q in [math.pi * j / 28 for j in range(29)]] + [(-a, back)]])
            for u, v in zip(R, R[1:]):
                for j in range(len(u)):
                    bm.faces.new((u[j], u[(j + 1) % len(u)], v[(j + 1) % len(u)], v[j]))
            bm.faces.new(R[0][::-1])
            bm.faces.new(R[-1])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            put(bm, mm, k.g, k.M, True)
        D = back + Y
        low = [(.13, X * .5, back - D * .42), (.16, X * .62, back - D * .56), (.22, X * .78, back - D * .76), (.29, X * .9, back - D * .9)] if hung else [(0, X * .62, back - D * .74), (.12, X * .6, back - D * .72), (.22, X * .74, back - D * .84), (.3, X * .9, back - D * .95)]
        oval(low + [(.36, X * .97, -Y + .012), (.403, X * .985, -Y + .004)], 'white')
        oval([(.403, X * .94, -Y + .02), (.41, X * .94, -Y + .02)], 'metal')
        oval([(.41, X, -Y), (.438, X, -Y), (.45, X * .93, -Y + .02)], 'white')
        if not hung:
            k.box((-X, Y - .16, .36), (X, Y, h), 'white', .025, 3)
            k.box((-.04, Y - .1, h), (.04, Y - .06, h + .006), 'steel', .003)
    elif t == 'shower':
        k.box((-X, -Y, 0), (X, Y, .03), 'white', .01)
        k.rod((0, Y - .03, .9), (0, Y - .03, h), .012, 'brass')
        k.rod((0, Y - .03, h), (0, Y - .3, h), .012, 'brass')
        k.turn([(.12, h - .03), (.12, h - .015)], 'brass', (0, Y - .3, 0))
        glass(k.M @ Vector((-X if i.get('side') == 'left' else X, 0, 1.03)), d, 2.0, i.get('rot', 0) + 90)
    elif t == 'bath':
        for lo, hi in (((-X, -Y, 0), (X, -Y + .08, h)), ((-X, Y - .08, 0), (X, Y, h)), ((-X, -Y + .08, 0), (-X + .1, Y - .08, h)), ((X - .1, -Y + .08, 0), (X, Y - .08, h)), ((-X + .1, -Y + .08, 0), (X - .1, Y - .08, .12))):
            k.box(lo, hi, 'white', .02, 3)
    elif t == 'plant':
        k.turn([(X * .42, 0), (X * .55, .3), (X * .5, .32), (X * .46, .29)], m('pot'))
        rng = np.random.default_rng(int(abs(i['at'][0] * 53 + i['at'][1] * 19)))
        for j in range(26):
            a, r, z = rng.uniform(0, 6.283), rng.uniform(.35, 1) * X, rng.uniform(.45, 1) * h
            q = Vector((math.cos(a) * r, math.sin(a) * r, z))
            k.rod((0, 0, .28), q * .9, .006, 'leaf', .003, 5)
            bm = bmesh.new()
            v = [bm.verts.new(c) for c in ((0, 0, 0), (.05, .1, .03), (.045, .2, .02), (0, .3, -.05), (-.045, .2, .02), (-.05, .1, .03))]
            bm.faces.new((v[0], v[1], v[2], v[3]))
            bm.faces.new((v[0], v[3], v[4], v[5]))
            put(bm, 'leaf', k.g, k.M @ Matrix.Translation(q * .82) @ Matrix.Rotation(a - math.pi / 2, 4, 'Z') @ Matrix.Rotation(rng.uniform(-.2, .8), 4, 'X') @ Matrix.Scale(X / .3, 4))
    elif t == 'pendant':
        z = i.get('z', 1.65 if high < 4 else high - 1.6)
        k.rod((0, 0, z + h), (0, 0, high), .004, 'metal')
        k.turn([(max(.02, X * math.sin(q)), z + h * (1 - math.cos(q)) / 2) for q in [math.pi * j / 18 for j in range(19)]], m('lamp'))
        lamp(k.M @ Vector((0, 0, z + h / 2)), 26, X)
    elif t == 'floor_lamp':
        k.turn([(.14, 0), (.14, .02), (.012, .03), (.012, h - .28)], 'metal')
        k.turn([(X * .95, h - .3), (X * .7, h)], 'lamp')
        lamp(k.M @ Vector((0, 0, h - .15)), 16)
    elif t in ('picture', 'mirror'):
        z = i.get('z', 1.15)
        k.box((-X, -Y, z), (X, Y, z + h), 'metal' if t == 'mirror' else i.get('frame', W), .004)
        if t == 'picture' and i.get('image'):
            STYLE.setdefault('materials', {})[i['image']] = {'kind': 'image', 'texture': i['image']}
            k.box((-X + .022, -Y - .004, z + .022), (X - .022, -Y + .01, z + h - .022), i['image'], 0)
            return
        if t == 'mirror':
            c = k.M @ Vector((0, -Y - .006, z + h / 2))
            MIRRORS.append([*[round(v, 3) for v in c], round(w - .06, 3), round(h - .06, 3), round(math.radians(i.get('rot', 0)), 4)])
        k.box((-X + .03, -Y - .003, z + .03), (X - .03, -Y + .01, z + h - .03), m('art') if t == 'picture' else 'mirror', 0)
    elif t == 'curtain':
        n = int(w / .012)
        bm = bmesh.new()
        r = [[bm.verts.new((-X + w * j / n, math.sin(j * .55) * d * .3, z)) for j in range(n + 1)] for z in (.02, h)]
        for j in range(n):
            bm.faces.new((r[0][j], r[0][j + 1], r[1][j + 1], r[1][j]))
        put(bm, m('white'), k.g, k.M, True)
        k.rod((-X - .05, 0, h), (X + .05, 0, h), .012, 'metal')
    elif t == 'office_chair':
        for j in range(5):
            q = j * 1.2566 + .3
            k.rod((0, 0, .1), (math.cos(q) * .27, math.sin(q) * .27, .065), .016, 'metal', .011, 8)
            k.box((math.cos(q) * .27 - .022, math.sin(q) * .27 - .022, 0), (math.cos(q) * .27 + .022, math.sin(q) * .27 + .022, .055), 'black', .012)
        k.rod((0, 0, .08), (0, 0, .42), .024, 'metal', n=10)
        k.soft((-.25, -.26, .42), (.25, .22, .51), F, .04, .012, 5)
        k.rod((0, .16, .42), (0, .27, .6), .018, 'metal', n=8)
        k.soft((-.22, .22, .56), (.22, .29, h), F, .035, 0, 5)
        if i.get('arms', True):
            for x in (-1, 1):
                k.rod((x * .24, .02, .45), (x * .29, .04, .66), .012, 'metal', n=8)
                k.box((x * .29 - .025, -.14, .66), (x * .29 + .025, .14, .685), 'black', .01)
    elif t == 'planter':
        k.box((-X, -Y, 0), (X, Y, h * .6), W, .008)
        k.box((-X + .02, -Y + .02, h * .6 - .004), (X - .02, Y - .02, h * .6 + .004), 'darkwood', 0)
        rng = np.random.default_rng(int(abs(i['at'][0] * 53 + i['at'][1] * 19)))
        for j in range(int(w * 60)):
            q = Vector((rng.uniform(-X + .06, X - .06), rng.uniform(-Y + .06, Y - .06), h * .6))
            bm = bmesh.new()
            u = rng.uniform(.6, 1.1) * h * .4
            v = [bm.verts.new((x * u, y * u, z * u)) for x, y, z in ((0, 0, 0), (.16, .12, .45), (.1, .3, .85), (0, .5, 1), (-.1, .3, .85), (-.16, .12, .45))]
            bm.faces.new(v[:4])
            bm.faces.new((v[0], *v[3:]))
            put(bm, 'leaf', k.g, k.M @ Matrix.Translation(q) @ Matrix.Rotation(rng.uniform(0, 6.283), 4, 'Z'))
    elif t == 'block':
        z = i.get('z', 0)
        k.box((-X, -Y, z), (X, Y, z + h), W, i.get('bevel', .006))


# ---------------------------------------------------------------- the house itself
GLASS = []
MIRRORS = []
NUDGE = []  # (low corner, high corner, material, move): small shifts made after the light layout is fixed, so finished light still fits


def glass(c, w, h, deg):
    GLASS.append([*[round(v, 3) for v in c], round(w, 3), round(h, 3), round(math.radians(deg), 4)])


def slab(poly, z0, z1, top, under, side, group):
    bm = bmesh.new()
    if sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly))) < 0:
        poly = poly[::-1]
    a, b = [[bm.verts.new((x, y, z)) for x, y in poly] for z in (z0, z1)]
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    for i in range(len(poly)):
        bm.faces.new((a[i - 1], a[i], b[i], b[i - 1]))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.normal_update()
    put(bm, lambda f: top if f.normal.z > .5 else under if f.normal.z < -.5 else side, group)


def house():
    levels = H['levels']
    allp = [p for l in levels for r in l['rooms'] for p in r['poly']]
    bb = [min(p[0] for p in allp), min(p[1] for p in allp), max(p[0] for p in allp), max(p[1] for p in allp)]
    for n, l in enumerate(levels):
        g, z, high, last = f'l{n}', l['z'], l['height'], n == len(levels) - 1
        full = high + l['slab'] if not last else high + .2
        holes = [P.void(H, s) for s in H['stairs'] if s['to'] == l['id']]
        above = [P.void(H, s) for s in H['stairs'] if s['from'] == l['id']]
        within = lambda p: any(P.inside(p, r['poly']) for r in l['rooms'] if not r.get('outdoor'))

        def cuts(poly, H_):
            R = [poly]
            for v in H_:
                R = P.cut(R, v)
            return R
        [P.opening(l, o) for o in l['openings']]  # fill in the usual heights first

        def solid(floor):
            """upright rectangles where a wall really stands on the floor, or reaches the ceiling"""
            out = []
            for w in l['walls']:
                (ax, ay), (bx, by) = w['a'], w['b']
                n_ = math.hypot(bx - ax, by - ay)
                ux, uy = (bx - ax) / n_, (by - ay) / n_
                if min(abs(ux), abs(uy)) > .01:
                    continue
                gaps = sorted((o['at'] - o['width'] / 2, o['at'] + o['width'] / 2) for o in l['openings'] if o['wall'] == w['id'] and (o['sill'] < .01 if floor else o['head'] > w.get('height', high) - .01))
                x = -w['t'] / 2
                for g0, g1 in gaps + [(n_ + w['t'] / 2, 0)]:
                    if g0 > x:
                        p, q, e = (ax + ux * x, ay + uy * x), (ax + ux * g0, ay + uy * g0), w['t'] / 2
                        out.append((min(p[0], q[0]) - e * abs(uy), min(p[1], q[1]) - e * abs(ux), max(p[0], q[0]) + e * abs(uy), max(p[1], q[1]) + e * abs(ux)))
                    x = g1
            return out

        def trim(poly):
            """pull a floor or ceiling back to the wall faces: the part under a wall is black and would show as a dark line"""
            n_, D_ = len(poly), []
            area = sum(poly[j - 1][0] * poly[j][1] - poly[j][0] * poly[j - 1][1] for j in range(n_))
            for j in range(n_):
                p, q = poly[j], poly[(j + 1) % n_]
                m, best = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), 0
                if min(abs(p[0] - q[0]), abs(p[1] - q[1])) > .005:
                    return poly, []
                for w in l['walls']:
                    if (abs(w['a'][0] - w['b'][0]) < .01) == (abs(p[0] - q[0]) < .005) and P.dist(p, q) > .02:
                        a_, b_ = Vector(w['a']), Vector(w['b'])
                        u_ = (b_ - a_).normalized()
                        v_ = Vector(m) - a_
                        if -.01 < v_.dot(u_) < (b_ - a_).length + .01:
                            best = max(best, w['t'] / 2 - abs(v_.x * -u_.y + v_.y * u_.x))
                d_ = Vector((q[0] - p[0], q[1] - p[1])).normalized()
                D_.append((Vector((-d_.y, d_.x)) * (1 if area > 0 else -1), max(0, best - .0005)))
            out, strips = [], []
            for j in range(n_):
                (n0, d0), (n1, d1), p = D_[j - 1], D_[j], Vector(poly[j])
                if abs(n0.dot(n1)) < .5:
                    out.append(list(p + n0 * d0 + n1 * d1))
                else:
                    out += [list(p + n0 * d0), list(p + n1 * d1)] if abs(d0 - d1) > 1e-4 else [list(p + n0 * d0)]
                q = Vector(poly[(j + 1) % n_])
                if d1 > .002:
                    strips.append([list(p), list(q), list(q + n1 * d1), list(p + n1 * d1)][::1 if area > 0 else -1])
            return out, strips

        def shown(poly, floor):
            out, strips = trim(poly)
            for v in solid(floor):
                strips = P.cut(strips, v)
            big = lambda q: max(c[0] for c in q) - min(c[0] for c in q) > .01 and max(c[1] for c in q) - min(c[1] for c in q) > .01
            return [out] + [q for q in strips if len(q) > 2 and big(q)]
        for r in l['rooms']:
            f = r.get('floor', 'paving' if r.get('outdoor') else 'floor')
            for p in [q for v in shown(r['poly'], True) for q in cuts(v, holes)]:
                slab(p, z - (.03 if n else .12), z, f, 'ceiling', 'wall', g)
            if not r.get('open_above') and not r.get('outdoor'):
                for p in [q for v in shown(r['poly'], False) for q in cuts(v, above)]:
                    slab(p, z + r.get('height', high), z + full - (.03 if not last else 0), 'outside', r.get('ceiling', 'ceiling'), 'wall', g)
        BEADS = []
        # walls: whole pieces between openings, plus the parts above and below each opening
        for w in l['walls']:
            a, b, t = Vector(w['a']), Vector(w['b']), w['t']
            L = (b - a).length
            dx = (b - a) / L
            ends = [0, 0]
            for q in l['walls']:
                if q is not w:
                    for e, p in enumerate((w['a'], w['b'])):
                        if min(P.dist(p, q['a']), P.dist(p, q['b'])) < .02:
                            ends[e] = max(ends[e], q['t'] / 2 - .002)
            M = Matrix.Translation((a.x, a.y, z)) @ Matrix.Rotation(math.atan2(dx.y, dx.x), 4, 'Z')
            top = w.get('height', full)
            ops = sorted((o for o in l['openings'] if o['wall'] == w['id']), key=lambda o: o['at'])
            [P.opening(l, o) for o in ops]
            nrm = Vector((-dx.y, dx.x))
            spans, x = [], -ends[0]
            for o in ops:
                p0, p1 = o['at'] - o['width'] / 2, o['at'] + o['width'] / 2
                spans.append((x, p0, 0, top))
                if o['sill'] > .01:
                    spans.append((p0, p1, 0, o['sill']))
                if o['head'] < top - .01:
                    spans.append((p0, p1, o['head'], top))
                x = p1
            spans.append((x, L + ends[1], 0, top))
            for x0, x1, z0, z1 in spans:
                if x1 - x0 < .005:
                    continue
                c = a + dx * max(.05, min(L - .05, (x0 + x1) / 2))
                side = {s: within(c + nrm * s * (t / 2 + .12)) for s in (-1, 1)}
                for part in ('in', 'out'):  # outdoor faces get their own light level, so they are baked separately
                    bm = bmesh.new()
                    bmesh.ops.create_cube(bm, size=1)
                    for v in bm.verts:
                        v.co = [x0 + (v.co.x + .5) * (x1 - x0), v.co.y * t, z0 + (v.co.z + .5) * (z1 - z0)]
                    whole = z0 == 0 and z1 == top
                    if part == 'in':  # faces towards rooms are made below, exactly as large as they can be seen
                        kill = [f for f in bm.faces if abs(f.normal.y) > .5 or (abs(f.normal.x) > .5 and not whole) or (f.normal.z > .5 and z1 >= high) or (f.normal.z < -.5 and z0 == 0)]
                    else:
                        kill = [f for f in bm.faces if abs(f.normal.y) <= .5 or side[1 if f.normal.y > 0 else -1]]
                    bmesh.ops.delete(bm, geom=kill, context='FACES')
                    if bm.faces:
                        put(bm, w.get('material', 'wall') if part == 'in' else w.get('outside', 'outside'), g if part == 'in' else 'ext', M)
                    else:
                        bm.free()
                for s in (-1, 1):
                    if not side[s]:
                        continue
                    runs, y = [(x0, x1)], s * (t / 2 + .003)
                    for q in l['walls']:  # leave out what another wall hides
                        if q is w or abs((q['b'][0] - q['a'][0]) * dx.x + (q['b'][1] - q['a'][1]) * dx.y) > .01:
                            continue
                        v = [(Vector(e) - a) for e in (q['a'], q['b'])]
                        qx, qy = v[0].dot(dx), sorted(e.dot(nrm) for e in v)
                        if qy[0] - t / 2 < y < qy[1] + t / 2:
                            lo, hi_ = qx - q['t'] / 2, qx + q['t'] / 2
                            runs = [e for r0, r1 in runs for e in ((r0, min(r1, lo)), (max(r0, hi_), r1)) if e[1] - e[0] > .004]
                    for r0, r1 in runs:
                        for r_, tip, u_ in ((r0, -ends[0], 1), (r1, L + ends[1], -1)):  # an outside corner gets a small rounded bead
                            zc = min(z1, high)
                            if abs(r_ - tip) < .003 and zc - z0 > .3:
                                c_ = M @ Vector((r_ + u_ * .0045, s * (t / 2 - .0045), 0))
                                if not any((c_ - p).length < .02 for p in BEADS):
                                    BEADS.append(c_)
                                    Kit(M, g).rod((r_ + u_ * .0045, s * (t / 2 - .0045), z0), (r_ + u_ * .0045, s * (t / 2 - .0045), zc), .0064, w.get('material', 'wall'), n=20)
                        at_ = a + dx * (r0 + r1) / 2 + nrm * s * (t / 2 + .12)
                        room = next((r for r in l['rooms'] if P.inside(at_, r['poly'])), {})
                        zt = z1 if room.get('open_above') or room.get('outdoor') else min(z1, room.get('height', high))
                        if zt - z0 < .004:
                            continue
                        bm = bmesh.new()
                        v = [bm.verts.new(e) for e in ((r0, s * t / 2, z0), (r1, s * t / 2, z0), (r1, s * t / 2, zt), (r0, s * t / 2, zt))]
                        bm.faces.new(v if s < 0 else v[::-1])
                        put(bm, w.get('material', 'wall'), g, M)
                        if z0 == 0 and z1 > .15 and STYLE.get('skirting', True):
                            Kit(M, g).box((r0, min(s * t / 2, s * (t / 2 + .012)), 0), (r1, max(s * t / 2, s * (t / 2 + .012)), .08), 'white', 0)
            k = Kit(M, g)
            for o in ops:
                p0, p1, s0, s1, fr = o['at'] - o['width'] / 2, o['at'] + o['width'] / 2, o['sill'], o['head'], o.get('frame', 'metal' if o['type'] in ('window', 'slider') else 'wood')
                if o['type'] == 'opening':
                    continue
                D, f = (t / 2 + .01, .04) if o['type'] == 'door' or t <= .12 else (.035, .045)  # doors and glass in a thin partition share one frame size
                side = [o['type'] != 'window' or not any(abs(v['at'] + n * v['width'] / 2 - e) < .005 for v in ops if v is not o and v['type'] != 'opening') for e, n in ((p0, 1), (p1, -1))]
                if side[0]:  # glass that meets a door leans on the door's post
                    k.box((p0, -D, s0), (p0 + f, D, s1), fr, .003)
                if side[1]:
                    k.box((p1 - f, -D, s0), (p1, D, s1), fr, .003)
                x0, x1 = p0 + f * side[0], p1 - f * side[1]
                k.box((x0, -D, s1 - f), (x1, D, s1), fr, .003)
                if o['type'] == 'window':
                    k.box((x0, -D, s0), (x1, D, s0 + f), fr, .003)
                if o['type'] in ('window', 'slider'):
                    c = max(1, round(o['width'] / .95))
                    c = max(2, c) if o['type'] == 'slider' else c if o.get('posts', True) else 1
                    for j in range(1, c):
                        x = p0 + (p1 - p0) * j / c
                        k.box((x - .02, -.03, s0 + .01), (x + .02, .03, s1 - f), fr, .003)
                    e = p1 if o['type'] == 'window' else p0 + (p1 - p0) * (c - max(1, c // 2)) / c  # a slider stands half open so people can walk through
                    q = M @ Vector(((p0 + e) / 2, 0, (s0 + s1) / 2))
                    glass(q, e - p0, s1 - s0, math.degrees(math.atan2(dx.y, dx.x)))
        for u in l['guards']:
            a, b = Vector(u['a']), Vector(u['b'])
            n_ = (b - a).length
            deg = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
            k = Kit(Matrix.Translation((a.x, a.y, z)) @ Matrix.Rotation(math.radians(deg), 4, 'Z'), g)
            k.box((0, -.025, .98), (n_, .025, 1.02), u.get('rail', 'metal'), .005)
            for j in range(int(n_ / 1.4) + 2):
                x = min(n_, j * n_ / (int(n_ / 1.4) + 1))
                k.box((x - .015, -.015, 0), (x + .015, .015, .98), 'metal', .003)
            glass(k.M @ Vector((n_ / 2, 0, .53)), n_, .86, deg)
        for i in l['items']:
            M = Matrix.Translation((*i['at'], z)) @ Matrix.Rotation(math.radians(i.get('rot', 0)), 4, 'Z')
            piece(i, Kit(M, g), next((r.get('height', high) for r in l['rooms'] if P.inside(i['at'], r['poly'])), high))
        for r in l['rooms']:  # ceiling spots, about one for every 5 m2
            if r.get('outdoor') or r.get('open_above') or r.get('spots') is False:
                continue
            X, Y = [p[0] for p in r['poly']], [p[1] for p in r['poly']]
            nx, ny = max(1, round((max(X) - min(X)) / 2.2)), max(1, round((max(Y) - min(Y)) / 2.2))
            for a in range(nx):
                for b in range(ny):
                    q = (min(X) + (max(X) - min(X)) * (a + .5) / nx, min(Y) + (max(Y) - min(Y)) * (b + .5) / ny)
                    if P.inside(q, r['poly']) and not any(v[0] - .1 < q[0] < v[2] + .1 and v[1] - .1 < q[1] < v[3] + .1 for v in above):
                        c = z + r.get('height', high)
                        spot(Kit(Matrix.Translation((*q, c)), g))
                        lamp(Vector((*q, c - .03)), 14, .1, 'SPOT')
    for s in H['stairs']:
        g = f"l{next(n for n, l in enumerate(levels) if l['id'] == s['from'])}"
        L, w = s['line'], s['width']
        k0 = Kit(Matrix(), g)
        i = 1
        floor = L[0][2]
        while i < len(L):
            p, q = L[i - 1], L[i]
            n_ = P.dist(p, q)
            a = math.atan2(q[1] - p[1], q[0] - p[0])
            if q[2] - p[2] > .01:
                k = Kit(Matrix.Translation(p) @ Matrix.Rotation(a, 4, 'Z'), g)
                c = max(1, round((q[2] - p[2]) / .17))
                rise, go = (q[2] - p[2]) / c, n_ / c
                for j in range(c):
                    lo = floor - p[2] if s.get('solid', True) and p[2] - floor < .5 else j * rise - .16
                    k.box((j * go, -w / 2, lo), ((j + 1) * go, w / 2, (j + 1) * rise - .035), s.get('body', 'wall'), 0)
                    k.box((j * go - .02, -w / 2, (j + 1) * rise - .035), ((j + 1) * go, w / 2, (j + 1) * rise), s.get('material', 'stair'), .004)
                for sd in {'left': (1,), 'right': (-1,), 'both': (1, -1), 'none': ()}[s.get('rail', 'right')]:
                    y = sd * (w / 2 - .04)
                    k.rod((0, y, rise + .9), (n_, y, c * rise + .9), .02, 'metal')
                    for j in range(0, c, 1 if s.get('balusters') else 3):
                        k.rod(((j + .5) * go, y, (j + 1) * rise), ((j + .5) * go, y, (j + 1.5) * rise + .9), .009, 'metal')
                i += 1
            else:
                j = i
                while j + 1 < len(L) and abs(L[j + 1][2] - q[2]) < .01:
                    j += 1
                v = P.corridor([x[:2] for x in L[i - 1:j + 1]], w)
                k0.box((v[0], v[1], q[2] - .16), (v[2], v[3], q[2] - .035), s.get('body', 'wall'), 0)
                k0.box((v[0], v[1], q[2] - .035), (v[2], v[3], q[2]), s.get('material', 'stair'), .004)
                i = j + 1
    e = 9
    slab([[bb[0] - e, bb[1] - e], [bb[2] + e, bb[1] - e], [bb[2] + e, bb[3] + e], [bb[0] - e, bb[3] + e]], -.3, -.05, STYLE.get('ground', 'garden'), 'garden', 'garden', 'ext')
    extra = os.path.join(PROJ, 'extra.py')  # pieces the library does not have
    if os.path.exists(extra):
        exec(compile(open(extra, encoding='utf-8').read(), extra, 'exec'), dict(globals()))
    return bb


# ---------------------------------------------------------------- light
SUN = {'day': (215, 48), 'gold': (262, 13), 'eve': (285, -4)}


def sunway(hour):
    """the direction sunlight travels, and its compass angle on the drawing"""
    az, el = H.get('sun', {}).get(hour, SUN[hour])
    a, e = math.radians(az - H.get('north', 0)), math.radians(el)  # north: degrees the drawing's up is turned clockwise from true north
    return Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e))), a, el


def light():
    way, a, el = sunway(HOUR)
    power, col, sky, lamps = {'day': (3.6, (1, .95, .88), .16, .35), 'gold': (3.4, (1, .68, .38), .15, .9), 'eve': (0, (1, 1, 1), .16, 1)}[HOUR]
    w = bpy.data.worlds.new('w')
    S.world = w
    w.use_nodes = True
    N, L = w.node_tree.nodes, w.node_tree.links
    B = N['Background']
    if HOUR == 'eve':
        tc, sp, r = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeSeparateXYZ'), N.new('ShaderNodeValToRGB')
        L.new(tc.outputs['Generated'], sp.inputs[0])
        L.new(sp.outputs[2], r.inputs[0])
        E = r.color_ramp.elements
        E[0].position, E[0].color, E[1].position, E[1].color = 0, (.85, .42, .25, 1), .75, (.035, .07, .2, 1)
        m = E.new(.18)
        m.color = (.25, .28, .48, 1)
        L.new(r.outputs[0], B.inputs[0])
        B.inputs[1].default_value = .55
    else:
        t = N.new('ShaderNodeTexSky')
        kinds = [e.identifier for e in t.bl_rna.properties['sky_type'].enum_items]
        t.sky_type = next(k for k in ('MULTIPLE_SCATTERING', 'NISHITA', 'SINGLE_SCATTERING', 'HOSEK_WILKIE') if k in kinds)
        for k, v in (('sun_disc', False), ('sun_elevation', math.radians(el)), ('sun_rotation', a)):
            if hasattr(t, k):
                setattr(t, k, v)
        L.new(t.outputs[0], B.inputs[0])
        B.inputs[1].default_value = sky
    real = os.path.join(PROJ, 'images', f'sky-{HOUR}.exr')  # the person's own sky, if there is one
    real = real if os.path.exists(real) else os.path.join(LIB, f'{HOUR}.exr')
    if os.path.exists(real):  # a photographed sky, turned so its sun stands where the sun of this hour stands
        im = bpy.data.images.load(real)
        iw, ih = im.size
        px = np.empty(iw * ih * 4, np.float32)
        im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        px, f_ = px.reshape(ih, iw, 4)[:, :, :3], max(1, iw // 2048)
        px = px[:ih // f_ * f_, :iw // f_ * f_].reshape(ih // f_, f_, iw // f_, f_, 3).mean((1, 3))
        ih, iw = px.shape[:2]
        lum, up_ = px.mean(2), slice(ih // 2 + 2, None)
        row, c_ = np.unravel_index(np.argmax(lum[up_]), lum[up_].shape)
        turn = (.5 - (c_ + .5) / iw) * 2 * math.pi - math.atan2(-way.y, -way.x)
        top_ = 7 * np.median(lum[up_])
        px *= np.minimum(1, top_ / np.maximum(lum, 1e-6))[:, :, None]  # the sun itself is a lamp, so shadows stay clean
        wt = np.cos((np.arange(ih) + .5) / ih * math.pi - math.pi / 2)[:, None]
        px *= {'eve': .08}.get(HOUR, .26) / float((px.mean(2) * wt)[up_].sum() / (wt * np.ones(iw))[up_].sum())
        sk = bpy.data.images.new('sky', iw, ih, float_buffer=True, alpha=False)
        sk.pixels.foreach_set(np.concatenate([px, np.ones((ih, iw, 1), np.float32)], 2).astype(np.float32).ravel())
        sk.update()
        tc, mp, en = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeMapping'), N.new('ShaderNodeTexEnvironment')
        en.image, mp.inputs['Rotation'].default_value = sk, (0, 0, turn)
        L.new(tc.outputs['Generated'], mp.inputs[0])
        L.new(mp.outputs[0], en.inputs[0])
        L.new(en.outputs[0], B.inputs[0])
        B.inputs[1].default_value = 1
        say(f'Photographed sky, sun at {(row + .5) / ih * 180:.0f} degrees, turned {math.degrees(turn) % 360:.0f}')
        s = bpy.data.lights.new('sun', 'SUN')
        s.energy, s.color, s.angle = power, col, math.radians(1.2)
        o = bpy.data.objects.new('sun', s)
        S.collection.objects.link(o)
        o.rotation_euler = way.to_track_quat('-Z', 'Y').to_euler()
    for p, e, size, kind in LAMPS:
        l = bpy.data.lights.new('l', kind)
        l.energy, l.color, l.shadow_soft_size = e * lamps * (3.2 if kind == 'SPOT' else 1), (1, .84, .66), size
        if kind == 'SPOT':
            l.spot_size, l.spot_blend = 2.3, 1
        o = bpy.data.objects.new('l', l)
        o.location = p
        S.collection.objects.link(o)


def cycles(samples):
    S.render.engine = 'CYCLES'
    C = S.cycles
    C.samples, C.use_adaptive_sampling, C.adaptive_threshold, C.max_bounces = samples, True, .015, 7
    C.sample_clamp_indirect = 6
    p = bpy.context.preferences.addons['cycles'].preferences
    for k in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            p.compute_device_type = k
            p.get_devices()
        except Exception:
            continue
        if any(d.type == k for d in p.devices):
            for d in p.devices:
                d.use = d.type == k
            C.device = 'GPU'
            return say('Rendering on the graphics card')
    say('No supported graphics card was found, so this will be slow')


def view(scene, ev):
    v = scene.view_settings
    v.view_transform = 'AgX'
    try:
        v.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    v.exposure = ev


def level(px, target):
    """exposure that brings the middle brightness of a picture to the target"""
    q = px[:, :3] @ np.array((.2126, .7152, .0722), dtype=np.float32)
    q = q[q > 1e-5]
    if len(q):  # leave out surfaces nobody sees, such as the undersides of desks and the backs of cabinets
        q = q[q > np.percentile(q, 90) * .12]
    return float(np.clip(math.log2(target / max(1e-5, np.median(q))), -6, 7)) if len(q) else 0


# ---------------------------------------------------------------- finished parts: joined, unwrapped, measured
def groups():
    G = {}
    for o in list(S.objects):
        if o.type == 'MESH' and o['g'] != 'veg':
            G.setdefault(o['g'], []).append(o)
    R = {}
    for g, L in G.items():  # big levels are shared between up to five pictures so detail stays sharp
        size = sum(p.area for o in L for p in o.data.polygons)
        n = 1 if g == 'ext' else min(10, max(1, math.ceil(size / 260)))
        c = [sum((Vector(q) for q in o.bound_box), Vector()) / 8 for o in L]
        k = 0 if max(v.x for v in c) - min(v.x for v in c) > max(v.y for v in c) - min(v.y for v in c) else 1
        order = sorted(range(len(L)), key=lambda i: c[i][k])
        run, part = 0, 0
        for i in order:
            R.setdefault(g + 'abcdefghij'[part] if n > 1 else g, []).append(L[i])
            run += sum(p.area for p in L[i].data.polygons)
            if run > size / n * (part + 1) and part < n - 1:
                part += 1
    return R


def select(L):
    bpy.ops.object.select_all(action='DESELECT')
    for x in L:
        x.select_set(True)
    bpy.context.view_layer.objects.active = L[0]


def join():
    out = []
    for g, L in sorted(groups().items()):
        select(L)
        bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = o.data.name = g
        me, nl = o.data, len(o.data.loops)
        puv, own = np.zeros(nl * 2, np.float32), np.zeros(len(me.polygons), np.int32)
        if 'puv' in me.uv_layers and 'own' in me.attributes:
            me.uv_layers['puv'].data.foreach_get('uv', puv)
            me.attributes['own'].data.foreach_get('value', own)
        while o.data.uv_layers:  # a piece may bring its own, and only the light's layout may be exported
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name='bake')
        select([o])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')
        o.data.polygons.foreach_set('select', own == 0)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.0014, area_weight=0, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        if own.any():
            thick = np.zeros(len(me.polygons), np.int32)
            if 'dense' in me.attributes:
                me.attributes['dense'].data.foreach_get('value', thick)
            lt = np.empty(len(o.data.polygons), np.int32)
            o.data.polygons.foreach_get('loop_total', lt)
            cur = np.empty(nl * 2, np.float32)
            o.data.uv_layers['bake'].data.foreach_get('uv', cur)
            cur = np.where(np.repeat(own > 0, lt)[:, None], puv.reshape(-1, 2) * .02, cur.reshape(-1, 2))
            o.data.uv_layers['bake'].data.foreach_set('uv', cur.ravel().astype(np.float32))
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.select_all(action='SELECT')
            bpy.ops.uv.average_islands_scale()
            bpy.ops.object.mode_set(mode='OBJECT')
            o.data.uv_layers['bake'].data.foreach_get('uv', cur := np.empty(nl * 2, np.float32))
            cur = cur.reshape(-1, 2) * np.where(np.repeat(thick > 0, lt), 2.4, 1)[:, None]
            o.data.uv_layers['bake'].data.foreach_set('uv', cur.ravel().astype(np.float32))
        pic = {j for j, x in enumerate(o.data.materials) if x and x.get('kind') == 'image'}
        me, uv = o.data, np.empty(len(o.data.loops) * 2, dtype=np.float32)
        me.uv_layers['bake'].data.foreach_get('uv', uv)
        uv, small, polys = uv.reshape(-1, 2), 5 / 4096, me.polygons
        for isle in mesh_linked_uv_islands(me):
            q = np.concatenate([np.arange(polys[f].loop_start, polys[f].loop_start + polys[f].loop_total) for f in isle])
            lo, hi = uv[q].min(0), uv[q].max(0)
            z = np.maximum(1, small / np.maximum(hi - lo, 1e-7))  # nothing thinner than a few dots, or it picks up its neighbours' colours
            if polys[isle[0]].material_index in pic and polys[isle[0]].area > .05:
                z = np.array((3, 3))  # pictures get more detail than plain walls
            uv[q] = (lo + hi) / 2 + (uv[q] - (lo + hi) / 2) * np.minimum(z, 400)
        me.uv_layers['bake'].data.foreach_set('uv', uv.ravel())
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=False, margin_method='FRACTION', margin=.0014, shape_method='AABB')
        bpy.ops.object.mode_set(mode='OBJECT')
        for lo, hi, mat, move in NUDGE:
            j = {i for i, x in enumerate(o.data.materials) if x and x.name.split('.')[0] == mat}
            for i in {i for f in o.data.polygons if f.material_index in j for i in f.vertices}:
                c = o.data.vertices[i].co
                if all(a <= b <= d for a, b, d in zip(lo, c, hi)):
                    o.data.vertices[i].co = c + Vector(move)
        out.append(o)
    return out


def grid(objs, z, bb):
    """10 cm cells where there is a floor and nothing between shin and head height"""
    x0, y0 = bb[0] - 3, bb[1] - 3
    w, h = round((bb[2] - bb[0] + 6) * 10), round((bb[3] - bb[1] + 6) * 10)
    hit, floor = np.zeros((h, w), bool), np.zeros((h, w), bool)
    T = []
    for o in objs:
        me = o.data
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get('co', v)
        t = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
        me.loop_triangles.foreach_get('vertices', t)
        T.append(v.reshape(-1, 3)[t.reshape(-1, 3)])
    for cx, cy, cz, a, b, r in GLASS:
        c, s = math.cos(r) * a / 2, math.sin(r) * a / 2
        q = [(cx - c, cy - s, cz - b / 2), (cx + c, cy + s, cz - b / 2), (cx + c, cy + s, cz + b / 2), (cx - c, cy - s, cz + b / 2)]
        T.append(np.array([[q[0], q[1], q[2]], [q[0], q[2], q[3]]], dtype=np.float32))
    T = np.concatenate(T)
    for lo, hi, m in ((z + .22, z + 1.75, hit), (z - .09, z + .06, floor)):
        for t in T[(T[:, :, 2].max(1) > lo) & (T[:, :, 2].min(1) < hi)]:
            a, b = t.min(0), t.max(0)
            if b[0] < x0 or a[0] > x0 + w / 10 or b[1] < y0 or a[1] > y0 + h / 10:
                continue
            e = max(np.linalg.norm(t[1] - t[0]), np.linalg.norm(t[2] - t[0]), np.linalg.norm(t[2] - t[1]))
            n = min(900, int(e / .06) + 2)
            u, q = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
            ok = u + q <= 1
            p = t[0] + u[ok][:, None] * (t[1] - t[0]) + q[ok][:, None] * (t[2] - t[0])
            p = p[(p[:, 2] >= lo) & (p[:, 2] <= hi)]
            i, j = ((p[:, 0] - x0) * 10).astype(int), ((p[:, 1] - y0) * 10).astype(int)
            k = (i >= 0) & (i < w) & (j >= 0) & (j < h)
            m[j[k], i[k]] = True
    f = floor & ~hit
    return dict(x0=round(x0, 3), y0=round(y0, 3), w=w, h=h, rows=[''.join('1' if c else '0' for c in r) for r in f])


def bake(objs, size, samples):
    cycles(samples)
    S.cycles.use_denoising = False
    k = S.render.bake
    k.use_pass_direct = k.use_pass_indirect = k.use_pass_diffuse = k.use_pass_emit = True
    k.use_pass_glossy = k.use_pass_transmission = False
    k.margin, k.use_clear, k.normal_space = 0, True, 'OBJECT'  # the gaps are filled after the noise cleanup, so noise is never smeared into them
    # finished parts wait in a folder named after this exact house, so a render that was cut short carries on where it stopped
    tag = hashlib.md5(f'{HOUR} {size} {samples}'.encode())
    for q in [os.path.join(PROJ, 'house.json'), os.path.join(PROJ, 'extra.py'), os.path.abspath(__file__), os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fine.py'), *sorted(glob.glob(os.path.join(glob.escape(PROJ), 'images', 'art*')))]:
        if os.path.exists(q):
            tag.update(open(q, 'rb').read())
    hold = os.path.join(tempfile.gettempdir(), 'hs-' + tag.hexdigest()[:12])
    os.makedirs(hold, exist_ok=True)
    say(f'Unfinished work is kept in {hold}')
    left = [o for o in objs if not os.path.exists(os.path.join(hold, f'{o.name}-{HOUR}.exr.ok'))]
    need, free = len(left) * size * size * 40 / 1e9 + 1.5, shutil.disk_usage(hold).free / 1e9
    if free < need:
        sys.exit(f'Not enough disk space: this render needs about {need:.1f} GB free and there is {free:.1f} GB.')
    for o in objs:
        f = os.path.join(hold, f'{o.name}-{HOUR}.exr')
        if o not in left:
            say(f'{HOUR}: {o.name} was already lit')
            continue
        im = bpy.data.images.new('bk_' + o.name, size, size, float_buffer=True, alpha=False)
        for m in {x for x in o.data.materials if x}:
            n = m.node_tree.nodes.get('BK') or m.node_tree.nodes.new('ShaderNodeTexImage')
            n.name, n.image = 'BK', im
            m.node_tree.nodes.active = n
        select([o])
        t = time.time()
        bpy.ops.object.bake(type='COMBINED')
        px = np.empty(size * size * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        im.filepath_raw, im.file_format = f, 'OPEN_EXR'
        im.save()
        bpy.data.images.remove(im)
        for what in ('albedo', 'normal'):  # plain colour and direction tell the cleanup what is surface and what is noise
            S.cycles.samples = 4
            g = bpy.data.images.new('g', size, size, float_buffer=True, alpha=False)
            for m in {x for x in o.data.materials if x}:
                m.node_tree.nodes['BK'].image = g
            bpy.ops.object.bake(**({'type': 'DIFFUSE', 'pass_filter': {'COLOR'}} if what == 'albedo' else {'type': 'NORMAL'}))
            q = np.empty(size * size * 4, dtype=np.float32)
            g.pixels.foreach_get(q)
            if what == 'albedo':
                alb = q
            if what == 'normal':
                q = q.reshape(-1, 4)
                seen, tone_ = q[:, :3].sum(1) > .01, np.maximum(alb.reshape(-1, 4)[:, :3].sum(1), .02)
                lit = px.reshape(-1, 4)[:, :3].sum(1) / tone_
                # a surface that runs inside a wall or under another piece gets no light; treat it as a gap, so its black never shows at the joint
                dark = (seen & (tone_ > .16) & (lit < .012 * np.median(lit[seen]))).reshape(size, size)
                for _ in range(2 if size > 3000 else 1):  # and the dots right beside it, which catch half of that black
                    dark = dark | np.roll(dark, 1, 0) | np.roll(dark, -1, 0) | np.roll(dark, 1, 1) | np.roll(dark, -1, 1)
                np.save(f + '.npy', seen & ~dark.ravel())
                q[:, :3] = np.where(q[:, :3].sum(1, keepdims=True) > .01, q[:, :3] * 2 - 1, 0)
                g.pixels.foreach_set(q.ravel())
            g.filepath_raw, g.file_format = f'{f}-{what}.exr', 'OPEN_EXR'
            g.save()
            bpy.data.images.remove(g)
        S.cycles.samples = samples
        np.save(f + '.mid.npy', px.reshape(-1, 4)[::7])
        open(f + '.ok', 'w').close()
        say(f'{HOUR}: {o.name} lit in {time.time() - t:.0f} s')
    names = [o.name for o in objs]
    json.dump(dict(hold=hold, size=size, parts=names), open(os.path.join(WORK, f'light-{HOUR}.json'), 'w'))
    return exposure(hold, size, names)


def exposure(hold, size, names):
    keep_ev = os.path.join(WORK, f'ev-{HOUR}.json')
    if os.environ.get('SAME_EV'):  # parts rendered in separate runs must share one exposure
        return json.load(open(keep_ev))
    mid = {}
    for n in names:
        f = os.path.join(hold, f'{n}-{HOUR}.exr')
        if not os.path.exists(f + '.mid.npy'):
            im = bpy.data.images.load(f)
            px = np.empty(size * size * 4, dtype=np.float32)
            im.pixels.foreach_get(px)
            bpy.data.images.remove(im)
            np.save(f + '.mid.npy', px.reshape(-1, 4)[::7])
            del px
        mid[n] = np.load(f + '.mid.npy')
    tone = STYLE.get('brightness', {}).get(HOUR, 0)
    ev = {'in': level(np.concatenate([p for n, p in mid.items() if n != 'ext']), {'day': .6, 'gold': .5, 'eve': .32}[HOUR]) + tone, 'ext': max(level(mid['ext'], {'day': .22, 'gold': .16, 'eve': .06}[HOUR]), {'day': 2.1, 'gold': 3.2, 'eve': 3.0}[HOUR]) + tone}
    json.dump(ev, open(keep_ev, 'w'))
    return ev


def finish():
    """clean up the noise and set the photographic tone. It runs without the house loaded and in tiles, so it needs little memory"""
    J = json.load(open(os.path.join(WORK, f'light-{HOUR}.json')))
    size, step, lap = J['size'], 1024, 96
    ev = exposure(J['hold'], size, J['parts'])
    for n in J['parts']:
        f, t = os.path.join(J['hold'], f'{n}-{HOUR}.exr'), time.time()
        if os.path.exists(f + '.done'):
            say(f'{HOUR}: {n} was already cleaned up')
            continue
        whole = np.zeros((size, size, 4), np.float32)
        three = []
        for x in ('', '-albedo.exr', '-normal.exr'):
            im = bpy.data.images.load(f + x)
            px = np.empty(size * size * 4, dtype=np.float32)
            im.pixels.foreach_get(px)
            bpy.data.images.remove(im)
            three.append(px.reshape(size, size, 4)[:, :, :3].astype(np.float16))
            del px
        for y in range(0, size, step):
            for x in range(0, size, step):
                x0, y0, x1, y1 = max(0, x - lap), max(0, y - lap), min(size, x + step + lap), min(size, y + step + lap)
                w, h, b = x1 - x0, y1 - y0, os.path.join(TMP, 'tile.exr')
                for k, q in zip(('', '-albedo.exr', '-normal.exr'), three):
                    im = bpy.data.images.new('tile', w, h, float_buffer=True, alpha=False)
                    c = np.ones((h, w, 4), np.float32)
                    c[:, :, :3] = q[y0:y1, x0:x1]
                    im.pixels.foreach_set(c.ravel())
                    im.filepath_raw, im.file_format = b + k, 'OPEN_EXR'
                    im.save()
                    bpy.data.images.remove(im)
                d = os.path.join(TMP, 'tile.png')
                develop(b, d, w, h, ev['ext' if n == 'ext' else 'in'], guides=b)
                im = bpy.data.images.load(d)
                im.colorspace_settings.name = 'Non-Color'
                c = np.empty(w * h * 4, dtype=np.float32)
                im.pixels.foreach_get(c)
                bpy.data.images.remove(im)
                X, Y = min(size, x + step), min(size, y + step)
                whole[y:Y, x:X] = c.reshape(h, w, 4)[y - y0:Y - y0, x - x0:X - x0]
        del three
        out = os.path.join(WORK, f'{n}-{HOUR}.png')
        save_png(whole, size, size, out)
        del whole
        fill(out, np.load(f + '.npy').reshape(size, size), max(6, size // 200))
        open(f + '.done', 'w').close()
        say(f'{HOUR}: {n} cleaned up in {time.time() - t:.0f} s')
        if n != J['parts'][-1]:  # Blender keeps a little memory after every tile, so make.py starts it afresh for the next part
            return
    shutil.rmtree(J['hold'], ignore_errors=True)


def fill(path, ok, steps, trim=True):
    """grow every surface outwards into the gaps, so no dark line shows where two surfaces meet"""
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = 'Non-Color'
    h, w = ok.shape
    px = np.empty(h * w * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    px, ok = px.reshape(h * w, 4), np.pad(ok, 1).ravel()
    W_ = w + 2
    near = np.array([-1, 1, -W_, W_, -W_ - 1, -W_ + 1, W_ - 1, W_ + 1])
    inner = np.pad(np.ones((h, w), bool), 1).ravel()
    at = lambda q: (q // W_ - 1) * w + q % W_ - 1
    if trim:  # the outermost dots catch light from behind their surface, so give them the colour just inside instead
        core, touch = ok.copy(), np.zeros_like(ok)
        spots = np.flatnonzero(ok)
        for d in near:
            core[spots] &= ok[spots + d]
        rim = spots[~core[spots]]
        for d in near:
            touch[rim] |= core[rim + d]
        ok[rim[touch[rim]]] = False
    mean = px[ok[inner]].mean(0)
    edge = np.flatnonzero(ok)
    for _ in range(steps):
        q = np.unique((edge[:, None] + near).ravel())
        q = q[inner[q] & ~ok[q]]
        if not len(q):
            break
        total, n = np.zeros((len(q), 4), np.float32), np.zeros((len(q), 1), np.float32)
        for d in near:
            y = ok[q + d]
            total[y] += px[at(q[y] + d)]
            n[y] += 1
        px[at(q)] = total / n
        ok[q] = True
        edge = q
    px[~ok[inner]] = mean
    save_png(px, w, h, path)


GLOSS = {'tile': (.045, 3), 'planks': (.045, 2), 'herringbone': (.05, 4.5), 'wood': (.045, 2), 'marble': (.05, 3), 'travertine': (.04, 3), 'image': (.045, 0), 'metal': (.06, 0), 'paint': (.045, 0), 'fabric': (0, 1), 'plaster': (0, 4), 'mirror': (0, 0), 'glow': (0, 0), 'ground': (0, 0), 'art': (0, 0)}


def gloss(objs, size):
    """how shiny each surface is, for the live reflections: red is strength, green is roughness, blue is the kind of grain"""
    def ready(o):  # keep a finished picture only if it belongs to this model and this size
        f = os.path.join(WORK, f'{o.name}-gloss.png')
        if not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(os.path.join(WORK, 'house.blend')):
            return False
        with open(f, 'rb') as h:
            return int.from_bytes(h.read(20)[16:20], 'big') == size
    todo = [o for o in objs if not ready(o)]
    back = []
    for m in {x for o in todo for x in o.data.materials if x}:
        N, L = m.node_tree.nodes, m.node_tree.links
        end = next(n for n in N if n.type == 'OUTPUT_MATERIAL')
        back.append((L, end, end.inputs[0].links[0].from_socket))
        s, grain = GLOSS.get(m['kind'], (0, 0))
        r = m['rough']
        if m.name.split('.')[0] == 'steel':
            s = .45
        s = 0 if r > .84 else s
        e, c, n, g = N.new('ShaderNodeEmission'), N.new('ShaderNodeCombineColor'), N.new('ShaderNodeTexNoise'), N.new('ShaderNodeMapRange')
        q = N.new('ShaderNodeNewGeometry')
        L.new(q.outputs['Position'], n.inputs['Vector'])
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = 3.5, 7  # smudges: some spots are duller than others
        L.new(n.outputs[0], g.inputs[0])
        for j, v in enumerate((.35, .7, max(.03, r - .1), min(1, r + .14))):
            g.inputs[j + 1].default_value = v
        c.inputs[0].default_value, c.inputs[2].default_value = s / .6, .1 + grain * .2
        L.new(g.outputs[0], c.inputs[1])
        if m['kind'] in ('wood', 'planks'):
            gr, k = N.new('ShaderNodeAttribute'), N.new('ShaderNodeMath')
            gr.attribute_name, k.operation = 'gr', 'MULTIPLY_ADD'
            L.new(gr.outputs['Fac'], k.inputs[0])
            k.inputs[1].default_value, k.inputs[2].default_value = .2, .1
            L.new(k.outputs[0], c.inputs[2])
        L.new(c.outputs[0], e.inputs[0])
        L.new(e.outputs[0], end.inputs[0])
    S.cycles.samples = 1
    for o in todo:
        im = bpy.data.images.new('gl', size, size, float_buffer=True, alpha=False)
        for m in {x for x in o.data.materials if x}:
            n = m.node_tree.nodes.get('BK') or m.node_tree.nodes.new('ShaderNodeTexImage')
            n.name, n.image = 'BK', im
            m.node_tree.nodes.active = n
        select([o])
        bpy.ops.object.bake(type='EMIT')
        px = np.empty(size * size * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        save_png(px, size, size, os.path.join(WORK, f'{o.name}-gloss.png'))
        fill(os.path.join(WORK, f'{o.name}-gloss.png'), px.reshape(size, size, 4)[:, :, 2] > .05, max(6, size // 200), False)
    for L, end, s in back:
        L.new(s, end.inputs[0])


def save_png(px, w, h, path):
    im = bpy.data.images.new('save', w, h, alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    px = px.reshape(-1, 4)
    px[:, 3] = 1
    im.pixels.foreach_set(px.ravel())
    f = os.path.join(TMP, 'save.png')
    im.filepath_raw, im.file_format = f, 'PNG'
    im.save()
    bpy.data.images.remove(im)
    keep(f, path)


def develop(src, dst, w, h, ev, clean=True, guides=None):
    """noise cleanup and photographic tone, with Blender's own tools"""
    s = bpy.data.scenes.new('dev')
    view(s, ev)
    t = bpy.data.node_groups.new('dev', 'CompositorNodeTree') if hasattr(s, 'compositing_node_group') else None
    if t:
        s.compositing_node_group = t
        t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        end = t.nodes.new('NodeGroupOutput')
    else:
        s.use_nodes = True
        t = s.node_tree
        t.nodes.clear()
        end = t.nodes.new('CompositorNodeComposite')
    a = t.nodes.new('CompositorNodeImage')
    a.image = bpy.data.images.load(src)
    out = a.outputs[0]
    if clean:
        d = t.nodes.new('CompositorNodeDenoise')
        t.links.new(out, d.inputs[0])
        for j, what in enumerate(('albedo', 'normal') if guides else ()):
            g = t.nodes.new('CompositorNodeImage')
            g.image = bpy.data.images.load(f'{guides}-{what}.exr')
            g.image.colorspace_settings.name = 'Non-Color'
            t.links.new(g.outputs[0], d.inputs[j + 1])
        out = d.outputs[0]
    t.links.new(out, end.inputs[0])
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
    s.collection.objects.link(c)
    s.camera = c
    r = s.render
    r.engine = 'CYCLES'
    s.cycles.samples = 1
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.image_settings.file_format = 'PNG'
    r.filepath = os.path.join(TMP, 'dev.png')
    bpy.ops.render.render(write_still=True, scene=s.name)
    keep(os.path.join(TMP, 'dev.png'), dst)
    for im in {n.image for n in t.nodes if n.type == 'IMAGE' and n.image}:  # each of these is a quarter of a gigabyte
        bpy.data.images.remove(im)
    bpy.data.scenes.remove(s)
    if t and t.name in bpy.data.node_groups:
        bpy.data.node_groups.remove(t)


def shoot(cam_data, M, w, h, dst, target, samples, ev=None):
    c = bpy.data.objects.new('cam', cam_data)
    c.matrix_world = M
    S.collection.objects.link(c)
    S.camera = c
    r = S.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.image_settings.file_format = 'OPEN_EXR'
    S.cycles.samples = samples
    S.cycles.use_denoising = False
    f = os.path.join(TMP, 'shot.exr')
    r.filepath = f
    bpy.ops.render.render(write_still=True)
    if ev is None:
        im = bpy.data.images.load(f)
        px = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(px)
        ev = level(px.reshape(w * h, -1)[::3], target)
        bpy.data.images.remove(im)
    develop(f, dst, w, h, ev)
    os.remove(f)
    bpy.data.objects.remove(c)


def sky(ev):
    for o in list(S.objects):
        if o.type == 'MESH':
            o.hide_render = True
    garden()
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=900, segments=96)
    o = put(bm, STYLE.get('ground', 'garden'), 'sky', Matrix.Translation((0, 0, -.05)))
    cam = bpy.data.cameras.new('p')
    cam.type = 'PANO'
    for q in (cam, getattr(cam, 'cycles', None)):
        try:
            q.panorama_type = 'EQUIRECTANGULAR'
        except (AttributeError, TypeError):
            pass
    cam.clip_end = 2000
    shoot(cam, Matrix.Translation((0, 0, 1.6)) @ Matrix.Rotation(math.pi / 2, 4, 'X'), *((6144, 3072) if A[3] == 'final' else (2048, 1024)), os.path.join(WORK, f'sky-{HOUR}.png'), 0, 40 if A[3] == 'final' else 16, ev)  # same exposure as the garden, so the ground meets the horizon
    bpy.data.objects.remove(o)


# ---------------------------------------------------------------- what make.py asks for
T0 = time.time()
if DO == 'finish':
    finish()
    shutil.rmtree(TMP, ignore_errors=True)
    say(f'DONE in {time.time() - T0:.0f} s')
    sys.exit()
exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fine.py'), encoding='utf-8').read(), 'fine.py', 'exec'))
BB = house()
if DO == 'model':
    objs = join()
    say(f'{COUNT} pieces in {len(objs)} parts: ' + ', '.join(f'{o.name} {sum(len(p.vertices) - 2 for p in o.data.polygons) // 1000}k' for o in objs))
    L = H['levels']
    start = H.get('start', {})
    lv = start.get('level', L[0]['id'])
    first = next(l for l in L if l['id'] == lv)
    if 'at' not in start:
        start['at'] = P.centroid(first['rooms'][0]['poly'])
    out = []  # panes with a room on one side and the open air on the other let sunbeams in
    for x, y, z, a, b, r in GLASS:
        fl = min(L, key=lambda l: abs(l['z'] + 1.2 - z))
        q = [any(P.inside((x - math.sin(r) * s * .4, y + math.cos(r) * s * .4), v['poly']) and not v.get('outdoor') for v in fl['rooms']) for s in (1, -1)]
        if q[0] != q[1]:
            out.append([x, y, z, a, b, r, -1 if q[0] else 1])
    data = dict(windows=out, mirrors=MIRRORS, sun={h: [round(v, 4) for v in sunway(h)[0]] for h in ('day', 'gold')}, name=H.get('name', 'House'), note=H.get('note', 'Concept model. Not for construction.'), parts=[o.name for o in objs], start=dict(level=lv, at=start['at'], look=start.get('look', 0)),
                ground=STYLE.get('ground', 'garden'), levels=[dict(id=l['id'], name=l.get('name', l['id']), z=l['z'], height=l['height'], grid=grid(objs, l['z'], BB)) for l in L], glass=GLASS,
                stairs=[{'from': s['from'], 'to': s['to'], 'width': s['width'], 'line': s['line'], 'foot': s['line'][0][:2], 'head': s['line'][-1][:2]} for s in H['stairs']],
                rooms=[dict(name=r['name'], level=l['id'], at=[round(v, 2) for v in r.get('stand', P.centroid(r['poly']))], poly=r['poly']) for l in L for r in l['rooms']])
    json.dump(data, open(os.path.join(WORK, 'walk.json'), 'w', encoding='utf-8'))
    select(objs)
    bpy.ops.export_scene.gltf(filepath=os.path.join(WORK, 'house.glb'), use_selection=True, export_format='GLB', export_materials='NONE', export_normals=False, export_texcoords=True, export_attributes=False,
                              export_yup=True, export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7, export_draco_position_quantization=15, export_draco_texcoord_quantization=14)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'house.blend'), copy=True)
    say(f"Model saved, {os.path.getsize(os.path.join(WORK, 'house.glb')) // 1000} KB")
elif DO in ('preview', 'photo'):
    photo = DO == 'photo'
    cycles(160 if photo else 48)
    light()
    if photo and HOUR != 'eve':  # a trace of haze, so sunbeams show
        v = bpy.data.materials.new('haze')
        v.use_nodes = True
        N, K = v.node_tree.nodes, v.node_tree.links
        s = N.new('ShaderNodeVolumeScatter')
        s.inputs['Density'].default_value, s.inputs['Anisotropy'].default_value = H.get('haze', .012), .55
        end = next(n for n in N if n.type == 'OUTPUT_MATERIAL')
        for n in [n for n in N if n.type == 'BSDF_PRINCIPLED']:
            N.remove(n)
        K.new(s.outputs[0], end.inputs['Volume'])
        v['kind'] = 'haze'
        MATS['haze'] = v
        Kit(Matrix(), 'x').box((BB[0] - 1, BB[1] - 1, -.02), (BB[2] + 1, BB[3] + 1, max(l['z'] + l['height'] for l in H['levels']) + 1), 'haze', 0)
        S.cycles.volume_bounces = 1
    g = bpy.data.materials.new('pane')
    g.use_nodes = True
    q = g.node_tree.nodes['Principled BSDF']
    q.inputs['Alpha'].default_value, q.inputs['Roughness'].default_value = .08, 0
    MATS['pane'] = g
    for x, y, z, a, b, r in GLASS:
        Kit(Matrix.Translation((x, y, z)) @ Matrix.Rotation(r, 4, 'Z'), 'x').box((-a / 2, -.004, -b / 2), (a / 2, .004, b / 2), 'pane', 0)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=900, segments=64)
    put(bm, STYLE.get('ground', 'garden'), 'x', Matrix.Translation((0, 0, -.06)))
    want = A[3].lower() if len(A) > 3 else ''
    n = 0
    for l in H['levels']:
        for r in l['rooms']:
            if (want and want not in r['name'].lower()) or (r.get('outdoor') and not want):
                continue
            c = Vector(P.centroid(r['poly']))
            if 'view' in r:
                p, c = Vector(r['view'][0]), Vector(r['view'][1])
            else:  # stand in the corner furthest from the middle and look across
                spots = [Vector(q) + (c - Vector(q)).normalized() * min(.8, (c - Vector(q)).length * .5) for q in r['poly']]

                def clear(p):  # how open the view is, over a fan of directions
                    a, d = Vector((*p, l['z'] + 1.5)), (c - p).normalized()
                    S_ = 0
                    for t in (-.6, -.3, 0, .3, .6):
                        hit, loc, *_ = S.ray_cast(bpy.context.evaluated_depsgraph_get(), a, Vector((*(Matrix.Rotation(t, 2) @ d), -.12)))
                        S_ += min(6, (loc - a).length) if hit else 6
                    return S_
                p = max(spots, key=clear)
            cam = bpy.data.cameras.new('c')
            cam.lens, cam.clip_start = 24 if photo else 19, .05
            e = Vector((*p, l['z'] + 1.55))
            if photo:  # focus on what the picture is of; things much nearer or further go soft
                cam.dof.use_dof, cam.dof.aperture_fstop = True, 1.2
                cam.dof.focus_distance = (Vector((*c, l['z'] + 1.15)) - e).length
            f = os.path.join(OUT, f"{DO}-{l['id']}-{'-'.join(r['name'].lower().replace('/', ' ').split())[:24]}-{HOUR}.png")
            shoot(cam, Matrix.Translation(e) @ (Vector((*c, l['z'] + 1.15)) - e).to_track_quat('-Z', 'Y').to_matrix().to_4x4(), *((1600, 1000) if photo else (960, 600)), f, {'day': .3, 'gold': .24, 'eve': .17}[HOUR], 160 if photo else 48)
            say('Picture: ' + f)
            n += 1
    if not n:
        say('No room matched that name')
elif DO == 'bake':
    size, samples = (4096, 128) if A[3] == 'final' else (1024, 32)
    light()
    parts = os.environ.get('HOUSE_PARTS', '').split()
    objs = [o for o in join() if not parts or o.name in parts]
    cycles(1)
    S.render.bake.margin = 0
    gloss(objs, size // 2)
    ev = bake(objs, size, samples)
    if not parts:
        veg_light(ev['in'])
        sky(ev['ext'])
    say(f"{HOUR}: finished at {A[3]} quality, exposure {ev['in']:.1f} indoors and {ev['ext']:.1f} outdoors")
shutil.rmtree(TMP, ignore_errors=True)
say(f'DONE in {time.time() - T0:.0f} s')

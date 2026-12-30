"""From house.json to a walkable 3D page.
  python make.py new     <project>            start from the sample house
  python make.py check   <project>            check the plan and draw it to scale (out/plan-*.png)
  python make.py model   <project>            build the model, list rooms nobody can reach
  python make.py preview <project> [--room NAME] [--hour gold]   quick realistic pictures (out/preview-*.jpg)
  python make.py photo   <project> [--room NAME] [--hour gold]   a finished still with camera blur and haze (out/photo-*.png)
  python make.py bake    <project> [--quality draft|final] [--hours day,gold,eve]
  python make.py site    <project>            write the finished page to <project>/site
  python make.py serve   <project>            show the page on this computer
"""
import argparse, glob, http.server, json, math, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan as P
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', 'assets')
HOURS = {'day': 'Afternoon', 'gold': 'Golden hour', 'eve': 'Dusk'}


def blender():
    c = [os.environ.get('BLENDER'), shutil.which('blender'), '/Applications/Blender.app/Contents/MacOS/Blender']
    home = os.path.expanduser('~')
    for pat in (r'C:\Program Files\Blender Foundation\*\blender.exe', home + '/Downloads/blender*/blender.exe', home + '/Downloads/blender*/*/blender.exe', home + '/blender*/blender', '/opt/blender*/blender'):
        c += sorted(glob.glob(pat), reverse=True)
    for b in c:
        if b and os.path.isfile(b):
            return b
    sys.exit('Blender was not found. Install Blender 4.2 or newer from blender.org, or set BLENDER to its full path.')


def run(project, *a):
    q = subprocess.Popen([blender(), '-b', '--factory-startup', '--disable-autoexec', '-P', os.path.join(HERE, 'house.py'), '--', os.path.abspath(project), *map(str, a)],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    log, ok = [], False
    for line in q.stdout:
        log.append(line)
        if line.startswith('>>'):
            ok = ok or line.startswith('>> DONE')
            print(line[3:].rstrip(), flush=True)
    q.wait()
    if not ok:
        print(''.join(log[-25:]))
        sys.exit('Blender stopped before finishing. The last lines above say why.')


def check(project):
    h = P.load(project)
    bad, warn = [], []
    ids = [l['id'] for l in h['levels']]
    for l in h['levels']:
        n = l['name'] if 'name' in l else l['id']
        W = {w['id']: w for w in l['walls']}
        if len(W) < len(l['walls']):
            bad.append(f'{n}: two walls share an id')
        for w in l['walls']:
            if P.dist(w['a'], w['b']) < .05:
                bad.append(f"{n}: wall {w['id']} has no length")
        spans = {}
        for o in l['openings']:
            if o.get('wall') not in W:
                bad.append(f"{n}: an opening names wall {o.get('wall')}, which does not exist")
                continue
            w = P.opening(l, o)
            L = P.dist(w['a'], w['b'])
            a, b = o['at'] - o['width'] / 2, o['at'] + o['width'] / 2
            if a < 0 or b > L:
                bad.append(f"{n}: the {o['type']} on wall {w['id']} runs past the end of the wall ({a:.2f} to {b:.2f} of {L:.2f} m)")
            if o['head'] > l['height'] + 1e-6:
                bad.append(f"{n}: the {o['type']} on wall {w['id']} is taller than the room")
            for c, d in spans.setdefault(w['id'], []):
                if a < d - .005 and b > c + .005:  # a door and its glass may meet edge to edge
                    bad.append(f"{n}: openings overlap on wall {w['id']}")
            spans[w['id']].append((a, b))
        tops = {}
        for o in l['openings']:
            if 'head' in o:
                tops.setdefault(round(o['head'], 2), []).append(o['wall'])
        if len(tops) > 1:
            warn.append(f"{n}: doors and glass stop at different heights (" + ', '.join(f"{t} m on {'/'.join(sorted(set(v)))}" for t, v in sorted(tops.items())) + '). Line them up unless the drawing shows otherwise')
        for r in l['rooms']:
            A = P.area(r['poly'])
            if r.get('area') and abs(A - r['area']) / r['area'] > .06:
                bad.append(f"{n}: {r['name']} measures {A:.1f} m2 but the drawing says {r['area']} m2")
            r['_a'] = A
        for i in l['items']:
            if i['type'] not in P.SIZES:
                bad.append(f"{n}: unknown piece '{i['type']}'. Known: {', '.join(sorted(P.SIZES))}")
                continue
            if not any(P.inside(i['at'], r['poly']) for r in l['rooms']):
                warn.append(f"{n}: {i['type']} at {i['at']} is outside every room")
            if i['type'] in P.HUNG:
                continue
            f = P.footprint(i)
            edge = [[f[k - 1][0] + (f[k][0] - f[k - 1][0]) * t / 8, f[k - 1][1] + (f[k][1] - f[k - 1][1]) * t / 8] for k in range(4) for t in range(8)]
            for w in l['walls']:
                deep = [w['t'] / 2 - d for t, d in (P.near(p, w['a'], w['b']) for p in edge) if d < w['t'] / 2 - .03]
                if deep:
                    warn.append(f"{n}: {i['type']} at {i['at']} is {max(deep) * 100:.0f} cm into wall {w['id']}")
                    break
            for o in l['openings']:
                if o['wall'] in W and o['type'] != 'window':
                    w = W[o['wall']]
                    L = P.dist(w['a'], w['b'])
                    c = [w['a'][k] + (w['b'][k] - w['a'][k]) * o['at'] / L for k in (0, 1)]
                    if any(P.dist(p, c) < min(.6, o['width'] / 2 + .1) for p in edge) or P.inside(c, f):
                        warn.append(f"{n}: {i['type']} at {i['at']} blocks the {o['type']} on wall {w['id']}")
    for s in h['stairs']:
        n = f"stairs {s['from']} to {s['to']}"
        if s['from'] not in ids or s['to'] not in ids:
            bad.append(n + ': level does not exist')
            continue
        a, b = (next(l for l in h['levels'] if l['id'] == s[k]) for k in ('from', 'to'))
        L = s['line']
        for p, l in ((L[0], a), (L[-1], b)):
            if abs(p[2] - l['z']) > .01:
                bad.append(f"{n}: the line should meet {l['id']} at z {l['z']}, not {p[2]}")
        for i in range(1, len(L)):
            d, r = P.dist(L[i - 1], L[i]), L[i][2] - L[i - 1][2]
            if r > .01:
                k = max(1, round(r / .17))
                if not .14 <= r / k <= .195 or d / k < .23:
                    warn.append(f'{n}: flight {i} has {k} steps of {r / k * 1000:.0f} mm rise and {d / k * 1000:.0f} mm tread; check it against the drawing')
                if i + 1 < len(L):
                    u = [(L[j][0] - L[j - 1][0], L[j][1] - L[j - 1][1]) for j in (i, i + 1)]
                    if abs(u[0][0] * u[1][1] - u[0][1] * u[1][0]) > 1e-3 * d:
                        bad.append(f'{n}: flight {i} turns a corner without a flat landing point first')
        v = P.void(h, s)
        head = L[-1][:2]
        loose = 0
        for (x, y), (u, w) in (((v[0], v[1]), (v[2], v[1])), ((v[2], v[1]), (v[2], v[3])), ((v[2], v[3]), (v[0], v[3])), ((v[0], v[3]), (v[0], v[1]))):
            k = max(2, int(P.dist((x, y), (u, w)) / .1))
            for t in range(k):
                q = [x + (u - x) * (t + .5) / k, y + (w - y) * (t + .5) / k]
                if P.dist(q, head) < s['width'] / 2 + .05:
                    continue
                if not any(P.near(q, g['a'], g['b'])[1] < .3 for g in b['walls'] + b['guards']) and any(P.inside(q, r['poly']) for r in b['rooms']):
                    loose += P.dist((x, y), (u, w)) / k
        if loose > .15:
            warn.append(f"{n}: {loose:.1f} m of the stair opening on {b['id']} has no wall or guard. Opening: {[round(c, 2) for c in v]}")
    os.makedirs(os.path.join(project, 'out'), exist_ok=True)
    for l in h['levels']:
        draw(h, l, os.path.join(project, 'out', f"plan-{l['id']}.png"))
    for l in h['levels']:
        print(f"{l.get('name', l['id'])}: " + ', '.join(f"{r['name']} {r['_a']:.1f} m2" for r in l['rooms']))
    for w in warn:
        print('CHECK  ' + w)
    for b in bad:
        print('WRONG  ' + b)
    print(f'{len(bad)} errors, {len(warn)} things to check. Compare out/plan-*.png with the architect\'s drawing.')
    return not bad


def draw(h, l, path):
    from PIL import Image, ImageDraw, ImageFont
    pts = [p for r in l['rooms'] for p in r['poly']] + [w[k] for w in l['walls'] for k in 'ab']
    x0, y0, x1, y1 = min(p[0] for p in pts) - 1.2, min(p[1] for p in pts) - 1.2, max(p[0] for p in pts) + 1.2, max(p[1] for p in pts) + 1.2
    k = min(1500 / (x1 - x0), 1300 / (y1 - y0))
    im = Image.new('RGB', (int((x1 - x0) * k), int((y1 - y0) * k)), 'white')
    d = ImageDraw.Draw(im)
    q = lambda p: ((p[0] - x0) * k, (y1 - p[1]) * k)
    try:
        f = ImageFont.load_default(size=22)
        g = ImageFont.load_default(size=16)
    except TypeError:
        f = g = ImageFont.load_default()
    for r in l['rooms']:
        d.polygon([q(p) for p in r['poly']], fill='#f3efe8' if not r.get('outdoor') else '#e6ecdf', outline='#cfc8bc')
    for i in l['items']:
        if i['type'] in P.SIZES:
            d.polygon([q(p) for p in P.footprint(i)], outline='#8b9aa5')
    for s in h['stairs']:
        if l['id'] in (s['from'], s['to']):
            d.line([q(p) for p in s['line']], fill='#b4552d', width=3)
            if l['id'] == s['to']:
                v = P.void(h, s)
                d.rectangle([*q((v[0], v[3])), *q((v[2], v[1]))], outline='#b4552d', width=2)
    for w in l['walls']:
        d.line([q(w['a']), q(w['b'])], fill='#2b2b2b', width=max(2, int(w['t'] * k)))
    for o in l['openings']:
        w = next((w for w in l['walls'] if w['id'] == o.get('wall')), None)
        if w:
            L = P.dist(w['a'], w['b'])
            e = [[w['a'][j] + (w['b'][j] - w['a'][j]) * (o['at'] + s * o['width'] / 2) / L for j in (0, 1)] for s in (-1, 1)]
            d.line([q(p) for p in e], fill={'window': '#6fb1d6', 'slider': '#6fb1d6'}.get(o['type'], 'white'), width=max(2, int(w['t'] * k) - 2))
    for w in l['walls']:
        m = [(w['a'][j] + w['b'][j]) / 2 for j in (0, 1)]
        if P.dist(w['a'], w['b']) > .7:
            d.text(q(m), f"{w['id']} {P.dist(w['a'], w['b']):.2f}", fill='#c0392b', font=g, anchor='mm', stroke_width=3, stroke_fill='white')
    for u in l['guards']:
        d.line([q(u['a']), q(u['b'])], fill='#2d8f6f', width=5)
    for r in l['rooms']:
        X, Y = [p[0] for p in r['poly']], [p[1] for p in r['poly']]
        d.text(q(P.centroid(r['poly'])), f"{r['name']}\n{max(X) - min(X):.2f} x {max(Y) - min(Y):.2f}\n{P.area(r['poly']):.1f} m2", fill='#222', font=f, anchor='mm', align='center', stroke_width=3, stroke_fill='white')
    d.line([(20, im.height - 20), (20 + k, im.height - 20)], fill='black', width=4)
    d.text((24 + k, im.height - 30), '1 m', fill='black', font=g)
    im.save(path)


def reach(project):
    """walk the finished model from the front door and list the rooms that cannot be reached"""
    w = json.load(open(os.path.join(project, 'work', 'walk.json'), encoding='utf-8'))
    R = 2  # a person is about 40 cm wide, cells are 10 cm

    def wide(g):
        r, W, H = g['rows'], g['w'], g['h']
        return {(i, j) for j in range(R, H - R) for i in range(R, W - R) if all(r[j + b][i + a] == '1' for a in range(-R, R + 1) for b in range(-R, R + 1) if a * a + b * b <= 4)}
    G = {l['id']: (l['grid'], wide(l['grid'])) for l in w['levels']}
    seen = {k: set() for k in G}

    def flood(lv, x, y):
        g, ok = G[lv]
        c = (int((x - g['x0']) * 10), int((y - g['y0']) * 10))
        n = min(ok, key=lambda q: (q[0] - c[0]) ** 2 + (q[1] - c[1]) ** 2, default=None)
        if not n or (n[0] - c[0]) ** 2 + (n[1] - c[1]) ** 2 > 81 or n in seen[lv]:
            return
        seen[lv].add(n)
        todo = [n]
        while todo:
            i, j = todo.pop()
            for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if q in ok and q not in seen[lv]:
                    seen[lv].add(q)
                    todo.append(q)
    flood(w['start']['level'], *w['start']['at'])
    for _ in w['levels']:
        for s in w['stairs']:
            for a, b, p, q in ((s['from'], s['to'], s['foot'], s['head']), (s['to'], s['from'], s['head'], s['foot'])):
                g = G[a][0]
                c = (int((p[0] - g['x0']) * 10), int((p[1] - g['y0']) * 10))
                if any((i - c[0]) ** 2 + (j - c[1]) ** 2 <= 25 for i, j in seen[a]):
                    flood(b, *q)
    miss = []
    for r in w['rooms']:
        g = G[r['level']][0]
        if not any(P.inside((g['x0'] + (i + .5) / 10, g['y0'] + (j + .5) / 10), r['poly']) for i, j in seen[r['level']]):
            miss.append(f"{r['name']} ({r['level']})")
    print('Every room can be reached on foot.' if not miss else 'CANNOT REACH  ' + ', '.join(miss) + '. Look for a missing door, a blocked doorway or a gap under 45 cm.')
    return not miss


def pack(project, show):
    from PIL import Image
    src, out = os.path.join(project, 'work'), os.path.join(project, 'site')
    for d in 'lm':
        os.makedirs(os.path.join(out, 'walk', d), exist_ok=True)
    w = json.load(open(os.path.join(src, 'walk.json'), encoding='utf-8'))
    have = [k for k in HOURS if k in show and all(os.path.exists(os.path.join(src, f'{p}-{k}.png')) for p in w['parts'] + ['sky'])]
    if not have:
        sys.exit('No finished light yet. Run bake first.')
    for k in have:
        for p in w['parts'] + ['sky']:
            m = Image.open(os.path.join(src, f'{p}-{k}.png')).convert('RGB')
            m.save(os.path.join(out, 'walk', 'l', f'{p}-{k}.webp'), quality=86, method=5)
            m.resize((m.width // 2, m.height // 2), Image.LANCZOS).save(os.path.join(out, 'walk', 'm', f'{p}-{k}.webp'), quality=82, method=5)
    w['gloss'] = all(os.path.exists(os.path.join(src, f'{p}-gloss.png')) for p in w['parts'])
    for p in w['parts'] if w['gloss'] else ():
        m = Image.open(os.path.join(src, f'{p}-gloss.png')).convert('RGB')
        m.save(os.path.join(out, 'walk', 'l', f'{p}-gloss.webp'), quality=95, method=5)
        m.resize((m.width // 2, m.height // 2), Image.BILINEAR).save(os.path.join(out, 'walk', 'm', f'{p}-gloss.webp'), quality=95, method=5)
    w['hours'] = [[k, HOURS[k]] for k in have]
    w['veg'] = {k: json.load(open(os.path.join(src, f'veg-{k}.json'))) for k in have}
    for k in have:
        shutil.copy(os.path.join(src, f'veg-{k}.bin'), os.path.join(out, 'walk'))
    shutil.copytree(os.path.join(ASSETS, 'viewer', 'scan'), os.path.join(out, 'walk', 'scan'), dirs_exist_ok=True)
    for r in w['rooms']:  # the outlines draw the map in the corner
        r['poly'] = [[round(v, 2) for v in p] for p in r['poly']]
    json.dump(w, open(os.path.join(out, 'walk', 'walk.json'), 'w', encoding='utf-8'))
    shutil.copy(os.path.join(src, 'house.glb'), os.path.join(out, 'walk'))
    for f in ('walk.js', 'walk.css'):
        shutil.copy(os.path.join(ASSETS, 'viewer', f), out)
    e = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;').replace('"', '&quot;')
    t = open(os.path.join(ASSETS, 'viewer', 'index.html'), encoding='utf-8').read()
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(t.replace('{{NAME}}', e(w['name'])).replace('{{NOTE}}', e(w['note'])))
    open(os.path.join(out, '_headers'), 'w').write('/*\n  X-Robots-Tag: noindex, nofollow\n')
    json.dump({'headers': [{'source': '/(.*)', 'headers': [{'key': 'X-Robots-Tag', 'value': 'noindex, nofollow'}]}]}, open(os.path.join(out, 'vercel.json'), 'w'))
    size = sum(os.path.getsize(os.path.join(a, f)) for a, _, F in os.walk(out) for f in F)
    print(f'Page ready in {out} ({size / 1e6:.1f} MB, light: {", ".join(HOURS[k] for k in have)})')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('do', choices='new check model preview photo bake site serve'.split())
    a.add_argument('project')
    a.add_argument('--room')
    a.add_argument('--hour', default='gold', choices=HOURS)
    a.add_argument('--hours', default='gold,eve,day')
    a.add_argument('--quality', default='draft', choices=['draft', 'final'])
    a.add_argument('--parts', help='light only these parts again, such as l0a,l0c, after a small change')
    a.add_argument('--port', type=int, default=8140)
    o = a.parse_args()
    if o.do == 'new':
        f = os.path.join(o.project, 'house.json')
        if os.path.exists(f):
            sys.exit(f'{f} already exists, so nothing was changed.')
        os.makedirs(o.project, exist_ok=True)
        shutil.copy(os.path.join(ASSETS, 'example', 'house.json'), f)
        return print('Sample house copied to ' + f)
    if o.do == 'serve':
        os.chdir(os.path.join(o.project, 'site'))
        print(f'http://localhost:{o.port}', flush=True)
        return http.server.ThreadingHTTPServer(('127.0.0.1', o.port), http.server.SimpleHTTPRequestHandler).serve_forever()
    if o.do == 'site':
        return pack(o.project, o.hours.split(','))
    if not check(o.project):
        sys.exit('Fix the lines marked WRONG first.')
    if o.do == 'model':
        run(o.project, 'model')
        reach(o.project)
    if o.do in ('preview', 'photo'):
        run(o.project, o.do, o.hour, o.room or '')
    if o.do == 'bake':
        if o.parts:
            os.environ.update(HOUSE_PARTS=o.parts.replace(',', ' '), SAME_EV='1')
        run(o.project, 'model')
        reach(o.project)
        for k in o.hours.split(','):
            if k not in HOURS:
                sys.exit(f'Unknown hour {k}. Use {", ".join(HOURS)}.')
            run(o.project, 'bake', k, o.quality)
            hold = json.load(open(os.path.join(o.project, 'work', f'light-{k}.json')))['hold']
            while os.path.isdir(hold):
                run(o.project, 'finish', k)


if __name__ == '__main__':
    main()

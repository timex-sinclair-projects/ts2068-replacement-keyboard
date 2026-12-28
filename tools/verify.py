"""Check net continuity on the new circuit board and render previews of the new boards as SVG.

Usage: python3 -I verify.py <new design dir> <review dir>
"""
import json, os, re, sys
from collections import defaultdict
from shapely.geometry import Point, LineString, Polygon

NEW, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)

def pad_geom(f):
    shape, x, y, w, h = f[1], float(f[2]), float(f[3]), float(f[4]), float(f[5])
    if shape == 'ELLIPSE':
        return Point(x, y).buffer(w / 2)
    c = list(map(float, f[10].split()))
    if shape == 'OVAL':
        return LineString([(c[0], c[1]), (c[2], c[3])]).buffer(min(w, h) / 2)
    return Polygon(list(zip(c[0::2], c[1::2])))

def line(coords, w):
    c = list(map(float, coords.split()))
    return LineString(list(zip(c[0::2], c[1::2]))).buffer(w / 2)

pcb = json.load(open(os.path.join(NEW, 'PCB_2068-keyboard-KS33.json')))
items = []   # (net, layers, geom, kind, label)
for s in pcb['shape']:
    f = s.split('~')
    if f[0] == 'TRACK' and f[2] in ('1', '2'):
        items.append((f[3], {f[2]}, line(f[4], float(f[1])), 'track', ''))
    elif f[0] == 'VIA':
        items.append((f[4], {'1', '2'}, Point(float(f[1]), float(f[2])).buffer(float(f[3]) / 2), 'via', ''))
    elif f[0] == 'LIB':
        parts = s.split('#@$')
        des = next((p.split('~')[10] for p in parts if p.startswith('TEXT~P')), '?')
        for p in parts:
            q = p.split('~')
            if q[0] == 'PAD':
                items.append((q[7], {'1', '2'}, pad_geom(q), 'pad', f'{des}.{q[8]}'))

bynet = defaultdict(list)
for it in items:
    bynet[it[0]].append(it)
ok = True
for net, its in sorted(bynet.items()):
    n = len(its); parent = list(range(n))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for i in range(n):
        for j in range(i + 1, n):
            if its[i][1] & its[j][1] and its[i][2].intersects(its[j][2]):
                parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i, it in enumerate(its):
        if it[3] == 'pad':
            groups[find(i)].append(it[4])
    status = 'OK' if len(groups) == 1 else 'BROKEN'
    if net != 'GND' and len(groups) != 1:
        ok = False
    print(f'{net:8s} {status:6s} pads={sum(len(g) for g in groups.values()):2d} islands={len(groups)} '
          + ('' if len(groups) == 1 else str(list(groups.values()))))
print('ALL NETS CONTINUOUS' if ok else 'CONTINUITY PROBLEMS')

# ---- previews
def svg_for(doc, fname, title, copper=True):
    sh = doc['shape']
    bb = doc['BBox']; x0, y0, W, H = bb['x'] - 15, bb['y'] - 15, bb['width'] + 30, bb['height'] + 30
    el = []
    def path_d(p): return p if p.strip().startswith('M') else 'M ' + p
    def add_shape(f, sub=False):
        k = f[0]
        if k == 'TRACK':
            lay = f[2]; c = f[4].split()
            pts = ' '.join(f'{c[i]},{c[i+1]}' for i in range(0, len(c), 2))
            col = {'1': '#d33', '2': '#36c', '10': '#a0a', '3': '#c90', '12': '#bbb', '4': '#6a3'}.get(lay)
            if col and (copper or lay not in ('1', '2')):
                op = '0.75' if lay in ('1', '2') else '1'
                el.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{max(float(f[1]), 0.6)}" '
                          f'stroke-linecap="round" stroke-linejoin="round" opacity="{op}"/>')
        elif k == 'VIA' and copper:
            el.append(f'<circle cx="{f[1]}" cy="{f[2]}" r="{float(f[3])/2}" fill="#2a2"/>')
        elif k == 'HOLE':
            el.append(f'<circle cx="{f[1]}" cy="{f[2]}" r="{f[3]}" fill="#222"/>')
        elif k == 'SOLIDREGION' and f[4] == 'npth':
            el.append(f'<path d="{f[3]}" fill="#222"/>')
        elif k == 'PAD' and copper:
            g = pad_geom(f)
            pts = ' '.join(f'{x:.3f},{y:.3f}' for x, y in g.exterior.coords)
            el.append(f'<polygon points="{pts}" fill="#d9a400" stroke="#806000" stroke-width="0.3"/>')
            if f[13] and float(f[13] or 0) > 0:
                hp = list(map(float, f[14].split()))
                el.append(f'<line x1="{hp[0]}" y1="{hp[1]}" x2="{hp[2]}" y2="{hp[3]}" stroke="#222" '
                          f'stroke-width="{2*float(f[9])}" stroke-linecap="round"/>')
            else:
                el.append(f'<circle cx="{f[2]}" cy="{f[3]}" r="{f[9]}" fill="#222"/>')
        elif k == 'TEXT' and f[1] == 'P' and sub:
            el.append(f'<text x="{f[2]}" y="{float(f[3])}" font-size="4" font-family="sans-serif" fill="#555">{f[10]}</text>')
    for s in sh:
        parts = s.split('#@$')
        if parts[0].startswith('LIB'):
            for p in parts[1:]:
                add_shape(p.split('~'), True)
        else:
            add_shape(s.split('~'))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {W} {H}" width="100%">'
           f'<rect x="{x0}" y="{y0}" width="{W}" height="{H}" fill="#f4f1e8"/>'
           f'<text x="{x0+4}" y="{y0+10}" font-size="7" font-family="sans-serif">{title}</text>' + ''.join(el) + '</svg>')
    open(os.path.join(OUT, fname), 'w').write(svg)

svg_for(pcb, 'new-circuit-board.svg', 'New circuit board (red = top copper, blue = bottom, green = vias, black = holes/cutouts)')
plate = json.load(open(os.path.join(NEW, 'PCB_2068-keyboard-KS33-plate.json')))
svg_for(plate, 'new-plate.svg', 'New plate (black = cutouts and holes)', copper=False)
print('previews written')

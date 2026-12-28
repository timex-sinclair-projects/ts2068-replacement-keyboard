"""Write laser-cut files (SVG and DXF, mm) for a board's outline and cutouts from an EasyEDA Standard PCB JSON.

Usage: python3 -I lasercut.py <board.json> <out basename>
Writes <basename>.svg and <basename>.dxf. Arcs stay true arcs. Silkscreen and copper are ignored.
The SVG uses Ponoko's cut convention: blue (#0000FF) hairline strokes, no fill.
The board's lower-left corner is 0,0 and y points up in the DXF (down in the SVG, as SVG always does).
"""
import json, math, re, sys

MM = 0.254
SNAP = 0.5          # units: endpoints closer than this (0.13 mm) are the same point

src, base = sys.argv[1], sys.argv[2]
doc = json.load(open(src))


def nums(s):
    return [float(v) for v in re.findall(r'-?\d+\.?\d*(?:e-?\d+)?', s)]


# segments: ('L', p1, p2) or ('A', p1, p2, r, sweep); EasyEDA units, y down
segs, loops = [], []
for s in doc['shape']:
    f = s.split('~')
    if f[0] == 'TRACK' and f[2] == '10':
        c = nums(f[4]); pts = list(zip(c[0::2], c[1::2]))
        segs += [('L', a, b) for a, b in zip(pts, pts[1:])]
    elif f[0] == 'ARC' and f[2] == '10':
        v = nums(f[4])
        segs.append(('A', (v[0], v[1]), (v[7], v[8]), v[2], int(v[6])))
    elif f[0] == 'HOLE':
        x, y, r = map(float, f[1:4])
        loops.append([('A', (x - r, y), (x + r, y), r, 1), ('A', (x + r, y), (x - r, y), r, 1)])
    elif f[0] == 'SOLIDREGION' and f[4] == 'npth':
        if re.search(r'[AC]', f[3]): sys.exit('curved cutout regions are not handled')
        v = nums(f[3]); pts = list(zip(v[0::2], v[1::2]))
        if pts[0] != pts[-1]: pts.append(pts[0])
        loops.append([('L', a, b) for a, b in zip(pts, pts[1:])])


def near(p, q): return math.dist(p, q) < SNAP
def rev(sg): return ('L', sg[2], sg[1]) if sg[0] == 'L' else ('A', sg[2], sg[1], sg[3], 1 - sg[4])


# chain the outline pieces into closed loops, snapping each joint to one shared point
while segs:
    loop = [segs.pop(0)]
    while not near(loop[-1][2], loop[0][1]):
        end = loop[-1][2]
        i = next((i for i, sg in enumerate(segs) if near(sg[1], end) or near(sg[2], end)), None)
        if i is None: sys.exit(f'outline is open at {end}')
        sg = segs.pop(i)
        if not near(sg[1], end): sg = rev(sg)
        loop.append((sg[0], end) + sg[2:])
    last = loop[-1]
    loop[-1] = (last[0], last[1], loop[0][1]) + last[3:]
    loops.append(loop)

pts = [p for lp in loops for sg in lp for p in sg[1:3]]
minx, maxy = min(p[0] for p in pts), max(p[1] for p in pts)
W = (max(p[0] for p in pts) - minx) * MM
H = (maxy - min(p[1] for p in pts)) * MM
def mm(p): return ((p[0] - minx) * MM, (maxy - p[1]) * MM)        # y up
def r6(v): return f'{v:.4f}'.rstrip('0').rstrip('.')

# outline first (largest), then the cutouts
loops.sort(key=lambda lp: -sum(math.dist(sg[1], sg[2]) for sg in lp))

# ---------------------------------------------------------------- SVG (y down, so EasyEDA's sweep flags carry over)
paths = []
for lp in loops:
    x, y = mm(lp[0][1])
    d = [f'M {r6(x)} {r6(H - y)}']
    for sg in lp:
        x, y = mm(sg[2])
        d.append(f'L {r6(x)} {r6(H - y)}' if sg[0] == 'L' else
                 f'A {r6(sg[3] * MM)} {r6(sg[3] * MM)} 0 0 {sg[4]} {r6(x)} {r6(H - y)}')
    paths.append(' '.join(d) + ' Z')
with open(base + '.svg', 'w') as fh:
    fh.write(f'<?xml version="1.0" encoding="UTF-8"?>\n'
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{r6(W)}mm" height="{r6(H)}mm" '
             f'viewBox="0 0 {r6(W)} {r6(H)}">\n'
             f'<g fill="none" stroke="#0000FF" stroke-width="0.01">\n')
    for d in paths:
        fh.write(f'<path d="{d}"/>\n')
    fh.write('</g>\n</svg>\n')


# ---------------------------------------------------------------- DXF R12 (y up: a sweep-1 arc in y-down is clockwise here)
def centre(p1, p2, r, sweep):
    """Centre of the minor arc from p1 to p2 (y-up mm), clockwise when sweep is 1."""
    dx, dy = (p2[0] - p1[0]) / 2, (p2[1] - p1[1]) / 2
    d = math.hypot(dx, dy); r = max(r, d)
    h = math.sqrt(r * r - d * d)
    mx, my = p1[0] + dx, p1[1] + dy
    ux, uy = -dy / d, dx / d          # left of the chord
    s = -1 if sweep else 1            # clockwise minor arc: centre on the right
    return (mx + s * h * ux, my + s * h * uy), r


ents = []
for lp in loops:
    for sg in lp:
        a, b = mm(sg[1]), mm(sg[2])
        if sg[0] == 'L':
            ents.append(f'0\nLINE\n8\nCUT\n10\n{a[0]:.4f}\n20\n{a[1]:.4f}\n30\n0\n11\n{b[0]:.4f}\n21\n{b[1]:.4f}\n31\n0\n')
        else:
            (cx, cy), r = centre(a, b, sg[3] * MM, sg[4])
            if sg[4]: a, b = b, a        # DXF arcs run counter-clockwise
            a1 = math.degrees(math.atan2(a[1] - cy, a[0] - cx)) % 360
            a2 = math.degrees(math.atan2(b[1] - cy, b[0] - cx)) % 360
            ents.append(f'0\nARC\n8\nCUT\n10\n{cx:.4f}\n20\n{cy:.4f}\n30\n0\n40\n{r:.4f}\n50\n{a1:.4f}\n51\n{a2:.4f}\n')
with open(base + '.dxf', 'w') as fh:
    fh.write('0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n')
    fh.write(''.join(ents))
    fh.write('0\nENDSEC\n0\nEOF\n')

print(f'{base}: {W:.2f} x {H:.2f} mm, {len(loops)} closed contour(s), {sum(len(l) for l in loops)} segments')

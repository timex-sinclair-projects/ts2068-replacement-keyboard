"""Write JLCPCB-ready Gerber (RS-274X) and Excellon drill files from an EasyEDA Standard PCB JSON.

Usage: python3 -I gerbers.py <board.json> <out dir> [--pour]
--pour fills the board's COPPERAREA (solid) instead of using EasyEDA's stored fill.
EasyEDA units are 10 mil; output is mm with y flipped and the board's lower-left corner at 0,0.
"""
import json, math, os, re, sys
from shapely.geometry import Point, LineString, Polygon, MultiPolygon
from shapely.ops import unary_union, polygonize

MM = 0.254
MASK_EXP = 0.05          # mm solder mask expansion per side
POUR_EDGE = 2.0          # units: pour keep-back from the board edge (0.5 mm)

src, out = sys.argv[1], sys.argv[2]
do_pour = '--pour' in sys.argv
doc = json.load(open(src))
os.makedirs(out, exist_ok=True)


def nums(s):
    return [float(v) for v in re.findall(r'-?\d+\.?\d*(?:e-?\d+)?', s)]


def arc_points(path, seg=16):
    """SVG 'M x y A rx ry rot large sweep x y' -> list of points."""
    v = nums(path)
    x1, y1, rx, ry, _, large, sweep, x2, y2 = v[:9]
    r = rx
    dx, dy = (x2 - x1) / 2, (y2 - y1) / 2
    d = math.hypot(dx, dy)
    r = max(r, d)
    h = math.sqrt(max(r * r - d * d, 0))
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    ux, uy = -dy / d, dx / d
    sgn = 1 if (large != sweep) else -1
    cx, cy = mx + sgn * h * ux, my + sgn * h * uy
    a1, a2 = math.atan2(y1 - cy, x1 - cx), math.atan2(y2 - cy, x2 - cx)
    if sweep:      # positive angle direction in SVG (y down) coordinates
        while a2 <= a1: a2 += 2 * math.pi
    else:
        while a2 >= a1: a2 -= 2 * math.pi
    return [(cx + r * math.cos(a1 + (a2 - a1) * i / seg), cy + r * math.sin(a1 + (a2 - a1) * i / seg))
            for i in range(seg + 1)]


def path_polylines(path):
    """'M x y L x y ... M ...' -> list of point lists."""
    out_, cur = [], []
    for cmd, body in re.findall(r'([ML])\s*([^ML]*)', path):
        v = nums(body)
        pts = list(zip(v[0::2], v[1::2]))
        if cmd == 'M':
            if len(cur) > 1: out_.append(cur)
            cur = pts[:]
        else:
            cur += pts
    if len(cur) > 1: out_.append(cur)
    return out_


# ---------------------------------------------------------------- collect primitives
outline_lines, cutouts = [], []
lines = {k: [] for k in ('1', '2', '3', '4')}       # layer -> (width, pts)
flashes = []        # (layers set, kind, params, x, y, net)
regions = {k: [] for k in ('1', '2')}               # copper polygons drawn as regions (RECT pads)
pth, slots, npth = [], [], []                      # drill: (dia, x, y) / (dia, x1, y1, x2, y2)
copper_geoms = []   # (layer set, net, geom) for the pour
pours = []


def handle(f):
    k = f[0]
    if k == 'TRACK':
        c = nums(f[4]); pts = list(zip(c[0::2], c[1::2])); w = float(f[1]); lay = f[2]
        if lay == '10':
            outline_lines.append(LineString(pts))
        elif lay in lines:
            lines[lay].append((w, pts))
            if lay in ('1', '2'):
                copper_geoms.append(({lay}, f[3], LineString(pts).buffer(w / 2)))
    elif k == 'ARC':
        lay = f[2]
        pts = arc_points(f[4])
        if lay == '10':
            outline_lines.append(LineString(pts))
        elif lay in lines:
            lines[lay].append((float(f[1]), pts))
    elif k == 'TEXT':
        if f[1] in ('P', 'L') and f[7] in ('3', '4'):
            for pl in path_polylines(f[11]):
                lines[f[7]].append((float(f[4]), pl))
    elif k == 'VIA':
        x, y, dia, net, hr = float(f[1]), float(f[2]), float(f[3]), f[4], float(f[5])
        flashes.append(({'1', '2'}, 'C', (dia,), x, y, net, False))
        pth.append((2 * hr, x, y))
        copper_geoms.append(({'1', '2'}, net, Point(x, y).buffer(dia / 2)))
    elif k == 'HOLE':
        npth.append((2 * float(f[3]), float(f[1]), float(f[2])))
        cutouts.append(('hole', Point(float(f[1]), float(f[2])).buffer(float(f[3]))))
    elif k == 'SOLIDREGION' and f[4] == 'npth':
        v = nums(f[3]); cutouts.append(('mill', Polygon(list(zip(v[0::2], v[1::2])))))
    elif k == 'COPPERAREA':
        v = nums(f[4]); pours.append((f[2], f[3], float(f[5]), Polygon(list(zip(v[0::2], v[1::2])))))
    elif k == 'PAD':
        shape, x, y, w, h, lay, net = f[1], float(f[2]), float(f[3]), float(f[4]), float(f[5]), f[6], f[7]
        layers = {'1', '2'} if lay == '11' else {lay}
        hr = float(f[9] or 0)
        if shape == 'ELLIPSE':
            flashes.append((layers, 'C', (w,), x, y, net, True))
            g = Point(x, y).buffer(w / 2)
        elif shape == 'OVAL':
            c = nums(f[10])
            vertical = abs(c[0] - c[2]) < abs(c[1] - c[3])
            W, H = (min(w, h), max(w, h)) if vertical else (max(w, h), min(w, h))
            flashes.append((layers, 'O', (W, H), x, y, net, True))
            g = LineString([(c[0], c[1]), (c[2], c[3])]).buffer(min(w, h) / 2)
        else:
            c = nums(f[10]); g = Polygon(list(zip(c[0::2], c[1::2])))
            flashes.append((layers, 'R', g, x, y, net, True))
        copper_geoms.append((layers, net, g))
        hl = float(f[13] or 0) if len(f) > 13 and f[13] else 0
        if hl > 0:
            hp = nums(f[14]); slots.append((2 * hr, hp[0], hp[1], hp[2], hp[3]))
        elif hr > 0:
            (pth if f[15] != 'N' else npth).append((2 * hr, x, y))


for s in doc['shape']:
    parts = s.split('#@$')
    if parts[0].startswith('LIB'):
        for p in parts[1:]:
            handle(p.split('~'))
    else:
        handle(s.split('~'))

faces = list(polygonize(unary_union(outline_lines)))
if not faces:     # outline segments that miss each other by a hair: snap to 0.1 unit (0.025 mm)
    faces = list(polygonize(unary_union([LineString([(round(x, 1), round(y, 1)) for x, y in l.coords])
                                         for l in outline_lines])))
board = max(faces, key=lambda p: p.area)
# a cutout that crosses the board edge is a notch: fold it into the outline instead of a separate contour
notches = [c for k, c in cutouts if k == 'mill' and c.intersects(board.exterior)]
if notches:
    board = board.difference(unary_union(notches))
    assert board.geom_type == 'Polygon'
    cutouts = [(k, c) for k, c in cutouts if not any(c is n for n in notches)]
minx, miny, maxx, maxy = board.bounds
def X(x): return (x - minx) * MM
def Y(y): return (maxy - y) * MM

# ---------------------------------------------------------------- copper pour
pour_polys = []
if do_pour:
    for lay, net, clr, area in pours:
        keep = area.intersection(board.buffer(-POUR_EDGE))
        obst = [g.buffer(clr) for L, n, g in copper_geoms if lay in L and n != net]
        obst += [c.buffer(max(clr, 1.0)) for _, c in cutouts]
        fill = keep.difference(unary_union(obst))
        fill = fill.buffer(-0.6, join_style=2).buffer(0.6, join_style=2)        # drop necks under 0.3 mm
        polys = [p for p in (fill.geoms if hasattr(fill, 'geoms') else [fill]) if p.area > 20]
        own = [g for L, n, g in copper_geoms if lay in L and n == net]
        kept = [p for p in polys if any(p.intersects(g) for g in own)]     # no floating islands
        pour_polys += [(lay, p) for p in kept]
        print(f'pour {net} on layer {lay}: kept {len(kept)} connected piece(s), dropped {len(polys) - len(kept)} islands')


# ---------------------------------------------------------------- gerber writer
class Gerber:
    def __init__(self, name, func):
        self.name, self.func, self.aps, self.body = name, func, {}, []

    def ap(self, kind, params):
        key = (kind, tuple(round(p, 4) for p in params))
        if key not in self.aps:
            self.aps[key] = 10 + len(self.aps)
        return self.aps[key]

    def c(self, v): return f"{round(v * 1e6):d}"

    def line(self, w, pts):
        d = self.ap('C', (w * MM,))
        self.body.append(f"D{d}*")
        self.body.append(f"X{self.c(X(pts[0][0]))}Y{self.c(Y(pts[0][1]))}D02*")
        for x, y in pts[1:]:
            self.body.append(f"X{self.c(X(x))}Y{self.c(Y(y))}D01*")

    def flash(self, kind, params, x, y):
        d = self.ap(kind, params)
        self.body.append(f"D{d}*X{self.c(X(x))}Y{self.c(Y(y))}D03*")

    def region(self, coords, clear=False):
        self.body.append('%LPC*%' if clear else '%LPD*%')
        self.body.append('G36*')
        pts = list(coords)
        self.body.append(f"X{self.c(X(pts[0][0]))}Y{self.c(Y(pts[0][1]))}D02*")
        for x, y in pts[1:]:
            self.body.append(f"X{self.c(X(x))}Y{self.c(Y(y))}D01*")
        self.body.append('G37*')
        if clear:
            self.body.append('%LPD*%')

    def write(self):
        hdr = ['G04 TS2068 keyboard - generated from EasyEDA Standard JSON*',
               f'%TF.FileFunction,{self.func}*%', '%FSLAX46Y46*%', '%MOMM*%', '%LPD*%', 'G01*']
        for (kind, p), d in sorted(self.aps.items(), key=lambda kv: kv[1]):
            if kind == 'C':
                hdr.append(f"%ADD{d}C,{p[0]:.4f}*%")
            elif kind == 'O':
                hdr.append(f"%ADD{d}O,{p[0]:.4f}X{p[1]:.4f}*%")
        open(os.path.join(out, self.name), 'w').write('\n'.join(hdr + self.body + ['M02*']) + '\n')


def poly_exterior_holes(p):
    yield list(p.exterior.coords), False
    for r in p.interiors:
        yield list(r.coords), True


files = {}
for lay, nm, func in (('1', 'Gerber_TopLayer.GTL', 'Copper,L1,Top'), ('2', 'Gerber_BottomLayer.GBL', 'Copper,L2,Bot')):
    g = Gerber(nm, func)
    for L, p in sorted([pp for pp in pour_polys if pp[0] == lay], key=lambda pp: -pp[1].area):
        for coords, clear in poly_exterior_holes(p):
            g.region(coords, clear)
    for w, pts in lines[lay]:
        g.line(w, pts)
    for layers, kind, params, x, y, net, is_pad in flashes:
        if lay not in layers: continue
        if kind == 'R':
            g.region(list(params.exterior.coords))
        else:
            g.flash(kind, tuple(v * MM for v in params), x, y)
    files[lay] = g

for lay, nm, func in (('3', 'Gerber_TopSilkLayer.GTO', 'Legend,Top'), ('4', 'Gerber_BottomSilkLayer.GBO', 'Legend,Bot')):
    g = Gerber(nm, func)
    for w, pts in lines[lay]:
        g.line(max(w, 0.6), pts)            # 0.15 mm minimum stroke
    files[lay] = g

for lay, nm, func in (('1', 'Gerber_TopSolderMaskLayer.GTS', 'Soldermask,Top'),
                      ('2', 'Gerber_BottomSolderMaskLayer.GBS', 'Soldermask,Bot')):
    g = Gerber(nm, func)
    e = MASK_EXP / MM
    for layers, kind, params, x, y, net, is_pad in flashes:
        if lay not in layers or not is_pad: continue      # vias stay tented
        if kind == 'R':
            g.region(list(params.buffer(e, join_style=2).exterior.coords))
        elif kind == 'C':
            g.flash('C', (params[0] * MM + 2 * MASK_EXP,), x, y)
        else:
            g.flash('O', (params[0] * MM + 2 * MASK_EXP, params[1] * MM + 2 * MASK_EXP), x, y)
    files['m' + lay] = g

g = Gerber('Gerber_BoardOutline.GKO', 'Profile,NP')
g.line(0.1 / MM, list(board.exterior.coords))
for kind, c in cutouts:
    # round holes go in the NPTH drill file; region cutouts are milled as inner contours
    if kind == 'mill':
        g.line(0.1 / MM, list(c.exterior.coords))
files['ko'] = g

for f_ in files.values():
    f_.write()


def excellon(name, holes, slots_, plated):
    if not holes and not slots_:
        return            # no empty drill files: they only confuse the fab's file check
    tools = sorted({round(d * MM, 3) for d, *_ in holes} | {round(d * MM, 3) for d, *_ in slots_})
    lines_ = ['M48', f'; {"plated" if plated else "non-plated"} through holes - TS2068 keyboard',
              f'; #@! TF.FileFunction,{"Plated" if plated else "NonPlated"},1,2,{"PTH" if plated else "NPTH"}',
              'FMAT,2', 'METRIC,TZ']
    for i, d in enumerate(tools, 1):
        lines_.append(f'T{i:02d}C{d:.3f}')
    lines_ += ['%', 'G90', 'G05']
    for i, d in enumerate(tools, 1):
        hs = [h for h in holes if round(h[0] * MM, 3) == d]
        ss = [s for s in slots_ if round(s[0] * MM, 3) == d]
        if not hs and not ss: continue
        lines_.append(f'T{i:02d}')
        for _, x, y in hs:
            lines_.append(f'X{X(x):.4f}Y{Y(y):.4f}')
        for _, x1, y1, x2, y2 in ss:
            lines_.append(f'X{X(x1):.4f}Y{Y(y1):.4f}G85X{X(x2):.4f}Y{Y(y2):.4f}')
    lines_.append('M30')
    open(os.path.join(out, name), 'w').write('\n'.join(lines_) + '\n')


excellon('Drill_PTH_Through.DRL', pth, slots, True)
excellon('Drill_NPTH_Through.DRL', npth, [], False)
w, h = (maxx - minx) * MM, (maxy - miny) * MM
print(f'{os.path.basename(src)}: {w:.2f} x {h:.2f} mm, {len(pth)} PTH holes, {len(slots)} plated slots, '
      f'{len(npth)} NPTH holes, {sum(1 for k, _ in cutouts if k == "mill")} milled cutouts, {len(notches)} edge notches')

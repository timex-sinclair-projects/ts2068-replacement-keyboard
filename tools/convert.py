"""Convert the TS2068 keyboard EasyEDA Standard design from Cherry MX to Gateron KS-33 LP 2.0.

Usage: python3 -I convert.py <old design dir> <new design dir>
EasyEDA Standard PCB units are 10 mil (0.254 mm); y grows downward.
"""
import json, math, os, re, secrets, sys
from shapely.geometry import Point, LineString, Polygon, box
from shapely.ops import unary_union

OLD, NEW = sys.argv[1], sys.argv[2]
U = 0.254
def u(mm): return mm / U
def f4(v): return f"{v:.4f}".rstrip('0').rstrip('.')

used_ids = set()
def gid():
    while True:
        g = 'gge' + secrets.token_hex(8)
        if g not in used_ids:
            used_ids.add(g); return g

def load(name):
    t = open(os.path.join(OLD, name)).read()
    used_ids.update(re.findall(r'gge[0-9a-f]+', t))
    return json.loads(t)

# ---------------------------------------------------------------- footprint data
# KS-33 (Gateron drawing KS-33H10B050NN-Y31), rotated 180 deg from the datasheet so the
# pins sit on the same (north) side as the old MX pins. Local coords in units, y down.
HOLE_R = u(5.25) / 2                       # centre post hole, dia 5.25
SLOT_W, SLOT_L = 1.0, 2.0                  # plated slot (datasheet 0.9 x 2.0, widened to 1.0)
PAD_W, PAD_L = 2.0, 3.2                    # copper oval around the slot
# old MX pad (local) -> (new pad local, slot axis). Seen from the switch side the vertical
# slot is on the right (checked against a physical KS-33 by the user).
PAD_MAP = {(-15, -10): ((u(4.4), -u(4.7)), 'v'),
           (10, -20):  ((-u(2.6), -u(5.75)), 'h')}
PKG = 'GATERON-KS33-LP2'
SW_PKGS = ('CHERRY MX SWITCH 1.0U', 'CHERRY-MX-PCB-2.25U-SILK', 'CHERRY-MX-PCB-1.25U-CR')
CLEAR = 0.6          # the board's own DRC clearance (6 mil)

def rot(x, y, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c

def slot_pad(x, y, axis, net, num):
    w, l = u(PAD_W), u(PAD_L)
    hr, hl = u(SLOT_W) / 2, u(SLOT_L)
    sp = (l - w) / 2      # half straight length of copper
    hp = (hl - 2 * hr) / 2
    if axis == 'v':
        W, H = w, l
        pts = f"{f4(x)} {f4(y - sp)} {f4(x)} {f4(y + sp)}"
        hpts = f"{f4(x)} {f4(y - hp)} {f4(x)} {f4(y + hp)}"
    else:
        W, H = l, w
        pts = f"{f4(x - sp)} {f4(y)} {f4(x + sp)} {f4(y)}"
        hpts = f"{f4(x - hp)} {f4(y)} {f4(x + hp)} {f4(y)}"
    s = (f"PAD~OVAL~{f4(x)}~{f4(y)}~{f4(W)}~{f4(H)}~11~{net}~{num}~{f4(hr)}~{pts}~0~{gid()}"
         f"~{f4(hl)}~{hpts}~Y~0~0~0.4~{f4(x)},{f4(y)}")
    geom = LineString([tuple(map(float, pts.split()[:2])), tuple(map(float, pts.split()[2:]))]).buffer(w / 2)
    return s, geom

# ---------------------------------------------------------------- copper model for DRC
def pad_geom(p):
    f = p.split('~')
    shape, x, y, w, h = f[1], float(f[2]), float(f[3]), float(f[4]), float(f[5])
    if shape == 'ELLIPSE':
        return Point(x, y).buffer(w / 2)
    if shape == 'RECT' or shape == 'POLYGON':
        c = list(map(float, f[10].split()))
        return Polygon(list(zip(c[0::2], c[1::2])))
    if shape == 'OVAL':
        c = list(map(float, f[10].split()))
        return LineString([(c[0], c[1]), (c[2], c[3])]).buffer(min(w, h) / 2)
    raise ValueError(shape)

def track_geom(coords, w):
    c = list(map(float, coords.split()))
    pts = list(zip(c[0::2], c[1::2]))
    if len(pts) == 1 or all(p == pts[0] for p in pts):
        return Point(pts[0]).buffer(w / 2)
    return LineString(pts).buffer(w / 2)

def path_poly(path):
    nums = list(map(float, re.findall(r'-?\d+\.?\d*', path)))
    return Polygon(list(zip(nums[0::2], nums[1::2])))

def copper_items(shapes):
    """Yield (layers, net, geom, label) for every copper object on the board."""
    for s in shapes:
        k = s.split('~')[0]
        if k == 'TRACK':
            f = s.split('~')
            if f[2] in ('1', '2'):
                yield ({f[2]}, f[3], track_geom(f[4], float(f[1])), s[:60])
        elif k == 'VIA':
            f = s.split('~')
            yield ({'1', '2'}, f[4], Point(float(f[1]), float(f[2])).buffer(float(f[3]) / 2), s[:60])
        elif k == 'LIB':
            for p in s.split('#@$'):
                if p.startswith('PAD'):
                    f = p.split('~')
                    lay = {'1', '2'} if f[6] == '11' else {f[6]}
                    yield (lay, f[7], pad_geom(p), p[:60])

def holes(shapes):
    out = []
    for s in shapes:
        parts = s.split('#@$') if s.startswith('LIB') else [s]
        for p in parts:
            f = p.split('~')
            if f[0] == 'HOLE':
                out.append((Point(float(f[1]), float(f[2])).buffer(float(f[3])), p[:50]))
            elif f[0] == 'SOLIDREGION' and f[4] == 'npth':
                out.append((path_poly(f[3]), p[:50]))
    return out

def drc(shapes, name):
    items = list(copper_items(shapes))
    errs = []
    for i in range(len(items)):
        li, ni, gi, ai = items[i]
        for j in range(i + 1, len(items)):
            lj, nj, gj, aj = items[j]
            if not (li & lj) or ni == nj:
                continue
            if gi.distance(gj) < CLEAR - 1e-6:
                errs.append(('copper', ni, nj, round(gi.distance(gj), 3), ai, aj))
    for hg, ha in holes(shapes):
        for l, n, g, a in items:
            dd = g.distance(hg)
            if dd < CLEAR - 1e-6:
                errs.append(('hole', n, '', round(dd, 3), a, ha))
    return errs

def errkey(e):
    return (e[0], e[1], e[2], e[4][:40], e[5][:40])

# ---------------------------------------------------------------- circuit board
pcb = load('PCB_PCB_2068-keyboard_2026-10-27.json')
base_errs = drc(pcb['shape'], 'old pcb')
print(f'old circuit board: {len(base_errs)} clearance issues before any change')

switches = []     # (designator, cx, cy, rot, pkg)
new_shapes, rpads = [], []
for s in pcb['shape']:
    k0 = s.split('~')[0]
    if k0 == 'VIA' or (k0 == 'TRACK' and s.split('~')[2] in ('1', '2')):
        continue                      # old MX routing is replaced wholesale
    if not s.startswith('LIB'):
        new_shapes.append(s); continue
    parts = s.split('#@$')
    head = parts[0].split('~')
    pkg = head[3].split('package`')[1].split('`')[0]
    if pkg not in SW_PKGS:
        new_shapes.append(s)
        for p in parts:
            if p.startswith('PAD'):
                rpads.append((p.split('~')[7], pad_geom(p)))
        continue
    cx, cy = float(head[1]), float(head[2])
    r = float(head[4] or 0)
    des = next(p.split('~')[10] for p in parts if p.startswith('TEXT~P'))
    switches.append((des, cx, cy, r, pkg))
    keep, new = [], []
    for p in parts[1:]:
        k = p.split('~')[0]
        if k in ('HOLE', 'PAD', 'SVGNODE'):
            if k == 'PAD':
                f = p.split('~')
                ox, oy, net = float(f[2]), float(f[3]), f[7]
                lx, ly = rot(ox - cx, oy - cy, -r)
                key = min(PAD_MAP, key=lambda q: math.hypot(q[0] - lx, q[1] - ly))
                assert math.hypot(key[0] - lx, key[1] - ly) < 0.1, (des, lx, ly)
                (nlx, nly), axis = PAD_MAP[key]
                num = '1' if key == (-15, -10) else '2'
                ps, g = slot_pad(cx + nlx, cy + nly, axis, net, num)
                new.append(ps)
                rpads.append((net, g))
            continue
        if k == 'TRACK' and p.split('~')[2] == '3' and pkg != 'CHERRY MX SWITCH 1.0U':
            continue      # MX stabiliser / corner silk marks
        keep.append(p)
    new.insert(0, f"HOLE~{f4(cx)}~{f4(cy)}~{f4(HOLE_R)}~{gid()}~0")
    cpara = head[3]
    cpara = re.sub(r'package`[^`]*`', f'package`{PKG}`', cpara)
    cpara = re.sub(r'BOM_Manufacturer Part`[^`]*`', 'BOM_Manufacturer Part`KS-33 Low Profile 2.0`', cpara)
    cpara = re.sub(r'BOM_Supplier Part`[^`]*`', 'BOM_Supplier Part``', cpara)
    cpara = re.sub(r'BOM_Supplier`[^`]*`', 'BOM_Supplier`Gateron`', cpara)
    head[3] = cpara
    head[4] = ''            # every switch in the same orientation (pins to the north)
    head[8] = ''            # unlink from the Cherry MX library footprint
    new_shapes.append('#@$'.join(['~'.join(head)] + keep + new))

# space bar stabiliser openings through the circuit board (housings hang below the 1.2 mm plate)
sb = next(s for s in switches if s[0] == 'SW42')
SBX, SBY = sb[1], sb[2]
STAB_DX = u(50.0)                      # 6.25U stabiliser: stems 100 mm apart
def rect_path(x0, y0, x1, y1):
    return f"M {f4(x0)} {f4(y0)} L {f4(x1)} {f4(y0)} L {f4(x1)} {f4(y1)} L {f4(x0)} {f4(y1)} Z "

def clear_title(shapes):
    """Slide the board title right so it no longer runs into the left stabiliser opening."""
    out = []
    for s in shapes:
        f = s.split('~')
        if f[0] == 'TEXT' and f[10] == 'Timex Sinclair 2068 replacement keyboard' and abs(float(f[2]) - 4314.369) < 1:
            dx = 70.0
            f[2] = f4(float(f[2]) + dx)
            toks = re.split(r'(\s+|[ML])', f[11])
            nums, isx = [], True
            for t in toks:
                if re.fullmatch(r'-?\d+\.?\d*', t):
                    nums.append(f4(float(t) + dx) if isx else t); isx = not isx
                else:
                    nums.append(t)
            f[11] = ''.join(nums)
            s = '~'.join(f)
        out.append(s)
    return out
for sx in (-1, 1):
    xc = SBX + sx * STAB_DX
    # the housing needs 9.8 mm south of the stem, which would leave only a 1.45 mm strip to the board
    # edge (JLCPCB wants 2 mm), so the opening runs out through the edge as a notch
    new_shapes.append(f"SOLIDREGION~11~~{rect_path(xc - u(3.3), SBY - u(5.7), xc + u(3.3), SBY + u(13.0))}~npth~{gid()}~~~~0")

# copper pour: drop the stale fill so EasyEDA has to rebuild it
for i, s in enumerate(new_shapes):
    if s.startswith('COPPERAREA'):
        f = s.split('~'); f[10] = '[]'; new_shapes[i] = '~'.join(f)
# silkscreen note about the reversed MX space bar no longer applies
new_shapes = [s for s in new_shapes if 'Space bar switches are reversed' not in s]
new_shapes = clear_title(new_shapes)

# ---- re-route the matrix
from shapely.ops import polygonize
import time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from router import Router
from silktext import NOTICE, NOTICE_NARROW, bottom_text
edge = []
for s in new_shapes:
    f = s.split('~')
    if f[0] == 'TRACK' and f[2] == '10':
        c = list(map(float, f[4].split()))
        edge.append(LineString(list(zip(c[0::2], c[1::2]))))
outline = max(polygonize(unary_union(edge)), key=lambda p: p.area)
hdr = [s for s in new_shapes if s.startswith('LIB') and 'HDR-M-2.54' in s.split('#@$')[0]]
hx, hy = (float(v) for v in hdr[0].split('~')[1:3])
t0 = time.time()
R = Router(outline, (hx, hy), rpads, [g for g, _ in holes(new_shapes)])
print(f'router grid {R.nx}x{R.ny} built in {time.time()-t0:.1f}s')
nets = {}
for net, g in rpads:
    if net and net != 'GND':
        nets.setdefault(net, []).append(R.nodes_in(g))
for net, pins in nets.items():
    assert all(pins), f'pad of {net} has no grid node inside'
def span(net):
    ks = [p[0] for p in nets[net]]
    xs = [k % R.nx for k in ks]; ys = [k // R.nx for k in ks]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))
order = sorted(nets, key=span, reverse=True)
result = None
for attempt in range(40):
    R.occ = {'1': {}, '2': {}}; R.vias = {}
    routed, failed = {}, None
    for net in order:
        paths = R.route_net(net, nets[net])
        if paths is None:
            failed = net; break
        routed[net] = paths
    if failed is None:
        result = routed; break
    print(f'  attempt {attempt}: {failed} failed, moving it first')
    order.remove(failed); order.insert(0, failed)
    if attempt > 10:
        random.shuffle(order[1:])
assert result, 'routing failed'
print(f'routed {len(result)} nets in {time.time()-t0:.1f}s')
for net, paths in result.items():
    tr, vi = R.to_shapes(net, paths, gid, f4)
    new_shapes += tr + vi

new_errs = drc(new_shapes, 'new pcb')
print(f'new circuit board: {len(new_errs)} clearance issues')
for e in new_errs: print('   ', e)

# repository address and licence, below the fourth row's solder joints
new_shapes += bottom_text(NOTICE, SBX, SBY - u(14.2), 1.5, 2.6, gid, f4)
pcb['shape'] = new_shapes
os.makedirs(NEW, exist_ok=True)
json.dump(pcb, open(os.path.join(NEW, 'PCB_2068-keyboard-KS33.json'), 'w'), separators=(',', ':'))

# ---------------------------------------------------------------- plate
plate = load('PCB_PCB_2068-keyboard-switch-carrier_2026-10-27.json')
old_cut = []
pshapes, seen_holes = [], set()
for s in plate['shape']:
    k = s.split('~')[0]
    if k == 'LIB':
        if 'CHERRY MX CUTOUT' in s.split('#@$')[0]:
            h = s.split('~'); old_cut.append((float(h[1]), float(h[2])))
        continue                       # drop switch footprints, headers and old cutouts
    if k in ('VIA',) or (k == 'TRACK' and s.split('~')[2] in ('1', '2')):
        continue                       # no copper on the plate
    if k == 'HOLE':
        f = s.split('~'); key = (round(float(f[1]), 1), round(float(f[2]), 1))
        if key in seen_holes: continue
        seen_holes.add(key)
    if 'Space bar switches are reversed' in s:
        continue
    pshapes.append(s)

def switch_cutout(cx, cy):
    hs = u(14.0) / 2
    return [f"SOLIDREGION~11~~{rect_path(cx - hs, cy - hs, cx + hs, cy + hs)}~npth~{gid()}~~~~0"]

def stab_cutout(sx):
    xc = SBX + sx * STAB_DX
    xin = xc - sx * u(3.0)              # housing edge facing the space bar switch
    xout = xc + sx * u(3.0)
    y0, y1 = SBY - u(6.8), SBY + u(5.7)
    pts = [(xin, y0), (xc - sx * u(0.85), y0), (xc - sx * u(0.85), SBY - u(8.0)),
           (xc + sx * u(0.85), SBY - u(8.0)), (xc + sx * u(0.85), y0), (xout, y0), (xout, y1),
           (xin, y1), (xin, SBY + u(2.0)), (xin - sx * u(1.7), SBY + u(2.0)),
           (xin - sx * u(1.7), SBY - u(3.0)), (xin, SBY - u(3.0))]
    path = 'M ' + ' L '.join(f"{f4(x)} {f4(y)}" for x, y in pts) + ' Z '
    return [f"SOLIDREGION~11~~{path}~npth~{gid()}~~~~0"]

for des, cx, cy, r, pkg in switches:
    pshapes += switch_cutout(cx, cy)
for sx in (-1, 1):
    pshapes += stab_cutout(sx)
# the old carrier carried a second copy of the circuit board's labels; keep one of each text
seen_txt, kept = set(), []
for s_ in pshapes:
    f = s_.split('~')
    if f[0] == 'TEXT':
        if f[10] in seen_txt or f[10] == 'Key switch board' or \
                (f[10] == 'Timex Sinclair 2068 replacement keyboard' and abs(float(f[2]) - 4314.369) < 1):
            continue
        seen_txt.add(f[10])
    kept.append(s_)
pshapes = kept

# report plate/circuit-board position mismatches from the old files
sw_pos = [(c[1], c[2]) for c in switches]
for x, y in old_cut:
    dmin = min(math.hypot(x - a, y - b) for a, b in sw_pos)
    if dmin > 0.5:
        print(f'old plate cutout at ({x:.2f},{y:.2f}) is {dmin*U:.2f} mm from nearest switch')

# repository address and licence, between the space bar switch and the right stabiliser cutout
pshapes += bottom_text(NOTICE_NARROW, SBX + u(26.0), SBY - u(5.5), 1.4, 2.6, gid, f4)
plate['shape'] = pshapes
json.dump(plate, open(os.path.join(NEW, 'PCB_2068-keyboard-KS33-plate.json'), 'w'), separators=(',', ':'))

# ---------------------------------------------------------------- faceplate: only the notice is new
face = load('PCB_2068-keyboard-panel-copy-copy-copy_2026-10-27.json')
face['shape'] += bottom_text(NOTICE_NARROW, 4200, 3420, 2.0, 3.4, gid, f4)
json.dump(face, open(os.path.join(NEW, 'PCB_2068-keyboard-KS33-faceplate.json'), 'w'), separators=(',', ':'))

# ---------------------------------------------------------------- schematic
sch = load('SCH_2068-keyboard-6.25-1.25u-shift-1.5-enter_2026-10-27.json')
ds = sch['schematics'][0]['dataStr']
out = []
for s in ds['shape']:
    if s.startswith('LIB'):
        head, *rest = s.split('#@$')
        h = head.split('~')
        if any(f'package`{p}`' in h[3] for p in SW_PKGS):
            h[3] = re.sub(r'package`[^`]*`', f'package`{PKG}`', h[3])
            h[3] = re.sub(r'Manufacturer Part`[^`]*`', 'Manufacturer Part`KS-33 Low Profile 2.0`', h[3])
            h[3] = re.sub(r'Supplier Part`[^`]*`', 'Supplier Part``', h[3])
            h[3] = re.sub(r'Supplier`[^`]*`', 'Supplier`Gateron`', h[3])
            s = '#@$'.join(['~'.join(h)] + rest)
    out.append(s)
# GND connector pin: copy of the A15 header, one grid step below it, tied to a GND net label
a15 = next(s for s in ds['shape'] if s.startswith('LIB~900~-595~'))
dy = 15
parts = a15.split('#@$')
newparts = []
for p in parts:
    f = p.split('~')
    if f[0] == 'LIB':
        f[2] = str(int(f[2]) + dy); f[6] = gid(); f[10] = secrets.token_hex(8)
    elif f[0] == 'T':
        f[3] = f4(float(f[3]) + dy); f[12] = 'GND'; f[15] = gid()
    elif f[0] == 'R':
        f[2] = f4(float(f[2]) + dy); f[11] = gid()
    elif f[0] == 'P':
        p = re.sub(r'-59[2568]\b', lambda m: str(int(m.group(0)) + dy), p)
        p = re.sub(r'gge[0-9a-f]+', gid(), p, count=1)
        newparts.append(p); continue
    newparts.append('~'.join(f))
gnd_hdr = '#@$'.join(newparts)
out.append(gnd_hdr)
py = -595 + dy
out.append(f"W~885 {py} 875 {py}~#008800~1~0~none~{gid()}~0")
out.append(f"N~875~{py}~0~#000080~GND~{gid()}~end~873~{py - 2}~~~0")
ds['shape'] = out
sch['title'] = '2068 keyboard KS-33 low profile'
json.dump(sch, open(os.path.join(NEW, 'SCH_2068-keyboard-KS33.json'), 'w'), separators=(',', ':'))
print('GND header:', gnd_hdr[:300])
print('done:', len(switches), 'switches converted')

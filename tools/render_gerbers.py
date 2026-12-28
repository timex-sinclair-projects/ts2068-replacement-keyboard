"""Render Gerbers with PyGerber (independent parser) and overlay Excellon holes parsed from the drill text."""
import re, sys, os
from pygerber.gerberx3.api.v2 import GerberFile
from PIL import Image, ImageDraw

d, out = sys.argv[1], sys.argv[2]
DPMM = 8
imgs = {}
for f in sorted(os.listdir(d)):
    if f.endswith(('.GTL', '.GBL', '.GTO', '.GBO', '.GKO', '.GTS', '.GBS')):
        p = os.path.join(d, f)
        png = os.path.join(out, os.path.basename(d) + '-' + f + '.png')
        res = GerberFile.from_file(p).parse()
        info = res.get_info()
        res.render_raster(png, dpmm=DPMM)
        imgs[f[-3:]] = (png, info)
        print(f, 'min', info.min_x_mm, info.min_y_mm, 'max', info.max_x_mm, info.max_y_mm)

def drills(path):
    tools, holes, cur = {}, [], None
    for line in open(path):
        line = line.strip()
        m = re.match(r'T(\d+)C([\d.]+)', line)
        if m: tools[m[1]] = float(m[2]); continue
        m = re.fullmatch(r'T(\d+)', line)
        if m: cur = tools[m[1]]; continue
        m = re.match(r'X([-\d.]+)Y([-\d.]+)(?:G85X([-\d.]+)Y([-\d.]+))?', line)
        if m and cur:
            holes.append((cur, float(m[1]), float(m[2]), m[3] and float(m[3]), m[4] and float(m[4])))
    return holes

# composite: outline extents define the frame
png, info = imgs['GKO']
x0, y1 = float(info.min_x_mm), float(info.max_y_mm)
W = int((float(info.max_x_mm) - x0) * DPMM) + 1; H = int((y1 - float(info.min_y_mm)) * DPMM) + 1
canvas = Image.new('RGB', (W, H), (30, 60, 30))
def paste(key, color, alpha):
    if key not in imgs: return
    p, inf = imgs[key]
    # PyGerber paints dark polarity (40,143,40) and clear polarity (60,181,60); only dark is copper
    im = Image.open(p).convert('RGB').getchannel('G')
    ox = int((float(inf.min_x_mm) - x0) * DPMM); oy = int((y1 - float(inf.max_y_mm)) * DPMM)
    layer = Image.new('RGB', im.size, color)
    mask = im.point(lambda v: int(alpha * 255) if 120 < v < 160 else 0)
    canvas.paste(layer, (ox, oy), mask)
paste('GBL', (60, 110, 220), 0.7)
paste('GTL', (220, 70, 60), 0.7)
paste('GTO', (255, 255, 255), 1.0)
paste('GKO', (255, 220, 0), 1.0)
dr = ImageDraw.Draw(canvas)
for name, col in (('Drill_PTH_Through.DRL', (0, 0, 0)), ('Drill_NPTH_Through.DRL', (0, 0, 0))):
    p = os.path.join(d, name)
    if not os.path.exists(p): continue
    for dia, x, y, x2, y2 in drills(p):
        r = dia / 2 * DPMM
        pts = [(x, y)] if x2 is None else [(x, y), (x2, y2)]
        for (a, b) in pts:
            cx, cy = (a - x0) * DPMM, (y1 - b) * DPMM
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
        if x2 is not None:
            dr.line([((x - x0) * DPMM, (y1 - y) * DPMM), ((x2 - x0) * DPMM, (y1 - y2) * DPMM)], fill=col, width=int(dia * DPMM))
canvas.save(os.path.join(out, os.path.basename(d) + '-composite.png'))

# bottom silkscreen as seen from below
canvas = Image.new('RGB', (W, H), (30, 60, 30))
paste('GBL', (60, 110, 220), 0.7)
paste('GBS', (200, 160, 60), 1.0)
paste('GBO', (255, 255, 255), 1.0)
paste('GKO', (255, 220, 0), 1.0)
canvas.transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(out, os.path.basename(d) + '-bottom.png'))
print('composites written')

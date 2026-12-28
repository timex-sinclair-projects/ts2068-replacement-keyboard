"""Small two-layer grid router (orthogonal moves + vias) for the keyboard matrix.

Coordinates are EasyEDA units (10 mil). Layer '1' prefers horizontal runs, layer '2' vertical.
"""
import heapq, math
from shapely.geometry import Point, LineString
from shapely.strtree import STRtree
from shapely.prepared import prep

PITCH = 2.0
TRACK_W = 1.0236
CLEAR = 0.6
VIA_D, VIA_HOLE_R = 2.4, 0.6
EDGE_CLEAR = 2.5
MARGIN = 0.3                              # extra keep-out so straight runs between nodes stay legal
COST = {('1', 'h'): 1.0, ('1', 'v'): 2.5, ('2', 'v'): 1.0, ('2', 'h'): 2.5}
VIA_COST = 12.0
LAYERS = ('1', '2')


class Router:
    def __init__(self, outline, origin, pads, holes):
        """outline: shapely Polygon of the board; origin: (x, y) a node must sit on;
        pads: list of (net, geom) through-hole copper; holes: list of geom (NPTH, cutouts)."""
        minx, miny, maxx, maxy = outline.bounds
        ox, oy = origin
        self.x0 = ox - math.floor((ox - minx) / PITCH) * PITCH
        self.y0 = oy - math.floor((oy - miny) / PITCH) * PITCH
        self.nx = int((maxx - self.x0) / PITCH) + 1
        self.ny = int((maxy - self.y0) / PITCH) + 1
        inner = prep(outline.buffer(-(EDGE_CLEAR + TRACK_W / 2)))
        inner_via = prep(outline.buffer(-(EDGE_CLEAR + VIA_D / 2)))
        hole_tree = STRtree(holes)
        pad_geoms = [g for _, g in pads]
        pad_tree = STRtree(pad_geoms)
        tk = TRACK_W / 2 + CLEAR + MARGIN
        vk = VIA_D / 2 + CLEAR + MARGIN
        n = self.nx * self.ny
        # static state per node: None = free, '*' = blocked for all, net name = only that net may use it
        self.track_ok = [None] * n
        self.via_ok = [None] * n
        self.pad_net = {}                  # node -> net for nodes inside a pad's copper
        for j in range(self.ny):
            for i in range(self.nx):
                k = j * self.nx + i
                p = Point(self.x(i), self.y(j))
                for kind, keep, okarr, inside in (('t', tk, self.track_ok, inner), ('v', vk, self.via_ok, inner_via)):
                    if not inside.contains(p):
                        okarr[k] = '*'; continue
                    if any(hole_tree.geometries[h].distance(p) < keep for h in hole_tree.query(p.buffer(keep))):
                        okarr[k] = '*'; continue
                    nets = {pads[h][0] for h in pad_tree.query(p.buffer(keep))
                            if pad_geoms[h].distance(p) < keep}
                    if len(nets) > 1:
                        okarr[k] = '*'
                    elif nets:
                        okarr[k] = nets.pop()
                for h in pad_tree.query(p):
                    if pad_geoms[h].contains(p):
                        self.pad_net[k] = pads[h][0]
        self.occ = {l: {} for l in LAYERS}       # layer -> node -> net (tracks)
        self.vias = {}                            # node -> net

    def x(self, i): return self.x0 + i * PITCH
    def y(self, j): return self.y0 + j * PITCH
    def node(self, x, y):
        return int(round((y - self.y0) / PITCH)) * self.nx + int(round((x - self.x0) / PITCH))

    def nodes_in(self, geom):
        minx, miny, maxx, maxy = geom.bounds
        out = []
        for j in range(max(0, int((miny - self.y0) / PITCH)), min(self.ny, int((maxy - self.y0) / PITCH) + 2)):
            for i in range(max(0, int((minx - self.x0) / PITCH)), min(self.nx, int((maxx - self.x0) / PITCH) + 2)):
                if geom.contains(Point(self.x(i), self.y(j))):
                    out.append(j * self.nx + i)
        return out

    def _free(self, k, layer, net):
        s = self.track_ok[k]
        if s == '*' or (s is not None and s != net):
            return False
        o = self.occ[layer].get(k)
        if o is not None and o != net:
            return False
        # stay clear of other nets' vias (one grid step is too close)
        i, j = k % self.nx, k // self.nx
        for di, dj in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            v = self.vias.get((j + dj) * self.nx + i + di)
            if v is not None and v != net:
                return False
        return True

    def _via_free(self, k, net):
        s = self.via_ok[k]
        if s == '*' or (s is not None and s != net):
            return False
        i, j = k % self.nx, k // self.nx
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                kk = (j + dj) * self.nx + i + di
                v = self.vias.get(kk)
                if v is not None and v != net:
                    return False
                if abs(di) + abs(dj) <= 1:
                    for l in LAYERS:
                        o = self.occ[l].get(kk)
                        if o is not None and o != net:
                            return False
        return True

    def route(self, net, sources, targets):
        """sources: set of (layer, node); targets: set of nodes (any layer, through-hole)."""
        tx = [k % self.nx for k in targets]; ty = [k // self.nx for k in targets]
        tminx, tmaxx, tminy, tmaxy = min(tx), max(tx), min(ty), max(ty)
        def h(k):
            i, j = k % self.nx, k // self.nx
            dx = max(tminx - i, 0, i - tmaxx); dy = max(tminy - j, 0, j - tmaxy)
            return dx + dy
        openq, came, g = [], {}, {}
        for s in sources:
            g[s] = 0.0; came[s] = None
            heapq.heappush(openq, (h(s[1]), 0.0, s))
        while openq:
            f, gc, cur = heapq.heappop(openq)
            if gc > g.get(cur, 1e18):
                continue
            layer, k = cur
            if k in targets:
                path = []
                while cur is not None:
                    path.append(cur); cur = came[cur]
                return path[::-1]
            i, j = k % self.nx, k // self.nx
            for di, dj, d in ((1, 0, 'h'), (-1, 0, 'h'), (0, 1, 'v'), (0, -1, 'v')):
                ii, jj = i + di, j + dj
                if not (0 <= ii < self.nx and 0 <= jj < self.ny):
                    continue
                kk = jj * self.nx + ii
                if not self._free(kk, layer, net):
                    continue
                ng = gc + COST[(layer, d)]
                nxt = (layer, kk)
                if ng < g.get(nxt, 1e18):
                    g[nxt] = ng; came[nxt] = cur
                    heapq.heappush(openq, (ng + h(kk), ng, nxt))
            other = '2' if layer == '1' else '1'
            if k not in self.pad_net and self._via_free(k, net) and self._free(k, other, net):
                ng = gc + VIA_COST
                nxt = (other, k)
                if ng < g.get(nxt, 1e18):
                    g[nxt] = ng; came[nxt] = cur
                    heapq.heappush(openq, (ng + h(k), ng, nxt))
        return None

    def commit(self, net, path):
        for (l, k) in path:
            self.occ[l][k] = net
        for a, b in zip(path, path[1:]):
            if a[1] == b[1] and a[0] != b[0]:
                self.vias[a[1]] = net

    def uncommit(self, net):
        for l in LAYERS:
            for k in [k for k, v in self.occ[l].items() if v == net]:
                del self.occ[l][k]
        for k in [k for k, v in self.vias.items() if v == net]:
            del self.vias[k]

    def route_net(self, net, pin_nodes):
        """pin_nodes: list of node lists (one per pad). Returns list of paths or None."""
        pins = sorted(pin_nodes, key=lambda p: (p[0] // self.nx, p[0] % self.nx))
        tree = {(l, k) for k in pins[0] for l in LAYERS}
        left = [set(p) for p in pins[1:]]
        paths = []
        while left:
            # connect the closest remaining pin to the tree
            def dist(p):
                k = next(iter(p)); i, j = k % self.nx, k // self.nx
                return min(abs(i - t[1] % self.nx) + abs(j - t[1] // self.nx) for t in tree)
            left.sort(key=dist)
            tgt = left.pop(0)
            path = self.route(net, tree, tgt)
            if path is None:
                self.uncommit(net)
                return None
            self.commit(net, path)
            paths.append(path)
            tree |= set(path)
            tree |= {(l, k) for k in tgt for l in LAYERS}
        return paths

    def to_shapes(self, net, paths, gid, f4):
        tracks, vias = [], []
        for path in paths:
            run = [path[0]]
            def flush(run):
                if len(run) < 2:
                    return
                pts = [(self.x(k % self.nx), self.y(k // self.nx)) for _, k in run]
                simp = [pts[0]]
                for a, b in zip(pts[1:], pts[2:]):
                    if (simp[-1][0] == a[0] == b[0]) or (simp[-1][1] == a[1] == b[1]):
                        continue
                    simp.append(a)
                simp.append(pts[-1])
                coords = ' '.join(f"{f4(x)} {f4(y)}" for x, y in simp)
                tracks.append(f"TRACK~{TRACK_W}~{run[0][0]}~{net}~{coords}~{gid()}~0")
            for a, b in zip(path, path[1:]):
                if a[0] != b[0]:
                    flush(run)
                    k = a[1]
                    vias.append(f"VIA~{f4(self.x(k % self.nx))}~{f4(self.y(k // self.nx))}~{VIA_D}~{net}~{VIA_HOLE_R}~{gid()}~0")
                    run = [b]
                else:
                    run.append(b)
            flush(run)
        return tracks, vias

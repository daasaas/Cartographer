#!/usr/bin/env python3
"""Midyekapı city map, drawn in the look of the owner's old Watabou map.

Our own renderer (no Watabou code). It reuses the canon layout from build_map.py:
coast, river, mussel rock, the two walls and breakwaters, gates, the planned street
grid, landmark spots, killing ground, dugouts, mansions, kilns, racing ground, fields.
The owner chose (2026-12-12): keep the brief's planned grid, but make it old and
crowded. So the grid stays; blocks are filled with packed white courtyard houses,
crooked alleys and yards, and the north blocks by the rock stay surveyed and empty.

1 SVG unit = 1 metre. Sea at the bottom, rock at the top (upriver).
Run:  python3 render_watabou.py                      -> SVGs next to this script
      python3 render_watabou.py --png --out DIR      -> SVGs + PNGs (2 px per metre) in DIR
Needs shapely, numpy and (for PNGs) cairosvg. Fonts: Alegreya (SIL OFL) in ./fonts.
"""
import math, random, sys, os
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, Point, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union, split
from shapely import affinity

import build_map as M

rng = random.Random(20261212)
W, H = 2400, 1700
FONT = "Alegreya,'Palatino Linotype','Book Antiqua',Georgia,serif"
FONT_SC = "'Alegreya SC',Alegreya,'Palatino Linotype',Georgia,serif"

# palette sampled from the owner's Watabou map, nudged toward Daji's red earth
P = dict(
    ground="#dcc8ad", town="#e3d5be", kill="#c88d6c", kill_dark="#9e5b42",
    water="#3a87a0", water_edge="#2b6577", shallow="#79adb8", flats_line="#a9cdd2",
    beach="#c2bcb1", shell="#f7f4ee", cliff="#b4664a", cliff_dark="#7a3b27",
    field="#b2bf88", field_edge="#8a9963", field_row="#6f8150",
    forest="#2f4528", forest_dark="#1f2f1a", forest_hi="#43603a",
    fern="#3d5832", fern_dark="#263a20", cycad="#5c6e3d",
    marsh="#aeb088", marsh_dark="#7b8459",
    wall="#665a4f", wall_dark="#3d342d", wall_hi="#8a7d70",
    roof_hi="#f8f5ef", roof_lo="#bdb4a6", ridge="#6c635a", outline="#4b4239",
    lm_hi="#a39383", lm_lo="#6e6054", lm_ridge="#4a3f36",
    dug_hi="#b7a27f", dug_lo="#8e7a5c", dug_line="#5f4e39",
    shadow="#a2907a", quay="#d2cabb", quay_edge="#8f8676", plaza="#eadfcb",
    road="#e7dac3", road_edge="#a9977c",
    rock_hi="#5d6773", rock_lo="#262c33", rock_band="#6d7783", rock_inner="#d9d6cf", rock_edge="#171b20",
    ink="#3a2e27", icon="#4a2a1e", halo="#efe5d3", gm="#8b1e1e",
    paper="#f1e7d3",
)
NT = 9  # roof tone buckets


# ---------------------------------------------------------------- helpers
def geoms(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type in ("Polygon", "LineString", "Point"):
        return [g]
    out = []
    for x in getattr(g, "geoms", []):
        out.extend(geoms(x))
    return out


def polys(g):
    return [x for x in geoms(g) if x.geom_type == "Polygon"]


def f1(v):
    return f"{v:.1f}"


def d_ring(pts):
    return "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"


def d_line(pts):
    return "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def d_geom(g):
    out = []
    for p in polys(g):
        out.append(d_ring(list(p.exterior.coords)[:-1]))
        for h in p.interiors:
            out.append(d_ring(list(h.coords)[:-1]))
    return " ".join(out)


def d_lines(g):
    out = []
    for l in geoms(g):
        if l.geom_type == "LineString" and len(l.coords) > 1:
            out.append(d_line(list(l.coords)))
    return " ".join(out)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def path(d, fill="none", stroke="none", sw=1.0, extra=""):
    if not d:
        return ""
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:.2f}" {extra}/>'


def lerp_col(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def clamp(v, a, b):
    return max(a, min(b, v))


class Layer:
    def __init__(self, lid, label, hidden=False):
        self.lid, self.label, self.hidden, self.items = lid, label, hidden, []

    def add(self, s):
        if s:
            self.items.append(s)

    def svg(self, hidden=None):
        hid = self.hidden if hidden is None else hidden
        st = ' style="display:none"' if hid else ""
        return (f'<g id="{self.lid}" inkscape:groupmode="layer" inkscape:label="{esc(self.label)}"{st}>\n'
                + "\n".join(self.items) + "\n</g>")


LAYERS = {}


def layer(key, label, hidden=False):
    LAYERS[key] = Layer(key, label, hidden)
    return LAYERS[key]


def text(x, y, s, size=16, anchor="middle", italic=False, weight="normal", fill=None, spacing=0.0,
         rotate=0.0, halo=True, family=FONT, opacity=1.0):
    fill = fill or P["ink"]
    tr = f' transform="rotate({rotate:.1f} {x:.1f} {y:.1f})"' if rotate else ""
    style = (f'font-family="{family}" font-size="{size:.1f}" font-weight="{weight}" '
             f'letter-spacing="{spacing:.1f}" text-anchor="{anchor}"' + (' font-style="italic"' if italic else ""))
    out = ""
    if halo:
        out += (f'<text x="{x:.1f}" y="{y:.1f}" {style} fill="none" stroke="{P["halo"]}" '
                f'stroke-width="{size * 0.24:.1f}" stroke-linejoin="round" opacity="0.92"{tr}>{esc(s)}</text>')
    out += f'<text x="{x:.1f}" y="{y:.1f}" {style} fill="{fill}" opacity="{opacity}"{tr}>{esc(s)}</text>'
    return out


# ---------------------------------------------------------------- convex roof geometry
LX, LY = -0.62, -0.78  # light from the upper left (screen coordinates)


def clip_hp(poly, a, b, c):
    """Keep the part of a convex polygon (list of points) with a*x + b*y <= c."""
    out = []
    n = len(poly)
    for i in range(n):
        P0, Q0 = poly[i], poly[(i + 1) % n]
        fp = a * P0[0] + b * P0[1] - c
        fq = a * Q0[0] + b * Q0[1] - c
        if fp <= 0:
            out.append(P0)
        if (fp < 0 < fq) or (fq < 0 < fp):
            t = fp / (fp - fq)
            out.append((P0[0] + t * (Q0[0] - P0[0]), P0[1] + t * (Q0[1] - P0[1])))
    return out


def area_pts(pts):
    s = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        s += x0 * y1 - x1 * y0
    return s / 2


def edge_lines(pts):
    """Inward unit normals and offsets (n.p = d) for a positively oriented polygon."""
    out = []
    n = len(pts)
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0) or 1e-9
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        out.append((nx, ny, nx * x0 + ny * y0))
    return out


def roof_faces(pts, eaves=None):
    """Hipped roof of a convex polygon = lower envelope of its eave planes.
    Returns [(edge_index, face_points)]."""
    ln = edge_lines(pts)
    idx = [k for k in range(len(pts)) if eaves is None or eaves[k]]
    faces = []
    for k in idx:
        poly = pts
        nk = ln[k]
        for j in idx:
            if j == k:
                continue
            nj = ln[j]
            poly = clip_hp(poly, nk[0] - nj[0], nk[1] - nj[1], nk[2] - nj[2])
            if len(poly) < 3:
                break
        if len(poly) >= 3 and abs(area_pts(poly)) > 0.05:
            faces.append((k, poly, ln[k]))
    return faces


def inset_convex(pts, d):
    ln = edge_lines(pts)
    n = len(pts)
    out = []
    for k in range(n):
        a, b = ln[k - 1], ln[k]
        ca, cb = a[2] + d, b[2] + d
        det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < 1e-9:
            return None
        out.append(((ca * b[1] - a[1] * cb) / det, (a[0] * cb - ca * b[0]) / det))
    for k in range(n):
        ox, oy = pts[(k + 1) % n][0] - pts[k][0], pts[(k + 1) % n][1] - pts[k][1]
        ix, iy = out[(k + 1) % n][0] - out[k][0], out[(k + 1) % n][1] - out[k][1]
        if ox * ix + oy * iy <= 0:
            return None
    return out


def clean_pts(g, tol=0.35):
    """Simplified, positively oriented vertex list of a polygon; drops tiny edges and straight vertices."""
    g = orient(g.simplify(tol, preserve_topology=True), 1.0)
    pts = list(g.exterior.coords)[:-1]
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            v1 = (b[0] - a[0], b[1] - a[1])
            v2 = (c[0] - b[0], c[1] - b[1])
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            cr = v1[0] * v2[1] - v1[1] * v2[0]
            if l1 < 0.7 or (l1 * l2 > 0 and abs(cr) < 0.07 * l1 * l2 and v1[0] * v2[0] + v1[1] * v2[1] > 0):
                pts.pop(i)
                changed = True
                break
    return pts


def is_convex(pts):
    n = len(pts)
    if n < 3:
        return False
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if cr < -1e-6:
            return False
    return True


def convex_parts(g, depth=0):
    """Split a polygon into convex pieces by cutting at reflex vertices."""
    if g.is_empty or g.area < 6:
        return []
    pts = clean_pts(g)
    if len(pts) < 3:
        return []
    if is_convex(pts):
        return [pts]
    if depth > 5:
        hull = orient(Polygon(pts).convex_hull, 1.0)
        if g.area / hull.area > 0.9:
            return [clean_pts(hull)]
        return []
    n = len(pts)
    worst, wi = 0, None
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if cr < worst:
            worst, wi = cr, i
    a, b = pts[wi - 1], pts[wi]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    cut = LineString([(b[0] - dx / L * 0.01, b[1] - dy / L * 0.01), (b[0] + dx / L * 400, b[1] + dy / L * 400)])
    try:
        pieces = polys(split(Polygon(pts), cut))
    except Exception:
        pieces = []
    if len(pieces) < 2:
        hull = orient(Polygon(pts).convex_hull, 1.0)
        return [clean_pts(hull)] if g.area / hull.area > 0.88 else []
    out = []
    for p in pieces:
        out.extend(convex_parts(p, depth + 1))
    return out


def split_convex(pts, px, py, nx, ny):
    c = nx * px + ny * py
    a = clip_hp(pts, nx, ny, c)
    b = clip_hp(pts, -nx, -ny, -c)
    return a, b


def frame_of(pts):
    """Long axis unit vector, long and short extents of a convex polygon (min rotated rect)."""
    mrr = Polygon(pts).minimum_rotated_rectangle
    c = list(mrr.exterior.coords)
    e1 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    e2 = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    l1, l2 = math.hypot(*e1), math.hypot(*e2)
    if l1 >= l2:
        return (e1[0] / (l1 or 1), e1[1] / (l1 or 1)), l1, l2, mrr.centroid
    return (e2[0] / (l2 or 1), e2[1] / (l2 or 1)), l2, l1, mrr.centroid


# ---------------------------------------------------------------- roof groups
class RoofGroup:
    """Buildings collected per tone bucket so the SVG stays light."""

    def __init__(self, hi, lo, ridge, outline, sw_out=0.55, sw_ridge=0.28, shadow=True):
        self.hi, self.lo, self.ridge, self.outline = hi, lo, ridge, outline
        self.sw_out, self.sw_ridge, self.do_shadow = sw_out, sw_ridge, shadow
        self.b = [[] for _ in range(NT)]
        self.out, self.sh, self.extra = [], [], []
        self.pieces = 0

    def tone(self, ln):
        bl = (-ln[0]) * LX + (-ln[1]) * LY
        t = clamp(0.5 + 0.5 * bl, 0, 1)
        return min(NT - 1, int(t * NT))

    def piece(self, pts, eaves=None, outline=True):
        if len(pts) < 3 or abs(area_pts(pts)) < 2:
            return
        for k, fp, ln in roof_faces(pts, eaves):
            self.b[self.tone(ln)].append(d_ring(fp))
        if outline:
            self.out.append(d_ring(pts))
        if self.do_shadow:
            self.sh.append(d_ring([(x + 0.9, y + 1.4) for x, y in pts]))
        self.pieces += 1

    def flat(self, pts, fill, stroke=None):
        self.extra.append(path(d_ring(pts), fill=fill, stroke=stroke or self.outline, sw=0.35))

    def svg(self):
        s = []
        if self.do_shadow and self.sh:
            s.append(path(" ".join(self.sh), fill=P["shadow"], extra='opacity="0.75"'))
        for i, bucket in enumerate(self.b):
            if bucket:
                col = lerp_col(self.lo, self.hi, (i + 0.5) / NT)
                s.append(path(" ".join(bucket), fill=col, stroke=self.ridge, sw=self.sw_ridge,
                              extra='stroke-linejoin="round"'))
        if self.out:
            s.append(path(" ".join(self.out), fill="none", stroke=self.outline, sw=self.sw_out,
                          extra='stroke-linejoin="round"'))
        s.extend(self.extra)
        return "\n".join(s)


# ---------------------------------------------------------------- small shapes
def star(x, y, ro, ri, n, rot=0.0):
    pts = []
    for i in range(2 * n):
        r = ro if i % 2 == 0 else ri
        a = rot + math.pi * i / n
        pts.append((x + r * math.cos(a), y + r * math.sin(a)))
    return pts


def tree_fern(x, y, s=1.0):
    pts = star(x, y, 4.9 * s, 2.7 * s, 10, rng.uniform(0, 1))
    return d_ring(pts)


def cycad_d(x, y, s=1.0):
    return d_ring(star(x, y, 2.7 * s, 1.0 * s, 7, rng.uniform(0, 1)))


def conifer_d(x, y, s=1.0):
    n = 11
    pts = []
    for i in range(2 * n):
        r = (6.5 if i % 2 == 0 else 3.6) * s * rng.uniform(0.85, 1.12)
        a = math.pi * i / n
        pts.append((x + r * math.cos(a), y + r * math.sin(a)))
    return d_ring(pts)


def roughen(g, amp, seed, step=5.0):
    """Natural, ragged edge for soft areas (forest, killing ground)."""
    r = random.Random(seed)
    ph = [r.uniform(0, 6.28) for _ in range(3)]
    out = []
    for p in polys(g):
        ring = p.exterior
        n = max(16, int(ring.length / step))
        pts = []
        for i in range(n):
            d = i / n * ring.length
            q = ring.interpolate(d)
            q2 = ring.interpolate(min(ring.length, d + 1.0))
            tx, ty = q2.x - q.x, q2.y - q.y
            tl = math.hypot(tx, ty) or 1
            nx, ny = -ty / tl, tx / tl
            off = amp * (math.sin(d * 0.021 + ph[0]) + 0.5 * math.sin(d * 0.057 + ph[1]) + 0.3 * math.sin(d * 0.16 + ph[2]))
            pts.append((q.x + nx * off, q.y + ny * off))
        out.append(Polygon(pts).buffer(0))
    return unary_union(out)


# ---------------------------------------------------------------- base geometry from the canon layout
land = M.land
town = M.town
river_line = M.river_line
river_poly = M.river_poly
quay_zone = M.quay_zone
west_valve, east_valve, rock = M.west_valve, M.east_valve, M.rock
ww_pts, ew_pts = M.west_wall_pts, M.east_wall_pts
west_wall, east_wall = LineString(ww_pts), LineString(ew_pts)
MAIN_Y, bridge_x = M.MAIN_Y, M.bridge_x
west_gate, east_gate = M.west_gate, M.east_gate
LM = M.LM
_rc = np.array(M.river_c)


def river_x(y):
    return float(np.interp(y, _rc[:, 1], _rc[:, 0]))


def bank(x, y):
    return "west" if x < river_x(y) else "east"


def _flared_river():
    parts = [river_line.buffer(20, cap_style=2)]
    d = river_line.project(Point(river_x(1150), 1150))
    while d < river_line.length:
        p = river_line.interpolate(d)
        t = clamp((p.y - 1150) / 100, 0, 1)
        parts.append(p.buffer(20 + 17 * t * t, quad_segs=6))
        d += 3
    return unary_union(parts)


river_draw = _flared_river()
channel = LineString(M.catmull([(1198, 1236), (1206, 1300), (1190, 1362), (1200, 1420), (1197, 1470), (1197, 1600)], n=10))


# ---------------------------------------------------------------- streets: the planned grid, aged
PINS = [(M.west_gate[0], M.MAIN_Y), (M.east_gate[0], M.MAIN_Y), (M.bridge_x, M.MAIN_Y)]


def disp(x, y):
    """Smooth displacement field: streets keep the grid but lose the ruler-straight look."""
    k = clamp((y - 640) / 360, 0.2, 1.0) * 2.1  # the surveyed north stays straight
    for px, py in PINS:
        k *= 1 - math.exp(-((x - px) ** 2 + (y - py) ** 2) / (2 * 45 ** 2))
    dx = 2.8 * math.sin(x / 97.0 + 1.3) * math.cos(y / 131.0 + 0.4) + 1.3 * math.sin((x + y) / 61.0 + 2.1)
    dy = 2.8 * math.cos(x / 113.0 + 0.7) * math.sin(y / 89.0 + 2.6) + 1.3 * math.cos((x - y) / 57.0 + 0.3)
    return dx * k, dy * k


def wob(ls, step=5.0):
    n = max(2, int(ls.length / step))
    out = []
    for i in range(n + 1):
        p = ls.interpolate(i / n, normalized=True)
        dx, dy = disp(p.x, p.y)
        out.append((p.x + dx, p.y + dy))
    return LineString(out)


ST = []  # (line, width, kind)
xs, ys = M.xs_av, M.ys_av
for y in ys:
    ST.append((wob(LineString([(380, y), (2020, y)])), 30 if y == MAIN_Y else 22, "avenue"))
for x in xs:
    ST.append((wob(LineString([(x, 430), (x, 1262)])), 22, "avenue"))


def lane(a, b, horizontal, north):
    """Mid-block lane between two avenues: some go through, some jog, some never got built."""
    r = rng.random()
    if not north and r < 0.3:
        return None
    w = rng.uniform(4.0, 5.5) if not north else 8
    if not north and r < 0.6:
        t = rng.uniform(0.35, 0.65)
        j = rng.choice([-1, 1]) * rng.uniform(5, 11)
        if horizontal:
            xm = a[0] + (b[0] - a[0]) * t
            pts = [a, (xm - 3, a[1]), (xm + 3, a[1] + j), (b[0], b[1] + j)]
        else:
            ym = a[1] + (b[1] - a[1]) * t
            pts = [a, (a[0], ym - 3), (a[0] + j, ym + 3), (b[0] + j, b[1])]
        return wob(LineString(pts)), w
    return wob(LineString([a, b])), w


xb = [380] + list(xs) + [2020]
for y in [y + 60 for y in ys[:-1]]:
    for x0, x1 in zip(xb, xb[1:]):
        r = lane((x0, y), (x1, y), True, y < 700)
        if r:
            ST.append((r[0], r[1], "lane"))
yb = [430] + list(ys) + [1262]
for x in [x + 60 for x in xs]:
    for y0, y1 in zip(yb, yb[1:]):
        r = lane((x, y0), (x, y1), False, y1 <= 680)
        if r:
            ST.append((r[0], r[1], "lane"))
# seafront promenade
ST.append((wob(LineString([(560, 1222), (1840, 1222)])), 18, "avenue"))
# ring road inside each wall
for wl in (west_wall, east_wall):
    for side in (1, -1):
        off = wl.offset_curve(13 * side)
        if off.is_empty:
            continue
        mid = off.interpolate(0.4, normalized=True)
        if town.contains(mid):
            ST.append((off, 7, "ring"))
            break

grid_streets = unary_union([l.buffer(w / 2, cap_style=2, join_style=2) for l, w, k in ST])
knot_area = M.knot_area
knot_lanes = unary_union([l.buffer(3.4) for l in M.knot_lines]).intersection(knot_area)
street_poly = grid_streets.difference(knot_area).union(knot_lanes)

# little squares where some lanes cross: wells and tree ferns
squares = []
for y in [y + 60 for y in ys[:-1]]:
    for x in [x + 60 for x in xs]:
        if y > 800 and rng.random() < 0.22 and town.buffer(-40).contains(Point(x, y)) and not knot_area.buffer(20).contains(Point(x, y)):
            dx, dy = disp(x, y)
            squares.append(Point(x + dx, y + dy).buffer(rng.uniform(8, 11), quad_segs=3))
square_poly = unary_union(squares) if squares else Polygon()

reserved = unary_union(list(LM.values())).buffer(4)
buildable = town.buffer(-6.5).difference(street_poly).difference(square_poly) \
    .difference(quay_zone.buffer(1.0)).difference(reserved)


# ---------------------------------------------------------------- lots
def subdivide(g, amin, amax, jit, alley_p=0.0, alley_w=2.5, minw=6.0, tmid=0.14):
    out, stack = [], [(g, 0)]
    while stack:
        cur, d = stack.pop()
        if cur.area < 4:
            continue
        target = rng.uniform(amin, amax)
        (ux, uy), L, S, c = frame_of(list(cur.exterior.coords)[:-1])
        if cur.area <= target or d > 14 or L < 2 * minw:
            out.append(cur)
            continue
        t = 0.5 + rng.uniform(-tmid, tmid)
        cx, cy = c.x + ux * (t - 0.5) * L, c.y + uy * (t - 0.5) * L
        a = math.radians(rng.gauss(0, jit))
        px, py = -uy, ux
        dx, dy = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)
        cut = LineString([(cx - dx * 600, cy - dy * 600), (cx + dx * 600, cy + dy * 600)])
        if cur.area > 3.2 * amax and rng.random() < alley_p:
            parts = polys(cur.difference(cut.buffer(alley_w / 2, cap_style=2)))
        else:
            try:
                parts = polys(split(cur, cut))
            except Exception:
                parts = []
        if len(parts) < 2:
            out.append(cur)
            continue
        for p in parts:
            stack.append((p, d + 1))
    return out


def frontage_lots(block, depth, wmin, wmax, jit=2.5):
    """Old-town block: a band of street-front lots of varied width round the edge, and the core."""
    from shapely.ops import polygonize
    core = block.buffer(-depth, join_style=2)
    core = max(polys(core), key=lambda p: p.area) if not core.is_empty else Polygon()
    band = block.difference(core.buffer(0.01)) if not core.is_empty else block
    blk = orient(block.simplify(0.8, preserve_topology=True), 1.0)
    cuts = []
    rings = [blk.exterior] + list(blk.interiors)
    for ring in rings:
        co = list(ring.coords)
        for i in range(len(co) - 1):
            (ax, ay), (bx, by) = co[i], co[i + 1]
            L = math.hypot(bx - ax, by - ay)
            if L < 4:
                continue
            ux, uy = (bx - ax) / L, (by - ay) / L
            nx, ny = -uy, ux  # inward for a positively oriented exterior
            d = rng.uniform(wmin, wmax) * 0.6
            while d < L - wmin * 0.5:
                a = math.radians(rng.gauss(0, jit))
                mx, my = nx * math.cos(a) - ny * math.sin(a), nx * math.sin(a) + ny * math.cos(a)
                px, py = ax + ux * d, ay + uy * d
                cuts.append(LineString([(px - mx * 2, py - my * 2), (px + mx * (depth + 4), py + my * (depth + 4))]))
                d += rng.uniform(wmin, wmax)
    pieces = polygonize(unary_union([band.boundary] + cuts))
    lots = [p for p in pieces if p.area > 6 and band.buffer(0.05).contains(p.representative_point())]
    return lots, core


def built_prob(x, y):
    """Surveyed but empty by the rock; filling up toward the bridge, the main avenue and the harbour."""
    t = clamp((y - 600) / 330, 0, 1)
    p = 0.05 + 0.88 * t ** 1.2
    br = math.exp(-math.dist((x, y), (bridge_x, MAIN_Y)) / 200) * 0.4
    av = math.exp(-abs(y - MAIN_Y) / 60) * 0.25
    return clamp(p + br + av, 0, 0.96)


RG = {
    "west": RoofGroup(P["roof_hi"], P["roof_lo"], P["ridge"], P["outline"]),
    "east": RoofGroup(lerp_col(P["roof_hi"], "#e9e1d4", 0.5), lerp_col(P["roof_lo"], "#b8ad9e", 0.5), P["ridge"], P["outline"]),
    "knot": RoofGroup("#eee6d8", "#bdb2a2", P["ridge"], P["outline"]),
    "out": RoofGroup(P["roof_hi"], P["roof_lo"], P["ridge"], P["outline"]),
    "lm": RoofGroup(P["lm_hi"], P["lm_lo"], P["lm_ridge"], P["outline"], sw_out=0.7),
    "keep": RoofGroup("#f4efe6", "#bfb6a8", P["ridge"], P["outline"], sw_out=0.7),
    "dug": RoofGroup(P["dug_hi"], P["dug_lo"], P["dug_line"], P["dug_line"], sw_out=0.4, sw_ridge=0.2),
}
yards, ferns, cycads, windtowers, survey, wells = [], [], [], [], [], []
stats = dict(houses=0, pieces=0, empty_plots=0, court=0, vault=0)


def add_vault(rg, pts, ribs=True):
    """Barrel vault: two long eaves only, ribs across."""
    (ux, uy), L, S, c = frame_of(pts)
    n = len(pts)
    eaves = []
    for k in range(n):
        ex, ey = pts[(k + 1) % n][0] - pts[k][0], pts[(k + 1) % n][1] - pts[k][1]
        le = math.hypot(ex, ey) or 1
        eaves.append(abs(ex / le * ux + ey / le * uy) > 0.8)
    if sum(eaves) < 2:
        eaves = None
    rg.piece(pts, eaves)
    if ribs:
        k = int(L / 3.2)
        for i in range(1, k):
            t = i / k - 0.5
            px_, py_ = c.x + ux * t * L, c.y + uy * t * L
            seg = LineString([(px_ - uy * S, py_ + ux * S), (px_ + uy * S, py_ - ux * S)]).intersection(Polygon(pts).buffer(-0.4))
            if not seg.is_empty:
                rg.extra.append(path(d_lines(seg), stroke=P["ridge"], sw=0.22, extra='opacity="0.8"'))


def compound(lot, zone, side):
    """Turn one lot into a house compound: courtyard house, row pieces, L-house or vault."""
    rg = RG[zone]
    g = lot.buffer(-rng.uniform(0.12, 0.35), join_style=2)
    if not g.is_empty:
        g = affinity.rotate(g, rng.uniform(-0.5, 0.5), origin="centroid")
    if g.is_empty or g.area < 20:
        return False
    g = max(polys(g), key=lambda p: p.area)
    pts = clean_pts(g)
    if len(pts) < 3:
        return False
    if not is_convex(pts):
        parts = convex_parts(g)
        if not parts:
            return False
        for pp in parts:
            if abs(area_pts(pp)) > 8:
                rg.piece(pp)
        stats["houses"] += 1
        return True
    (ux, uy), L, S, c = frame_of(pts)
    r = rng.random()
    rich = side == "west" and zone == "west"
    if zone == "knot":
        rg.piece(pts)
    elif S >= 13 and ((rich and r < 0.8) or (not rich and r < 0.3)):
        d = clamp(S * rng.uniform(0.26, 0.31), 3.4, 6.0)
        inner = inset_convex(pts, d)
        if inner is None or abs(area_pts(inner)) < 18:
            rg.piece(pts)
        else:
            n = len(pts)
            drop = rng.randrange(n) if rng.random() < 0.22 else -1
            for k in range(n):
                if k == drop:
                    continue
                wing = [pts[k], pts[(k + 1) % n], inner[(k + 1) % n], inner[k]]
                if abs(area_pts(wing)) > 3:
                    rg.piece(wing, [True, False, True, False])
            yards.append(Polygon(inner))
            ccx, ccy = Polygon(inner).centroid.coords[0]
            if rng.random() < 0.55:
                ferns.append((ccx + rng.uniform(-1, 1), ccy + rng.uniform(-1, 1), rng.uniform(0.7, 1.0)))
            elif rich and rng.random() < 0.4:
                wells.append((ccx, ccy, "pool", inner))
            if rich and rng.random() < 0.35:
                k = rng.randrange(n)
                vx, vy = pts[k]
                nx_, ny_ = inner[k][0] - vx, inner[k][1] - vy
                ln = math.hypot(nx_, ny_) or 1
                cx_, cy_ = vx + nx_ / ln * 2.6, vy + ny_ / ln * 2.6
                windtowers.append((cx_, cy_, math.atan2(uy, ux)))
            stats["court"] += 1
    elif side == "east" and zone == "east" and L / max(S, 1) > 1.9 and r < 0.35:
        add_vault(rg, pts)
        stats["vault"] += 1
    elif L > 15 and r < 0.75:
        # row pieces: split across the long axis into two or three houses of different depth
        cuts = [rng.uniform(0.4, 0.62)] if L < 26 else sorted([rng.uniform(0.25, 0.4), rng.uniform(0.6, 0.75)])
        rest = pts
        last = 0.0
        pieces = []
        for t in cuts:
            px_, py_ = c.x + ux * (t - 0.5) * L, c.y + uy * (t - 0.5) * L
            a_, b_ = split_convex(rest, px_, py_, ux, uy)
            pieces.append(a_)
            rest = b_
        pieces.append(rest)
        for k, pc in enumerate(pieces):
            if len(pc) < 3 or abs(area_pts(pc)) < 10:
                continue
            if rng.random() < 0.18 and len(pieces) > 1:
                # yard instead of a house: an L-shaped compound
                yards.append(Polygon(pc))
                if rng.random() < 0.5:
                    q = Polygon(pc).centroid
                    ferns.append((q.x, q.y, rng.uniform(0.7, 1.0)))
                continue
            if rng.random() < 0.15:
                # shrink the piece a little across the short axis, leaving a side passage
                (vx_, vy_), L2, S2, c2 = frame_of(pc)
                sh = rng.uniform(1.0, 2.2)
                a_, _ = split_convex(pc, c2.x + vy_ * (S2 / 2 - sh), c2.y - vx_ * (S2 / 2 - sh), vy_, -vx_)
                if len(a_) >= 3 and abs(area_pts(a_)) > 10:
                    pc = a_
            rg.piece(pc)
    else:
        rg.piece(pts)
    stats["houses"] += 1
    return True


blocks = polys(buildable.difference(knot_area.buffer(3)))


def place_lot(lot, side, p_built, north):
    lx, ly = lot.centroid.coords[0]
    if rng.random() < p_built:
        compound(lot, side, side)
        return
    stats["empty_plots"] += 1
    if north:
        survey.append(lot.buffer(-1.2, join_style=2))
    elif rng.random() < 0.35:
        q = lot.representative_point()
        for _ in range(rng.randint(1, 3)):
            ferns.append((q.x + rng.uniform(-4, 4), q.y + rng.uniform(-4, 4), rng.uniform(0.6, 1.0)))


for b in blocks:
    if b.area < 60 or b.buffer(-2.5).is_empty:
        continue
    cx, cy = b.centroid.coords[0]
    side = bank(cx, cy)
    if cy < 700:
        # surveyed and mostly empty: neat plots, a few new houses
        for lot in subdivide(b, 300, 420, 0.0, minw=12, tmid=0.0):
            if lot.area < 30 or lot.buffer(-2.0).is_empty:
                continue
            place_lot(lot, side, built_prob(*lot.centroid.coords[0]), True)
        continue
    if side == "west":
        lots, core = frontage_lots(b, rng.uniform(15, 19), 9, 17)
    else:
        lots, core = frontage_lots(b, rng.uniform(11, 14), 6, 11)
    wmax = 17 if side == "west" else 11
    depth_ = 17 if side == "west" else 12.5
    split_lots = []
    for lot in lots:
        if lot.area > 1.6 * depth_ * wmax:
            split_lots.extend(subdivide(lot, 0.6 * depth_ * wmax, 1.2 * depth_ * wmax, 3.0, minw=5))
        else:
            split_lots.append(lot)
    for lot in split_lots:
        if lot.area < 25 or lot.buffer(-1.8).is_empty:
            continue
        lx, ly = lot.centroid.coords[0]
        place_lot(lot, side, built_prob(lx, ly), ly < 760)
    # the core: yards, gardens and the odd big compound or workshop
    for core_g in polys(core):
        if core_g.area < 40:
            continue
        for lot in subdivide(core_g, 220, 600, 5.0, minw=8):
            if lot.area < 40 or lot.buffer(-2.5).is_empty:
                continue
            lx, ly = lot.centroid.coords[0]
            if rng.random() < built_prob(lx, ly) * (0.45 if side == "west" else 0.6):
                compound(lot, side, side)
            else:
                yards.append(lot.buffer(-0.8, join_style=2))
                if rng.random() < 0.6:
                    q = lot.representative_point()
                    for _ in range(rng.randint(1, 4)):
                        ferns.append((q.x + rng.uniform(-6, 6), q.y + rng.uniform(-6, 6), rng.uniform(0.7, 1.1)))

# landing-camp knot: crooked, old, packed
for b in polys(knot_area.intersection(town.buffer(-6)).difference(knot_lanes.buffer(0.5)).difference(quay_zone.buffer(1)).difference(reserved)):
    if b.area < 30:
        continue
    for lot in subdivide(b, 50, 130, 9.0, alley_p=0.2, alley_w=2.2, minw=5.0):
        if lot.area < 22 or lot.buffer(-2.1).is_empty:
            continue
        if rng.random() < 0.9:
            compound(lot, "knot", "east")

stats["pieces"] = sum(r.pieces for r in RG.values())

# ---------------------------------------------------------------- landmarks (darker roofs, Watabou style)
lmL = RG["lm"]


def lm_piece(g, eaves=None):
    for pp in convex_parts(g):
        lmL.piece(pp, eaves)


def rect(cx, cy, w, h, ang=0):
    return affinity.rotate(box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), ang, origin=(cx, cy))


plazas = []
# meydan at the west bridgehead: paved square with a fountain
plazas.append(LM["meydan"].buffer(3, join_style=2))
# Mizan: courtyard building
mz = clean_pts(LM["mizan"])
inner = inset_convex(mz, 12)
for k in range(len(mz)):
    lmL.piece([mz[k], mz[(k + 1) % len(mz)], inner[(k + 1) % len(mz)], inner[k]], [True, False, True, False])
plazas.append(Polygon(inner))
lm_piece(LM["yazicilar"])
# theatre: half ring of seats opening south, stage house in front
th = LM["tiyatro"].centroid
cav = Point(th.x, th.y + 6).buffer(40).difference(Point(th.x, th.y + 6).buffer(17)).intersection(box(th.x - 50, th.y - 50, th.x + 50, th.y + 6))
theatre_cavea = cav
lm_piece(rect(th.x, th.y + 16, 46, 10))
# guild halls round a yard
g0 = LM["guilds"].centroid
plazas.append(LM["guilds"].buffer(2, join_style=2))
for dx, dy, w_, h_ in [(-40, -24, 26, 20), (0, -26, 30, 18), (40, -24, 26, 20), (-40, 22, 26, 22), (40, 22, 26, 22)]:
    lm_piece(rect(g0.x + dx, g0.y + dy, w_, h_))
# fighters' pit
dv = LM["dovus"].centroid
# fish market hall at the river mouth
fb = LM["balik"]
lm_piece(rect(fb.centroid.x, fb.centroid.y - 1, 84, 16))
# Boru stable halls (vaulted) with ramps to the river
boru_halls = [rect(1365 + k * 28, 700, 22, 66) for k in range(4)]
for hgeom in boru_halls:
    add_vault(lmL, clean_pts(hgeom), ribs=True)
# Navos enclave against the east wall: walled, drill yard, barracks
nv = LM["navos"]
navos_wall = nv
for (x0, y0, x1, y1) in [(1650, 890, 1712, 902), (1650, 906, 1712, 918), (1655, 990, 1735, 1002)]:
    lm_piece(box(x0, y0, x1, y1).intersection(nv.buffer(-4)))
# customs houses
for k in ("tarti_w", "tarti_e", "tarti_r"):
    lm_piece(LM[k].buffer(-1, join_style=2))
# guard posts (Karakol): small square towers
karakol = [(west_gate[0] + 26, MAIN_Y + 22), (east_gate[0] - 26, MAIN_Y + 22), (bridge_x - 48, MAIN_Y + 24), (bridge_x + 48, MAIN_Y - 24)]

# ---------------------------------------------------------------- outside the walls
outG = RG["out"]
dugG = RG["dug"]

# mansions on the western coastal rise (one burned: GM only)
mansion_walls, mansion_gardens, mansion_pools = [], [], []
for i, (x, y) in enumerate(M.mansion_spots):
    ang = rng.uniform(-12, 12)
    garden = rect(x, y, 62, 50, ang)
    if i == 4:
        burned_garden = garden
        continue
    mansion_walls.append(garden)
    mansion_gardens.append(garden)
    house = clean_pts(rect(x - 6, y - 4, 34, 28, ang))
    inn = inset_convex(house, 7)
    for k in range(4):
        outG.piece([house[k], house[(k + 1) % 4], inn[(k + 1) % 4], inn[k]], [True, False, True, False])
    yards.append(Polygon(inn))
    ferns.append((Polygon(inn).centroid.x, Polygon(inn).centroid.y, 0.9))
    windtowers.append((house[0][0] + 3, house[0][1] + 3, math.radians(ang)))
    outG.piece(clean_pts(rect(x + 20, y + 14, 12, 8, ang)))           # Tazı stalls
    mansion_pools.append(rect(x + 16, y - 12, 10, 6, ang))
    for _ in range(7):
        px_, py_ = x + rng.uniform(-28, 28), y + rng.uniform(-22, 22)
        q = Point(px_, py_)
        if garden.buffer(-3).contains(q) and not rect(x - 6, y - 4, 38, 32, ang).contains(q):
            ferns.append((px_, py_, rng.uniform(0.7, 1.1)))

# dugout fields on the coast outside both walls: half the city lives here
dug_zones = []
for dz, wl in ((M.dug_w, west_wall), (M.dug_e, east_wall)):
    z = dz.buffer(28).intersection(land.buffer(-10)).difference(wl.buffer(30)).difference(M.mansion_rise.buffer(10))
    for g_ in polys(z):
        if g_.area > 2000:
            dug_zones.append(g_)
dug_paths = []
n_dug = 0
for z in dug_zones:
    minx, miny, maxx, maxy = z.bounds
    # a few winding footpaths through the field, roughly along the shore
    paths_here = []
    for k in range(5):
        y0 = miny + (maxy - miny) * (k + 0.5) / 5
        pts = []
        for i in range(14):
            xx = minx - 20 + (maxx - minx + 40) * i / 13
            pts.append((xx, y0 + 9 * math.sin(xx / 37 + k * 1.7) + rng.uniform(-3, 3)))
        ln = LineString(pts).intersection(z)
        for l in geoms(ln):
            if l.geom_type == "LineString" and l.length > 30:
                paths_here.append(l)
    for k in range(3):
        x0 = minx + (maxx - minx) * (k + 0.5) / 3 + rng.uniform(-20, 20)
        pts = [(x0 + 12 * math.sin(yy / 29 + k), yy) for yy in np.linspace(miny - 20, maxy + 20, 12)]
        ln = LineString(pts).intersection(z)
        for l in geoms(ln):
            if l.geom_type == "LineString" and l.length > 30:
                paths_here.append(l)
    dug_paths.extend(paths_here)
    path_buf = unary_union([l.buffer(2.0) for l in paths_here])
    occupied = []
    for l in paths_here:
        d = 3.0
        while d < l.length - 3:
            p0 = l.interpolate(d)
            p1 = l.interpolate(min(l.length, d + 1))
            tx, ty = p1.x - p0.x, p1.y - p0.y
            tl = math.hypot(tx, ty) or 1
            tx, ty = tx / tl, ty / tl
            for sgn in (1, -1):
                for row in (0, 1):
                    if row == 1 and rng.random() < 0.45:
                        continue
                    w_, h_ = rng.uniform(5.0, 7.5), rng.uniform(4.0, 5.5)
                    off = 2.0 + h_ / 2 + 0.6 + row * (h_ + 1.4)
                    cx_, cy_ = p0.x - ty * off * sgn, p0.y + tx * off * sgn
                    ang = math.degrees(math.atan2(ty, tx)) + rng.uniform(-8, 8)
                    g_ = rect(cx_, cy_, w_, h_, ang)
                    if z.contains(g_) and not g_.intersects(path_buf) and all(not g_.intersects(o) for o in occupied[-60:]):
                        occupied.append(g_.buffer(0.7))
                        pp = clean_pts(g_)
                        dugG.piece(pp)
                        n_dug += 1
            d += rng.uniform(6.5, 8.0)
stats["dugouts"] = n_dug

# lime kilns and shell heaps on the eastern shore
kx0, ky0 = M.kilns_c
kilns = [(kx0 - 60 + i * 30 + rng.uniform(-5, 5), ky0 - 30 + rng.uniform(-10, 10)) for i in range(5)]
shell_heaps = []
for i in range(8):
    x, y = kx0 - 85 + rng.uniform(0, 175), ky0 + rng.uniform(-2, 26)
    shell_heaps.append(Point(x, y).buffer(1).buffer(rng.uniform(6, 11)).intersection(land.buffer(-3)))
for i in range(3):
    outG.piece(clean_pts(rect(kx0 - 40 + i * 34, ky0 - 62 + rng.uniform(-4, 4), 18, 10, rng.uniform(-10, 10))))

# racing ground on the eastern flats
hx, hy = M.hip_c
track_out = affinity.scale(Point(hx, hy).buffer(1, quad_segs=32), 160, 62)
track_in = affinity.scale(Point(hx, hy).buffer(1, quad_segs=32), 126, 34)
add_vault(outG, clean_pts(rect(hx, hy - 82, 120, 12)), ribs=False)  # stands
outG.piece(clean_pts(rect(hx - 74, hy - 74, 16, 10, -18)))
outG.piece(clean_pts(rect(hx + 74, hy - 74, 16, 10, 18)))

# fenced cycad fields with watchtowers
field_parts, field_fences, towers_f = [], [], []
for fbox in M.fields:
    f = affinity.rotate(fbox, rng.uniform(-6, 6), origin="centroid")
    field_fences.append(f.buffer(5, join_style=2))
    for part in subdivide(f, 4000, 9000, 6.0, minw=30):
        q = part.buffer(-3.0, join_style=2).buffer(-3, join_style=1).buffer(3, join_style=1)
        if not q.is_empty:
            field_parts.append(q)
    c = list(f.exterior.coords)[rng.randrange(4)]
    towers_f.append(c)

# ---------------------------------------------------------------- layers
ground = layer("ground", "01 Zemin ve deniz")
ground.add(f'<rect x="-10" y="-10" width="{W + 20}" height="{H + 20}" fill="{P["water"]}"/>')
# tidal flats inside the basin (it dries at low tide)
tf = Polygon(M.lowtide_pts + list(reversed([p for p in M.coast_pts if 370 <= p[0] <= 2030]))).buffer(0)
ground.add(path(d_geom(tf.buffer(6).difference(land)), fill=P["shallow"], extra='opacity="0.85"'))
def _channel_poly():
    parts, d = [], 0.0
    while d <= channel.length:
        p = channel.interpolate(d)
        t = clamp((1300 - p.y) / 64, 0, 1)
        parts.append(p.buffer(16 + 21 * t * t * (3 - 2 * t), quad_segs=6))
        d += 3
    return unary_union(parts)


ground.add(path(d_geom(_channel_poly().difference(land)), fill=P["water"]))
for k in range(1, 6):
    off = M.coast_line.offset_curve(-k * 26)
    ln = off.intersection(tf.buffer(-4))
    ground.add(path(d_lines(ln), stroke=P["flats_line"], sw=1.2, extra='stroke-dasharray="20 9" opacity="0.7"'))
ground.add(path(d_geom(land), fill=P["ground"], stroke=P["water_edge"], sw=1.2))
# ash-grey beach with white shell tide-lines
beach = land.intersection(M.coast_line.buffer(22)).intersection(box(380, 1000, 2020, 1600))
ground.add(path(d_geom(beach), fill=P["beach"]))
for k in range(1, 4):
    off = M.coast_line.offset_curve(k * 5.5)
    ln = off.intersection(beach)
    ground.add(path(d_lines(ln), stroke=P["shell"], sw=0.9, extra='stroke-dasharray="11 4 2 4" opacity="0.9"'))
# red cliffs on the inlet sides
for side_pts in ([p for p in M.coast_pts if p[0] < 470], [p for p in M.coast_pts if p[0] > 1930]):
    if len(side_pts) < 2:
        continue
    cl = LineString(side_pts)
    ground.add(path(d_geom(cl.buffer(16, cap_style=2).intersection(land)), fill=P["cliff"]))
    n = int(cl.length / 7)
    hd = []
    for i in range(n):
        p = cl.interpolate(i * 7)
        q = cl.interpolate(min(cl.length, i * 7 + 1))
        dx, dy = q.x - p.x, q.y - p.y
        Lh = math.hypot(dx, dy) or 1
        nx, ny = dy / Lh, -dx / Lh
        if ny > 0:
            nx, ny = -nx, -ny
        ln_ = 9 + 6 * (i % 2)
        hd.append(f"M{p.x:.1f},{p.y:.1f} L{p.x + nx * ln_:.1f},{p.y + ny * ln_:.1f}")
    ground.add(path(" ".join(hd), stroke=P["cliff_dark"], sw=1.1))
# town ground: swept and lighter inside the walls
ground.add(path(d_geom(town), fill=P["town"]))
# red dust at the foot of the walls
dust = unary_union([west_wall.buffer(16), east_wall.buffer(16)]).intersection(town)
ground.add(path(d_geom(dust), fill="#c98c6c", extra='opacity="0.28"'))

cl_ = layer("country", "02 Sur dışı: ölüm tarlası, tarlalar, bataklık")
# killing ground: cleared red earth with stumps and bones (soft edge)
kill = roughen(M.kill, 9, 7).difference(rock.buffer(4)).difference(river_poly)
for b_, op in ((16, 0.18), (8, 0.3)):
    cl_.add(path(d_geom(kill.buffer(b_).difference(rock).difference(river_poly).intersection(land)), fill=P["kill"], extra=f'opacity="{op}"'))
cl_.add(path(d_geom(kill), fill=P["kill"], extra='opacity="0.72"'))
stumps, bones = [], []
minx, miny, maxx, maxy = kill.bounds
for _ in range(420):
    x, y = rng.uniform(minx, maxx), rng.uniform(miny, maxy)
    if kill.buffer(-3).contains(Point(x, y)):
        if rng.random() < 0.72:
            r_ = rng.uniform(1.1, 2.3)
            stumps.append(f"M{x - r_:.1f},{y:.1f} a{r_:.1f},{r_:.1f} 0 1,0 {2 * r_:.1f},0 a{r_:.1f},{r_:.1f} 0 1,0 {-2 * r_:.1f},0Z")
        else:
            a_ = rng.uniform(0, math.pi)
            l_ = rng.uniform(2.5, 4.5)
            bones.append(f"M{x - l_ * math.cos(a_):.1f},{y - l_ * math.sin(a_):.1f} L{x + l_ * math.cos(a_):.1f},{y + l_ * math.sin(a_):.1f}")
cl_.add(path(" ".join(stumps), fill="#5e3426", extra='opacity="0.85"'))
cl_.add(path(" ".join(bones), stroke="#f3ece0", sw=0.9, extra='stroke-linecap="round"'))
# two great ribcages of beasts that tried
for (bx, by, ang) in ((1010, 250, -20), (1420, 300, 25)):
    ribs = []
    for i in range(7):
        t = (i - 3) * 4.2
        ribs.append(f"M{bx + t:.1f},{by:.1f} Q{bx + t + 3:.1f},{by - 9:.1f} {bx + t + 1:.1f},{by - 14:.1f}")
        ribs.append(f"M{bx + t:.1f},{by:.1f} Q{bx + t + 3:.1f},{by + 9:.1f} {bx + t + 1:.1f},{by + 14:.1f}")
    ribs.append(f"M{bx - 16:.1f},{by:.1f} L{bx + 18:.1f},{by:.1f}")
    cl_.add(f'<g transform="rotate({ang} {bx} {by})">' + path(" ".join(ribs), stroke="#f3ece0", sw=1.1, extra='stroke-linecap="round"') + "</g>")
# grazing marsh upriver
marsh = M.marsh
cl_.add(path(d_geom(marsh.buffer(6).difference(river_poly)), fill=P["marsh"], extra='opacity="0.45"'))
cl_.add(path(d_geom(marsh), fill=P["marsh"], extra='opacity="0.8"'))
pools, tufts = [], []
mnx, mny, mxx, mxy = marsh.bounds
for _ in range(26):
    x, y = rng.uniform(mnx, mxx), rng.uniform(mny, mxy)
    if marsh.buffer(-8).contains(Point(x, y)):
        pools.append(d_geom(affinity.scale(Point(x, y).buffer(1, quad_segs=6), rng.uniform(5, 11), rng.uniform(2.5, 4.5))))
for _ in range(500):
    x, y = rng.uniform(mnx, mxx), rng.uniform(mny, mxy)
    if marsh.buffer(-3).contains(Point(x, y)):
        tufts.append(f"M{x:.1f},{y:.1f} l0,-4.5 M{x - 1.5:.1f},{y:.1f} l-0.9,-3.4 M{x + 1.5:.1f},{y:.1f} l0.9,-3.4")
cl_.add(path(" ".join(pools), fill=P["water"], extra='opacity="0.75"'))
cl_.add(path(" ".join(tufts), stroke=P["marsh_dark"], sw=0.6))
# fields
cl_.add(path(" ".join(d_geom(f) for f in field_fences), fill="none", stroke="#7d5f42", sw=1.0, extra='stroke-dasharray="4 2.5"'))
cl_.add(path(" ".join(d_geom(f) for f in field_parts), fill=P["field"], stroke=P["field_edge"], sw=0.9))
rows = []
for f in field_parts:
    (ux, uy), L, S, c = frame_of(list(f.exterior.coords)[:-1])
    k = int(S / 7)
    for i in range(-k // 2, k // 2 + 1):
        ox, oy = -uy * i * 7, ux * i * 7
        ln = LineString([(c.x + ox - ux * L, c.y + oy - uy * L), (c.x + ox + ux * L, c.y + oy + uy * L)]).intersection(f.buffer(-3))
        for l in geoms(ln):
            if l.geom_type != "LineString":
                continue
            d = 2.0
            while d < l.length:
                p = l.interpolate(d)
                rows.append(cycad_d(p.x, p.y, 0.8))
                d += 6.5
cl_.add(path(" ".join(rows), fill=P["field_row"], extra='opacity="0.85"'))
for (x, y) in towers_f:
    cl_.add(f'<rect x="{x - 4:.1f}" y="{y - 4:.1f}" width="8" height="8" fill="#6d5640" stroke="{P["outline"]}" stroke-width="0.6"/>'
            f'<path d="M{x - 4:.1f},{y - 4:.1f} L{x + 4:.1f},{y + 4:.1f} M{x + 4:.1f},{y - 4:.1f} L{x - 4:.1f},{y + 4:.1f}" stroke="#3b2c20" stroke-width="0.6"/>')
# racing ground
cl_.add(path(d_geom(track_out.difference(track_in)), fill="#e3cfae", stroke=P["outline"], sw=0.8))
cl_.add(path(d_geom(track_in), fill="#d2bb98", stroke=P["outline"], sw=0.6))
cl_.add(path(f"M{hx - 95},{hy} L{hx + 95},{hy}", stroke="#9b8466", sw=3))
# dugout field ground
cl_.add(path(" ".join(d_geom(z.buffer(6).buffer(-6)) for z in dug_zones), fill="#cdb594", extra='opacity="0.55"'))

rd = layer("roads", "03 Yollar ve patikalar")
for rp, w in ((M.r1, 12), (M.r2, 8), (M.r3, 11)):
    ln = LineString(rp)
    rd.add(path(d_line(rp), stroke=P["road_edge"], sw=w + 1.6, extra='stroke-linecap="round" stroke-linejoin="round"'))
    rd.add(path(d_line(rp), stroke=P["road"], sw=w, extra='stroke-linecap="round" stroke-linejoin="round"'))
# footpaths: dugouts to the gates and the beach, mansions, kilns, fields
foot = [
    [west_gate, (690, 900), (640, 1010), (560, 1100)],
    [east_gate, (1720, 900), (1770, 1010), (1860, 1100)],
    [(1900, 780), (2000, 900), (2060, 1060), (2100, 1190)],
    [(330, 470), (300, 380), (330, 330)],
    [(560, 110), (600, 200), (610, 300)],
    [(1900, 780), (1860, 600), (1820, 420), (1810, 300)],
    [(1820, 420), (1960, 380), (2040, 360)],
]
rd.add(path(" ".join(d_line(M.catmull(f, n=8)) for f in foot), stroke="#9a8669", sw=1.0, extra='stroke-dasharray="5 3" opacity="0.8"'))
rd.add(path(" ".join(d_lines(l) for l in dug_paths), stroke="#b39c7c", sw=3.4, extra='stroke-linecap="round" opacity="0.7"'))

veg = layer("veg", "04 Bitki örtüsü: dev kozalaklılar, ağaç eğrelti otları, sikadlar")
forest_d, forest_edge, forest_hi = [], [], []
FOREST = [roughen(z, 16, 30 + i) for i, z in enumerate(M.forest_zones)]
for z in FOREST:
    zz = z.intersection(box(-20, -20, W + 20, H + 20)).intersection(land)
    for g_ in polys(zz):
        forest_d.append(d_geom(g_))
        bd = g_.exterior
        d = 0.0
        while d < bd.length:
            p = bd.interpolate(d)
            if 0 < p.x < W and 0 < p.y < H:
                forest_edge.append(conifer_d(p.x, p.y, rng.uniform(1.2, 1.9)))
            d += rng.uniform(5, 9)
        mnx, mny, mxx, mxy = g_.bounds
        for _ in range(int(g_.area / 700)):
            x, y = rng.uniform(mnx, mxx), rng.uniform(mny, mxy)
            if g_.buffer(-10).contains(Point(x, y)):
                forest_hi.append(conifer_d(x, y, rng.uniform(1.0, 1.6)))
veg.add(path(" ".join(forest_edge), fill=P["forest"], stroke=P["forest_dark"], sw=0.7))
veg.add(path(" ".join(forest_d), fill=P["forest"]))
veg.add(path(" ".join(forest_hi), fill=P["forest_hi"], extra='opacity="0.55"'))
# scattered giant conifers, tree ferns, cycads and fungus on the open red earth
blocked = unary_union([kill.buffer(20), town.buffer(30), rock.buffer(25), river_poly.buffer(8), marsh.buffer(10),
                       track_out.buffer(25), M.mansion_rise.buffer(5)] + field_fences + [z.buffer(8) for z in dug_zones]
                      + [LineString(r).buffer(10) for r in (M.r1, M.r2, M.r3)] + [Point(M.kilns_c).buffer(120)])
lone_con, lone_fern, lone_cyc, fungus = [], [], [], []
for _ in range(700):
    x, y = rng.uniform(0, W), rng.uniform(0, 1300)
    pt = Point(x, y)
    if not land.buffer(-12).contains(pt) or blocked.contains(pt):
        continue
    near_forest = min(z.distance(pt) for z in FOREST)
    r = rng.random()
    if near_forest < 110 and r < 0.7:
        for _k in range(rng.randint(2, 6)):
            lone_con.append(conifer_d(x + rng.uniform(-11, 11), y + rng.uniform(-11, 11), rng.uniform(1.0, 1.6)))
    elif r < 0.22:
        for _k in range(rng.randint(2, 5)):
            lone_fern.append(tree_fern(x + rng.uniform(-8, 8), y + rng.uniform(-8, 8), rng.uniform(0.8, 1.15)))
    elif r < 0.45:
        for _k in range(rng.randint(1, 4)):
            lone_cyc.append(cycad_d(x + rng.uniform(-6, 6), y + rng.uniform(-6, 6), rng.uniform(0.8, 1.2)))
    elif r < 0.55:
        fungus.append(f"M{x - 2.4:.1f},{y:.1f} a2.4,1.8 0 0 1 4.8,0Z")
    elif r < 0.62:
        lone_con.append(conifer_d(x, y, rng.uniform(1.1, 1.5)))
# horsetail beds along the river above the rock
ht = []
for _ in range(240):
    t = rng.uniform(0.0, 0.26)
    p = river_line.interpolate(t, normalized=True)
    x, y = p.x + rng.choice([-1, 1]) * rng.uniform(24, 60), p.y + rng.uniform(-8, 8)
    if not kill.buffer(5).contains(Point(x, y)) and not rock.buffer(12).contains(Point(x, y)) and land.contains(Point(x, y)):
        ht.append(f"M{x:.1f},{y:.1f} l0,-5 M{x - 1.6:.1f},{y:.1f} l-1,-3.8 M{x + 1.6:.1f},{y:.1f} l1,-3.8")
veg.add(path(" ".join(ht), stroke="#5b6d44", sw=0.7))
for _ in range(90):
    x, y = rng.uniform(0, W), rng.uniform(0, 1250)
    pt = Point(x, y)
    if not land.buffer(-20).contains(pt) or blocked.buffer(15).contains(pt):
        continue
    n_ = rng.randint(4, 11)
    for _k in range(n_):
        a_, r_ = rng.uniform(0, 6.28), rng.uniform(0, 16)
        lone_con.append(conifer_d(x + r_ * math.cos(a_), y + r_ * math.sin(a_), rng.uniform(1.1, 1.8)))
    for _k in range(rng.randint(0, 3)):
        lone_fern.append(tree_fern(x + rng.uniform(-22, 22), y + rng.uniform(-22, 22), rng.uniform(0.8, 1.1)))
con_d = " ".join(lone_con)
veg.add(f'<g transform="translate(1.6,2.2)">' + path(con_d, fill="#6f5d48", extra='opacity="0.35"') + '</g>')
veg.add(path(con_d, fill=P["forest"], stroke=P["forest_dark"], sw=0.5))
veg.add(path(" ".join(lone_fern), fill=P["fern"], stroke=P["fern_dark"], sw=0.4))
veg.add(path(" ".join(lone_cyc), fill=P["cycad"], stroke=P["fern_dark"], sw=0.3))
veg.add(path(" ".join(fungus), fill="#efe4cf", stroke="#7a6550", sw=0.4))

wa = layer("water", "05 Nehir, rıhtımlar, iskeleler")
river_vis = river_draw.intersection(land.buffer(3))
wa.add(path(d_geom(river_vis), fill=P["water"]))
banks = unary_union([LineString(list(p.exterior.coords)) for p in polys(river_draw)]).intersection(land.buffer(-0.6))
wa.add(path(d_lines(banks), stroke=P["water_edge"], sw=1.0))
quays = quay_zone.difference(river_draw).intersection(town.buffer(4))
wa.add(path(d_geom(quays), fill=P["quay"], stroke=P["quay_edge"], sw=0.7))
# quay steps down to the water
steps = []
for side in (1, -1):
    off = river_line.offset_curve(side * 20.5)
    for l in geoms(off.intersection(town)):
        d = 10.0
        while d < l.length:
            p = l.interpolate(d)
            steps.append(f"M{p.x - 1.5:.1f},{p.y - 1.5:.1f} l3,3")
            d += 14
wa.add(path(" ".join(steps), stroke=P["quay_edge"], sw=0.6))
# ramps from the Boru stable halls into the river
for hgeom in boru_halls[:3]:
    c_ = hgeom.centroid
    for yy in (c_.y - 14, c_.y + 14):
        xr = river_x(yy)
        wa.add(path(d_geom(box(xr + 14, yy - 3, 1354, yy + 3)), fill="#b99f83", stroke="#6b5a46", sw=0.5))


def pier(x0, y0, x1, y1, w=6, fill="#cdb894"):
    ln = LineString([(x0, y0), (x1, y1)])
    s = path(d_geom(ln.buffer(w / 2, cap_style=2)), fill=fill, stroke="#5b4a39", sw=0.6)
    n = int(ln.length / 9)
    dots = []
    for i in range(n + 1):
        p = ln.interpolate(i * 9)
        for sgn in (-1, 1):
            dx, dy = (y1 - y0) / ln.length * w / 2 * sgn, -(x1 - x0) / ln.length * w / 2 * sgn
            dots.append(f"M{p.x + dx - 0.7:.1f},{p.y + dy:.1f} a0.7,0.7 0 1,0 1.4,0 a0.7,0.7 0 1,0 -1.4,0Z")
    return s + path(" ".join(dots), fill="#3e2f22")


# passenger quay (west, showroom) and its long stilt piers
wa.add(path(d_geom(box(860, 1224, 1122, 1246)), fill="#ece6da", stroke=P["outline"], sw=0.7))
wa.add(pier(940, 1246, 940, 1410, 8, "#efe7d7"))
wa.add(pier(1060, 1246, 1060, 1430, 8, "#efe7d7"))
# cargo and fishing quays (east, working)
wa.add(path(d_geom(box(1288, 1226, 1642, 1248)), fill=P["quay"], stroke=P["outline"], sw=0.7))
for x in (1330, 1400, 1470, 1540, 1610):
    wa.add(pier(x, 1248, x - 20 + rng.uniform(-8, 8), 1392 + rng.uniform(-20, 20), 6))
for x in (1355, 1495):  # cranes turned by Boru
    wa.add(f'<circle cx="{x}" cy="1236" r="5.5" fill="#8a7764" stroke="{P["outline"]}" stroke-width="0.7"/>'
           + path(f"M{x},1236 l15,-9", stroke=P["outline"], sw=1.6, extra='stroke-linecap="round"'))


def ship(x, y, L_, ang, hull="#6d4c34", deck="#a8865f", masts=2):
    B = L_ * 0.27
    pts = [(L_ / 2, 0), (L_ * 0.3, B / 2), (-L_ / 2 + 2, B / 2), (-L_ / 2, B * 0.3), (-L_ / 2, -B * 0.3), (-L_ / 2 + 2, -B / 2), (L_ * 0.3, -B / 2)]
    inner = [(px * 0.82, py * 0.6) for px, py in pts]
    a = math.radians(ang)
    rot = lambda p: (x + p[0] * math.cos(a) - p[1] * math.sin(a), y + p[0] * math.sin(a) + p[1] * math.cos(a))
    s = path(d_ring([rot(p) for p in pts]), fill=hull, stroke="#2b1f17", sw=0.7)
    s += path(d_ring([rot(p) for p in inner]), fill=deck, stroke="none")
    for i in range(masts):
        mx, my = rot((L_ * (0.22 - 0.4 * i / max(1, masts - 1)) if masts > 1 else 0, 0))
        s += f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{max(0.8, L_ / 40):.1f}" fill="#2b1f17"/>'
    return s


for (x, y, l, a) in [(1000, 1468, 46, 90), (1150, 1565, 60, 80), (1262, 1610, 58, 97), (880, 1600, 40, 70), (1540, 1600, 44, 105)]:
    wa.add(ship(x, y, l, a, masts=3 if l > 50 else 2))
for i in range(9):
    wa.add(ship(1360 + rng.uniform(0, 250), 1300 + rng.uniform(0, 95), rng.uniform(9, 13), rng.uniform(60, 120), hull="#8a6a4a", deck="#b89a72", masts=1))
for (x, y) in ((990, 1300), (1090, 1350)):
    wa.add(ship(x, y, 14, rng.uniform(80, 100), hull="#7a5a40", deck="#c4a77e", masts=1))


def river_walker(x, y, ang, s=1.0):
    """A hollowed giant bug that carries river traffic: oval body, long splayed legs."""
    a = math.radians(ang)
    rot = lambda px, py: (x + (px * math.cos(a) - py * math.sin(a)) * s, y + (px * math.sin(a) + py * math.cos(a)) * s)
    legs = []
    for side in (1, -1):
        for t, (kx_, ky_, ex, ey) in enumerate([(5, 6, 13, 16), (0, 8, 1, 20), (-5, 6, -13, 16)]):
            p0, p1, p2 = rot(t * 0 + (4 - t * 4), 2 * side), rot(kx_, ky_ * side), rot(ex, ey * side)
            legs.append(f"M{p0[0]:.1f},{p0[1]:.1f} L{p1[0]:.1f},{p1[1]:.1f} L{p2[0]:.1f},{p2[1]:.1f}")
    body = [rot(10 * math.cos(t), 3.6 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 18, endpoint=False)]
    return (path(" ".join(legs), stroke="#2f241c", sw=0.8, extra='stroke-linejoin="round"')
            + path(d_ring(body), fill="#7d6650", stroke="#2f241c", sw=0.6)
            + path(d_ring([rot(6 * math.cos(t), 1.8 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 12, endpoint=False)]), fill="#c9b08c"))


for yy in (560, 610, 905, 940, 1060, 1105, 1150):
    sgn = 1 if yy % 2 else -1
    xr = river_x(yy)
    d_ = river_line.project(Point(xr, yy))
    p1 = river_line.interpolate(d_ + 2)
    ang_ = math.degrees(math.atan2(p1.y - yy, p1.x - xr))
    wa.add(ship(xr + sgn * 13.5, yy, rng.uniform(11, 15), ang_, hull="#7d5a3f", deck="#c2a47b", masts=1))
wa.add(river_walker(river_x(880) + 2, 880, 66))
wa.add(river_walker(river_x(255) - 2, 255, 92, 1.1))

pl = layer("plots", "06 Ölçülmüş boş arsalar")
stakes = []
for g_ in survey:
    for p in polys(g_):
        for (x, y) in list(p.exterior.coords)[:-1]:
            stakes.append(f"M{x - 0.6:.1f},{y:.1f} a0.6,0.6 0 1,0 1.2,0 a0.6,0.6 0 1,0 -1.2,0Z")
pl.add(path(" ".join(d_geom(g_) for g_ in survey), fill="none", stroke="#9d8a72", sw=0.45, extra='stroke-dasharray="2.5 1.8"'))
pl.add(path(" ".join(stakes), fill="#6b5844"))

bl = layer("buildings", "07 Yapılar (beyaz evler, avlular)")
bl.add(path(" ".join(d_geom(p_) for p_ in plazas), fill=P["plaza"], stroke="#bca98d", sw=0.5))
bl.add(path(d_geom(square_poly), fill=P["plaza"], stroke="#c6b497", sw=0.4))
bl.add(path(" ".join(d_geom(y_) for y_ in yards), fill="#e8dcc8"))
# theatre cavea and the fighters' pit
seat = []
for r_ in range(19, 40, 3):
    arc = Point(th.x, th.y + 6).buffer(r_).exterior.intersection(box(th.x - 50, th.y - 50, th.x + 50, th.y + 5.5))
    seat.append(d_lines(arc))
bl.add(path(d_geom(theatre_cavea), fill="#d8ccb9", stroke=P["outline"], sw=0.7))
bl.add(path(" ".join(seat), stroke="#8f8373", sw=0.35))
bl.add(path(d_geom(Point(dv.x, dv.y).buffer(30).difference(Point(dv.x, dv.y).buffer(17))), fill="#d8ccb9", stroke=P["outline"], sw=0.7))
rings = " ".join(d_lines(Point(dv.x, dv.y).buffer(r_).exterior) for r_ in range(20, 30, 3))
bl.add(path(rings, stroke="#8f8373", sw=0.35))
bl.add(path(d_geom(Point(dv.x, dv.y).buffer(16.5)), fill="#b77556", stroke=P["outline"], sw=0.6))
# Navos enclave wall and drill yard
bl.add(path(d_geom(navos_wall.buffer(-2)), fill="#d6c4a6", stroke=P["wall"], sw=3.2, extra='stroke-linejoin="round"'))
# mansion garden walls, pools
bl.add(path(" ".join(d_geom(g_) for g_ in mansion_gardens), fill="#e3d2b6", stroke=P["wall"], sw=1.4))
bl.add(path(" ".join(d_geom(g_) for g_ in mansion_pools), fill=P["water"], stroke=P["outline"], sw=0.5))
for key in ("dug", "out", "knot", "east", "west", "lm"):
    bl.add(RG[key].svg())
# wind towers on rich houses
wt = []
for (x, y, a) in windtowers:
    pts = [(x + 1.8 * math.cos(a + k * math.pi / 2 + math.pi / 4) * 1.414, y + 1.8 * math.sin(a + k * math.pi / 2 + math.pi / 4) * 1.414) for k in range(4)]
    wt.append(d_ring(pts))
bl.add(path(" ".join(wt), fill="#bfae92", stroke=P["outline"], sw=0.45))
# fountain in the meydan, wells, courtyard pools
mc = LM["meydan"].centroid
bl.add(f'<circle cx="{mc.x:.1f}" cy="{mc.y:.1f}" r="7" fill="#cfc6b5" stroke="{P["outline"]}" stroke-width="0.6"/>'
       f'<circle cx="{mc.x:.1f}" cy="{mc.y:.1f}" r="4.6" fill="{P["water"]}"/>')
for (x, y, kind, inner_) in wells:
    q = Polygon(inner_).buffer(-2.2)
    if not q.is_empty and q.area > 4:
        bl.add(path(d_geom(q), fill=P["water"], stroke=P["outline"], sw=0.35, extra='opacity="0.9"'))
for sq in squares:
    c_ = sq.centroid
    bl.add(f'<circle cx="{c_.x:.1f}" cy="{c_.y:.1f}" r="2.2" fill="#9fb7ba" stroke="{P["outline"]}" stroke-width="0.5"/>')
    for k in range(rng.randint(0, 2)):
        a_ = rng.uniform(0, 6.28)
        ferns.append((c_.x + 6 * math.cos(a_), c_.y + 6 * math.sin(a_), 0.9))
# lime kilns, shell heaps
for (x, y) in kilns:
    bl.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#d9d2c4" stroke="{P["outline"]}" stroke-width="0.8"/>'
           f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#3e2f25"/>')
bl.add(path(" ".join(d_geom(s_) for s_ in shell_heaps), fill="#f4f1ea", stroke="#aaa294", sw=0.6))
# tree ferns in courtyards, squares, gardens
bl.add(path(" ".join(tree_fern(x, y, s) for (x, y, s) in ferns), fill=P["fern"], stroke=P["fern_dark"], sw=0.4))
# guard posts
for (x, y) in karakol:
    bl.add(f'<rect x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" fill="{P["wall"]}" stroke="{P["wall_dark"]}" stroke-width="0.6"/>')
# the white toll bridge on the main avenue
br = box(bridge_x - 36, MAIN_Y - 8, bridge_x + 36, MAIN_Y + 8)
bl.add(path(d_geom(br), fill="#faf8f3", stroke=P["outline"], sw=0.8))
bl.add(path(d_geom(box(bridge_x - 5, MAIN_Y - 11, bridge_x + 5, MAIN_Y + 11)), fill="#f1ece2", stroke=P["outline"], sw=0.6))
bl.add(path(f"M{bridge_x - 36:.1f},{MAIN_Y - 6} L{bridge_x + 36:.1f},{MAIN_Y - 6} M{bridge_x - 36:.1f},{MAIN_Y + 6} L{bridge_x + 36:.1f},{MAIN_Y + 6}", stroke="#b9b0a2", sw=0.4))

# ---------------------------------------------------------------- walls
wl = layer("walls", "08 Surlar, kuleler, kapılar, zincirler")


def cut_gap(line, pt, half):
    d = line.project(Point(pt))
    from shapely.ops import substring
    a = substring(line, 0, max(0, d - half))
    b = substring(line, min(line.length, d + half), line.length)
    return [a, b], line.interpolate(max(0, d - half)), line.interpolate(min(line.length, d + half))


tower_d, tower_in, wall_segs, gate_towers = [], [], [], []
for line, gate in ((west_wall, west_gate), (east_wall, east_gate)):
    segs, ga, gb = cut_gap(line, gate, 9)
    wall_segs.extend(segs)
    gate_towers.extend([ga, gb])
    gd = line.project(Point(gate))
    d = 70.0
    while d < line.length - 50:
        if abs(d - gd) > 35:
            p = line.interpolate(d)
            tower_d.append((p.x, p.y, 7.0))
        d += 84
    e = line.interpolate(line.length)
    tower_d.append((e.x, e.y, 11.5))
for g_ in gate_towers:
    tower_d.append((g_.x, g_.y, 6.5))
wall_d = " ".join(d_line(list(s.coords)) for s in wall_segs if s.length > 1)
wl.add(path(wall_d, stroke=P["wall_dark"], sw=10.5, extra='stroke-linecap="round" stroke-linejoin="round"'))
wl.add(path(wall_d, stroke=P["wall"], sw=8.6, extra='stroke-linecap="round" stroke-linejoin="round"'))
wl.add(path(wall_d, stroke=P["wall_hi"], sw=1.2, extra='stroke-linecap="round" stroke-linejoin="round" opacity="0.6"'))
wl.add(path(" ".join(f"M{x - r:.1f},{y:.1f} a{r:.1f},{r:.1f} 0 1,0 {2 * r:.1f},0 a{r:.1f},{r:.1f} 0 1,0 {-2 * r:.1f},0Z" for x, y, r in tower_d),
            fill=P["wall"], stroke=P["wall_dark"], sw=1.0))
wl.add(path(" ".join(f"M{x - r * 0.45:.1f},{y:.1f} a{r * 0.45:.1f},{r * 0.45:.1f} 0 1,0 {r * 0.9:.1f},0 a{r * 0.45:.1f},{r * 0.45:.1f} 0 1,0 {-r * 0.9:.1f},0Z" for x, y, r in tower_d),
            fill="none", stroke=P["wall_hi"], sw=0.8, extra='opacity="0.7"'))


def chain(a, b, sag=2.0):
    ln = LineString([a, b])
    n = int(ln.length / 3.2)
    s = []
    for i in range(n + 1):
        p = ln.interpolate(i * 3.2)
        t = i / max(1, n)
        yy = p.y + sag * 4 * t * (1 - t)
        rx, ry = (1.9, 1.0) if i % 2 == 0 else (1.0, 0.6)
        s.append(f'<ellipse cx="{p.x:.1f}" cy="{yy:.1f}" rx="{rx}" ry="{ry}" fill="none" stroke="#1d1916" stroke-width="0.8"/>')
    return "".join(s)


tw, te = ww_pts[-1], ew_pts[-1]
wl.add(chain((tw[0] + 11, tw[1]), (te[0] - 11, te[1]), sag=6))
wl.add(chain((1188, 426), (1216, 426), sag=1.5))
wl.add(chain((1188, 440), (1216, 440), sag=1.5))

# ---------------------------------------------------------------- the mussel rock
rk = layer("rock", "09 Midye Kayası ve Kale")
rk.add('<defs><radialGradient id="rockg" cx="0.38" cy="0.32" r="0.75">'
       f'<stop offset="0" stop-color="{P["rock_hi"]}"/><stop offset="1" stop-color="{P["rock_lo"]}"/></radialGradient></defs>')
for v, inner_dir in ((west_valve, 1), (east_valve, -1)):
    rk.add(path(d_geom(affinity.translate(v, 5, 7)), fill="#2a2018", extra='opacity="0.35"'))
    rk.add(path(d_geom(v), fill="url(#rockg)", stroke=P["rock_edge"], sw=1.6))
    minx, miny, maxx, maxy = v.bounds
    cxv, cyv = v.centroid.x, v.centroid.y
    # shell growth bands on the back (outer, north half)
    bands = []
    for k in range(1, 7):
        bnd = affinity.scale(v, 1 - k * 0.13, 1 - k * 0.13, origin=(cxv + inner_dir * -24, maxy))
        b2 = bnd.exterior.intersection(box(minx, miny - 5, maxx, (miny + maxy) / 2 + 3))
        bands.append(d_lines(b2))
    rk.add(path(" ".join(bands), stroke=P["rock_band"], sw=1.3, extra='opacity="0.9"'))
    # pale pearl-grey inner face toward the town, with the honeycomb of carved homes
    inner_face = v.intersection(box(minx - 5, (miny + maxy) / 2 + 7, maxx + 5, maxy + 5))
    rk.add(path(d_geom(inner_face), fill=P["rock_inner"], stroke="#8d8a83", sw=0.8))
    holes = []
    for yy in range(int((miny + maxy) / 2 + 12), int(maxy) - 1, 5):
        for xx in range(int(minx) + 4, int(maxx) - 3, 6):
            off = 3 if (yy // 5) % 2 else 0
            pt = Point(xx + off, yy)
            if inner_face.buffer(-2.2).contains(pt) and rng.random() < 0.82:
                holes.append(f"M{xx + off - 1.3:.1f},{yy - 1.0:.1f} h2.6 v2.0 h-2.6Z")
    rk.add(path(" ".join(holes), fill="#4a4844"))
    # carved giant eyes on the outer face, looking at the wild
    ex, ey = cxv + inner_dir * -16, miny + 14
    eye_xs = (1038, 1136) if v is west_valve else (ex - 21, ex + 21)
    for exx in eye_xs:
        rk.add(f'<path d="M{exx - 12:.1f},{ey:.1f} Q{exx:.1f},{ey - 8.5:.1f} {exx + 12:.1f},{ey:.1f} Q{exx:.1f},{ey + 8.5:.1f} {exx - 12:.1f},{ey:.1f}Z" fill="#dcd8cc" stroke="#0e1114" stroke-width="1"/>'
               f'<circle cx="{exx:.1f}" cy="{ey:.1f}" r="3.3" fill="#0e1114"/>')
    # cannon gallery: gun ports along the outer face, pointing the same way
    ports = []
    for k in range(-6, 7):
        gx_ = cxv + k * 10
        pt = Point(gx_, miny + 29)
        if v.buffer(-4).contains(pt):
            ports.append(f"M{gx_ - 2:.1f},{miny + 27:.1f} h4 v3.2 h-4Z")
    rk.add(path(" ".join(ports), fill="#0e1114"))
# the League keep on the summit of the west (bigger) half
kx, ky = M.kx, M.ky
kp = RG["keep"]
keep_out = clean_pts(rect(kx, ky - 2, 34, 26, -8))
keep_in = inset_convex(keep_out, 7)
for k in range(4):
    kp.piece([keep_out[k], keep_out[(k + 1) % 4], keep_in[(k + 1) % 4], keep_in[k]], [True, False, True, False])
kp.piece(clean_pts(rect(kx - 22, ky - 9, 11, 11, -8)))
rk.add(path(d_ring(keep_in), fill="#e6dccb", stroke="none"))
rk.add(kp.svg())

# ---------------------------------------------------------------- icons
ICON = {}
ICON["crown"] = ('<path d="M12,76 L88,76 L88,88 L12,88 Z M12,72 L16,34 L33,55 L50,22 L67,55 L84,34 L88,72 Z"/>'
                 '<circle cx="16" cy="29" r="6"/><circle cx="50" cy="17" r="7"/><circle cx="84" cy="29" r="6"/>')
_musket = '<path d="M47.5,4 L52.5,4 L52.5,66 L47.5,66 Z M44,60 L56,60 L61,95 L43,95 Z M42,58 L47,58 L47,66 L42,66 Z"/>'
ICON["muskets"] = f'<g transform="rotate(32 50 50)">{_musket}</g><g transform="rotate(-32 50 50)">{_musket}</g>'
ICON["scales"] = ('<path d="M47,14 L53,14 L53,84 L47,84 Z M30,84 L70,84 L74,94 L26,94 Z M10,20 L90,20 L90,26 L10,26 Z '
                  'M2,58 L30,58 Q16,76 2,58 Z M70,58 L98,58 Q84,76 70,58 Z"/><circle cx="50" cy="12" r="5"/>'
                  '<path d="M14,26 L5,58 M14,26 L27,58 M86,26 L73,58 M86,26 L95,58" fill="none" stroke-width="2.6"/>')
ICON["quill"] = '<path d="M88,4 Q62,10 44,38 Q32,58 25,82 L31,85 Q42,64 58,46 Q76,24 88,4 Z M25,82 L16,97 L31,86 Z"/>'
ICON["fountain"] = ('<path d="M8,60 L92,60 Q87,82 50,84 Q13,82 8,60 Z M43,84 L57,84 L61,95 L39,95 Z M46,32 L54,32 L54,60 L46,60 Z '
                    'M30,30 L70,30 Q65,41 50,41 Q35,41 30,30 Z M48,30 L52,30 L52,12 L48,12 Z"/>'
                    '<path d="M50,13 Q30,6 22,28 M50,13 Q70,6 78,28" fill="none" stroke-width="4"/>')
ICON["mask"] = ('<path fill-rule="evenodd" d="M18,14 Q50,1 82,14 L80,52 Q74,88 50,95 Q26,88 20,52 Z '
                'M27,38 Q36,29 45,38 Q36,45 27,38 Z M55,38 Q64,29 73,38 Q64,45 55,38 Z M33,61 Q50,79 67,61 Q50,70 33,61 Z"/>')
ICON["anvil"] = '<path d="M4,28 L72,28 Q92,28 97,39 Q84,41 72,44 L64,52 Q60,58 64,66 L77,66 L77,82 L23,82 L23,66 L36,66 Q40,58 36,52 L28,44 Q11,42 4,35 Z"/>'
_sword = '<path d="M47,4 L53,4 L54,64 L50,70 L46,64 Z M35,63 L65,63 L65,70 L35,70 Z M47,70 L53,70 L53,86 L47,86 Z"/><circle cx="50" cy="90" r="5"/>'
ICON["swords"] = f'<g transform="rotate(38 50 50)">{_sword}</g><g transform="rotate(-38 50 50)">{_sword}</g>'
ICON["fish"] = '<path fill-rule="evenodd" d="M6,50 Q30,20 62,44 L90,28 L81,50 L90,72 L62,56 Q30,80 6,50 Z M20,46 a4,4 0 1,0 8,0 a4,4 0 1,0 -8,0 Z"/>'
ICON["foot"] = ('<ellipse cx="50" cy="73" rx="16" ry="14"/><ellipse cx="50" cy="32" rx="7.5" ry="19"/>'
                '<ellipse cx="27" cy="45" rx="7" ry="17" transform="rotate(-38 27 45)"/><ellipse cx="73" cy="45" rx="7" ry="17" transform="rotate(38 73 45)"/>')
ICON["flag"] = '<path d="M17,5 L24,5 L24,90 L17,90 Z M9,89 L32,89 L32,96 L9,96 Z M24,9 Q52,2 88,15 Q66,24 88,34 Q52,46 24,38 Z"/>'
ICON["weight"] = '<path d="M23,40 L77,40 L91,93 L9,93 Z"/><circle cx="50" cy="25" r="12" fill="none" stroke-width="7"/>'
ICON["tankard"] = ('<path d="M24,24 L68,24 L66,92 L26,92 Z M19,16 Q29,4 40,12 Q49,1 59,12 Q69,4 74,18 L74,26 L19,26 Z"/>'
                   '<path d="M66,38 Q90,38 88,57 Q86,76 66,76" fill="none" stroke-width="8"/>')
ICON["anchor"] = ('<circle cx="50" cy="13" r="8" fill="none" stroke-width="6"/><path d="M46,20 L54,20 L54,88 L46,88 Z M30,28 L70,28 L70,35 L30,35 Z '
                  'M5,63 L14,46 L23,63 Z M77,63 L86,46 L95,63 Z"/><path d="M14,58 Q17,91 50,91 Q83,91 86,58" fill="none" stroke-width="8"/>')
ICON["tazi"] = ('<path fill-rule="evenodd" d="M28,97 Q33,70 40,55 Q42,39 50,29 Q58,19 71,19 Q81,19 87,26 L99,32 L85,36 Q76,38 70,42 '
                'Q60,50 58,63 Q56,81 61,97 Z M68,27 a3.5,3.5 0 1,0 7,0 a3.5,3.5 0 1,0 -7,0 Z M51,26 Q47,9 60,4 Q57,15 62,21 Z"/>')
_lv = []
for ang in (-165, -135, -108, -72, -45, -15):
    a = math.radians(ang)
    tx, ty = 50 + 44 * math.cos(a), 56 + 44 * math.sin(a)
    nx, ny = -math.sin(a), math.cos(a)
    _lv.append(f"M50,56 Q{50 + 22 * math.cos(a) + 7 * nx:.1f},{56 + 22 * math.sin(a) + 7 * ny:.1f} {tx:.1f},{ty:.1f} "
               f"Q{50 + 22 * math.cos(a) - 7 * nx:.1f},{56 + 22 * math.sin(a) - 7 * ny:.1f} 50,56 Z")
ICON["cycad"] = f'<path d="M45,58 L55,58 L58,95 L42,95 Z {" ".join(_lv)}"/>'
ICON["kiln"] = ('<path fill-rule="evenodd" d="M18,93 L18,58 Q18,27 50,27 Q82,27 82,58 L82,93 Z M40,93 L40,73 Q50,60 60,73 L60,93 Z"/>'
                '<circle cx="47" cy="16" r="6"/><circle cx="59" cy="9" r="5"/>')
ICON["barrel"] = ('<path d="M28,8 Q19,50 28,92 L72,92 Q81,50 72,8 Z"/>'
                  '<path d="M23,30 L77,30 M21,50 L79,50 M23,70 L77,70" fill="none" stroke="#f1e2cf" stroke-width="4"/>')
ICON["flame"] = '<path d="M50,3 Q71,29 66,46 Q80,40 78,25 Q97,52 85,76 Q75,97 50,97 Q25,97 15,76 Q5,53 24,35 Q24,52 34,56 Q28,29 50,3 Z"/>'


def icon(name, x, y, size=26, color=None, halo=True):
    color = color or P["icon"]
    s = size / 100.0
    g = f'<g transform="translate({x - size / 2:.1f},{y - size / 2:.1f}) scale({s:.4f})">'
    out = ""
    if halo:
        out += g + f'<g fill="{P["halo"]}" stroke="{P["halo"]}" stroke-width="12" stroke-linejoin="round" opacity="0.9">{ICON[name]}</g></g>'
    out += g + f'<g fill="{color}" stroke="{color}" stroke-width="0">{ICON[name]}</g></g>'
    return out


# strokes inside icon groups need a width when the group's is 0
for k in ICON:
    ICON[k] = ICON[k].replace('fill="none" stroke-width', 'fill="none" stroke="currentColor" stroke-width')


def icon_c(name, x, y, size=26, color=None, halo=True):
    c = color or P["icon"]
    return icon(name, x, y, size, c, halo).replace('stroke="currentColor"', f'stroke="{c}"', 1).replace("currentColor", c)


ic = layer("icons", "10 Simgeler (önemli yerler)")
ic.add(icon_c("crown", kx + 2, ky - 34, 30))
ic.add(icon_c("scales", LM["mizan"].centroid.x, LM["mizan"].centroid.y, 26))
ic.add(icon_c("quill", LM["yazicilar"].centroid.x, LM["yazicilar"].centroid.y - 2, 22))
ic.add(icon_c("fountain", mc.x, mc.y - 20, 22))
ic.add(icon_c("mask", th.x, th.y - 8, 26))
ic.add(icon_c("anvil", g0.x, g0.y, 26))
ic.add(icon_c("swords", dv.x, dv.y, 26))
ic.add(icon_c("fish", fb.centroid.x, fb.centroid.y - 22, 26))
ic.add(icon_c("foot", 1407, 742 + 12, 24))
ic.add(icon_c("flag", nv.centroid.x + 4, nv.centroid.y + 8, 26))
for k in ("tarti_w", "tarti_e", "tarti_r"):
    c_ = LM[k].centroid
    ic.add(icon_c("weight", c_.x, c_.y - 18 if k != "tarti_r" else c_.y + 22, 16))
for (x, y) in karakol:
    ic.add(icon_c("muskets", x, y - 13 if y > MAIN_Y else y + 13, 15))
ic.add(icon_c("tankard", 1330, 1150, 22))
ic.add(icon_c("anchor", 1000, 1345, 26))
ic.add(icon_c("anchor", 1440, 1330, 26))
ic.add(icon_c("tazi", hx, hy, 34))
for fbox in M.fields:
    c_ = fbox.centroid
    ic.add(icon_c("cycad", c_.x, c_.y, 30))
ic.add(icon_c("kiln", kx0, ky0 - 34, 24))

# ---------------------------------------------------------------- labels (Turkish only)
lb = layer("labels", "11 Yazılar")
lb.add(text(905, 650, "Gösteriş Yakası", 40, spacing=10, family=FONT, weight="500"))
lb.add(text(1565, 650, "İşçi Yakası", 40, spacing=10, family=FONT, weight="500"))
lb.add(text(1203, 372, "Midye Kayası", 22, weight="bold", spacing=3))
lb.add(text(kx - 44, ky - 22, "Kale", 15, weight="bold", anchor="end"))
lb.add(text(1203, 236, "Ölüm Tarlası", 26, italic=True, spacing=6, fill="#5b2414"))
lb.add(text(1252, 520, "Nehir Kapısı", 12.5, italic=True, anchor="start"))
lb.add(text(1197, 1505, "Deniz Kapısı", 16, italic=True))
lb.add(text(west_gate[0] - 30, MAIN_Y - 16, "Batı Kapısı", 13, anchor="end"))
lb.add(text(east_gate[0] + 30, MAIN_Y - 16, "Doğu Kapısı", 13, anchor="start"))
lb.add(text(bridge_x, MAIN_Y + 30, "Paralı Köprü", 12, italic=True))
lb.add(text(1000, 1296, "Yolcu İskelesi", 13, italic=True))
lb.add(text(1478, 1414, "Yük ve Balıkçı İskeleleri", 13, italic=True))
lb.add(text(430, 1150, "Çukur Evler", 20, italic=True, spacing=3))
lb.add(text(1975, 1150, "Çukur Evler", 20, italic=True, spacing=3))
lb.add(text(270, 905, "Konaklar", 20, italic=True, spacing=3))
lb.add(text(kx0, ky0 + 52, "Kireç Ocakları", 14, italic=True))
lb.add(text(hx, hy + 92, "Hipodrom", 22, spacing=4))
lb.add(text(1330, 114, "Otlak Bataklığı", 16, italic=True))
lb.add(text(355, 362, "Sikad Tarlaları", 15, italic=True))
lb.add(text(1930, 392, "Sikad Tarlaları", 15, italic=True))
lb.add(text(1236, 46, "Solucan Nehri", 30, italic=True, spacing=4, fill="#1f4d5d"))
lb.add(text(river_x(1000) + 38, 1000, "Solucan Nehri", 15, italic=True, spacing=2, fill="#1f4d5d", rotate=-62))
lb.add(text(1338, 1062, "İlk İniş Kampı", 14, italic=True))
lb.add(text(LM["meydan"].centroid.x, LM["meydan"].bounds[1] - 4, "Meydan", 11.5, italic=True))
lb.add(text(1420, 655, "Boru Ahırları", 11.5, italic=True))

ph = layer("placeholder", "12 Yer tutucu eski adlar (gizli)", hidden=True)
ph.add(text(860, 900, "İpekkemer?", 18, italic=True, fill="#7d6f60"))
ph.add(text(1540, 780, "Kervanlık?", 18, italic=True, fill="#7d6f60"))
ph.add(text(1120, 1100, "Yeşilkayık?", 18, italic=True, fill="#7d6f60"))

# ---------------------------------------------------------------- GM layer
gm = layer("gm", "13 GM katmanı (oyunculara gizli)")
mx, my = M.mansion_spots[4]
gm.add(path(d_geom(burned_garden), fill="#cdb79a", stroke=P["wall"], sw=1.4))
ruin = rect(mx - 6, my - 4, 34, 28, 0)
gm.add(path(d_geom(ruin.difference(ruin.buffer(-6))), fill="#3a2c26", stroke="#120c0a", sw=0.8))
for _ in range(16):
    gm.add(f'<circle cx="{mx + rng.uniform(-26, 26):.1f}" cy="{my + rng.uniform(-22, 22):.1f}" r="{rng.uniform(1.2, 3.5):.1f}" fill="#1b1310" opacity="0.75"/>')
gm.add(icon_c("flame", mx - 6, my - 4, 22, P["gm"]))
gm.add(text(mx, my + 44, "Leydi Cellyn'in yanık konağı", 13, italic=True, fill=P["gm"]))
gm.add(f'<rect x="{kx - 8:.1f}" y="{ky + 8:.1f}" width="16" height="11" fill="none" stroke="{P["gm"]}" stroke-width="1.4" stroke-dasharray="3 2"/>')
gm.add(icon_c("barrel", kx - 26, ky + 22, 16, P["gm"]))
gm.add(text(1080, 506, "Barut mahzeni", 13, italic=True, fill=P["gm"]))
gm.add(text(1080, 520, "(kalenin altında)", 11, italic=True, fill=P["gm"]))
gm.add(f'<ellipse cx="1300" cy="452" rx="28" ry="10" fill="none" stroke="{P["gm"]}" stroke-width="1.4" stroke-dasharray="4 2"/>')
gm.add(icon_c("foot", 1336, 466, 14, P["gm"]))
gm.add(text(1322, 506, "Kalan koboldlar", 13, italic=True, fill=P["gm"]))
gm.add(text(1322, 520, "(en derin sığınak katı)", 11, italic=True, fill=P["gm"]))

# ---------------------------------------------------------------- frame, title, legend, compass, scale
fr = layer("frame", "14 Başlık, lejant, pusula, ölçek")
LEG = [("crown", "Kale (Lig'in yönetim yeri)"), ("muskets", "Karakol"), ("scales", "Mizan"), ("quill", "Yazıcılar"),
       ("fountain", "Meydan"), ("mask", "Tiyatro"), ("anvil", "Loncalar"), ("swords", "Dövüş Çukuru"),
       ("fish", "Balık Pazarı"), ("foot", "Boru Ahırları"), ("flag", "Navos Kışlası (Cumhuriyet)"),
       ("weight", "Tartı (gümrük)"), ("tankard", "Taverna"), ("anchor", "İskeleler"), ("tazi", "Hipodrom"),
       ("cycad", "Sikad Tarlaları"), ("kiln", "Kireç Ocakları")]
LEG_GM = [("barrel", "Barut mahzeni"), ("foot", "Kalan koboldlar"), ("flame", "Yanık konak")]


def legend(show_gm):
    items = LEG + (LEG_GM if show_gm else [])
    rows = (len(items) + 1) // 2
    x0, y0 = 1885, H - 26 - rows * 30 - 24
    w_, h_ = 2400 - 18 - x0, rows * 30 + 36
    s = [f'<rect x="{x0}" y="{y0}" width="{w_}" height="{h_}" rx="6" fill="{P["paper"]}" stroke="{P["ink"]}" stroke-width="1.6" opacity="0.96"/>']
    for i, (ik, name) in enumerate(items):
        col, row = i // rows, i % rows
        cx_, cy_ = x0 + 26 + col * 250, y0 + 30 + row * 30
        gmc = P["gm"] if (show_gm and i >= len(LEG)) else None
        s.append(icon_c(ik, cx_, cy_ - 5, 22, gmc, halo=False))
        s.append(text(cx_ + 20, cy_ + 1, name, 14.5, anchor="start", halo=False, fill=gmc or P["ink"]))
    return "\n".join(s)


def title_block():
    s = []
    x0, y0, w_, h_ = 26, H - 236, 500, 210
    s.append(f'<rect x="{x0}" y="{y0}" width="{w_}" height="{h_}" rx="6" fill="{P["paper"]}" stroke="{P["ink"]}" stroke-width="1.6" opacity="0.96"/>')
    s.append(text(x0 + w_ / 2, y0 + 70, "MİDYEKAPI", 58, family=FONT_SC, weight="bold", spacing=6, halo=False))
    s.append(text(x0 + w_ / 2, y0 + 102, "Cumhuriyet'e bağlı özel statülü liman kenti", 17, italic=True, halo=False))
    # scale bar 0-200 m
    sx, sy = x0 + 40, y0 + 160
    for i in range(4):
        s.append(f'<rect x="{sx + i * 50}" y="{sy}" width="50" height="7" fill="{P["ink"] if i % 2 == 0 else P["paper"]}" stroke="{P["ink"]}" stroke-width="1"/>')
    for i, lab in enumerate(["0", "50", "100", "150", "200 m"]):
        s.append(text(sx + i * 50, sy - 6, lab, 12, halo=False))
    # compass: true north from the Azgaar world (the sea lies west-southwest of the town)
    cx_, cy_ = x0 + w_ - 90, y0 + 150
    ang = math.radians(198)
    tipx, tipy = cx_ + 40 * math.cos(ang), cy_ + 40 * math.sin(ang)
    tailx, taily = cx_ - 26 * math.cos(ang), cy_ - 26 * math.sin(ang)
    px_, py_ = -math.sin(ang) * 8, math.cos(ang) * 8
    s.append(f'<circle cx="{cx_}" cy="{cy_}" r="30" fill="none" stroke="{P["ink"]}" stroke-width="1"/>')
    s.append(f'<path d="M{tipx:.1f},{tipy:.1f} L{cx_ + px_:.1f},{cy_ + py_:.1f} L{tailx:.1f},{taily:.1f} L{cx_ - px_:.1f},{cy_ - py_:.1f}Z" fill="{P["ink"]}"/>')
    s.append(f'<path d="M{tipx:.1f},{tipy:.1f} L{cx_ + px_:.1f},{cy_ + py_:.1f} L{cx_:.1f},{cy_:.1f}Z" fill="{P["paper"]}" stroke="{P["ink"]}" stroke-width="0.8"/>')
    s.append(text(tipx - 12 * math.cos(ang) - 2, tipy - 12 * math.sin(ang) + 6, "K", 16, weight="bold", halo=False))
    return "\n".join(s)


def frame_svg(show_gm):
    s = [f'<rect x="4" y="4" width="{W - 8}" height="{H - 8}" fill="none" stroke="{P["ink"]}" stroke-width="5"/>',
         f'<rect x="12" y="12" width="{W - 24}" height="{H - 24}" fill="none" stroke="{P["ink"]}" stroke-width="1.2"/>',
         title_block(), legend(show_gm)]
    return "\n".join(s)


ORDER = ["ground", "country", "roads", "veg", "water", "plots", "buildings", "walls", "rock", "icons", "labels", "placeholder", "gm"]


def build(show_gm):
    body = "\n".join(LAYERS[k].svg(hidden=(not show_gm) if k == "gm" else None) for k in ORDER)
    fr.items = [frame_svg(show_gm)]
    body += "\n" + fr.svg()
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'<title>Midyekapı: şehir haritası (Watabou görünümü)</title>\n'
            f'<rect x="-10" y="-10" width="{W + 20}" height="{H + 20}" fill="{P["water"]}"/>\n{body}\n</svg>\n')


if __name__ == "__main__":
    out_dir = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(out_dir, exist_ok=True)
    files = {}
    for gm_on, name in ((False, "midyekapi-watabou-oyuncu"), (True, "midyekapi-watabou-gm")):
        svg = build(gm_on)
        fn = os.path.join(out_dir, name + ".svg")
        with open(fn, "w", encoding="utf-8") as f:
            f.write(svg)
        files[name] = fn
    print("stats:", stats, "| roof pieces:", stats["pieces"], "| blocks:", len(blocks))
    if "--png" in sys.argv:
        import cairosvg
        for name, fn in files.items():
            cairosvg.svg2png(url=fn, write_to=fn[:-4] + ".png", output_width=W * 2, output_height=H * 2)
            print("png", fn[:-4] + ".png")
        # close-up of the walled town and the harbour, player version, 2.5 px per metre
        svg = open(files["midyekapi-watabou-oyuncu"], encoding="utf-8").read()
        close = svg.replace(f'width="{W}" height="{H}" viewBox="0 0 {W} {H}"', 'width="3300" height="3025" viewBox="560 330 1320 1210"', 1)
        fn = os.path.join(out_dir, "midyekapi-watabou-sehir-oyuncu.png")
        cairosvg.svg2png(bytestring=close.encode("utf-8"), write_to=fn, output_width=3300, output_height=3025)
        print("png", fn)

"""Midyekapı city map: authored, layered SVG (Inkscape layers).

1 SVG unit = 1 metre. Sea at the bottom, mussel rock at the top (upriver).
Geometry follows "Midyekapı city brief 2026-12-12.md". Placements tagged EXTRAP
in the brief are working defaults and live in clearly named groups so they can
be moved in Inkscape. Run: python3 build_map.py  -> midyekapi.svg
"""
import math, random
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.ops import unary_union
from shapely import affinity

W, H = 2400, 1900
rnd = random.Random(1380841392)  # the old watabou seed, for reproducibility

FONT = "'Palatino Linotype','Book Antiqua',Georgia,'Liberation Serif','DejaVu Serif',serif"

# palette
C = dict(
    earth="#c98f6e", earth_dark="#b0735a", dust="#e7d5bd", beach="#b8b4ad", flats="#97a3a0",
    sea="#3f6f88", sea_deep="#335d75", river="#4a7d94", quay="#a9a39a", wall="#3b3530",
    wall_hi="#6a625a", ink="#2b2420", house="#f7f3ea", house_work="#e6e0d4", shadow="#7c6555",
    rock_back="#2c3440", rock_band="#465263", rock_inner="#d9d7d1", cliff="#a2533a",
    conifer="#2f4a3a", fern="#4d6b45", cycad="#6b7f4a", marsh="#7d8c6a", kill="#b5674a",
    label="#2b2420", gm="#8b1e1e", plot="#9c8a74", road="#d9c2a3",
)


# ---------- helpers ----------
def catmull(pts, n=12, closed=False):
    """Catmull-Rom spline through pts, returns dense point list."""
    P = list(pts)
    if closed:
        P = [P[-1]] + P + [P[0], P[1]]
    else:
        P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    if not closed:
        out.append(P[-2])
    return out


def wobble(pts, amp, freq_seed, waves=((0.012, 1.0), (0.031, 0.5), (0.07, 0.25))):
    """Perpendicular low-frequency noise along a polyline (natural, curvy walls)."""
    r = random.Random(freq_seed)
    phases = [r.uniform(0, 6.28) for _ in waves]
    out, dist = [], 0.0
    for i, (x, y) in enumerate(pts):
        if i:
            dist += math.dist(pts[i - 1], pts[i])
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        off = sum(m * math.sin(dist * f + ph) for (f, m), ph in zip(waves, phases)) * amp
        # fade noise to zero at both ends so joins stay put
        fade = min(1.0, i / 6, (len(pts) - 1 - i) / 6)
        out.append((x + nx * off * fade, y + ny * off * fade))
    return out


def d_poly(pts, closed=True):
    s = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return s + ("Z" if closed else "")


def d_geom(g):
    """SVG path data for shapely Polygon/MultiPolygon (with holes)."""
    if g.is_empty:
        return ""
    polys = [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
    parts = []
    for p in polys:
        parts.append(d_poly(list(p.exterior.coords)[:-1]))
        for h in p.interiors:
            parts.append(d_poly(list(h.coords)[:-1]))
    return " ".join(parts)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Layer:
    def __init__(self, lid, label, hidden=False):
        self.lid, self.label, self.hidden, self.items = lid, label, hidden, []

    def add(self, s):
        self.items.append(s)

    def svg(self):
        st = ' style="display:none"' if self.hidden else ""
        return (f'<g id="{self.lid}" inkscape:groupmode="layer" inkscape:label="{esc(self.label)}"{st}>\n'
                + "\n".join(self.items) + "\n</g>")


def path(d, fill="none", stroke="none", sw=1, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'


def text(x, y, s, size=18, anchor="middle", weight="normal", fill=None, italic=False, rotate=0, spacing=0, halo=True, extra=""):
    fill = fill or C["label"]
    tr = f' transform="rotate({rotate:.1f} {x:.1f} {y:.1f})"' if rotate else ""
    style = f"font-family:{FONT};font-size:{size}px;font-weight:{weight};letter-spacing:{spacing}px;" + ("font-style:italic;" if italic else "")
    base = f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" style="{style}" fill="{fill}"{tr} {extra}>{esc(s)}</text>'
    if not halo:
        return base
    h = f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" style="{style}" fill="none" stroke="#f3ead9" stroke-width="{size * 0.18:.1f}" stroke-linejoin="round" opacity="0.85"{tr}>{esc(s)}</text>'
    return h + base


# ---------- base geometry ----------
# coastline (land above, sea below). Cliffs on the inlet sides.
coast_pts = catmull([(-20, 1480), (180, 1380), (360, 1290), (520, 1248), (700, 1236), (950, 1246), (1200, 1252),
                     (1450, 1246), (1700, 1236), (1880, 1248), (2040, 1290), (2220, 1380), (2420, 1480)], n=14)
coast_line = LineString(coast_pts)
land = Polygon([(-50, -50), (W + 50, -50)] + [(W + 50, 1480)] + coast_pts[::-1] + [(-50, 1480)])
land = Polygon([(-50, -50), (W + 50, -50), (W + 50, 1490)] + list(reversed(coast_pts)) + [(-50, 1490)]).buffer(0)
# low-tide line: tidal flats between coast and this line (basin dries at low tide)
lowtide_pts = catmull([(380, 1330), (560, 1400), (800, 1470), (1200, 1500), (1600, 1470), (1840, 1400), (2020, 1330)], n=14)

# river centreline (one long bend), upriver at top
river_c = catmull([(1196, -30), (1192, 120), (1200, 300), (1200, 420), (1212, 520), (1262, 660), (1318, 800),
                   (1318, 900), (1272, 1020), (1214, 1130), (1198, 1250), (1196, 1420), (1196, 1600)], n=12)
river_line = LineString(river_c)
river = river_line.buffer(20, cap_style=2)
river_mouth = LineString([(1197, 1180), (1196, 1600)]).buffer(34, cap_style=2)
river_poly = unary_union([river, river_mouth])
quay_zone = river_line.buffer(34, cap_style=2)

# mussel rock: two valves, hinge (pointed ends) at the river gap, broad ends outward
def valve(cx, cy, length, width, pointed_right=True, seed=0):
    pts = []
    for i in range(48):
        t = i / 48 * 2 * math.pi
        x = math.cos(t)
        y = math.sin(t)
        # teardrop: narrow toward hinge side
        k = 0.55 + 0.45 * (1 - x) / 2 if pointed_right else 0.55 + 0.45 * (1 + x) / 2
        pts.append((cx + x * length / 2, cy + y * width / 2 * k))
    return Polygon(pts)

west_valve = valve(1100, 430, 172, 96, pointed_right=True)    # bigger half (keep on summit)
east_valve = valve(1296, 432, 152, 84, pointed_right=False)
# tilt them slightly open like a gaping shell
west_valve = affinity.rotate(west_valve, -8, origin=(1186, 430))
east_valve = affinity.rotate(east_valve, 8, origin=(1222, 430))
rock = unary_union([west_valve, east_valve])
wv_b, ev_b = west_valve.bounds, east_valve.bounds
west_outer = (wv_b[0] + 4, 436)
east_outer = (ev_b[2] - 4, 438)

# walls: spring from outer ends, curve to the shore, run out as breakwaters
west_wall_pts = wobble(catmull([west_outer, (930, 520), (820, 660), (720, 840), (650, 1040), (612, 1200),
                                (640, 1330), (800, 1420), (1000, 1462), (1132, 1470)], n=18), 16, 11)
east_wall_pts = wobble(catmull([east_outer, (1480, 530), (1600, 680), (1700, 860), (1765, 1050), (1790, 1200),
                                (1750, 1330), (1590, 1420), (1400, 1462), (1262, 1470)], n=18), 16, 23)
west_wall = LineString(west_wall_pts)
east_wall = LineString(east_wall_pts)

# town interior polygon: between the walls, south of the rock, north of the shore
west_on_land = [p for p in west_wall_pts if land.contains(Point(p))]
east_on_land = [p for p in east_wall_pts if land.contains(Point(p))]
town = Polygon(west_on_land + list(reversed(east_on_land))).buffer(0)
town = town.intersection(land).difference(rock.buffer(14))
town = max(town.geoms, key=lambda g: g.area) if town.geom_type == "MultiPolygon" else town
town_inner = town.buffer(-12)

# ---------- streets: the planned grid ----------
AV = 22   # "too-wide" avenues
LANE = 8
ys_av = [560, 680, 800, 920, 1040, 1160]
xs_av = [700, 820, 940, 1060, 1450, 1570, 1690]
MAIN_Y = 800
lines = []
for y in ys_av:
    lines.append((LineString([(400, y), (2000, y)]), AV if y != MAIN_Y else 30))
for x in xs_av:
    lines.append((LineString([(x, 450), (x, 1260)]), AV))
for y in [y + 60 for y in ys_av[:-1]]:
    lines.append((LineString([(400, y), (2000, y)]), LANE))
for x in [x + 60 for x in xs_av]:
    lines.append((LineString([(x, 450), (x, 1260)]), LANE))
# quay-side streets along the river
lines.append((river_line.parallel_offset(48, "left"), 12))
lines.append((river_line.parallel_offset(48, "right"), 12))
# seafront promenade
lines.append((LineString([(560, 1222), (1840, 1222)]), 20))

# landing-camp knot (first camp, crooked, old) on the east bank near the mouth
knot_area = Polygon(catmull([(1236, 1090), (1330, 1060), (1420, 1090), (1440, 1170), (1380, 1215), (1250, 1212)], n=6, closed=True))
knot_lanes = []
knot_lines = []
for i in range(9):
    a = (rnd.uniform(1240, 1430), rnd.uniform(1070, 1210))
    b = (a[0] + rnd.uniform(-70, 70), a[1] + rnd.uniform(-50, 50))
    m = ((a[0] + b[0]) / 2 + rnd.uniform(-20, 20), (a[1] + b[1]) / 2 + rnd.uniform(-20, 20))
    knot_lines.append(LineString(catmull([a, m, b], n=6)))
    knot_lanes.append(knot_lines[-1].buffer(4))
knot_streets = unary_union(knot_lanes).intersection(knot_area)

streets = unary_union([l.buffer(w / 2, cap_style=2) for l, w in lines if not l.is_empty])
streets = streets.difference(knot_area).union(knot_streets).intersection(town)

# gates where the main avenue meets each wall
main_av = LineString([(300, MAIN_Y), (2100, MAIN_Y)])
wg = west_wall.intersection(main_av)
eg = east_wall.intersection(main_av)
west_gate = (wg.x, wg.y) if wg.geom_type == "Point" else (list(wg.geoms)[0].x, MAIN_Y)
east_gate = (eg.x, eg.y) if eg.geom_type == "Point" else (list(eg.geoms)[0].x, MAIN_Y)
bx = river_line.intersection(main_av)
bridge_x = bx.x if bx.geom_type == "Point" else list(bx.geoms)[0].x

# ---------- landmark footprints (reserve ground) ----------
LM = {}
def rect(cx, cy, w, h, ang=0):
    return affinity.rotate(box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), ang, origin=(cx, cy))

west_bank_x = bridge_x - 60
LM["meydan"] = rect(bridge_x - 95, MAIN_Y - 58, 90, 70)          # square at west bridgehead
LM["mizan"] = rect(bridge_x - 170, MAIN_Y - 62, 50, 58)
LM["yazicilar"] = rect(bridge_x - 226, MAIN_Y - 58, 40, 34)
LM["tiyatro"] = Point(bridge_x - 120, MAIN_Y + 75).buffer(42)
LM["guilds"] = rect(1510, 980, 110, 72)                            # five guild halls round a yard
LM["dovus"] = Point(1630, 1110).buffer(30)
LM["balik"] = rect(1300, 1238, 90, 26)
LM["boru"] = rect(1405, 700, 120, 70, ang=0)
LM["navos"] = Polygon([(1640, 880), (1716, 880), (1745, 1010), (1660, 1010)])
LM["tarti_w"] = rect(west_gate[0] + 38, MAIN_Y - 30, 34, 22)
LM["tarti_e"] = rect(east_gate[0] - 38, MAIN_Y - 30, 34, 22)
LM["tarti_r"] = rect(1240, 492, 30, 20)
reserved = unary_union(list(LM.values())).buffer(6)

# ---------- plots and houses ----------
blocks = town_inner.difference(streets).difference(quay_zone).difference(reserved)
houses, plots, workshops, windtowers = [], [], [], []
roofs = 0

def built_prob(x, y):
    """Build-out: dense toward the sea and the main avenue, empty surveyed plots near the rock."""
    sea = (y - 480) / (1240 - 480)               # 0 at rock, 1 at shore
    av = math.exp(-abs(y - MAIN_Y) / 120) * 0.35
    br = math.exp(-math.dist((x, y), (bridge_x, MAIN_Y)) / 260) * 0.35
    p = 0.05 + 0.75 * sea ** 1.6 + av + br
    if y < 600:
        p *= 0.25
    return max(0.0, min(0.96, p))

bgeoms = list(blocks.geoms) if blocks.geom_type == "MultiPolygon" else [blocks]
for b in bgeoms:
    if b.area < 300:
        continue
    minx, miny, maxx, maxy = b.bounds
    cx = b.centroid.x
    side = "west" if cx < Point(bridge_x, 0).x and not knot_area.contains(b.centroid) else "east"
    # which bank: compare with river line x at this y
    ry = river_line.intersection(LineString([(0, b.centroid.y), (W, b.centroid.y)]))
    rx = ry.x if ry.geom_type == "Point" else (list(ry.geoms)[0].x if not ry.is_empty else 1200)
    side = "west" if cx < rx else "east"
    in_knot = knot_area.buffer(10).contains(b.centroid)
    if in_knot:
        continue
    s = 19 if side == "west" else 13
    if in_knot:
        s = 10
    y = miny + 1
    while y + s <= maxy:
        x = minx + 1
        while x + s <= maxx:
            cell = box(x, y, x + s - 2, y + s - 2)
            if b.contains(cell):
                jitter = 0 if not in_knot else rnd.uniform(-2, 2)
                cell = affinity.rotate(cell, jitter * 6, origin="centroid") if in_knot else cell
                p = built_prob(x, y) if not in_knot else 0.92
                if rnd.random() < p:
                    if side == "west" and s >= 18 and rnd.random() < 0.7:
                        inner = cell.buffer(-5.5)
                        houses.append(("court", cell, inner, side))
                        if rnd.random() < 0.28:
                            wx, wy = cell.bounds[2] - 6, cell.bounds[1] + 2
                            windtowers.append(box(wx, wy, wx + 4.5, wy + 4.5))
                    elif side == "east" and not in_knot and rnd.random() < 0.18:
                        workshops.append(box(x, y + 3, x + s - 2, y + s - 6))
                    else:
                        houses.append(("flat", cell.buffer(-1.5, join_style=2), None, side))
                    roofs += 1
                else:
                    plots.append(cell)
            x += s
        y += s

# landing-camp knot: crooked, irregular, older buildings scattered between the lanes
knot_free = knot_area.difference(knot_streets.buffer(2)).difference(quay_zone).intersection(town_inner)
placed = []
for _ in range(900):
    x, y = rnd.uniform(*knot_area.bounds[0::2]), rnd.uniform(*knot_area.bounds[1::2])
    w_, h_ = rnd.uniform(6, 12), rnd.uniform(5, 9)
    g_ = affinity.rotate(box(x, y, x + w_, y + h_), rnd.uniform(-35, 35), origin="centroid")
    if knot_free.contains(g_) and all(not g_.buffer(1.5).intersects(o) for o in placed):
        placed.append(g_)
        houses.append(("flat", g_, None, "east"))
        roofs += 1

# ---------- outside the walls ----------
# killing ground in front of the outer (north) faces
kill = Polygon(catmull([(820, 200), (1050, 160), (1350, 160), (1580, 205), (1610, 330), (1520, 470), (1420, 455),
                        (1300, 380), (1100, 380), (980, 450), (880, 470), (790, 330)], n=8, closed=True))
kill = kill.difference(rock).difference(river_poly)

dug_w = Polygon(catmull([(300, 1120), (470, 1080), (585, 1110), (596, 1215), (470, 1250), (330, 1280), (280, 1200)], n=6, closed=True)).intersection(land)
dug_e = Polygon(catmull([(1815, 1110), (1960, 1080), (2110, 1120), (2120, 1210), (2010, 1265), (1840, 1245)], n=6, closed=True)).intersection(land)
dug_w = dug_w.difference(west_wall.buffer(26))
dug_e = dug_e.difference(east_wall.buffer(26))

mansion_rise = Polygon(catmull([(80, 930), (300, 890), (460, 960), (470, 1060), (360, 1150), (160, 1170), (60, 1060)], n=6, closed=True))
hip_c = (2060, 770)
kilns_c = (2120, 1250)

# ---------- assemble layers ----------
L = {}
def layer(key, label, hidden=False):
    L[key] = Layer(key, label, hidden)
    return L[key]

ground = layer("ground", "1 Zemin")
ground.add(f'<rect x="-50" y="-50" width="{W+100}" height="{H+100}" fill="{C["sea_deep"]}"/>')
ground.add(path(d_poly(lowtide_pts + [(2400, 1900), (0, 1900)]), fill=C["sea"]))
# tidal flats + beach band
flats = Polygon(coast_pts + list(reversed(lowtide_pts))).buffer(0)
ground.add(path(d_geom(Polygon([(-50, 1480)] + coast_pts + [(W + 50, 1480), (W + 50, 1600), (-50, 1600)]).buffer(0).intersection(Polygon(lowtide_pts + [(2400, 1250), (0, 1250)]).buffer(0)) ), fill=C["flats"], extra='opacity="0.0"'))
beach = coast_line.buffer(26).intersection(Polygon([(-50, 1100), (W + 50, 1100), (W + 50, 1700), (-50, 1700)]))
ground.add(path(d_geom(land), fill=C["earth"]))
# tidal flats polygon between coast and low-tide line (central basin only)
tf = Polygon(lowtide_pts + list(reversed([p for p in coast_pts if 370 <= p[0] <= 2030]))).buffer(0)
ground.add(path(d_geom(tf), fill=C["flats"]))
ground.add(path(d_geom(beach.difference(Polygon([(0, 0), (W, 0), (W, 1100), (0, 1100)]))), fill=C["beach"]))
# white shell tide-lines ruled on the ash beach
for k in range(1, 6):
    off = coast_line.parallel_offset(k * 7.5, "right") if k else coast_line
    if not off.is_empty:
        g = off.intersection(box(420, 0, 1980, H))
        segs = [g] if g.geom_type == "LineString" else list(getattr(g, "geoms", []))
        for sgm in segs:
            ground.add(path(d_poly(list(sgm.coords), closed=False), stroke="#f4f1ea", sw=1.1, extra='stroke-dasharray="14 6 3 6" opacity="0.8"'))
# red cliffs on the inlet sides
cliffs = Layer("cliffs", "1b Kızıl yarlar")
for side_pts in ([p for p in coast_pts if p[0] < 470], [p for p in coast_pts if p[0] > 1930]):
    if len(side_pts) < 2:
        continue
    cl = LineString(side_pts)
    cliffs.add(path(d_geom(cl.buffer(18, cap_style=2).intersection(land)), fill=C["cliff"]))
    n = int(cl.length / 9)
    for i in range(n):
        p = cl.interpolate(i * 9)
        q = cl.interpolate(min(cl.length, i * 9 + 1))
        dx, dy = q.x - p.x, q.y - p.y
        Lh = math.hypot(dx, dy) or 1
        nx, ny = dy / Lh, -dx / Lh
        if ny > 0:
            nx, ny = -nx, -ny
        cliffs.add(path(f"M{p.x:.1f},{p.y:.1f} L{p.x + nx * 16:.1f},{p.y + ny * 16:.1f}", stroke="#6e3423", sw=1.4))
L["cliffs"] = cliffs

# town ground (dust) and red-dust staining
tg = layer("townground", "2 Kent zemini")
tg.add(path(d_geom(town), fill=C["dust"]))

outside = layer("outside", "3 Sur dışı (EXTRAP yerleşim)")
outside.add(path(d_geom(kill), fill=C["kill"], extra='opacity="0.85"'))
for _ in range(260):  # stumps and bones on the killing ground
    x, y = rnd.uniform(800, 1600), rnd.uniform(170, 470)
    if kill.contains(Point(x, y)):
        if rnd.random() < 0.7:
            outside.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.uniform(1.6, 3.2):.1f}" fill="#6b3d2c"/>')
        else:
            a = rnd.uniform(0, 3.14)
            outside.add(path(f"M{x - 4 * math.cos(a):.1f},{y - 4 * math.sin(a):.1f} L{x + 4 * math.cos(a):.1f},{y + 4 * math.sin(a):.1f}", stroke="#efe6d2", sw=1.3))
# dugout fields: pits 2-3 m deep, roofed with turf and rubble
for dz in (dug_w, dug_e):
    outside.add(path(d_geom(dz), fill=C["earth_dark"], extra='opacity="0.45"'))
    minx, miny, maxx, maxy = dz.bounds
    for _ in range(int(dz.area / 140)):
        x, y = rnd.uniform(minx, maxx), rnd.uniform(miny, maxy)
        if dz.buffer(-4).contains(Point(x, y)):
            w = rnd.uniform(5, 9)
            outside.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{w * 0.7:.1f}" fill="#5b3a2c" stroke="#3a241b" stroke-width="0.6" rx="1.5"/>')
# mansions on the western coastal rise
outside.add(path(d_geom(mansion_rise), fill="#d4a78a", extra='opacity="0.6"'))
mansion_spots = [(140, 990), (250, 960), (360, 1000), (190, 1080), (320, 1090), (420, 1050)]
for i, (x, y) in enumerate(mansion_spots):
    burned = (i == 4)
    if burned:
        continue  # drawn on the GM layer only
    outside.add(path(d_geom(box(x - 22, y - 18, x + 22, y + 18).difference(box(x - 11, y - 8, x + 11, y + 8))), fill=C["house"], stroke=C["ink"], sw=1.2))
    outside.add(f'<rect x="{x + 14:.1f}" y="{y - 18:.1f}" width="6" height="6" fill="#8a7a66"/>')
# lime kilns and shell heaps (eastern shore)
for i in range(5):
    x, y = kilns_c[0] - 60 + i * 30 + rnd.uniform(-5, 5), kilns_c[1] - 30 + rnd.uniform(-10, 10)
    outside.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#d8d2c6" stroke="{C["ink"]}" stroke-width="1"/><circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="#4b3a2e"/>')
for i in range(7):
    x, y = kilns_c[0] - 80 + rnd.uniform(0, 170), kilns_c[1] + rnd.uniform(-5, 25)
    outside.add(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rnd.uniform(8, 14):.1f}" ry="{rnd.uniform(4, 7):.1f}" fill="#f2efe8" stroke="#b9b2a5" stroke-width="0.8"/>')
# racing ground on the eastern flats
outside.add(f'<ellipse cx="{hip_c[0]}" cy="{hip_c[1]}" rx="160" ry="62" fill="#d6a283" stroke="{C["ink"]}" stroke-width="2"/>')
outside.add(f'<ellipse cx="{hip_c[0]}" cy="{hip_c[1]}" rx="128" ry="36" fill="{C["earth"]}" stroke="{C["ink"]}" stroke-width="1.2"/>')
outside.add(f'<rect x="{hip_c[0] - 60}" y="{hip_c[1] - 82}" width="120" height="14" fill="{C["house"]}" stroke="{C["ink"]}" stroke-width="1"/>')
# fenced cycad fields with watchtowers (wild herds raid them)
fields = [box(240, 150, 470, 330), box(500, 120, 700, 300), box(1700, 130, 1910, 300), box(1940, 170, 2160, 360)]
for f in fields:
    f = affinity.rotate(f, rnd.uniform(-8, 8), origin="centroid")
    outside.add(path(d_geom(f), fill="#9c8e5c", stroke="#5a4a32", sw=1.6, extra='stroke-dasharray="6 3" opacity="0.9"'))
    minx, miny, maxx, maxy = f.bounds
    for yy in range(int(miny) + 10, int(maxy) - 5, 14):
        for xx in range(int(minx) + 10, int(maxx) - 5, 14):
            if f.contains(Point(xx, yy)):
                outside.add(f'<circle cx="{xx}" cy="{yy}" r="2.6" fill="{C["cycad"]}"/>')
    c = list(f.exterior.coords)[0]
    outside.add(f'<rect x="{c[0] - 5:.1f}" y="{c[1] - 5:.1f}" width="10" height="10" fill="#7a5c3e" stroke="{C["ink"]}" stroke-width="1"/>')
# grazing marsh upriver
marsh = Polygon(catmull([(1000, 20), (1200, 0), (1420, 30), (1430, 130), (1300, 150), (1100, 150), (990, 110)], n=6, closed=True)).difference(river_poly)
outside.add(path(d_geom(marsh), fill=C["marsh"], extra='opacity="0.7"'))
for _ in range(220):
    x, y = rnd.uniform(990, 1430), rnd.uniform(0, 150)
    if marsh.contains(Point(x, y)):
        outside.add(path(f"M{x:.1f},{y:.1f} l0,-6 M{x + 2:.1f},{y:.1f} l1,-5", stroke="#4d5e3e", sw=0.9))

# roads outside: west gate -> mansions + inland skirting the killing ground; east gate -> racing ground
roads = layer("roads", "4 Yollar")
r1 = catmull([west_gate, (560, 790), (430, 760), (330, 640), (330, 470), (420, 300), (560, 110), (640, -30)], n=10)
r2 = catmull([(430, 760), (360, 880), (300, 960)], n=6)
r3 = catmull([east_gate, (1820, 790), (1900, 780)], n=6)
for rp, w in ((r1, 14), (r2, 9), (r3, 12)):
    roads.add(path(d_poly(rp, closed=False), stroke="#8a6a52", sw=w + 3, extra='stroke-linecap="round" stroke-linejoin="round"'))
    roads.add(path(d_poly(rp, closed=False), stroke=C["road"], sw=w, extra='stroke-linecap="round" stroke-linejoin="round"'))

# vegetation: giant conifers, tree ferns, cycads, horsetail beds, fungus (no grass, no flowers, no palms)
veg = layer("veg", "5 Bitki örtüsü")
forest_zones = [Polygon(catmull([(-50, -50), (240, -50), (210, 120), (150, 420), (60, 700), (-50, 760)], n=6, closed=True)),
                Polygon(catmull([(2180, -50), (2450, -50), (2450, 600), (2330, 560), (2240, 380), (2200, 140)], n=6, closed=True)),
                Polygon(catmull([(720, -50), (980, -50), (960, 100), (830, 150), (730, 90)], n=6, closed=True)),
                Polygon(catmull([(1460, -50), (1700, -50), (1680, 90), (1560, 120), (1470, 60)], n=6, closed=True))]
blocked = unary_union([kill.buffer(30), town.buffer(40), rock.buffer(30), river_poly.buffer(10)] + [box(*f.bounds).buffer(10) for f in fields])
def conifer(x, y, s):
    return (f'<path d="M{x:.1f},{y - s:.1f} L{x + s * 0.55:.1f},{y + s * 0.5:.1f} L{x - s * 0.55:.1f},{y + s * 0.5:.1f}Z" fill="{C["conifer"]}" stroke="#1c2d23" stroke-width="0.8"/>')
def fern(x, y, s):
    d = " ".join(f"M{x:.1f},{y:.1f} l{s * math.cos(a):.1f},{s * math.sin(a):.1f}" for a in [i * math.pi / 4 for i in range(8)])
    return path(d, stroke=C["fern"], sw=1.4)
for z in forest_zones:
    minx, miny, maxx, maxy = z.bounds
    for _ in range(int(z.area / 90)):
        x, y = rnd.uniform(minx, maxx), rnd.uniform(miny, maxy)
        if z.contains(Point(x, y)) and not blocked.contains(Point(x, y)):
            veg.add(conifer(x, y, rnd.uniform(9, 16)) if rnd.random() < 0.7 else fern(x, y, rnd.uniform(5, 8)))
# scattered tree ferns, cycads and fungus on the open red earth
for _ in range(500):
    x, y = rnd.uniform(0, W), rnd.uniform(0, 1250)
    pt = Point(x, y)
    if land.contains(pt) and not blocked.contains(pt) and not mansion_rise.contains(pt) and not dug_w.contains(pt) and not dug_e.contains(pt) \
            and math.dist((x, y), hip_c) > 190 and math.dist((x, y), kilns_c) > 110:
        r = rnd.random()
        if r < 0.35:
            veg.add(fern(x, y, rnd.uniform(4, 7)))
        elif r < 0.6:
            veg.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="{C["cycad"]}"/>')
        elif r < 0.75:
            veg.add(f'<path d="M{x - 3:.1f},{y:.1f} a3,2.4 0 0 1 6,0 Z" fill="#c9b9a2" stroke="#6b5a46" stroke-width="0.6"/>')  # fungus
        else:
            veg.add(conifer(x, y, rnd.uniform(8, 12)))
# horsetail beds along the river outside the town
for _ in range(160):
    t = rnd.uniform(0, 1)
    p = river_line.interpolate(t * 0.33, normalized=True)
    x, y = p.x + rnd.choice([-1, 1]) * rnd.uniform(26, 60), p.y + rnd.uniform(-10, 10)
    if not kill.contains(Point(x, y)) and not rock.buffer(10).contains(Point(x, y)):
        veg.add(path(f"M{x:.1f},{y:.1f} l0,-7 M{x - 2:.1f},{y:.1f} l-1,-5 M{x + 2:.1f},{y:.1f} l1,-5", stroke="#5c6e47", sw=1))

# water: river + quays
water = layer("water", "6 Nehir ve rıhtımlar")
water.add(path(d_geom(quay_zone.difference(river_poly).intersection(town.buffer(8))), fill=C["quay"], stroke="#7b746a", sw=1))
water.add(path(d_geom(river_poly.intersection(land.buffer(2))), fill=C["river"]))
water.add(path(d_geom(river_poly.difference(land)), fill=C["river"], extra='opacity="0.55"'))
# river channel across the tidal flats to the sea gate
# ramps from the Boru stables into the river
for i in range(3):
    y = 678 + i * 22
    xr = river_line.intersection(LineString([(1200, y), (1500, y)]))
    if not xr.is_empty:
        xx = xr.x if xr.geom_type == "Point" else list(xr.geoms)[0].x
        water.add(f'<rect x="{xx + 4:.1f}" y="{y - 4:.1f}" width="{1345 - xx:.1f}" height="8" fill="#b89d83" stroke="#6b5a46" stroke-width="0.8"/>')

# streets layer (drawn implicitly as gaps; add faint kerbs for the grand avenues)
st = layer("streets", "7 Caddeler")
st.add(path(d_geom(streets), fill="#efe3cf", stroke="#cdb99c", sw=0.8))

# surveyed empty plots: stakes and string lines
pl = layer("plots", "8 Ölçülmüş boş arsalar")
for c in plots:
    minx, miny, maxx, maxy = c.bounds
    pl.add(f'<rect x="{minx:.1f}" y="{miny:.1f}" width="{maxx - minx:.1f}" height="{maxy - miny:.1f}" fill="none" stroke="{C["plot"]}" stroke-width="0.7" stroke-dasharray="3 3"/>')
    pl.add(f'<circle cx="{minx:.1f}" cy="{miny:.1f}" r="0.9" fill="#6b5a46"/>')

# buildings
bl = layer("buildings", "9 Yapılar")
for kind, outer, inner, side in houses:
    fill = C["house"] if side == "west" else C["house_work"]
    bl.add(path(d_geom(affinity.translate(outer, 1.8, 2.2)), fill=C["shadow"], extra='opacity="0.55"'))
    g = outer.difference(inner) if inner is not None else outer
    bl.add(path(d_geom(g), fill=fill, stroke=C["ink"], sw=0.7))
    if inner is not None:
        bl.add(path(d_geom(inner), fill="#e9dcc8", stroke=C["ink"], sw=0.4))
        bl.add(f'<circle cx="{inner.centroid.x:.1f}" cy="{inner.centroid.y:.1f}" r="1.6" fill="{C["cycad"]}"/>')
for wsh in workshops:  # barrel-vaulted sheds on the working bank
    minx, miny, maxx, maxy = wsh.bounds
    bl.add(path(d_geom(affinity.translate(wsh, 1.8, 2.2)), fill=C["shadow"], extra='opacity="0.55"'))
    bl.add(path(d_geom(wsh), fill="#d9d1c2", stroke=C["ink"], sw=0.7))
    for k in range(1, 4):
        yy = miny + (maxy - miny) * k / 4
        bl.add(path(f"M{minx:.1f},{yy:.1f} L{maxx:.1f},{yy:.1f}", stroke="#9d9383", sw=0.5))
for wt in windtowers:
    bl.add(path(d_geom(wt), fill="#b9a789", stroke=C["ink"], sw=0.5))
# red dust at the foot of the walls: a soft band inside the town edge
bl.add(path(d_geom(town.difference(town.buffer(-10))), fill="#c47e5c", extra='opacity="0.35"'))

# landmarks
lm = layer("landmarks", "10 Önemli yapılar (EXTRAP yerleşim)")
def bld(g, fill=C["house"], sw=1.2):
    lm.add(path(d_geom(affinity.translate(g, 2.5, 3)), fill=C["shadow"], extra='opacity="0.6"'))
    lm.add(path(d_geom(g), fill=fill, stroke=C["ink"], sw=sw))
lm.add(path(d_geom(LM["meydan"]), fill="#efe6d6", stroke="#bda88a", sw=1))
lm.add(f'<circle cx="{LM["meydan"].centroid.x:.1f}" cy="{LM["meydan"].centroid.y:.1f}" r="5" fill="none" stroke="{C["ink"]}" stroke-width="1"/>')
bld(LM["mizan"].difference(LM["mizan"].buffer(-14)))
lm.add(path(d_geom(LM["mizan"].buffer(-14)), fill="#e9dcc8", stroke=C["ink"], sw=0.6))
bld(LM["yazicilar"])
th = LM["tiyatro"]
bld(th.difference(Point(th.centroid.x, th.centroid.y + 8).buffer(26)))
lm.add(path(d_geom(Point(th.centroid.x, th.centroid.y + 8).buffer(26).intersection(th)), fill="#e2d3bb", stroke=C["ink"], sw=0.6))
g = LM["guilds"]
gx, gy = g.centroid.x, g.centroid.y
for i, (dx, dy, w, h) in enumerate([(-40, -24, 26, 20), (0, -26, 30, 18), (40, -24, 26, 20), (-40, 22, 26, 22), (40, 22, 26, 22)]):
    bld(rect(gx + dx, gy + dy, w, h), fill=C["house_work"])
lm.add(path(d_geom(Point(LM["dovus"].centroid).buffer(30).difference(Point(LM["dovus"].centroid).buffer(18))), fill="#d2c3ab", stroke=C["ink"], sw=1))
lm.add(path(d_geom(Point(LM["dovus"].centroid).buffer(18)), fill="#a86a4f", stroke=C["ink"], sw=1))
bld(LM["balik"], fill="#dcd5c8")
for k in range(4):  # Boru stable halls: long vaulted halls
    bld(rect(1365 + k * 28, 700, 22, 66), fill="#d9d1c2")
nv = LM["navos"]
lm.add(path(d_geom(nv), fill="#cbbca6", stroke="#3b3530", sw=4))      # walled-off enclave
lm.add(path(d_geom(nv.buffer(-16)), fill="#bfa98a", stroke="none"))   # drill yard
for k in range(3):
    bld(rect(1670 + k * 8, 898 + k * 0, 46, 9), fill=C["house_work"])
for k in ("tarti_w", "tarti_e", "tarti_r"):
    bld(LM[k], fill="#e8e0cf")
# Karakol: League musket guard posts at the gates and the bridge
def karakol(x, y):
    lm.add(f'<rect x="{x - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" fill="#7a2f22" stroke="{C["ink"]}" stroke-width="1" transform="rotate(45 {x:.1f} {y:.1f})"/>')
karakol(west_gate[0] + 26, MAIN_Y + 22)
karakol(east_gate[0] - 26, MAIN_Y + 22)
karakol(bridge_x - 34, MAIN_Y + 22)
karakol(bridge_x + 34, MAIN_Y - 22)

# white toll bridge on the main avenue
lm.add(f'<rect x="{bridge_x - 40:.1f}" y="{MAIN_Y - 9}" width="80" height="18" fill="#fbf9f3" stroke="{C["ink"]}" stroke-width="1.4"/>')
lm.add(f'<rect x="{bridge_x - 6:.1f}" y="{MAIN_Y - 13}" width="12" height="26" fill="#fbf9f3" stroke="{C["ink"]}" stroke-width="1"/>')

# harbour: stilt piers over the tidal flats, inside the breakwaters
hb = layer("harbour", "11 Liman ve iskeleler")
def pier(x0, y0, x1, y1, w=6, fill="#9b8466"):
    ln = LineString([(x0, y0), (x1, y1)])
    hb.add(path(d_geom(ln.buffer(w / 2, cap_style=2)), fill=fill, stroke="#4b3a2b", sw=0.8))
    n = int(ln.length / 10)
    for i in range(n + 1):
        p = ln.interpolate(i * 10)
        hb.add(f'<circle cx="{p.x:.1f}" cy="{p.y:.1f}" r="1.1" fill="#3a2b20"/>')
# passenger quay (west side, showroom)
hb.add(path(d_geom(box(860, 1226, 1120, 1244)), fill="#e8e2d6", stroke=C["ink"], sw=1))
pier(940, 1244, 940, 1410, 8, "#efe9dc")
pier(1060, 1244, 1060, 1430, 8, "#efe9dc")
# cargo + fishing quays (east side, working)
hb.add(path(d_geom(box(1290, 1226, 1640, 1246)), fill=C["quay"], stroke=C["ink"], sw=1))
for x in (1330, 1400, 1470, 1540, 1610):
    pier(x, 1246, x - 20 + rnd.uniform(-8, 8), 1395 + rnd.uniform(-20, 20), 6)
# cranes turned by Boru
for x in (1355, 1495):
    hb.add(f'<circle cx="{x}" cy="1236" r="7" fill="none" stroke="{C["ink"]}" stroke-width="1.4"/><path d="M{x},1236 l16,-10" stroke="{C["ink"]}" stroke-width="2"/>')
# boats: League ships at anchor in the basin, pearl boats by the working piers
def boat(x, y, L_, ang, fill="#6b4a33"):
    g = affinity.rotate(Polygon([(x - L_ / 2, y), (x - L_ / 3, y - L_ / 7), (x + L_ / 3, y - L_ / 7), (x + L_ / 2, y), (x + L_ / 3, y + L_ / 7), (x - L_ / 3, y + L_ / 7)]), ang, origin=(x, y))
    hb.add(path(d_geom(g), fill=fill, stroke="#2b1f17", sw=0.8))
for (x, y, l, a) in [(1000, 1470, 46, 90), (1150, 1560, 60, 80), (1260, 1600, 58, 95), (900, 1600, 40, 70)]:
    boat(x, y, l, a, "#5a3e2c")
for i in range(8):
    boat(1380 + rnd.uniform(0, 230), 1300 + rnd.uniform(0, 90), 12, rnd.uniform(60, 120), "#8a6a4a")

# walls: dark dry-stone, curvy, boulders built in, round gun platforms
wl = layer("walls", "12 Surlar ve kuleler")
for wl_pts, outward in ((west_wall_pts, -1), (east_wall_pts, 1)):
    line = LineString(wl_pts)
    wl.add(path(d_poly(wl_pts, closed=False), stroke=C["wall"], sw=13, extra='stroke-linejoin="round" stroke-linecap="round"'))
    wl.add(path(d_poly(wl_pts, closed=False), stroke=C["wall_hi"], sw=4, extra='stroke-linejoin="round" stroke-linecap="round" opacity="0.7"'))
    for _ in range(int(line.length / 9)):
        p = line.interpolate(rnd.uniform(0, line.length))
        wl.add(f'<circle cx="{p.x + rnd.uniform(-5, 5):.1f}" cy="{p.y + rnd.uniform(-5, 5):.1f}" r="{rnd.uniform(2.5, 6.5):.1f}" fill="#2a2521" stroke="#57504a" stroke-width="0.6"/>')
    # gun platforms every ~140 m (skip the breakwater stretch over the flats)
    d = 90
    while d < line.length - 60:
        p = line.interpolate(d)
        if land.contains(p):
            q = line.interpolate(d + 1)
            dx, dy = q.x - p.x, q.y - p.y
            Lh = math.hypot(dx, dy) or 1
            nx, ny = -dy / Lh, dx / Lh
            cx, cy = p.x + nx * 8 * outward * -1, p.y + ny * 8 * outward * -1
            wl.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="13" fill="#3b3530" stroke="#1d1916" stroke-width="1.2"/><circle cx="{cx:.1f}" cy="{cy:.1f}" r="7" fill="#6a625a"/>')
        d += 140
# end towers with the chained sea gate between
tw, te = west_wall_pts[-1], east_wall_pts[-1]
for (x, y) in (tw, te):
    wl.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="18" fill="#3b3530" stroke="#1d1916" stroke-width="1.5"/><circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="#6a625a"/>')
def chain(a, b):
    ln = LineString([a, b])
    n = int(ln.length / 7)
    for i in range(n + 1):
        p = ln.interpolate(i * 7)
        wl.add(f'<ellipse cx="{p.x:.1f}" cy="{p.y + 2 * math.sin(i * 0.4):.1f}" rx="3.2" ry="1.8" fill="none" stroke="#1d1916" stroke-width="1.4"/>')
chain((tw[0] + 16, tw[1]), (te[0] - 16, te[1]))
# land gates (openings with flanking towers)
for (x, y) in (west_gate, east_gate):
    wl.add(f'<rect x="{x - 15:.1f}" y="{y - 15:.1f}" width="30" height="30" fill="{C["dust"]}" stroke="none"/>')
    for dy in (-17, 17):
        wl.add(f'<circle cx="{x:.1f}" cy="{y + dy:.1f}" r="10" fill="#3b3530" stroke="#1d1916" stroke-width="1.2"/>')

# the mussel rock
rk = layer("rock", "13 Midye Kayası")
for v, inner_dir in ((west_valve, 1), (east_valve, -1)):
    rk.add(path(d_geom(affinity.translate(v, 6, 8)), fill="#1a1d22", extra='opacity="0.45"'))
    rk.add(path(d_geom(v), fill=C["rock_back"], stroke="#14181d", sw=2))
    # pale pearl-grey inner (town-facing, south) face
    minx, miny, maxx, maxy = v.bounds
    inner_face = v.intersection(box(minx - 5, (miny + maxy) / 2 + 6, maxx + 5, maxy + 5))
    rk.add(path(d_geom(inner_face), fill=C["rock_inner"], stroke="#8d8a83", sw=1))
    # growth bands on the back
    cxv, cyv = v.centroid.x, v.centroid.y
    for k in range(1, 6):
        band = affinity.scale(v, 1 - k * 0.15, 1 - k * 0.15, origin=(cxv + inner_dir * -20, maxy))
        b2 = band.exterior.intersection(box(minx, miny - 5, maxx, (miny + maxy) / 2 + 4))
        segs = [b2] if b2.geom_type == "LineString" else list(getattr(b2, "geoms", []))
        for sg in segs:
            if sg.geom_type == "LineString":
                rk.add(path(d_poly(list(sg.coords), closed=False), stroke=C["rock_band"], sw=2.2))
    # carved homes: honeycomb of small dark openings on the inner face
    for yy in range(int((miny + maxy) / 2 + 12), int(maxy) - 2, 7):
        for xx in range(int(minx) + 6, int(maxx) - 4, 8):
            off = 4 if (yy // 7) % 2 else 0
            pt = Point(xx + off, yy)
            if inner_face.buffer(-3).contains(pt) and rnd.random() < 0.8:
                rk.add(f'<rect x="{xx + off - 1.6:.1f}" y="{yy - 1.3:.1f}" width="3.2" height="2.6" rx="0.8" fill="#4a4844"/>')
    # carved giant eyes on the outer (north) face, looking at the wild
    ex = cxv + inner_dir * -18
    ey = miny + 16
    for e in (-1, 1):
        exx = ex + e * 22
        rk.add(f'<path d="M{exx - 13:.1f},{ey:.1f} Q{exx:.1f},{ey - 9:.1f} {exx + 13:.1f},{ey:.1f} Q{exx:.1f},{ey + 9:.1f} {exx - 13:.1f},{ey:.1f}Z" fill="#d6d2c6" stroke="#0e1114" stroke-width="1.2"/>')
        rk.add(f'<circle cx="{exx:.1f}" cy="{ey:.1f}" r="3.6" fill="#0e1114"/>')
    # cannon gallery: row of gun ports along the outer face, pointing the same way
    for k in range(-5, 6):
        gx_ = cxv + k * 11
        pt = Point(gx_, miny + 30)
        if v.buffer(-4).contains(pt):
            rk.add(f'<rect x="{gx_ - 2.2:.1f}" y="{miny + 28:.1f}" width="4.4" height="3.6" fill="#0e1114"/>')
            rk.add(path(f"M{gx_:.1f},{miny + 28:.1f} l0,-5", stroke="#0e1114", sw=1.6))
# League keep on the summit of the west (bigger) half
kx, ky = west_valve.centroid.x - 8, west_valve.centroid.y - 4
rk.add(f'<rect x="{kx - 16:.1f}" y="{ky - 14:.1f}" width="32" height="26" fill="#efe9dd" stroke="{C["ink"]}" stroke-width="1.5"/>')
rk.add(f'<rect x="{kx - 6:.1f}" y="{ky - 6:.1f}" width="12" height="10" fill="#d7cbb6" stroke="{C["ink"]}" stroke-width="0.8"/>')
rk.add(f'<path d="M{kx:.1f},{ky - 14:.1f} l0,-12 l9,3 l-9,3" fill="#7a2f22" stroke="{C["ink"]}" stroke-width="1"/>')
# river gate: chains across the gap between the halves
gap_y = 432
chain((1188, gap_y - 6), (1214, gap_y - 6))
chain((1188, gap_y + 8), (1214, gap_y + 8))

# ---------- labels (Turkish only) ----------
lb = layer("labels", "14 Yazılar")
lb.add(text(1205, 372, "Midye Kayası", 22, weight="bold", spacing=3))
lb.add(text(kx, ky - 34, "Kale", 15, weight="bold"))
lb.add(text(1201, 520, "Nehir Kapısı", 13, italic=True))
lb.add(text(1195, 1505, "Deniz Kapısı", 15, italic=True))
lb.add(text(1205, 250, "Ölüm Tarlası", 20, italic=True, spacing=4, fill="#5a2418"))
lb.add(text(1345, 880, "Solucan Nehri", 18, italic=True, rotate=78, spacing=3, fill="#1f3d4d"))
lb.add(text(940, 640, "Gösteriş Yakası", 30, spacing=8, fill="#3b3028"))
lb.add(text(1520, 610, "İşçi Yakası", 30, spacing=8, fill="#3b3028"))
lb.add(text(west_gate[0] - 46, MAIN_Y - 26, "Batı Kapısı", 13, anchor="end"))
lb.add(text(east_gate[0] + 46, MAIN_Y - 26, "Doğu Kapısı", 13, anchor="start"))
lb.add(text(bridge_x, MAIN_Y + 34, "Paralı Köprü", 12, italic=True))
lb.add(text(1000, 1520, "Yolcu İskelesi", 13, italic=True))
lb.add(text(1470, 1445, "Yük ve Balıkçı İskeleleri", 13, italic=True))
lb.add(text(430, 1300, "Çukur Evler", 16, italic=True))
lb.add(text(1960, 1300, "Çukur Evler", 16, italic=True))
lb.add(text(270, 900, "Konaklar", 16, italic=True))
lb.add(text(kilns_c[0], kilns_c[1] + 48, "Kireç Ocakları", 13, italic=True))
lb.add(text(hip_c[0], hip_c[1] + 90, "Hipodrom", 18, weight="bold"))
lb.add(text(1215, 85, "Otlak Bataklığı", 15, italic=True))
lb.add(text(360, 140, "Sikad Tarlaları", 14, italic=True))
lb.add(text(1930, 120, "Sikad Tarlaları", 14, italic=True))
# numbered landmark markers
num = [
    (1, (kx + 26, ky + 4), "Kale (Lig'in yönetim yeri)"),
    (2, (LM["mizan"].centroid.x, LM["mizan"].centroid.y), "Mizan"),
    (3, (LM["yazicilar"].centroid.x, LM["yazicilar"].centroid.y), "Yazıcılar"),
    (4, (LM["meydan"].centroid.x, LM["meydan"].centroid.y - 18), "Meydan"),
    (5, (th.centroid.x, th.centroid.y), "Tiyatro"),
    (6, (gx, gy), "Loncalar"),
    (7, (LM["dovus"].centroid.x, LM["dovus"].centroid.y), "Dövüş Çukuru"),
    (8, (LM["balik"].centroid.x, LM["balik"].centroid.y), "Balık Pazarı"),
    (9, (1407, 742), "Boru Ahırları"),
    (10, (nv.centroid.x, nv.centroid.y), "Navos Kışlası (Cumhuriyet)"),
    (11, (LM["tarti_w"].centroid.x, LM["tarti_w"].centroid.y), "Tartı (gümrük)"),
    (12, (1330, 1150), "Taverna (ilk iniş kampı)"),
    (13, (west_gate[0] + 26, MAIN_Y + 40), "Karakol"),
]
for n_, (x, y), _name in num:
    lb.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="#f3ead9" stroke="{C["ink"]}" stroke-width="1.2"/>')
    lb.add(text(x, y + 4.2, str(n_), 11, weight="bold", halo=False))
lb.add(text(LM["tarti_e"].centroid.x, LM["tarti_e"].centroid.y - 14, "11", 10, weight="bold"))
lb.add(text(1252, 470, "11", 10, weight="bold"))

# placeholder layer: old district names, hidden by default
ph = layer("placeholder", "15 Yer tutucu eski adlar (gizli)", hidden=True)
ph.add(text(860, 900, "İpekkemer?", 18, italic=True, fill="#7d6f60"))
ph.add(text(1540, 780, "Kervanlık?", 18, italic=True, fill="#7d6f60"))
ph.add(text(1120, 1100, "Yeşilkayık?", 18, italic=True, fill="#7d6f60"))

# GM layer
gm = layer("gm", "16 GM katmanı (oyunculara gizli)")
mx, my = mansion_spots[4]
gm.add(path(d_geom(box(mx - 22, my - 18, mx + 22, my + 18).difference(box(mx - 11, my - 8, mx + 11, my + 8))), fill="#3a2c26", stroke="#120c0a", sw=1.2))
for _ in range(10):
    gm.add(f'<circle cx="{mx + rnd.uniform(-24, 24):.1f}" cy="{my + rnd.uniform(-20, 20):.1f}" r="{rnd.uniform(1.5, 4):.1f}" fill="#1b1310" opacity="0.8"/>')
gm.add(text(mx, my + 36, "Leydi Cellyn'in yanık konağı", 13, italic=True, fill=C["gm"]))
gm.add(f'<rect x="{kx - 9:.1f}" y="{ky + 12:.1f}" width="18" height="12" fill="none" stroke="{C["gm"]}" stroke-width="1.6" stroke-dasharray="3 2"/>')
gm.add(text(kx - 60, ky + 52, "Barut mahzeni (kalenin altında)", 12, italic=True, fill=C["gm"]))
gm.add(f'<ellipse cx="1300" cy="452" rx="30" ry="11" fill="none" stroke="{C["gm"]}" stroke-width="1.6" stroke-dasharray="4 2"/>')
gm.add(text(1390, 486, "Kalan koboldlar (en derin sığınak katı)", 12, italic=True, fill=C["gm"], anchor="start"))

# ---------- frame, legend, compass, scale ----------
fr = layer("frame", "17 Lejant, pusula, ölçek")
fr.add(f'<rect x="6" y="6" width="{W - 12}" height="{H - 12}" fill="none" stroke="{C["ink"]}" stroke-width="5"/>')
fr.add(f'<rect x="16" y="16" width="{W - 32}" height="{H - 32}" fill="none" stroke="{C["ink"]}" stroke-width="1.2"/>')
# title cartouche
fr.add(f'<rect x="1900" y="1560" width="470" height="300" fill="#f3ead9" stroke="{C["ink"]}" stroke-width="2"/>')
fr.add(text(2135, 1615, "MİDYEKAPI", 42, weight="bold", spacing=6, halo=False))
fr.add(text(2135, 1645, "Cumhuriyet'e bağlı özel statülü liman kenti", 14, italic=True, halo=False))
leg = [n for n in num]
for i, (n_, _, name) in enumerate(leg):
    col, row = i // 7, i % 7
    x0, y0 = 1925 + col * 225, 1685 + row * 23
    fr.add(f'<circle cx="{x0:.1f}" cy="{y0 - 4:.1f}" r="8" fill="#f3ead9" stroke="{C["ink"]}" stroke-width="1"/>')
    fr.add(text(x0, y0, str(n_), 10, weight="bold", halo=False))
    fr.add(text(x0 + 14, y0, name, 13, anchor="start", halo=False))
# scale bar 0-200 m
sx, sy = 60, 1820
for i in range(4):
    fr.add(f'<rect x="{sx + i * 50}" y="{sy}" width="50" height="8" fill="{C["ink"] if i % 2 == 0 else "#f3ead9"}" stroke="{C["ink"]}" stroke-width="1"/>')
for i, lab in enumerate(["0", "50", "100", "150", "200 m"]):
    fr.add(text(sx + i * 50, sy - 6, lab, 12, halo=True))
# compass: true north from the Azgaar world (sea lies west-southwest of the town)
cx_, cy_ = 2270, 120
ang = 198  # map-screen angle of true north after rotating the sea to the bottom
rad = math.radians(ang)
tipx, tipy = cx_ + 46 * math.cos(rad), cy_ + 46 * math.sin(rad)
tailx, taily = cx_ - 30 * math.cos(rad), cy_ - 30 * math.sin(rad)
px, py = -math.sin(rad) * 10, math.cos(rad) * 10
fr.add(f'<circle cx="{cx_}" cy="{cy_}" r="52" fill="#f3ead9" stroke="{C["ink"]}" stroke-width="1.5" opacity="0.9"/>')
fr.add(f'<path d="M{tipx:.1f},{tipy:.1f} L{cx_ + px:.1f},{cy_ + py:.1f} L{tailx:.1f},{taily:.1f} L{cx_ - px:.1f},{cy_ - py:.1f}Z" fill="{C["ink"]}"/>')
fr.add(f'<path d="M{tipx:.1f},{tipy:.1f} L{cx_ + px:.1f},{cy_ + py:.1f} L{cx_:.1f},{cy_:.1f}Z" fill="#f3ead9" stroke="{C["ink"]}" stroke-width="0.8"/>')
fr.add(text(tipx - 14, tipy - 4, "K", 18, weight="bold"))

order = ["ground", "cliffs", "townground", "outside", "roads", "veg", "water", "streets", "plots", "buildings",
         "landmarks", "harbour", "walls", "rock", "labels", "placeholder", "gm", "frame"]

def build(show_gm=True):
    L["gm"].hidden = not show_gm
    body = "\n".join(L[k].svg() for k in order)
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
            f'width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'<title>Midyekapı: şehir haritası (taslak)</title>\n{body}\n</svg>\n')

if __name__ == "__main__":
    import sys
    with open("midyekapi-gm.svg", "w", encoding="utf-8") as f:
        f.write(build(True))
    with open("midyekapi-oyuncu.svg", "w", encoding="utf-8") as f:
        f.write(build(False))
    print("roofs inside walls:", roofs, "| courtyard/flat houses:", len(houses), "| workshops:", len(workshops),
          "| empty plots:", len(plots), "| town area ha:", round(town.area / 10000, 1))

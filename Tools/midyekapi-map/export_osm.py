"""Export the Midyekapı layout (build_map.py geometry) for Magna Urbis's OpenStreetMap importer.

Writes:
  layout.json  features in import-square metres (x east, y south, origin = NW corner of the square)
  dem.bin      Float32 relief, GRID x GRID, north-up, cell-centred, metres (the mussel rock is in here)
The Node side (make_muproj.mjs) turns metres into lat/lon with Magna Urbis's own projection and runs importOsm.
"""
import json, math, struct
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely import affinity

import build_map as M

SIZE, GRID = 2400.0, 512
OX, OY = 0.0, -250.0            # map coords of the square's NW corner
CELL = SIZE / GRID

feats = []
def sq(p):
    return [round(p[0] - OX, 2), round(p[1] - OY, 2)]
def way(coords, tags, closed=False):
    cs = [sq(c) for c in coords]
    if closed and cs[0] != cs[-1]:
        cs.append(cs[0])
    feats.append({"type": "way", "tags": tags, "coords": cs})
def node(p, tags):
    feats.append({"type": "node", "tags": tags, "coords": [sq(p)]})
def area(poly, tags):
    """Polygon (with holes) -> way, or multipolygon relation when it has holes."""
    polys = [poly] if poly.geom_type == "Polygon" else list(poly.geoms)
    for p in polys:
        if p.is_empty or p.area < 1:
            continue
        p = shapely.geometry.polygon.orient(p, 1.0)
        outer = list(p.exterior.coords)
        if not p.interiors:
            way(outer, tags, closed=True)
        else:
            feats.append({"type": "relation", "tags": {**tags, "type": "multipolygon"},
                          "outer": [sq(c) for c in outer],
                          "inner": [[sq(c) for c in h.coords] for h in p.interiors]})
def lines_of(g):
    if g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [g]
    return [x for x in getattr(g, "geoms", []) if x.geom_type == "LineString"]

# ---------- coast, river ----------
way(M.coast_pts, {"natural": "coastline"})
river_center = LineString(M.river_c)
_rl = river_center.intersection(M.land)          # stop the river at the shore (its label stays on land)
_rl = max(_rl.geoms, key=lambda g: g.length) if _rl.geom_type != "LineString" else _rl
way(list(_rl.coords), {"waterway": "river", "width": "40", "name": "Solucan Nehri"})
area(M.river_poly.intersection(M.land), {"natural": "water", "water": "river"})

# ---------- walls, towers, gates ----------
for pts in (M.west_wall_pts, M.east_wall_pts):
    way(pts, {"barrier": "city_wall", "wall": "dry_stone", "height": "10"})
    line = LineString(pts)
    d = 90
    while d < line.length - 60:
        p = line.interpolate(d)
        node((p.x, p.y), {"man_made": "tower", "tower:type": "defensive"})
        d += 140
    node(pts[-1], {"man_made": "tower", "tower:type": "defensive"})      # sea-gate towers
node(M.west_gate, {"barrier": "city_gate", "name": "Batı Kapısı"})
node(M.east_gate, {"barrier": "city_gate", "name": "Doğu Kapısı"})

# ---------- streets (cut at the river: one bridge, ferries elsewhere) ----------
river_cut = M.river_poly.buffer(4)
town = M.town
for line, w in M.lines:
    if line.is_empty:
        continue
    inside = line.intersection(town.buffer(-2))
    for seg in lines_of(inside):
        for piece in lines_of(seg.difference(river_cut)):
            if piece.length < 12:
                continue
            hw = "pedestrian" if w in (12, 20) else ("residential" if w >= 22 else "living_street")
            way(list(piece.coords), {"highway": hw, "width": str(w)})
# the white toll bridge on the main avenue
bx = M.bridge_x
way([(bx - 34, M.MAIN_Y), (bx + 34, M.MAIN_Y)], {"highway": "residential", "bridge": "yes", "width": "14", "name": "Paralı Köprü"})
# landing-camp lanes (crooked)
for ln in M.knot_lines:
    for piece in lines_of(ln.intersection(M.knot_area).difference(river_cut)):
        if piece.length > 8:
            way(list(piece.coords), {"highway": "footway", "width": "4"})
# roads outside the walls
way(M.r1, {"highway": "tertiary", "width": "10"})
way(M.r2, {"highway": "track", "width": "6"})
way(M.r3, {"highway": "track", "width": "8"})

# ---------- squares ----------
area(M.LM["meydan"], {"place": "square", "name": "Meydan"})
area(M.LM["navos"].buffer(-16), {"place": "square"})
area(M.LM["dovus"], {"place": "square", "name": "Dövüş Çukuru"})

# ---------- buildings ----------
for kind, outer, inner, side in M.houses:
    g = outer.difference(inner) if inner is not None else outer
    area(g, {"building": "house", "building:levels": "2" if side == "west" else "1"})
for wsh in M.workshops:
    area(wsh, {"building": "industrial", "roof:shape": "round"})
for wt in M.windtowers:  # wind towers on rich houses
    area(wt.buffer(0.6, join_style=2), {"building": "yes", "height": "11", "building:levels": "3"})

LM = M.LM
area(LM["mizan"].difference(LM["mizan"].buffer(-14)), {"building": "public", "building:levels": "2"})
area(LM["yazicilar"], {"building": "office", "building:levels": "2"})
th = LM["tiyatro"]
area(th.difference(Point(th.centroid.x, th.centroid.y + 8).buffer(26)), {"building": "civic", "height": "11"})
gx, gy = LM["guilds"].centroid.x, LM["guilds"].centroid.y
for dx, dy, w, h in [(-40, -24, 26, 20), (0, -26, 30, 18), (40, -24, 26, 20), (-40, 22, 26, 22), (40, 22, 26, 22)]:
    area(M.rect(gx + dx, gy + dy, w, h), {"building": "civic", "building:levels": "2"})
area(LM["balik"], {"building": "retail", "building:levels": "1"})
for k in range(4):
    area(M.rect(1365 + k * 28, 700, 22, 66), {"building": "barn", "roof:shape": "round", "height": "8"})
nv = LM["navos"]
way(list(nv.exterior.coords), {"barrier": "wall", "height": "5"}, closed=True)
for k in range(3):
    area(M.rect(1690, 900 + k * 14, 46, 9), {"building": "civic", "building:levels": "2"})
for k in ("tarti_w", "tarti_e", "tarti_r"):
    area(LM[k], {"building": "public", "building:levels": "1"})
for (x, y) in [(M.west_gate[0] + 26, M.MAIN_Y + 22), (M.east_gate[0] - 26, M.MAIN_Y + 22), (bx - 34, M.MAIN_Y + 22), (bx + 34, M.MAIN_Y - 22)]:
    area(M.rect(x, y, 7, 7), {"building": "yes", "building:levels": "2"})        # karakol posts
# the League keep on the summit of the west (bigger) half
area(M.rect(M.kx, M.ky, 30, 24), {"building": "castle", "historic": "castle", "name": "Kale", "height": "16", "roof:shape": "flat"})
# landing-camp knot houses come from M.houses (already added)

# outside the walls
for i, (x, y) in enumerate(M.mansion_spots):
    if i == 4:
        continue  # Leydi Cellyn's burned manor: GM only, not in the player world
    area(box(x - 22, y - 18, x + 22, y + 18).difference(box(x - 11, y - 8, x + 11, y + 8)), {"building": "house", "building:levels": "2"})
rnd = M.random.Random(7)
for dz in (M.dug_w, M.dug_e):
    minx, miny, maxx, maxy = dz.bounds
    for _ in range(int(dz.area / 140)):
        x, y = rnd.uniform(minx, maxx), rnd.uniform(miny, maxy)
        if dz.buffer(-4).contains(Point(x, y)):
            w = rnd.uniform(5, 9)
            area(box(x, y, x + w, y + w * 0.7), {"building": "hut", "height": "1.2", "building:levels": "1"})
for i in range(5):
    x, y = M.kilns_c[0] - 60 + i * 30, M.kilns_c[1] - 30
    area(Point(x, y).buffer(7, quad_segs=4), {"building": "industrial", "height": "5"})
hx, hy = M.hip_c
track = [(hx + 144 * math.cos(a), hy + 50 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 49)]
way(track, {"highway": "track", "width": "14"}, closed=True)
area(box(hx - 60, hy - 82, hx + 60, hy - 68), {"building": "civic", "height": "7"})

# harbour: stilt piers as bridge decks over the basin
for x0, y1, w in [(940, 1410, 8), (1060, 1430, 8)]:
    way([(x0, 1236), (x0, y1)], {"highway": "footway", "bridge": "yes", "width": str(w)})
for x in (1330, 1400, 1470, 1540, 1610):
    way([(x, 1240), (x - 20, 1395)], {"highway": "footway", "bridge": "yes", "width": "6"})

# ---------- land use ----------
area(M.town, {"landuse": "residential"})
for f in M.fields:
    area(f, {"landuse": "farmland", "crop": "cycad"})
    way(list(f.exterior.coords), {"barrier": "fence"}, closed=True)
    c = list(f.exterior.coords)[0]
    area(M.rect(c[0], c[1], 7, 7), {"building": "tower", "height": "9"})
for z in M.forest_zones:
    area(z.intersection(box(-40, -240, 2440, 2140)).difference(M.blocked), {"landuse": "forest", "leaf_type": "needleleaved"})
area(M.marsh, {"natural": "wetland"})

# ---------- names (Turkish only) ----------
node((bx, M.MAIN_Y), {"place": "town", "name": "Midyekapı"})
labels = [
    ((M.LM["mizan"].centroid.x, M.LM["mizan"].centroid.y), "Mizan"),
    ((M.LM["yazicilar"].centroid.x, M.LM["yazicilar"].centroid.y), "Yazıcılar"),
    ((th.centroid.x, th.centroid.y), "Tiyatro"),
    ((gx, gy), "Loncalar"),
    ((M.LM["balik"].centroid.x, M.LM["balik"].centroid.y), "Balık Pazarı"),
    ((1407, 742), "Boru Ahırları"),
    ((nv.centroid.x, nv.centroid.y), "Navos Kışlası"),
    ((M.LM["tarti_w"].centroid.x, M.LM["tarti_w"].centroid.y), "Tartı"),
    ((M.LM["tarti_e"].centroid.x, M.LM["tarti_e"].centroid.y), "Tartı"),
    ((1240, 492), "Nehir Kapısı"),
    ((1330, 1150), "Taverna"),
    ((1200, 1490), "Deniz Kapısı"),
    ((1205, 372), "Midye Kayası"),
    ((1205, 250), "Ölüm Tarlası"),
    ((430, 1180), "Çukur Evler"),
    ((1960, 1180), "Çukur Evler"),
    ((270, 905), "Konaklar"),
    ((M.kilns_c[0], M.kilns_c[1] + 30), "Kireç Ocakları"),
    ((hx, hy), "Hipodrom"),
    ((1215, 85), "Otlak Bataklığı"),
    ((1000, 1380), "Yolcu İskelesi"),
    ((1470, 1380), "Yük ve Balıkçı İskeleleri"),
]
for p, name in labels:
    node(p, {"place": "locality", "name": name})
node((900, 640), {"place": "quarter", "name": "Gösteriş Yakası"})
node((1540, 610), {"place": "quarter", "name": "İşçi Yakası"})

# ---------- relief ----------
X = (np.arange(GRID) + 0.5) * CELL + OX
Y = (np.arange(GRID) + 0.5) * CELL + OY
XX, YY = np.meshgrid(X, Y)          # row 0 = north (top of the map)
def mask(geom):
    return shapely.contains_xy(geom, XX, YY)
def dist_to(geom):
    pts = shapely.points(XX.ravel(), YY.ravel())
    return shapely.distance(geom, pts).reshape(XX.shape)
def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)

land_m = mask(M.land) | (YY < 0)              # the land polygon stops at y=-50; the square reaches y=-250
# gentle plain rising inland (north)
h = 2.0 + 10.0 * np.clip((1250 - YY) / 1500.0, 0, 1)
# small undulations
h += 0.8 * np.sin(XX / 97.0) * np.cos(YY / 131.0)
# coastal rise for the mansions (west)
h += 12.0 * np.exp(-(((XX - 270) / 190) ** 2 + ((YY - 1030) / 150) ** 2))
# red cliffs on the inlet sides: the land stands high right at the shore
cliff_w = 1 - smooth(470, 600, XX)
cliff_e = smooth(1820, 1950, XX)
h += 16.0 * np.maximum(cliff_w, cliff_e) * smooth(900, 1150, YY)
# town ground: keep it gentle and low toward the sea
town_m = mask(M.town.buffer(30))
h = np.where(town_m, 2.0 + 5.0 * np.clip((1240 - YY) / 800.0, 0, 1), h)
# river valley: carve a channel and soften the banks
dr = dist_to(river_center)
surface = 0.4 + 5.0 * np.clip((1250 - YY) / 1300.0, 0, 1)
h = np.where(dr < 22, surface - 1.2, h)
bank = smooth(22, 70, dr)
h = np.where((dr >= 22) & (dr < 70), surface + (h - surface) * bank + 1.2 * (1 - bank), h)
# the mussel rock: two valves ~80 m high. Each is a whaleback: steep near its foot, rounded on top, the crest pushed
# toward the inner (town, south) face so that face is the cliff; growth bands on the outer (north) back.
for v, top in ((M.west_valve, 84.0), (M.east_valve, 76.0)):
    inside = mask(v)
    d_in = np.where(inside, dist_to(v.exterior), 0.0)
    u = np.clip(d_in / max(float(d_in.max()), 1.0), 0, 1)
    cy = v.centroid.y
    south = YY > cy
    prof = np.where(south, u ** 0.28, u ** 0.62)            # inner face steep, outer back convex
    bands = np.where(south, 0.0, 1.6 * np.abs(np.sin(d_in / 4.2)))  # shell growth bands on the back
    rock_h = h + top * prof - bands * (u < 0.92)
    h = np.where(inside, np.maximum(h, rock_h), h)
# a level summit for the League keep on the west (bigger) half
keep_pad = M.rect(M.kx, M.ky, 44, 36)
pad = mask(keep_pad.intersection(M.west_valve))
h = np.where(pad, float(h[mask(Point(M.kx, M.ky).buffer(6))].max()), h)
# killing ground: flat cleared earth in front of the outer faces
kill_m = mask(M.kill)
h = np.where(kill_m, np.minimum(h, 9.5 + 0.0 * h), h)
# the shore: land comes down to the waterline in a low ramp, so Magna Urbis paints a beach there; the inlet sides keep
# their red cliffs (no ramp where the cliff rise is)
sea_d = dist_to(M.coast_line)
cliffness = np.maximum(cliff_w, cliff_e) * smooth(900, 1150, YY)
ramp = 0.15 + 0.028 * sea_d
h = np.where(land_m & (sea_d < 120), np.minimum(h, ramp + (h - ramp) * cliffness), h)
# sea floor: shallow in the basin (tidal flats), deeper offshore
h = np.where(land_m, np.maximum(h, 0.15), -2.0 - np.clip(sea_d / 35.0, 0, 14))
dem = h.astype(np.float32)
dem.tofile("dem.bin")

# ---------- the walls as one Magna Urbis enclosure (drawn by its own wall renderer, 2D and 3D) ----------
# One ring: west wall (rock -> sea), the sea gate, east wall (sea -> rock), back over the rock. The two jumps are
# 'shore' openings, so no curtain is drawn there: the walls stay two open walls that never meet.
def P(p):
    return {"x": round(p[0] - OX, 3), "y": round(p[1] - OY, 3)}
def shape(poly):
    poly = shapely.geometry.polygon.orient(poly, 1.0)
    return {"outer": [P(c) for c in list(poly.exterior.coords)[:-1]], "holes": []}
W_pts, E_pts = list(M.west_wall_pts), list(M.east_wall_pts)
ring = W_pts + E_pts[::-1]
ring_poly = Polygon(ring).buffer(0)
def outward(p, step=3.0):
    line = LineString(ring + [ring[0]])
    s = line.project(Point(p))
    a, b = line.interpolate(max(0, s - 2)), line.interpolate(min(line.length, s + 2))
    tx, ty = b.x - a.x, b.y - a.y
    n = math.hypot(tx, ty) or 1
    nx, ny = -ty / n, tx / n
    return (nx, ny) if not ring_poly.contains(Point(p[0] + nx * step, p[1] + ny * step)) else (-nx, -ny)
def disc(c, r, k=18):
    return Polygon([(c[0] + r * math.cos(2 * math.pi * i / k), c[1] + r * math.sin(2 * math.pi * i / k)) for i in range(k)])
towers, towers_detail = [], []
def tower(anchor, r, height, kind="flank"):
    ox, oy = outward(anchor)
    c = (anchor[0] + ox * r * 0.45, anchor[1] + oy * r * 0.45)
    towers.append(P(anchor))
    towers_detail.append({"anchor": P(anchor), "center": P(c), "shape": "round", "radius_m": r, "angle": 0, "height_m": height,
                          "kind": kind, "footprint": shape(disc(c, r))})
for pts in (W_pts, E_pts):
    line = LineString(pts)
    d = 90
    while d < line.length - 60:
        q = line.interpolate(d)
        if min(Point(q).distance(Point(g)) for g in (M.west_gate, M.east_gate)) > 30:
            tower((q.x, q.y), 6.0, 13.0)           # round gun platforms
        d += 140
    tower(pts[-1], 9.0, 15.0)                       # the two sea-gate towers at the breakwater heads
gates, gatehouses = [], []
for gi, g in enumerate((M.west_gate, M.east_gate)):
    gates.append(P(g))
    ox, oy = outward(g)
    tx, ty = -oy, ox                                # along the wall
    pw = 9.0
    masses = [M.rect(g[0] + tx * s * (pw / 2 + 4.5), g[1] + ty * s * (pw / 2 + 4.5), 9, 9, math.degrees(math.atan2(ty, tx))) for s in (-1, 1)]
    roof = M.rect(g[0], g[1], pw + 18, 9, math.degrees(math.atan2(ty, tx)))
    gatehouses.append({"gate": gi, "kind": "twin-tower", "shape": shape(roof), "masses": [shape(m) for m in masses],
                       "passage": [P((g[0] + ox * 10, g[1] + oy * 10)), P((g[0] - ox * 10, g[1] - oy * 10))],
                       "passage_width_m": pw, "height_m": 14.0})
for a, b in ((W_pts[-1], E_pts[-1]), (E_pts[0], W_pts[0])):  # sea gate, then the rock and the river gate
    gates.append(P(a))
    gatehouses.append({"gate": len(gates) - 1, "kind": "shore", "shape": shape(LineString([a, b]).buffer(1.0)), "masses": [],
                       "passage": [P(a), P(b)], "passage_width_m": 0, "height_m": 0})
def chain(a, b):
    return {"kind": "river-chain", "shape": shape(LineString([a, b]).buffer(0.6, cap_style=2)), "height_m": 0.3, "passage": [P(a), P(b)]}
wa, ea = W_pts[-1], E_pts[-1]
L = math.hypot(ea[0] - wa[0], ea[1] - wa[1])
ux, uy = (ea[0] - wa[0]) / L, (ea[1] - wa[1]) / L
outworks = [
    chain((wa[0] + ux * 9, wa[1] + uy * 9), (ea[0] - ux * 9, ea[1] - uy * 9)),        # the chained sea gate
    chain((1178, 432), (1226, 432)),                                                  # the chained river gate
] + [{"kind": "glacis", "shape": shape(k), "height_m": 0}                        # the killing ground, both banks
     for k in ([M.kill] if M.kill.geom_type == "Polygon" else list(M.kill.geoms)) if k.area > 500]
enclosure = {"edit_key": "midyekapi-walls", "path": [P(p) for p in ring], "kind": "wall", "style": "curtain", "material": "earth-stone",   # dark dry-stone in 2D; coursed faces in 3D
             "curtain_width_m": 5.0, "height_m": 10.0, "gates": gates, "towers": towers, "towers_detail": towers_detail,
             "gatehouses": gatehouses, "outworks": outworks}

with open("layout.json", "w", encoding="utf-8") as f:
    json.dump({"size": SIZE, "grid": GRID, "features": feats, "enclosure": enclosure, "population": 16000}, f, ensure_ascii=False)
print("enclosure: ring", len(ring), "towers", len(towers), "gatehouses", len(gatehouses), "outworks", len(outworks))
n = {}
for ft in feats:
    n[ft["type"]] = n.get(ft["type"], 0) + 1
print("features", n, "dem", float(dem.min()), float(dem.max()))
